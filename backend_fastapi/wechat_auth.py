"""WeChat website-app OAuth helpers. Tokens here are short-lived and signed server-side."""

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional
from urllib.parse import quote

import httpx

from auth import SECRET_KEY, create_access_token


WEBSITE_PROVIDER = "website"
OFFICIAL_ACCOUNT_PROVIDER = "official_account"


def config(provider: str = WEBSITE_PROVIDER) -> dict:
    if provider not in (WEBSITE_PROVIDER, OFFICIAL_ACCOUNT_PROVIDER):
        raise ValueError("微信登录方式无效")
    if provider == OFFICIAL_ACCOUNT_PROVIDER:
        app_id = os.getenv("WECHAT_MP_APP_ID", "").strip()
        secret = os.getenv("WECHAT_MP_APP_SECRET", "").strip()
        redirect_uri = os.getenv("WECHAT_MP_REDIRECT_URI", os.getenv("WECHAT_REDIRECT_URI", "")).strip()
    else:
        app_id = os.getenv("WECHAT_APP_ID", "").strip()
        secret = os.getenv("WECHAT_APP_SECRET", "").strip()
        redirect_uri = os.getenv("WECHAT_REDIRECT_URI", "").strip()
    configured = all((app_id, secret, redirect_uri)) and not any(
        value.startswith("<") or value.startswith("YOUR_")
        for value in (app_id, secret, redirect_uri)
    )
    return {"enabled": configured, "appId": app_id, "secret": secret, "redirectUri": redirect_uri}


def _encode(payload: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def _decode(token: str, purpose: str, max_age: int) -> dict:
    try:
        body, signature = token.split(".", 1)
        expected = hmac.new(SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload.get("purpose") != purpose or time.time() - payload["issuedAt"] > max_age:
            raise ValueError("expired")
        return payload
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("微信登录凭证无效或已过期，请重新发起登录") from exc


def new_state(provider: str = WEBSITE_PROVIDER) -> str:
    if provider not in (WEBSITE_PROVIDER, OFFICIAL_ACCOUNT_PROVIDER):
        raise ValueError("微信登录方式无效")
    return _encode({"purpose": "wechat-state", "provider": provider, "nonce": base64.urlsafe_b64encode(os.urandom(24)).decode(), "issuedAt": int(time.time())})


def validate_state(state: str) -> str:
    payload = _decode(state, "wechat-state", 600)
    provider = payload.get("provider", WEBSITE_PROVIDER)
    if provider not in (WEBSITE_PROVIDER, OFFICIAL_ACCOUNT_PROVIDER):
        raise ValueError("微信登录状态无效")
    return provider


def pending_token(open_id: str, provider: str = WEBSITE_PROVIDER, union_id: Optional[str] = None) -> str:
    if provider not in (WEBSITE_PROVIDER, OFFICIAL_ACCOUNT_PROVIDER):
        raise ValueError("微信登录方式无效")
    return _encode({"purpose": "wechat-pending", "openId": open_id, "unionId": union_id, "provider": provider, "issuedAt": int(time.time())})


def pending_identity(token: str) -> dict:
    payload = _decode(token, "wechat-pending", 600)
    provider = payload.get("provider", WEBSITE_PROVIDER)
    if provider not in (WEBSITE_PROVIDER, OFFICIAL_ACCOUNT_PROVIDER):
        raise ValueError("微信登录凭证无效")
    return {"openId": payload["openId"], "unionId": payload.get("unionId"), "provider": provider}


def identity_column(provider: str) -> str:
    if provider == OFFICIAL_ACCOUNT_PROVIDER:
        return "wechatMpOpenId"
    if provider == WEBSITE_PROVIDER:
        return "wechatOpenId"
    raise ValueError("微信登录方式无效")


def official_account_authorize_url(state: str) -> str:
    settings = config(OFFICIAL_ACCOUNT_PROVIDER)
    return (
        "https://open.weixin.qq.com/connect/oauth2/authorize?"
        f"appid={quote(settings['appId'])}&redirect_uri={quote(settings['redirectUri'], safe='')}"
        f"&response_type=code&scope=snsapi_base&state={quote(state)}#wechat_redirect"
    )


async def exchange_code(code: str, provider: str = WEBSITE_PROVIDER) -> dict:
    settings = config(provider)
    if not settings["enabled"]:
        raise RuntimeError("微信登录尚未配置，请检查服务端微信环境变量")
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get("https://api.weixin.qq.com/sns/oauth2/access_token", params={
            "appid": settings["appId"], "secret": settings["secret"],
            "code": code, "grant_type": "authorization_code",
        })
        response.raise_for_status()
        data = response.json()
    if data.get("errcode") or not data.get("openid"):
        raise RuntimeError("微信授权失败，请重新发起登录")
    return {"openId": data["openid"], "unionId": data.get("unionid") or None}


def login_payload(user) -> dict:
    username = user["studentId"] or user["id"]
    return {
        "success": True,
        "status": "success",
        "token": create_access_token(user["id"], user["name"], user["role"], username=username),
        "user": {"id": user["id"], "name": user["name"], "role": user["role"], "userId": user["studentId"]},
    }
