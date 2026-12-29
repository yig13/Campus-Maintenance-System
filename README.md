<div align="center">

# 通航后勤报修

面向校园宿舍、教学楼及公共区域的在线报修与维修协作系统，包含用户、维修人员和管理员三类角色，支持工单跟踪、公告、通知、配件库存和 SLA 监控。

**前端：React 18 + TypeScript + Vite** · **后端：FastAPI** · **数据库：SQLite**

</div>

---

## 功能概览

### 用户

- 注册、登录和修改密码。
- 提交报修：选择楼栋、楼层、房间号和故障类型，填写最多 50 字的描述，并至少上传 1 张故障照片（最多 3 张）。
- 查看自己的工单和处理进度；维修完成后可评价。
- 查看系统公告和通知。

### 维修人员

- 查看所有待接单工单，以及分配给自己的工单。
- 接单、开始维修并提交维修完成状态。
- 查看自己的任务统计和绩效。

### 管理员

- 查看、筛选和处理所有工单，调整状态、优先级和维修人员。
- 管理用户、维修人员技能、公告和配件库存。
- 查看报修统计、维修人员绩效及 SLA 达标率。

### 工单状态

```text
待接单 waiting → 已接单 ready → 维修中 in_progress → 待评价 pending_evaluation → 已结案 closed
      └────────────────────────────────────────────────────────────→ 已拒绝 rejected
```

用户提交的工单默认普通优先级，SLA 为 24 小时。管理员调整优先级时，截止时间按当前配置重新计算：紧急 2 小时、高 6 小时、普通 24 小时、低 48 小时。后台每分钟检查一次 SLA，在剩余时长进入最后 20% 时发送预警，超期后标记工单并通知相关人员。工单进入“待评价”后 24 小时仍未评价，系统会默认 5 星并结案。

---
### 系统架构
┌─────────────────────────────────────────────────────────┐
│                    Frontend (React + Vite)              │
│  ┌──────────┐   ┌──────────┐    ┌──────────┐            │
│  │ student  │   │ repairman│    │  admin   │            │
│  │   view   │   │   view   │    │   view   │            │
│  └────┬─────┘   └────┬─────┘    └────┬─────┘            │
│       └──────────────┼──────────────┘                   │
│                 authFetch (JWT)                         │
└─────────────────────┬───────────────────────────────────┘
                      │ HTTP /api/*
┌─────────────────────┴───────────────────────────────────┐
│                  Backend (FastAPI)                      │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌──────────┐       │
│  │  Auth   │ │ Repairs │ │  Users  │ │   AI     │       │
│  │ Routes  │ │ Routes  │ │ Routes  │ │  Routes  │       │
│  └────┬────┘ └────┬────┘ └────┬────┘ └────┬─────┘       │
│       └───────────┼───────────┼───────────┘             │
│              ┌────┴────┐ ┌────┴────┐                    │
│              │  SLA    │ │   AI    │                    │
│              │ Service │ │ Service │                    │
│              └────┬────┘ └────┬────┘                    │
│                   └───────────┘                         │
│                    SQLite (dorm.db)                     │
└─────────────────────────────────────────────────────────┘
## 技术栈

| 部分 | 技术 |
| --- | --- |
| 前端 | React 18、TypeScript、Vite、Tailwind CSS、React Router、Recharts |
| 后端 | Python、FastAPI、Uvicorn、Pydantic |
| 数据库 | SQLite，默认文件为 `backend_fastapi/dorm.db` |
| 认证 | JWT（HS256）、`sha256_crypt` 密码哈希 |
| 联系电话 | Fernet 加密存储；维修人员接单后按权限查看完整号码 |

## 项目结构

```text
Dormitory-Maintenance-System/
├── backend_fastapi/
│   ├── main.py                 # FastAPI 应用入口及 SLA 后台任务
│   ├── database.py             # SQLite 初始化、迁移和索引
│   ├── auth.py                 # JWT 认证与权限校验
│   ├── phone_crypto.py         # 联系电话加密/解密
│   ├── routes/                 # 认证、工单、用户、公告、通知、配件、统计接口
│   ├── services/sla_service.py # SLA 检查和超时未评价自动结案
│   ├── seed_db.py              # 仅用于空数据库的本地演示数据
│   ├── reset_user_password.py  # 按学号/工号重置密码
│   └── uploads/                # 上传图片
├── frontend/
│   ├── src/components/         # 登录注册、三类角色页面和共享组件
│   ├── src/contexts/           # 登录状态与中英文语言状态
│   └── src/lib/                # API、图片压缩和工具函数
├── dev_win.bat                 # Windows 开发启动脚本
└── dev_mac.sh                  # macOS/Linux 开发启动脚本
```

SQLite 当前包含 `users`、`repairs`、`reviews`、`notifications`、`announcements`、`parts`、`repair_parts` 七张业务表。应用启动时会创建缺失的表和索引，并将旧的明文联系电话迁移为密文。

---

## 快速启动

### 环境要求

- Python 3.10 或更高版本
- Node.js 18 或更高版本
- npm 8 或更高版本

### 配置密钥

手机号加密密钥是必需配置。首次启动前，在项目根目录创建 `.env` 文件，并填入新生成的 Fernet 密钥：

```env
PHONE_ENCRYPTION_KEY=填入生成的密钥
JWT_SECRET=请设置一个长期保存的随机密钥
TOKEN_EXPIRE_MINUTES=1440
```

生成 Fernet 密钥：

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

请妥善保存 `PHONE_ENCRYPTION_KEY` 和 `JWT_SECRET`。更换手机号加密密钥会导致已有密文无法解密；未设置 `JWT_SECRET` 时，后端会每次启动生成临时密钥，重启后已有登录令牌会失效。`.env` 不应提交到版本库。

可选配置 `DB_PATH` 指定 SQLite 数据库文件路径；未配置时使用 `backend_fastapi/dorm.db`。

微信网站应用登录使用服务端环境变量 `WECHAT_APP_ID`、`WECHAT_APP_SECRET` 和 `WECHAT_REDIRECT_URI`。微信公众号内的移动网页登录另需配置公众号的 `WECHAT_MP_APP_ID` 和 `WECHAT_MP_APP_SECRET`；`WECHAT_MP_REDIRECT_URI` 可配置为公众号网页授权回调地址，未设置时沿用 `WECHAT_REDIRECT_URI`。公众号后台的网页授权域名必须覆盖该回调地址的域名。为跨网站应用和公众号统一账号，需在同一微信开放平台账号下关联网站应用与公众号，使授权接口返回 UnionID。系统以 UnionID 优先匹配账号，同时保留各应用 OpenID；已有账号不需批量迁移，用户下次授权返回 UnionID 时会补存。

### 使用一键脚本

Windows：

```bat
dev_win.bat
```

macOS/Linux：

```bash
chmod +x dev_mac.sh
./dev_mac.sh
```

脚本会准备前端依赖和 Python 虚拟环境，并分别启动前后端开发服务器。

### 手动启动

在项目根目录执行：

```bash
python -m venv .venv
```

激活虚拟环境：

```bash
# Windows PowerShell
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate
```

安装后端依赖并启动 API：

```bash
pip install -r backend_fastapi/requirements.txt
cd backend_fastapi
python -m uvicorn main:app --reload --port 8000
```

在另一个终端安装并启动前端：

```bash
cd frontend
npm install
npm run dev
```

开发环境中 Vite 会将 `/api` 和 `/uploads` 请求代理到 `http://127.0.0.1:8000`。生产构建时可通过前端环境变量 `VITE_API_BASE_URL` 指定后端地址。

### 访问地址

| 服务 | 地址 |
| --- | --- |
| 前端 | http://127.0.0.1:5173 |
| API 文档 | http://127.0.0.1:8000/docs |
| API OpenAPI JSON | http://127.0.0.1:8000/openapi.json |

---

## 本地演示数据

`seed_db.py` 只用于本地演示。它会在数据库中没有用户时创建演示账号和模拟工单；数据库已有用户时会跳过。**不要对生产数据库运行该脚本。**

在完成密钥配置后运行：

```bash
cd backend_fastapi
python seed_db.py
```

演示账号（仅限本地测试）：

| 角色 | 学号/工号 | 密码 |
| --- | --- | --- |
| 管理员 | `admin001` | `admin123` |
| 用户 | `20230001` | `user123` |
| 维修人员 | `STAFF001` | `tech123` |
| 维修人员 | `STAFF002` | `tech123` |

普通公开注册只创建普通用户账号。当前仓库没有可用于生产环境首次创建管理员的初始化命令；`seed_db.py` 是本地演示脚本，不能用于生产数据。部署前需通过受控的运维流程准备首个管理员账号。`reset_user_password.py` 可由有数据库访问权限的运维人员用于重置指定账号密码：

```bash
cd backend_fastapi
python reset_user_password.py
# 或指定学号/工号
python reset_user_password.py --student-id 20230001
```

脚本会交互式读取新密码，并校验密码长度为 6–10 位且包含大小写字母和数字。

---

## 常用命令

```bash
# 前端生产构建
cd frontend
npm run build

# 前端类型检查
npm run typecheck

# 前端 lint
npm run lint
```

## 主要 API

后端启动后可在 `/docs` 查看完整接口定义。主要路由包括：

| 模块 | 路由示例 |
| --- | --- |
| 注册与登录 | `POST /api/register`、`POST /api/login` |
| 工单 | `GET/POST /api/repairs`、`PATCH /api/repairs/{id}/status`、`POST /api/repairs/{id}/evaluate` |
| 用户管理 | `/api/users`、`/api/users/create-admin`、`/api/users/create-repairman` |
| 通知与公告 | `/api/notifications`、`/api/announcements` |
| 统计与配件 | `/api/stats`、`/api/parts` |
| 图片上传 | `POST /api/upload` |

管理员 CSV 导出接口仍在后端提供（`GET /api/repairs/export`），当前前端暂未显示导出按钮。

---

## 安全与部署提示

- 公开注册固定创建普通用户；管理员和维修人员账号由管理员管理。
- 联系电话以密文保存在数据库中。生产环境需备份数据库，并单独安全备份加密密钥。
- 默认 CORS 只允许本地 Vite 开发地址。部署时使用 `CORS_ORIGINS` 配置前端来源，例如以逗号分隔的来源列表。
- 上传图片保存在 `backend_fastapi/uploads/`；部署时应将数据库和上传目录纳入备份。
- SQLite 适用于当前单机部署规模。若改为多实例或高并发部署，应评估数据库和后台定时任务的集中化方案。
