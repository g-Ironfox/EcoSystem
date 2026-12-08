# NPC 住民控制服务

独立的 Python 进程通过 WebSocket 进入游戏。每位住民拥有一个 `NpcController` 控制线程、一条连接、独立的随机数发生器与行为状态。当前接入十二位住民；默认启动 12 个角色控制线程，也可通过 `NPC_COUNT` 调整数量。

## 容器与通信

```text
npc_aaagora ── net_bridge ── ws://webui_aaagora:8000/ws/meadow?user_id=xinghe
```

`net_bridge` 是 Compose 创建的固定名称 bridge 网络，游戏、NPC、数据库、Redis 和开发前端都连接到该网络。NPC 使用游戏容器名和容器内的 8000 端口。宿主机的 8077 端口只用于浏览器访问，不用于容器间连接。

在项目根目录启动开发环境：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

浏览器打开 `http://localhost:5173/?user_id=farmer-001`。农场会显示在线农夫与住民。正式部署使用 `docker compose up -d --build`，默认访问 `http://localhost:8077/`。

只重建、更新 NPC 服务：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build --no-deps npc
```

开发模式会挂载 `npc/` 源码，修改后执行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml restart npc` 使其生效。停止 NPC 不会停止游戏，住民会随连接关闭从地图移除。

## 初始行为

每个控制线程循环执行：

1. 进入地图，从服务器欢迎消息读取地图尺寸和出生坐标。
2. 停留 0.3–2.5 秒，让入场时间稍有错开。
3. 从上、下、左、右中随机选择可移动方向，选取 1–3 格远的目标点；目标限制在地图边界内。
4. 以每秒 40 像素向目标行走，每秒更新约 10 次。到达后停留 0.7–3 秒，再选下一个目标。

地图边缘保留 24 像素余量；时间步长最多取 0.25 秒，进程短暂停顿后也会继续小步移动。静止时只在状态变化或每 2 秒发送一次心跳。每个线程持续接收、消化房间广播。连接失败后使用带随机抖动的指数退避重连，基础间隔从 0.5 秒增长到 15 秒；连接稳定后恢复短间隔。进程接收 SIGTERM/SIGINT 后通知各线程退出并关闭连接。

本阶段地图没有统一的障碍碰撞数据，算法只限制地图外边界，住民会经过装饰物或水面。后续服务器提供可行走网格时，可替换 `RandomWalker` 的目标选择与移动逻辑，沿用线程、连接和动画协议。

## 配置

在根目录 `.env` 中设置，修改后重新运行对应的 `compose up -d npc`：

| 变量 | 默认值 | 含义 |
| --- | --- | --- |
| `NPC_ROOM` | `meadow` | 住民进入的房间；当前游戏前端使用 meadow |
| `NPC_COUNT` | `12` | 启动名单前 N 位住民，范围 0–12 |
| `NPC_SPEED` | `40` | 速度，单位 px/s，范围大于 0 且不超过 200 |
| `NPC_TICK_HZ` | `10` | 控制更新频率，范围 1–30 Hz |
| `NPC_RANDOM_SEED` | `0` | 为每位住民派生独立的随机种子，方便复现行为选择 |

`behavior.py` 的 `RESIDENTS` 登记十二位控制对象；后端 `webui/residents.json` 仅用于首次创建普通用户资料和默认皮肤。已存在的用户资料以 PostgreSQL 为准。角色绘制源、动画帧与图鉴现已恢复到活动素材目录，历史副本保留在 `archive/npc-art/2026-12-05-legacy/`。

脱离 Docker 调试时，在项目根目录运行 `python -m npc`。可通过 `GAME_WS_URL` 指定 WebSocket 服务 origin；本机调试默认 `ws://127.0.0.1:8000`，Compose 固定为 `ws://webui_aaagora:8000`。

## 游戏协议

连接 `/ws/{room}?user_id=<user-id>`，与浏览器使用相同入口。成功后收到 `welcome`，包含 `playerId`（等于持久化用户 ID）、独立的 `connectionId`、`inventory`、`player`、地图和 `world`，然后收到房间 `state`。

所有角色都带 `userId`、`skinId`，不再有 `kind`、`character` 或 `userId: null`。NPC 同样创建用户表记录、显示在管理后台，拥有持久化背包，能移动、种地、收获和整理物品。当前自动行为仍只负责散步；获得相同能力不会自动改变行为策略。皮肤通过普通用户资料 API 或管理后台修改，控制程序不会覆盖已保存的皮肤。

同一身份在同一房间只允许一个控制 WebSocket 连接；追加 `&mode=observer` 可建立任意数量的只读观察连接，观察者可读取房间动态与目标背包，并在角色离线时读取其上次房间位置。观察连接发来的动作会被忽略。重复控制连接收到 `User already connected` 错误并以关闭码 `1008` 拒绝，原连接断开后即可重连。NPC 还可以使用 HTTP：`X-User-Id` 选择身份，`GET /api/me`、`GET /api/me/inventory`、`PATCH /api/me`、`POST /api/me/actions?room_id=meadow`；动作结构和 WebSocket 相同。完整例子见根目录 README。

该原型沿用现有无鉴权连接，用户 ID 用于选择身份，不是访问凭据。所有持久化数据统一存入 PostgreSQL；房间、位置和农田仍由单个游戏后端进程维护。

## 运维与验证

```powershell
docker compose logs -f npc
docker compose exec npc python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:9000/health').read().decode())"
```

健康接口仅监听容器内 9000 端口，没有宿主机端口映射。它报告每位住民的线程、连接次数、行为阶段、位置和最近错误；全部期望线程存活且连接成功时返回 200，否则返回 503。默认应报告 12 个期望线程与连接；Compose 用它检查容器健康。

在项目根目录安装依赖并运行测试：

```powershell
# 先导出 POSTGRES_* 配置（本机连接开发容器时 POSTGRES_HOST=127.0.0.1）
python -m pip install -r webui/requirements.txt -r npc/requirements.txt
python -m unittest discover -s npc/tests -v
python -m unittest discover -s webui/tests -v
```

NPC 测试使用真实 PostgreSQL 中独立的临时 schema与独立游戏进程，覆盖边界、步长、随机种子、使用仅测试用虚拟住民的多线程真实连接和移动、统一用户身份、共用背包与种植、重复连接拒绝、消息校验、退出清理和后端重启后重连。
