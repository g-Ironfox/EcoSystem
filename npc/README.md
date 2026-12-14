# NPC 住民控制服务

Compose 下，`python -m npc` 启动一个异步 Supervisor，每位启用的住民独占一个子进程，在其中运行原有 `NpcController` 线程及 WebSocket。未设置 `REDIS_HOST` 的单机调试仍使用原多线程入口。

## 管理住民

在项目根目录运行 `docker compose up -d --build npc npc-manager`，访问 `http://127.0.0.1:8078/`。管理页面无登录，仅绑定本机。先在游戏管理后台创建并启用房间。可按住民修改开关、房间、速度、频率及种子；保存会重启该角色，断开旧连接，不迁移房间数据。种子影响重连抖动，不改变确定性的种麦策略。

- `GET /api/npcs` 返回配置、版本号和实际状态；`GET /api/rooms` 返回可用房间。`PUT /api/npcs/{id}?version=当前版本号` 提交完整 `config`，版本冲突返回 409。
- FastAPI 用 Redis 事务更新 `npc:config:{id}` 并向 `npc:commands` 推送唤醒通知。保存成功只表示配置已写入；实际状态由子进程每秒写入 `npc:status:{id}`，5 秒过期。
- 父进程异步 `BLPOP`，超时 1 秒后也核对配置、补启退出的子进程。通知丢失不会丢配置。每套 Redis 只运行一个 Supervisor；保留 Redis 的 AOF 数据卷。

## 容器与通信

```text
npc_aaagora ── net_bridge ── ws://webui_aaagora:8000/ws/meadow?user_id=xinghe
```

`net_bridge` 是 Compose 创建的固定名称 bridge 网络，游戏、NPC、数据库、Redis 和开发前端都连接到该网络。NPC 使用游戏容器名和容器内的 8000 端口。宿主机的 8077 端口只用于浏览器访问，不用于容器间连接。

在项目根目录启动开发环境：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

浏览器打开 `http://localhost:5173/?room_id=meadow&user_id=farmer-001`。要使用其他房间，请先在后台创建该房间，再在住民管理页选择房间。正式部署使用 `docker compose up -d --build`，默认访问 `http://localhost:8077/`。

只重建、更新 NPC 服务：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build --no-deps npc
```

开发模式会挂载 `npc/` 源码，修改后执行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml restart npc` 使其生效。停止 NPC 不会停止游戏，住民会随连接关闭从地图移除。

## 自动种麦与脱粒

默认每位住民持续执行以下循环：

1. 从欢迎消息读取地图、背包和出生位置，等待房间状态同步。
2. 按住民在名单中的固定序号划分候选地块，优先使用已有耕地，并避开水面、小路和物件附近。每位住民照看一块地，其他作物占用的地块会跳过。
3. 走到地块并停下；草地先用锄头开垦，再播下 1 颗小麦种子、浇水。
4. 根据服务器时间和地块的 `maturesAt` 等待成熟，正常规则下为浇水后 60 秒，再用镰刀收获 1 份小麦。
5. 走到最近的空闲脱粒机并停下，发送 `start`，随后约每 200 毫秒发送 `hold`。工作期间保持原位，等待服务器发出完成状态；正常规则下耗时 10 秒。
6. 收到背包同步后，带着得到的 2 颗小麦种子和 1 份麦秆返回田里，继续播种。

角色使用普通用户的背包、工具和游戏接口。初始背包已有 6 颗小麦种子、锄头、浇水壶和镰刀；每轮消耗 1 颗种子并从脱粒得到 2 颗。种子和麦秆都会留在背包，背包容量不足时暂停并间隔重试，不会丢弃物资。缺少种子、工具、脱粒机或可用地块时等待条件恢复；健康接口的 `phase`、`field`、`batches` 和 `last_error` 可用于查看当前状态。

所有行动策略集中在 `WheatFarmer.decide()`：它消费会改变策略的结果，再选择下一步动作。WebSocket 接收侧只同步世界事实并筛选事件；玩家位置广播会忽略，机器 `working` 进度只更新占用快照，不送入决策队列，也不作为 NPC 的任务确认。机器是否完成或取消由服务器终态事件告知；NPC 不靠进度广播维持任务判断。

播种、收割等动作等待对应结果和背包同步。机器任务由服务端任务表持有，NPC 在决策循环里每 200 毫秒发送一次 `hold` 维持工作；进度广播用于前端显示。断线重连时重新读取真实地图、地块与背包。地图变动导致目标机器改变时，决策函数发出取消动作。未收到普通动作结果时，决策函数通过超时触发重连并重新同步状态。

移动默认为每秒 40 像素，每秒更新约 10 次；机器心跳调度间隔最多 200 毫秒，即使 `NPC_TICK_HZ` 设置较低也会维持。时间步长最多取 0.25 秒，进程短暂停顿后也会继续小步移动。每个线程持续接收房间广播，连接失败后使用带随机抖动的指数退避重连，基础间隔从 0.5 秒增长到 15 秒；连接稳定后恢复短间隔。进程接收 SIGTERM/SIGINT 后通知各线程退出并关闭连接。

当前移动仍只限制地图外边界，没有完整障碍寻路，住民行进途中可能经过装饰物或水面。`RandomWalker` 保留为可复用的随机移动实现，默认控制器使用 `WheatFarmer`。

## 配置

在根目录 `.env` 中设置初始值。仅当 Redis 中没有对应住民配置时生效：

| 变量 | 默认值 | 含义 |
| --- | --- | --- |
| `NPC_ROOM` | `meadow` | 住民进入的已创建房间 |
| `NPC_COUNT` | `15` | 启动名单前 N 位住民，范围 0–15 |
| `NPC_SPEED` | `40` | 速度，单位 px/s，范围大于 0 且不超过 200 |
| `NPC_TICK_HZ` | `10` | 控制更新频率，范围 1–30 Hz |
| `NPC_RANDOM_SEED` | `0` | 为每位住民派生独立的随机种子，方便复现行为选择 |

`behavior.py` 的 `RESIDENTS` 登记十五位控制对象；后端 `webui/residents.json` 仅用于首次创建普通用户资料和默认皮肤。已存在的用户资料以 PostgreSQL 为准。角色绘制源、动画帧与图鉴现已恢复到活动素材目录，历史副本保留在 `archive/npc-art/2026-12-05-legacy/`。

脱离 Docker 调试时，在项目根目录运行 `python -m npc`。可通过 `GAME_WS_URL` 指定 WebSocket 服务 origin；本机调试默认 `ws://127.0.0.1:8000`，Compose 固定为 `ws://webui_aaagora:8000`。

## 游戏协议

连接 `/ws/{room}?user_id=<user-id>`，与浏览器使用相同入口。成功后收到 `welcome`，包含 `playerId`（等于持久化用户 ID）、独立的 `connectionId`、`inventory`、`player`、地图和 `world`，然后收到房间 `state`。

所有角色都带 `userId`、`skinId`，不再有 `kind`、`character` 或 `userId: null`。NPC 同样创建用户表记录、显示在管理后台，拥有持久化背包，能移动、种地、收获和整理物品。NPC 会根据服务端同步的饱腹度和在线饥饿时间提前安排食物：有面包且进入进食阈值时主动进食；没有面包时按小麦、种子、面粉、面团、面包的机器链规划下一步，并保留一部分种子用于继续种植。机器决策会读取占用任务的进度和预计剩余时间，若到达时仍无法释放就转去浇水、收割或播种；多个 NPC 同时抢占产生 409 时会退避 2 秒，避免重复冲突。角色死亡后停止决策，需由管理后台复活。皮肤通过普通用户资料 API 或管理后台修改，控制程序不会覆盖已保存的皮肤。

同一身份在同一房间只允许一个控制 WebSocket 连接；追加 `&mode=observer` 可建立任意数量的只读观察连接，观察者可读取房间动态与目标背包，并在角色离线时读取其上次房间位置。观察连接发来的动作会被拒绝（`action_result`，状态码 403）。重复控制连接收到 `User already connected` 错误并以关闭码 `1008` 拒绝，原连接断开后即可重连。NPC 还可以使用 HTTP：`X-User-Id` 选择身份，`GET /api/me`、`GET /api/me/inventory`、`PATCH /api/me`、`POST /api/me/actions?room_id=meadow`；动作结构和 WebSocket 相同。完整例子见根目录 README。

该原型沿用现有无鉴权连接，用户 ID 用于选择身份，不是访问凭据。游戏持久化数据存入 PostgreSQL，NPC 控制配置存入 Redis；房间、位置和农田仍由单个游戏后端进程维护。

## 运维与验证

```powershell
docker compose logs -f npc
docker compose exec npc python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:9000/health').read().decode())"
```

健康接口仅监听容器内 9000 端口，没有宿主机端口映射。它报告每位住民的线程、连接次数、行为阶段、位置和最近错误；全部期望线程存活且连接成功时返回 200，否则返回 503。默认应报告 15 个期望进程与连接；Compose 用它检查容器健康。

在项目根目录安装依赖并运行测试：

```powershell
# 先导出 POSTGRES_* 配置（本机连接开发容器时 POSTGRES_HOST=127.0.0.1）
python -m pip install -r webui/requirements.txt -r npc/requirements.txt
python -m unittest discover -s npc/tests -v
python -m unittest discover -s webui/tests -v
```

NPC 测试使用真实 PostgreSQL 中独立的临时 schema与独立游戏进程，覆盖边界、步长、随机种子、使用仅测试用虚拟住民的多线程真实连接和移动、统一用户身份、共用背包与种植、重复连接拒绝、消息校验、退出清理和后端重启后重连。
