# KeyGate · 机器授权控制台

一机一码的程序注册激活码服务，包含三个独立部分：

- **后端**：Python 3.12 + FastAPI + SQLAlchemy Async + **MySQL 8.4**，使用 **uv** 管理环境。
- **管理前端**：React 19 + TypeScript + Vite + **Astryx**，负责管理员登录、授权总览、激活码与设备占线管理。
- **授权客户端**：现有 PySide6 客户端 `wechat-friend` 已接入启动授权门禁。每次启动（即登录主程序）前，客户端必须先向服务端查询状态、激活或刷新授权，并通过登录放行校验；未通过时主窗口不会创建。

授权规则：一台设备只能绑定一枚激活码，一枚激活码只能绑定一台设备。管理员手动解绑后，原设备持有的短时凭证会失效，且该设备被禁止自动重新绑定这枚激活码；解绑后的激活码仍可分配给其他设备。

## 功能一览

| 模块 | 能力 |
| --- | --- |
| 管理员认证 | Argon2 密码哈希、JWT 登录、受保护的管理 API |
| 运行总览 | 激活码总量、占线率、设备在线率、最近绑定/解绑动态 |
| 激活码管理 | 批量自动生成、自定义激活码、备注、搜索与状态筛选、复制、停用/启用 |
| 设备占线 | 设备指纹、在线/离线、占线激活码、最近校验时间、手动解绑、解除原设备重绑限制 |
| 一机一码 | MySQL 唯一约束 + 事务化条件更新，双方都只能存在一个有效绑定 |
| 登录前校验 | 客户端启动时执行「状态查询 → 绑定/刷新 → 登录放行」完整链路；每次点击开始执行前再次复核 |
| 客户端授权门禁 | PySide6 启动先显示 Astryx 中性风格设备激活窗口；服务地址收进高级设置；失败不进入主程序 |
| 解绑失效 | 管理员解绑后，原设备被加入该激活码的禁止重绑名单；旧 Token 与再次启动均被拒绝 |
| 审计追踪 | 绑定、解绑、操作人、设备快照与原因写入授权动态 |

## 项目结构

```text
.
├── backend/                          # FastAPI 后端（uv 项目）
│   ├── app/
│   │   ├── core/                     # 配置、JWT、密码哈希
│   │   ├── routers/                  # auth / admin / client 路由
│   │   ├── services/                 # 激活、绑定、解绑、展示与领域异常
│   │   ├── database.py               # MySQL Async Engine 与会话
│   │   ├── dependencies.py           # 管理员 / 客户端授权依赖
│   │   ├── models.py                 # ORM 实体
│   │   ├── schemas.py                # Pydantic 请求与响应契约
│   │   └── main.py                   # 应用工厂、生命周期、CORS、错误处理
│   ├── examples/client_demo.py       # 零依赖客户端协议示例
│   ├── scripts/init_mysql.sql        # 原生 MySQL 数据库/账号初始化
│   ├── tests/                        # 18 个 MySQL 后端业务测试
│   ├── Dockerfile                    # uv 多阶段构建、非 root 运行
│   ├── .dockerignore
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/                         # React 管理控制台
│   ├── .agents/skills/astryx-project/ # Astryx 项目级 agent skill
│   ├── astryx.config.mjs              # Astryx skill 配置
│   ├── src/
│   │   ├── api/                      # 类型化 API 客户端
│   │   ├── auth/                     # 管理员会话上下文
│   │   ├── components/               # Astryx AppShell、Dialog、共享状态组件
│   │   ├── hooks/                    # 轮询数据 Hook
│   │   ├── pages/                    # 登录、总览、激活码、设备、404（全部 Astryx）
│   │   ├── test/                     # 9 个前端测试
│   │   ├── astryx-themes.ts          # Astryx Neutral 主题注册
│   │   └── utils/
│   ├── Dockerfile                    # Node 构建 + Nginx 静态服务
│   ├── nginx.conf                    # SPA 回退与 /api 反向代理
│   ├── .dockerignore
│   ├── vite.config.ts
│   └── package.json
├── wechat-friend/                    # 现有 PySide6 授权客户端
│   ├── src/wechat_friend/
│   │   ├── licensing.py              # 设备指纹 + 授权 API 客户端
│   │   └── gui/
│   │       ├── license_dialog.py     # 启动前设备激活/登录放行窗口
│   │       ├── license_worker.py     # 启动与开始执行前的后台授权复核
│   │       └── app.py                # 未授权不创建 MainWindow
│   └── tests/test_licensing.py       # 客户端授权流程测试
├── docker/mysql/init/
│   └── 01-test-databases.sh          # 首次初始化数据卷时创建测试库并授权
├── compose.yml                       # MySQL + FastAPI 后端 + Nginx 前端
├── .env.example                      # Compose 环境变量模板（复制为 .env）
├── .gitattributes                    # 容器内脚本/Dockerfile 强制 LF 换行
└── README.md
```

## 快速启动

前置环境：Docker Desktop / Docker Engine 24+ 与 Compose v2（推荐 v2.24+），或本地 MySQL 8.0+（推荐 8.4）、Python 3.12+、[uv](https://docs.astral.sh/uv/)、Node.js 20+、npm。

### 一键启动全栈（Docker Compose，推荐）

```powershell
Copy-Item .env.example .env
# 首次部署先改 .env：MySQL 密码、管理员密码、两个密钥（生成方式见 .env 注释）
docker compose config --quiet   # 只校验变量与语法，不启动容器
docker compose up -d --build
docker compose ps
```

Compose 会启动三个服务：

| 服务 | 地址 | 说明 |
| --- | --- | --- |
| `frontend` | <http://127.0.0.1:8080> | Nginx 静态资源 + `/api` 反向代理 |
| `backend` | <http://127.0.0.1:8000> | FastAPI；Swagger 在 `/docs` |
| `mysql` | `127.0.0.1:3306` | MySQL 8.4，只绑定本机回环地址 |

启动顺序由健康检查串联，首次启动约需 30–60 秒：

1. `mysql` 按 `MYSQL_*` 建库建账号；**首次创建数据卷**时执行 `docker/mysql/init/01-test-databases.sh`，额外创建测试库并授权给应用账号；
2. `mysql` 健康后 `backend` 启动，自动建表并创建首个管理员；
3. `backend` 健康后 `frontend` 启动，`/api/` 反代到 `backend:8000`。

启动后：

- 管理前端：<http://127.0.0.1:8080>（`/healthz` 为 Nginx 健康探针）
- 后端健康检查：<http://127.0.0.1:8000/api/v1/health>
- 前端构建期写入 `VITE_API_BASE_URL=/api/v1`，浏览器只访问前端端口，`/api/` 由 Nginx 同源转发；因此 Compose 部署下浏览器侧不涉及跨域。
- 客户端授权地址仍填写**直连后端**：`http://127.0.0.1:8000/api/v1`（若前面加了 HTTPS 反代，则填反代地址）。
- 生产部署前必须修改 `.env` 中的默认密码与密钥；`APP_ENVIRONMENT=production` 时后端会拒绝默认凭据启动。

#### 日常运维命令

| 目的 | 命令 |
| --- | --- |
| 查看状态 / 健康 | `docker compose ps` |
| 跟踪后端日志 | `docker compose logs -f backend` |
| 只重启后端 | `docker compose up -d --force-recreate backend` |
| 改代码后重建镜像 | `docker compose up -d --build backend frontend` |
| 忽略缓存重建 | `docker compose build --no-cache backend` |
| 进 MySQL 执行 SQL | `docker compose exec mysql mysql -u root -p"$env:MYSQL_ROOT_PASSWORD" activation_service` |
| 停止并保留数据 | `docker compose down` |
| 停止并清空数据卷 | `docker compose down -v`（激活码与绑定关系全部丢失） |

备份与恢复 MySQL 数据卷：

```powershell
docker compose exec mysql sh -c 'exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction activation_service' > backup.sql
Get-Content .\backup.sql -Raw | docker compose exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" activation_service'
```

#### 排障速查

| 现象 | 原因与处理 |
| --- | --- |
| `frontend` 长时间停在 `Created` | 它在等 `backend` 健康；`docker compose logs backend` 看真实原因 |
| 后端启动即退出，日志含「生产环境必须修改 …」 | `APP_ENVIRONMENT=production` 但仍是默认密码/密钥，改 `.env` |
| 后端日志 `Access denied for user` | `.env` 改了 `MYSQL_PASSWORD` 但数据卷里是旧密码：`down -v` 重建，或手动 `ALTER USER` |
| 前端 `/api/` 返回 502 | `backend` 未就绪或崩溃，先看 `docker compose ps` 与后端日志 |
| 改密码后仍能用旧密码登录 | 管理员只在首次建库时创建，改密需删除数据卷或手动更新 `admins` 表 |
| 测试库不存在 | 初始化脚本只在空数据卷执行；`down -v` 后重来，或按 `backend/scripts/init_mysql.sql` 手动建 |
| 端口冲突 | 改 `.env` 里的 `FRONTEND_PORT`、`BACKEND_PORT`、`MYSQL_PORT` |
| 数据库密码含 `@ : / # ?` 导致连不上 | `APP_DATABASE_URL` 需 URL 编码；推荐直接用 `secrets.token_urlsafe` 生成 URL 安全密码 |

> 修改 `docker/mysql/init/` 下的初始化脚本后，必须先 `docker compose down -v` 才会重新执行。
> Windows 上请确认脚本以 LF 换行保存（仓库已用 `.gitattributes` 固定）。

### 本地开发：准备 MySQL

**使用原生 MySQL 8.4**

```powershell
Get-Content .\backend\scripts\init_mysql.sql -Raw | mysql -u root -p
```

脚本会创建两个数据库和开发账号。脚本中的密码仅用于本地开发，部署前请修改密码并同步修改
`backend/.env`。

数据库字符集使用 `utf8mb4`，排序规则为 `utf8mb4_0900_ai_ci`。

### 本地开发：后端

```powershell
cd backend
Copy-Item .env.example .env
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

首次启动会自动建表并创建管理员。

- Swagger UI：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/v1/health>
- 开发环境默认管理员：`admin` / `Admin@12345`

> 部署前必须在 `.env` 中修改 MySQL 密码、`APP_ADMIN_PASSWORD`、`APP_JWT_SECRET` 与
> `APP_LICENSE_TOKEN_SECRET`。修改管理员密码只对首次初始化的数据库生效。

### 本地开发：管理前端

```powershell
cd frontend
npm install
npm run dev
```

> 如果当前终端预设了 `NODE_ENV=production`（部分 CI/托管环境会这样设置），请改用
> `npm install --include=dev`，否则 Vite、TypeScript 等开发依赖会被跳过。

访问 <http://127.0.0.1:5173>。Vite 已将 `/api` 代理到 `http://127.0.0.1:8000`。
如需连接其他后端地址，复制 `.env.example` 为 `.env.local` 并修改
`VITE_API_BASE_URL`。

### 本地开发：启动授权客户端

先在管理前端「激活码」页面创建一枚激活码，然后：

```powershell
cd wechat-friend
uv sync
uv run wechat-friend
```

客户端会先显示「激活此设备」窗口：

1. 自动带出本机设备指纹；
2. 第一次输入激活码；授权服务地址默认收在「高级设置」中；
3. 点击「验证并进入」，服务端完成绑定并执行登录放行校验；
4. 保存激活码和服务器地址。以后每次启动都会自动重新向服务端确认状态，不再依赖本地缓存。

授权窗口使用与管理前端一致的 Astryx 中性视觉：浅色画布、白色卡片、12px 圆角、10px 控件圆角、黑色主按钮；深色模式使用深色画布与反相主按钮。启动授权窗口采用无系统标题栏的圆角窗口，带 1px 浅色描边，可拖动；「取消」紧挨「验证并进入」。消息提示、确认执行和截图预览也已改为同样的无标题栏圆角弹窗，确认弹窗的「取消」紧邻主操作按钮。

客户端主界面也统一到同一套 Astryx 中性主题：`#f1f1f1` 画布、白色卡片、黑色主按钮、10px 控件圆角；深色模式使用 `#141414` 画布、`#1b1b1b` 卡片和反相按钮。原有绿色品牌色只保留在成功状态中。

未通过授权时不会创建主窗口。可通过环境变量修改默认服务地址：

```powershell
$env:WECHAT_FRIEND_LICENSE_URL = "https://license.example.com/api/v1"
uv run wechat-friend
```

命令行客户端协议示例仍可单独使用：

```powershell
cd backend
uv run python examples/client_demo.py --code LIC-XXXX-XXXX-XXXX
```

## Astryx UI

管理前端的全部界面已经迁移到 [Astryx](https://astryx.atmeta.com/)：

- 登录页
- AppShell 侧边栏、页面头、移动端导航
- 运行总览
- 激活码列表、筛选、搜索、新增激活码 Dialog
- 设备占线列表、设备解绑与解除设备限制 Dialog
- 加载状态、错误 Banner、空状态、404
- Astryx Toast 与 StatusDot
- 浅色/深色模式切换，初始跟随系统偏好，选择持久化到 `localStorage`
- 页面切换过渡：使用 Astryx motion tokens 的短距离淡入，不阻塞点击，并尊重系统减少动画偏好
- 路由 chunk 在后台预加载，列表数据使用 stale-while-revalidate 缓存；网络波动时切换页面仍先展示已有数据

不再包含自定义 CSS 文件，也不使用裸 `div`/`span` 或手写图标；所有布局、按钮、输入、表格、弹层和状态展示均来自 Astryx Core。

技术配置：

```text
@astryxdesign/core          0.7.22
@astryxdesign/theme-neutral 0.7.22
@astryxdesign/cli           0.7.22
主题：neutral
项目 skill：frontend/.agents/skills/astryx-project/SKILL.md
```

验证：

```powershell
cd frontend
npx astryx doctor --built src
```

源码级 Astryx purity 检查通过：20 个 JSX 源文件中没有裸元素、手绘/库图标直出或自定义样式。

全量迁移后，前端产物约为 `1.17 MB JS + 385 KB CSS`（gzip 后约 `368 KB + 55 KB`）。这是完整设计系统的体积成本；React 页面仍按路由懒加载，管理端需要完整主题与组件库。

明暗模式由 Astryx `<Theme mode={mode}>` 驱动；登录页和主界面页头都有切换按钮，`color-scheme` 与 `data-theme` 会在首屏脚本中提前设置，避免刷新时闪烁。切换时使用浏览器原生 View Transition API 做全页交叉淡入（当前环境约 125ms）；系统启用 Reduce Motion 时立即切换、不播放动画。

交互延迟优化：

- 登录后预加载未访问页面的 JS chunk；
- 登录后后台预热激活码与设备接口数据；
- `usePolling` 缓存最近一次响应，返回页面时立即显示缓存，再后台校验；
- 页面切换动画只改变透明度与短距离位移，不遮挡或阻止指针交互；
- 系统启用 Reduce Motion 时跳过页面位移动画。

## 授权流程

```text
客户端                                    服务端
  │  POST /client/status                   │
  │  machine_id + activation_code          │
  │ ─────────────────────────────────────► │ 查询当前绑定状态（不写入）
  │ ◄───────────────────────────────────── │ active / available / 冲突
  │                                        │
  │  POST /client/activate                 │
  │  machine_id + machine_name + code      │
  │ ─────────────────────────────────────► │ 首次使用时事务化绑定
  │ ◄───────────────────────────────────── │ 短时 License Token（默认 5 分钟）
  │                                        │
  │  POST /client/login                    │
  │  Authorization: Bearer <License Token> │
  │ ─────────────────────────────────────► │ 重新读取 MySQL 绑定状态
  │ ◄───────────────────────────────────── │ login_allowed=true 才能放行
```

绑定规则：

1. 激活码未绑定、设备未绑定 → 原子条件更新完成绑定。
2. 同一台设备重复使用同一激活码 → 刷新 License Token，不重复绑定。
3. 设备已有其他激活码，或激活码已属于其他设备 → `409 Conflict`，提示管理员解绑。
4. 管理员解绑 → 激活码恢复为「待分配」，原设备与这枚激活码的组合写入
   `activation_revocations`；旧 Token 失效，原设备也不能在下次启动时自动重新占用该激活码。
5. 解绑后的激活码可以绑定到另一台设备。原设备如需重新授权，应使用管理员签发的新激活码。
6. 客户端启动时执行一次完整授权链路；每次点击「开始执行」前会再次向服务端复核。管理员解绑后，
   下一次开始执行会被拒绝；已经运行的流程不会被打断，但无法再发起新的执行。

设备在线判定：客户端激活、查询有效状态或登录校验成功后刷新 `last_seen_at`，默认 5 分钟内视为在线
（`APP_ONLINE_THRESHOLD_SECONDS=300`）。

## API 概览

所有业务接口以 `/api/v1` 为前缀。

### 管理端

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/admin/auth/login` | 管理员登录，返回 JWT |
| `GET` | `/admin/auth/me` | 当前管理员资料 |
| `GET` | `/admin/dashboard` | 总览统计与最近 8 条授权动态 |
| `GET` | `/admin/activation-codes` | 激活码列表，支持 `status` 与 `q` |
| `POST` | `/admin/activation-codes` | 批量生成或自定义新增激活码 |
| `POST` | `/admin/activation-codes/{id}/status` | 停用或启用未绑定激活码，写入授权动态 |
| `POST` | `/admin/activation-codes/{id}/allow-rebind` | 解除该激活码下原设备的重新绑定限制 |
| `POST` | `/admin/activation-codes/{id}/unbind` | 手动解绑，可填写原因 |
| `GET` | `/admin/devices` | 设备占线列表，支持 `status=online/offline` 与 `q` |
| `POST` | `/admin/devices/{id}/allow-rebind` | 解除该设备的重新绑定限制 |

管理端除登录接口外均需要：

```http
Authorization: Bearer <admin_access_token>
```

### 客户端

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/client/status` | 查询设备与激活码的当前绑定状态，可能返回 `revoked`、`disabled` |
| `POST` | `/client/activate` | 首次绑定或刷新授权；被解绑设备重试同一码返回 `403` |
| `POST` | `/client/login` | 登录前最终授权校验，需要 License Token |

### 新增激活码示例

```json
{
  "count": 5,
  "note": "华东区客户首批",
  "custom_code": null
}
```

`count` 取值为 1–100；填写 `custom_code` 时只能创建 1 枚。自动生成的编码格式为
`LIC-XXXX-XXXX-XXXX`，字符集排除了易混淆的 `I/O/0/1`。

### 客户端激活示例

```json
{
  "activation_code": "LIC-ABCD-EFGH-JKLM",
  "machine_id": "WF-0123456789ABCDEF0123456789ABCDEF",
  "machine_name": "设计工作站 A",
  "os_info": "Windows 11 10.0.26100 AMD64"
}
```

成功响应含 `license_token`、`expires_in`、`login_allowed: true` 和绑定时间。

## 环境变量

环境变量分三层：根目录 `.env` 由 Compose 读取（编排参数 + 透传给容器的 `APP_*`），
后端自身配置统一使用 `APP_` 前缀（模板见 `backend/.env.example`），前端只有一个构建期变量。
改了 `.env` 后需要 `docker compose up -d` 让容器重建生效；只有构建期变量才需要 `--build`。

### Compose 编排层（根目录 `.env`）

模板见 `.env.example`，全部变量都有开发兜底值，只有真正需要时才改。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `COMPOSE_PROJECT_NAME` | `activation-service` | Compose 工程名，同时是容器、网络与数据卷名前缀；改动等于换一套数据卷 |
| `TZ` | `Asia/Shanghai` | 三个容器统一时区，影响日志时间戳 |
| `APP_ENVIRONMENT` | `development` | `development` / `test` / `production`；`production` 会校验默认凭据 |
| `MYSQL_ROOT_PASSWORD` | `root_dev_password` | root 密码，仅容器内使用 |
| `MYSQL_DATABASE` | `activation_service` | 业务库名 |
| `MYSQL_USER` / `MYSQL_PASSWORD` | `activation_app` / `activation_app_password` | 应用账号；建议用 URL 安全字符 |
| `MYSQL_PORT` | `3306` | 宿主机映射端口，固定绑定 `127.0.0.1` |
| `MYSQL_CREATE_TEST_DATABASE` | `true` | 首次初始化数据卷时是否创建测试库 |
| `MYSQL_DATABASE_TEST` | `${MYSQL_DATABASE}_test` | 测试库名，留空则按规则推导 |
| `BACKEND_PORT` / `FRONTEND_PORT` | `8000` / `8080` | 宿主机映射端口 |
| `VITE_API_BASE_URL` | `/api/v1` | 前端构建期常量，改动需 `--build` 重建 |
| `LOG_MAX_SIZE` / `LOG_MAX_FILES` | `10m` / `3` | json-file 日志轮转，避免写满磁盘 |
| `APP_DATABASE_URL` | 由 `MYSQL_USER`/`MYSQL_PASSWORD`/`MYSQL_DATABASE` 自动拼装 | 需要独立账号或外置数据库时才覆盖；密码含特殊字符须 URL 编码 |

`APP_*` 应用变量（管理员密码、JWT/License 密钥、Token 有效期、在线窗口、CORS）在 Compose 与本地开发中共用同一批名字，含义见下表。

### 后端应用层

进程环境变量优先于 `backend/.env`；Compose 部署时由 `compose.yml` 显式透传。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_ENVIRONMENT` | `development` | `production` 下使用默认密码/密钥会拒绝启动 |
| `APP_API_PREFIX` | `/api/v1` | 路由前缀，一般不需要改（改了需同步 Nginx 与前端） |
| `APP_DATABASE_URL` | `mysql+aiomysql://activation_app:activation_app_password@127.0.0.1:3306/activation_service?charset=utf8mb4` | MySQL 异步连接；必须是 `mysql` 驱动 |
| `APP_ADMIN_USERNAME` | `admin` | 首次启动创建的管理员账号 |
| `APP_ADMIN_PASSWORD` | `Admin@12345` | 初始管理员密码（仅首次建库生效） |
| `APP_JWT_SECRET` | 开发占位值 | 管理端 JWT 签名密钥 |
| `APP_LICENSE_TOKEN_SECRET` | 开发占位值 | 客户端 License Token 独立签名密钥，不可与 JWT 相同 |
| `APP_ADMIN_TOKEN_EXPIRE_MINUTES` | `120` | 管理端登录有效期（5–1440 分钟） |
| `APP_LICENSE_TOKEN_EXPIRE_MINUTES` | `5` | 客户端授权凭证有效期（1–60 分钟） |
| `APP_ONLINE_THRESHOLD_SECONDS` | `300` | 在线判定窗口（≥30 秒） |
| `APP_CORS_ORIGINS` | 本地 Vite 地址 | 允许的前端来源；环境变量中须为 JSON 数组 |

> `APP_CORS_ORIGINS` 通过环境变量传入时会被当成 JSON 解析，必须写成
> `["https://admin.example.com"]` 这种形式；只写裸域名会启动失败。前端经 Nginx 同源代理时无需配置该变量。

### 前端构建层

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `/api/v1` | 浏览器端 API 前缀；容器构建时通过 `--build-arg` 注入，运行时不可改 |

### 客户端

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `WECHAT_FRIEND_LICENSE_URL` | `http://127.0.0.1:8000/api/v1` | 授权服务地址；首次输入后也会保存在用户配置中 |

## 测试与质量检查

测试使用真实 MySQL，不使用 SQLite。`backend/scripts/init_mysql.sql`（原生安装）或
`docker/mysql/init/01-test-databases.sh`（Compose 首次初始化）都会创建 `activation_service_test` 测试库。

```powershell
# 后端：18 个测试（连接 MySQL 8.4）
cd backend
$env:TEST_DATABASE_URL = "mysql+aiomysql://activation_app:activation_app_password@127.0.0.1:3306/activation_service_test?charset=utf8mb4"
uv run pytest
uv run ruff check .
uv run ruff format --check .

# 管理前端：9 个测试
cd ..\frontend
npm test
npm run lint
npm run build
npx astryx doctor --built src

# 授权客户端
cd ..\wechat-friend
uv run pytest
uv run ruff check src tests
uv run ruff format --check src tests
```

测试覆盖：

- 管理员登录与未授权访问；
- 批量/自定义激活码；
- 一码多机与一机多码冲突；
- 客户端状态查询、激活、登录放行；
- 管理员解绑后旧 Token 被拒绝、原设备被禁止自动重绑；
- 设备页展示被限制的激活码，并可解除该设备的重新绑定限制；
- 激活码停用后客户端状态返回 `disabled`、激活返回 403，重新启用后可正常绑定；
- 已绑定激活码必须先解绑才能停用；
- 管理员解除原设备重绑限制后，原设备可重新绑定；
- 生产环境使用默认管理员密码或默认 JWT/License 密钥时拒绝启动；
- 解绑释放的激活码可绑定到另一台设备，原设备使用新激活码重新授权；
- 统计与设备列表；
- 客户端授权三步调用顺序、服务端错误、网络异常与设备指纹；
- 客户端每次开始执行前的后台授权复核成功/失败路径；
- 登录页、激活码列表筛选、新增弹窗；
- Astryx 全站浏览器验证：登录、总览、激活码、设备页、新增激活码提交、设备解绑、解除设备限制、激活码停用/启用、明暗模式切换动画与刷新持久化、移动端布局；
- 慢网络验证：模拟 1500ms 延迟时，使用已预热缓存切换页面仍在约 70–90ms 内完成内容切换；
- 浏览器级登录、导航、创建激活码、移动端布局；
- 客户端真实启动门禁：授权通过时打开主窗口，激活码属于其他设备时不打开主窗口。

## 设计说明与生产注意事项

- **数据库**：MySQL 8.4 + `utf8mb4`。`activation_codes.bound_device_id` 唯一索引保证一枚码最多绑定一台设备；
  服务层在事务中先检查再条件更新，避免并发重复占用。应用启动时自动建表，生产环境如需版本化变更可在
  `create_all` 之外接入 Alembic。
- **授权状态实时性**：客户端每次启动都会重新执行服务端授权链路，且在每次点击「开始执行」前再次
  执行完整复核（状态、激活刷新、登录放行），不依赖上次登录缓存。即使持有未过期的 License Token，
  `/client/login` 仍会重新读取当前绑定关系。管理员解绑会把「设备 + 激活码」写入
  `activation_revocations`，因此原设备无法通过自动激活重新占用该码；该码仍可供其他设备使用。
  **停用/启用只改变激活码状态，不会自动清除解绑黑名单**；如果确认原设备可信，需要在「设备占线」页面
  找到该设备并点击「解除限制」，或在 API 调用 `/admin/devices/{id}/allow-rebind`。解除后原设备才能重新绑定。
- **客户端门禁**：`wechat-friend` 在创建 `MainWindow` 之前显示授权窗口；失败、取消或网络不可用时不会
  进入主程序。执行入口也有独立复核线程，授权失效时不会创建 `FlowWorker`。许可证 Token 不写入磁盘。
- **激活码存储**：为了支持管理员再次展示与复制，激活码以可逆明文存储。若业务不要求回显，可改为只存
  哈希并仅在创建成功时展示一次。生产环境应配合数据库访问控制、审计和备份加密。
- **安全加固建议**：修改所有默认密码和密钥、限制 CORS 来源、在反向代理层启用 HTTPS、为登录接口增加
  限流/锁定策略、限制 MySQL 账号权限。生产环境（`APP_ENVIRONMENT=production`）若仍使用默认管理员密码、
  默认 JWT 密钥或默认 License 密钥，应用会拒绝启动。本项目未包含多管理员 RBAC、租户隔离或邮件通知。
- **仍需关注的风险**：激活码为支持后台回显而明文存储；`machine_id` 由客户端上报，无法抵御被完全控制的
  客户端伪造；登录与激活接口尚未内置限流。高安全场景应增加服务端设备证明、接口限流和数据库字段加密。

### 容器与部署

- **镜像**：后端为 `uv` 多阶段构建，运行阶段只带虚拟环境与 `app/`，以 UID 10001 非 root 启动；
  前端为 Node 构建 + Nginx 静态托管，无源码泄漏。两个应用镜像都设置了 `no-new-privileges`。
- **端口暴露**：MySQL 只绑定 `127.0.0.1`；后端对外映射是为了让客户端直连，生产环境应在其前面加
  HTTPS 反向代理或只允许内网访问，必要时把 `BACKEND_PORT` 改为 `127.0.0.1:8000:8000`。
- **健康检查**：MySQL 用 `mysqladmin ping`，后端用 `/api/v1/health`，前端用 Nginx `/healthz`；
  `depends_on.condition: service_healthy` 保证启动顺序，`docker compose ps` 会直接显示 unhealthy。
- **日志**：三服务均为 json-file + 10m×3 轮转（`LOG_MAX_SIZE`/`LOG_MAX_FILES` 可调），
  避免长期运行写满磁盘；集中式日志可改接 fluentd/loki 驱动。
- **数据**：只有 `mysql_data` 是持久卷；重建应用镜像不动数据，`down -v` 才会清空。
  修改 `MYSQL_*`、初始化脚本或管理员密码后，需要 `down -v` 重新初始化。
- **生产清单**：改掉 `MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD`、`APP_ADMIN_PASSWORD` 与两个密钥；
  设 `APP_ENVIRONMENT=production`；按实际域名收紧 `APP_CORS_ORIGINS`；`MYSQL_CREATE_TEST_DATABASE=false`；
  外层启用 HTTPS；为登录/激活接口加限流；定期 `mysqldump` 备份。
