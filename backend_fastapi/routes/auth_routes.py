import uuid
import time
import re
import sqlite3
import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from database import get_db
from auth import pwd_context, create_access_token
from models import SignupRequest, LoginRequest, WechatCodeRequest, WechatBindRequest, WechatSearchRequest
from repair_taxonomy import DORM_BUILDINGS
from phone_crypto import encrypt_phone, decrypt_phone
import wechat_auth

router = APIRouter()


@router.post("/api/register")
async def register(payload: SignupRequest):
    # 报修申请人统一注册为 user，可提交报修申请。
    role = 'user'

    name = payload.username.strip()
    phone = payload.phone.strip()
    student_id = payload.userId.strip()
    building = payload.dormBuilding.strip()
    name_pattern = re.compile(r"[\u4e00-\u9fa5]+")
    phone_pattern = re.compile(r"^1[3-9]\d{9}$")
    PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[^\s]{6,10}$")
    if not name or not phone or not student_id or not building:
        raise HTTPException(status_code=400, detail="姓名、学号/工号、手机号和楼栋均为必填项")
    if not name_pattern.match(name):
        raise HTTPException(status_code=400, detail="姓名无效，请填写正确的中文姓名")
    if not phone_pattern.match(phone):
        raise HTTPException(status_code=400, detail="手机号码无效，请填写正确的号码")
    if not re.fullmatch(r"[0-9]{8,9}", student_id):
        raise HTTPException(status_code=400, detail="学号/工号无效，请填写8~9位学号/工号")
    if building not in DORM_BUILDINGS:
        raise HTTPException(status_code=400, detail="楼栋选择无效")
    if not PASSWORD_PATTERN.match(payload.password):
        raise HTTPException(status_code=400, detail="密码需包含大小写字母和数字，6-10位")
    if payload.confirmPassword is not None and payload.password != payload.confirmPassword:
        raise HTTPException(status_code=400, detail="两次输入的密码不一致")

    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM users WHERE studentId = ?", (student_id,)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="该学号/工号已注册")

        user_id = str(uuid.uuid4())
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        hashed_password = pwd_context.hash(payload.password or "")
        identity = None
        if payload.wechatPendingToken:
            try:
                identity = wechat_auth.pending_identity(payload.wechatPendingToken)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            identity_column = wechat_auth.identity_column(identity["provider"])
            already_bound = conn.execute(f"SELECT 1 FROM users WHERE {identity_column} = ?", (identity["openId"],)).fetchone()
            if already_bound:
                raise HTTPException(status_code=409, detail="该微信账号已绑定其他用户")
            union_id = identity["unionId"]
            if union_id and conn.execute("SELECT 1 FROM users WHERE wechatUnionId = ?", (union_id,)).fetchone():
                raise HTTPException(status_code=409, detail="该微信账号已绑定其他用户，请选择绑定已有账号")

        website_open_id = identity["openId"] if identity and identity["provider"] == wechat_auth.WEBSITE_PROVIDER else None
        mp_open_id = identity["openId"] if identity and identity["provider"] == wechat_auth.OFFICIAL_ACCOUNT_PROVIDER else None
        union_id = identity["unionId"] if identity else None

        conn.execute(
            "INSERT INTO users (id, name, password, role, studentId, dormBuilding, phone, skills, wechatOpenId, wechatMpOpenId, wechatUnionId, createdAt) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, name, hashed_password, role, student_id, building, encrypt_phone(phone), "", website_open_id, mp_open_id, union_id, now),
        )
        conn.commit()
    finally:
        conn.close()
    print(f"[/api/register] User account registered: {name} ({student_id})")
    return JSONResponse(
        status_code=201,
        content={"status": "success", "success": True, "message": "注册成功", "data": None},
    )


@router.post("/api/login")
def login(payload: LoginRequest):
    identifier = payload.userId.strip()
    if not identifier:
        raise HTTPException(status_code=400, detail="请输入学号/工号")
    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE studentId = ? LIMIT 1", (identifier,)).fetchone()
    finally:
        conn.close()
    if not user:
        raise HTTPException(status_code=401, detail="学号/工号或密码错误")

    password_match = pwd_context.verify(payload.password, user["password"])
    if not password_match:
        raise HTTPException(status_code=401, detail="学号/工号或密码错误")

    username = user["studentId"] or identifier
    token = create_access_token(user["id"], user["name"], user["role"], username=username)
    print(f"[/api/login] Login successful: {user['name']} ({username})")
    return {
        "status": "success",
        "success": True,
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "role": user["role"],
            "userId": user["studentId"],
            "dormBuilding": user["dormBuilding"] if "dormBuilding" in user.keys() else None,
            "dormRoom": user["dormRoom"],
            "phone": decrypt_phone(user["phone"]),
            "skills": user["skills"] if "skills" in user.keys() else None,
        },
    }


@router.get("/api/auth/wechat/config")
def get_wechat_config():
    settings = wechat_auth.config()
    if not settings["enabled"]:
        return {"success": True, "enabled": False}
    state = wechat_auth.new_state()
    return {"success": True, "enabled": True, "appId": settings["appId"], "redirectUri": settings["redirectUri"], "state": state}


@router.get("/api/auth/wechat/official-account/authorize")
def get_official_account_authorize_url():
    provider = wechat_auth.OFFICIAL_ACCOUNT_PROVIDER
    settings = wechat_auth.config(provider)
    if not settings["enabled"]:
        raise HTTPException(status_code=503, detail="公众号网页授权尚未配置")
    state = wechat_auth.new_state(provider)
    return {"success": True, "state": state, "authorizeUrl": wechat_auth.official_account_authorize_url(state)}


@router.post("/api/auth/wechat/exchange")
async def exchange_wechat_code(payload: WechatCodeRequest):
    try:
        provider = wechat_auth.validate_state(payload.state)
        identity = await wechat_auth.exchange_code(payload.code, provider)
    except (ValueError, RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=400, detail=str(exc) or "微信授权服务暂不可用") from exc
    identity_column = wechat_auth.identity_column(provider)
    open_id = identity["openId"]
    union_id = identity["unionId"]
    conn = get_db()
    try:
        user = None
        if union_id:
            user = conn.execute("SELECT * FROM users WHERE wechatUnionId = ?", (union_id,)).fetchone()
        if not user:
            user = conn.execute(f"SELECT * FROM users WHERE {identity_column} = ?", (open_id,)).fetchone()
        if user:
            bound_open_id = user[identity_column]
            if bound_open_id and bound_open_id != open_id:
                raise HTTPException(status_code=409, detail="该账号已绑定其他微信身份")
            other_open_id_owner = conn.execute(
                f"SELECT id FROM users WHERE {identity_column} = ? AND id != ?", (open_id, user["id"])
            ).fetchone()
            if other_open_id_owner:
                raise HTTPException(status_code=409, detail="微信身份已关联到其他账号，请联系管理员处理")
            existing_union_id = user["wechatUnionId"]
            if union_id and existing_union_id and existing_union_id != union_id:
                raise HTTPException(status_code=409, detail="该微信身份与当前账号绑定不一致，请联系管理员处理")
            try:
                conn.execute(
                    f"UPDATE users SET {identity_column} = ?, wechatUnionId = COALESCE(wechatUnionId, ?) WHERE id = ?",
                    (open_id, union_id, user["id"]),
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                conn.rollback()
                raise HTTPException(status_code=409, detail="微信身份已绑定到其他账号") from exc
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
            return wechat_auth.login_payload(user)
    finally:
        conn.close()
    return {"success": True, "status": "unbound", "pendingToken": wechat_auth.pending_token(open_id, provider, union_id)}


@router.post("/api/auth/wechat/search")
def search_wechat_binding_accounts(payload: WechatSearchRequest):
    try:
        wechat_auth.pending_identity(payload.pendingToken)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    query = payload.query.strip()
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, name, studentId, phone FROM users WHERE name LIKE ? OR studentId LIKE ? ORDER BY name LIMIT 50",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
        if query.isdigit():
            rows = list(rows) + conn.execute(
                "SELECT id, name, studentId, phone FROM users WHERE phone IS NOT NULL ORDER BY name"
            ).fetchall()
        matches = []
        for row in rows:
            phone = decrypt_phone(row["phone"])
            if query not in row["name"] and query not in (row["studentId"] or "") and query not in (phone or ""):
                continue
            digits = "".join(ch for ch in (phone or "") if ch.isdigit())
            matches.append({"id": row["id"], "name": row["name"], "userId": row["studentId"], "phoneMasked": f"{digits[:3]}****{digits[-4:]}" if len(digits) >= 8 else "手机号已登记"})
            if len(matches) == 10:
                break
        return {"success": True, "data": matches}
    finally:
        conn.close()


@router.post("/api/auth/wechat/bind")
def bind_wechat_account(payload: WechatBindRequest):
    try:
        identity = wechat_auth.pending_identity(payload.pendingToken)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    identity_column = wechat_auth.identity_column(identity["provider"])
    open_id = identity["openId"]
    union_id = identity["unionId"]
    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE studentId = ?", (payload.userId.strip(),)).fetchone()
        if not user or not pwd_context.verify(payload.password, user["password"]):
            raise HTTPException(status_code=401, detail="学号/工号或密码错误")
        if user[identity_column] and user[identity_column] != open_id:
            raise HTTPException(status_code=409, detail="该账号已绑定其他微信")
        if union_id and user["wechatUnionId"] and user["wechatUnionId"] != union_id:
            raise HTTPException(status_code=409, detail="该账号已绑定其他微信")
        other = conn.execute(f"SELECT 1 FROM users WHERE {identity_column} = ? AND id != ?", (open_id, user["id"])).fetchone()
        if other:
            raise HTTPException(status_code=409, detail="该微信账号已绑定其他用户")
        if union_id:
            other_union = conn.execute("SELECT 1 FROM users WHERE wechatUnionId = ? AND id != ?", (union_id, user["id"])).fetchone()
            if other_union:
                raise HTTPException(status_code=409, detail="该微信账号已绑定其他用户")
        try:
            conn.execute(
                f"UPDATE users SET {identity_column} = ?, wechatUnionId = COALESCE(wechatUnionId, ?) WHERE id = ?",
                (open_id, union_id, user["id"]),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="该微信账号已绑定其他用户") from exc
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        return wechat_auth.login_payload(user)
    finally:
        conn.close()
