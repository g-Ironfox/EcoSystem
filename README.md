# Little Acre

网页版多人农场原型：FastAPI + WebSocket + TypeScript + Phaser + Vite。

## 用户与后台

- 游戏：`/?user_id=farmer-001`。首次进入自动创建用户；后续用相同 ID 进入复用用户资料。
- 不带 `user_id` 时，前端生成访客 ID 并写入地址栏；保留该链接可再次使用此身份。
- 用户 ID 支持 1–64 个英文字母、数字、点、下划线和连字符。
- 后台：`/admin.html`（也支持 `/admin`）。可添加用户、改名、启用/停用、删除，以及通过“进入游戏”打开对应身份。
- 改名同步更新在线角色。停用立即断开该用户的全部连接，并阻止重新进入。
- 删除会断开连接；再次用相同 ID 进入时会重新建档。需要阻止进入请使用“停用”。
- 用户表保存 `user_id`、`display_name`、`active`、`created_at`、`last_seen`。后台在线状态来自当前进程的 WebSocket 连接。

当前没有注册、登录或后台鉴权；URL 中的 ID 只用于选择身份，不能证明身份。后台和管理接口仅适用于本机或可信内网。

## Docker 部署

Docker Compose 默认构建生产镜像，启动 FastAPI 并托管已构建的前端；PostgreSQL 数据保存在 `data/postgres`，使用 SQLite 时数据保存在 `data/sqlite`。启动前确认根目录 `.env` 已配置 `POSTGRES_USER` 和强密码 `POSTGRES_PASSWORD`（可从 `.env.example` 复制并修改）。

```powershell
docker compose up -d --build
docker compose ps
```

游戏地址为 `http://localhost:8077/`，后台为 `http://localhost:8077/admin.html`。可在 `.env` 中设置 `WEBUI_PORT` 修改宿主机端口。查看日志：`docker compose logs -f webui`；停止服务：`docker compose down`。`docker compose down -v` 会删除 Compose 管理的数据卷；数据库当前使用目录绑定挂载，删除数据前请自行备份并确认目标。

本地容器开发模式会挂载源码、启用后端热重载，并通过 Vite 提供前端：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

开发游戏地址为 `http://localhost:5173/`，后台为 `http://localhost:5173/admin.html`。使用完成后运行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml down`。

## 项目目录

- `npc/`：Python NPC 控制服务与测试。
- `webui/`：FastAPI 后端、TypeScript/Phaser 前端、游戏运行素材与美术源文件。NPC 绘制脚本在 `webui/art/npc/`，参考和审阅稿分别归在 `references/`、`reviews/`。
- `docs/`：美术方向、研究笔记和项目文档；`data/`：用户保留的原始参考与本地数据库。
- `scripts/npc_art/`：辅助生成和审阅脚本。部分脚本按项目根目录定位输入输出，请从根目录运行。
- `tmp/`：短期临时文件；确认要保留的成果应归入 `webui/art/npc/` 或 `docs/`。
- `archive/`：历史版本与归档材料。

像素采样工具只保留网站版本：`webui/frontend/public/tools/pixel-grid-tool.html`，访问路径为 `/tools/pixel-grid-tool.html`。

## NPC 住民

十二位原有 NPC 已重新接入，`NPC_COUNT` 默认值为 `12`，每位住民由独立线程控制并在农场随机走动。

独立的 Python NPC 服务通过 WebSocket 接入游戏：一位住民对应一个控制线程，支持随机走动、断线重连与正常退出。十二位角色名单在 `npc/behavior.py`，后端允许的角色 ID 在 `webui/main.py`。

容器继续使用固定名称的 `net_bridge` 网络；`npc_aaagora` 通过 `ws://webui_aaagora:8000` 与游戏通信。

角色绘制源、四方向帧和图鉴已从 [旧 NPC 美术归档](archive/npc-art/2026-12-05-legacy/RUNTIME-ARCHIVE.md) 恢复到活动目录；归档副本保留。后续美术打磨记录见 [NPC 美术工作目录](webui/art/npc/README.md)。

详细行为、配置、协议与测试方式见 [npc/README.md](npc/README.md)。

## 地图范围

农场地图为 **72×48 格**（每格 32 像素，世界尺寸 2304×1536 像素），面积为上一版 36×24 格的四倍。保留原农舍与池塘，向东、向南延伸小路、草地和树林；镜头维持原来的像素缩放比例并跟随角色。

地图四周以新绘制的实心木板墙封闭，竖向木板搭配横梁、木纹、钉头和立柱，侧墙使用独立透视素材，转角由立柱衔接。最外一圈地块为墙体，内侧 **70×46 格**可用于游玩与耕种；玩家与 NPC 的坐标由服务端限制在墙内，墙体地块不可开垦。NPC 从 `welcome.world.borderTiles` 获取边界宽度。

木墙素材源文件为 `webui/art/generate_wood_wall.py`，运行 `python webui/art/generate_wood_wall.py` 可重新生成素材。

## 数据存储

配置 `POSTGRES_HOST` 时使用 PostgreSQL，并读取 `POSTGRES_PORT`、`POSTGRES_USER`、`POSTGRES_PASSWORD`、`POSTGRES_DB`。Docker Compose 已配置该方式。

没有配置 `POSTGRES_HOST` 时使用 SQLite，默认路径为容器内 `/app/data/users.sqlite3`，可通过 `SQLITE_PATH` 覆盖。Compose 将该目录映射到项目根目录的 `data/sqlite`。服务启动时自动创建表。

用户资料持久化；当前地图、耕地与玩家位置仍保存在单进程内存，重启后重置。多进程部署前还需要共享房间状态与消息同步。

## 构建与检查

重建生产镜像：

```powershell
docker compose build webui
```

开发模式启动后，在容器中运行集成测试：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec webui python -m unittest discover -s tests -v
```

测试使用临时 SQLite 数据库和独立服务，覆盖 HTTP 管理接口、参数校验、WebSocket 用户身份、在线改名、停用/删除断开连接与页面托管。测试不覆盖真实 PostgreSQL 实例。
## 像素素材

游戏采用原创 32×32 田园像素资源。图鉴：`/art/index.html`；完整素材包：`/art/little-acre-32px.zip`。513 个素材帧，包括 12 位 NPC、地形自动拼接、四配色四方向玩家农夫、作物、物件和 UI 图标。较大的木屋与树木使用 32×32 小块拼装。像素采样工具：`/tools/pixel-grid-tool.html`，支持网格对齐、面积平均与量化主色采样、误差可视化及结果导出。

绘制源文件：`webui/art/generate_assets.py`；说明：`webui/art/README.md`。安装 Pillow 后，在项目根目录运行 `python webui/art/generate_assets.py` 可重新生成图集、单张透明 PNG、预览和素材包。Pillow 只用于制作素材，不是游戏服务运行依赖。
