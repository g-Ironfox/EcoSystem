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

Docker Compose 默认构建生产镜像，启动 FastAPI 并托管已构建的前端；PostgreSQL 数据保存在 `data/postgres`。所有用户、背包和地图统一使用 PostgreSQL。启动前确认根目录 `.env` 已配置 `POSTGRES_USER` 和强密码 `POSTGRES_PASSWORD`（可从 `.env.example` 复制并修改）。

```powershell
docker compose up -d --build
docker compose ps
```

游戏地址为 `http://localhost:8077/`，后台为 `http://localhost:8077/admin.html`。可在 `.env` 中设置 `WEBUI_PORT` 修改宿主机端口。查看日志：`docker compose logs -f webui`；停止服务：`docker compose down`。`docker compose down -v` 会删除 Compose 管理的数据卷；数据库当前使用目录绑定挂载，删除数据前请自行备份并确认目标。

本地容器开发模式会挂载源码并启用后端热重载，默认仍通过 `http://localhost:8077/` 使用后端提供的已构建前端：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

只有需要前端热更新时，才运行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile frontend-dev up -d game-client`，开启可选的 Vite 开发服务（`http://localhost:5173/`）。Vite 使用轮询监听 Windows Docker 挂载下的源码变化。停止该服务可运行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml stop game-client`。前端源码修改后，运行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build webui` 重建并更新后端容器，`8077` 就会提供更新后的页面。镜像内的前端产物位于 `/opt/little-acre/frontend-dist`，不受源码挂载或宿主机旧 `dist` 影响。使用完成后运行 `docker compose -f docker-compose.yml -f docker-compose.dev.yml down`。

## 项目目录

- `npc/`：Python NPC 控制服务与测试。
- `webui/`：FastAPI 后端、TypeScript/Phaser 前端、游戏运行素材与美术源文件。NPC 绘制脚本在 `webui/art/npc/`，参考和审阅稿分别归在 `references/`、`reviews/`。
- `docs/`：美术方向、研究笔记和项目文档；`data/`：用户保留的原始参考与本地数据库。
- `scripts/npc_art/`：辅助生成和审阅脚本。部分脚本按项目根目录定位输入输出，请从根目录运行。
- `tmp/`：短期临时文件；确认要保留的成果应归入 `webui/art/npc/` 或 `docs/`。
- `archive/`：历史版本与归档材料。

像素采样工具只保留网站版本：`webui/frontend/public/tools/pixel-grid-tool.html`，访问路径为 `/tools/pixel-grid-tool.html`。

## NPC 住民

十二位原有 NPC 已重新接入，`NPC_COUNT` 默认值为 `12`，每位住民由独立线程控制，自动循环种植小麦、浇水、收割、脱粒，再用产出的种子续种。

独立的 Python NPC 服务通过 WebSocket 接入游戏：一位住民对应一个控制线程，支持各自地块的自动种麦、机器持续交互、断线重连与正常退出。十二位角色名单在 `npc/behavior.py`，后端首次建档名单在 `webui/residents.json`。

容器继续使用固定名称的 `net_bridge` 网络；`npc_aaagora` 通过 `ws://webui_aaagora:8000` 与游戏通信。

角色绘制源、四方向帧和图鉴已从 [旧 NPC 美术归档](archive/npc-art/2026-12-05-legacy/RUNTIME-ARCHIVE.md) 恢复到活动目录；归档副本保留。后续美术打磨记录见 [NPC 美术工作目录](webui/art/npc/README.md)。

详细行为、配置、协议与测试方式见 [npc/README.md](npc/README.md)。

## 地图范围

农场地图为 **72×48 格**（每格 32 像素，世界尺寸 2304×1536 像素），面积为上一版 36×24 格的四倍。保留原农舍与池塘，向东、向南延伸小路、草地和树林；镜头维持原来的像素缩放比例并跟随角色。

地图四周以新绘制的实心木板墙封闭，竖向木板搭配横梁、木纹、钉头和立柱，侧墙使用独立透视素材，转角由立柱衔接。最外一圈地块为墙体，内侧 **70×46 格**可用于游玩与耕种；玩家与 NPC 的坐标由服务端限制在墙内，墙体地块不可开垦。NPC 从 `welcome.world.borderTiles` 获取边界宽度。

木墙素材源文件为 `webui/art/generate_wood_wall.py`，运行 `python webui/art/generate_wood_wall.py` 可重新生成素材。

## 地图编辑器

访问 `/editor.html`（也支持 `/editor`），或从游戏页、用户后台进入「地图编辑器」。编辑器与游戏共用同一套地形、木墙和物件素材。

- 地图固定为 72×48 格，外圈木墙锁定；在内侧绘制草地、小路、水域，可选 1、3、5 格画笔。
- 素材栏可放置农舍、树木及装饰等 19 种物件。物件按整个占地的左上角吸附网格；选择工具可拖动、修改左上角坐标、复制或删除，整个物件保持在墙内。
- 滚轮缩放，空格或平移工具拖动画布；支持网格开关、全图适配和小地图导航。
- 支持撤销/重做、JSON 导入导出、本机草稿恢复。点击「保存地图」后写入数据库，并立即同步给已连接的游戏页面；编辑草稿不会直接更新游戏。
- 快捷键：`B` 画笔、`V` 选择、`E` 橡皮、`H` 平移、`G` 网格、`Ctrl+Z` 撤销、`Ctrl+Shift+Z` / `Ctrl+Y` 重做、`Ctrl+S` 保存。

地图通过 `GET /api/map` 读取，`PUT /api/admin/map` 保存。保存请求包含 `map` 与读取到的 `expectedRevision`；版本冲突返回 409 并保留当前草稿，可先导出备份后重新载入。编辑器沿用现有管理接口的可信本地访问方式。

地图 JSON 第 1 版包含 `name`、`width`、`height`、`tileSize`、`borderTiles`、`terrain` 和 `objects`。地形使用整数格坐标，物件保存渲染锚点坐标（建筑底部中心、普通物件底部中心、水景中心）；编辑器自动把左上角网格坐标换算成这些锚点，因此 JSON 中物件坐标可能为小数。素材目录和初始地图分别位于 `webui/frontend/src/assets/map-catalog.json` 与 `default-map.json`。

## 背包与种植

- 底部固定 **8 格快捷栏**，按 **1–8** 或点击切换手持；默认 **1 锄头、2 浇水壶、3 芜菁种子、4 镰刀、5 小麦种子**，6–8 格为空。所有栏位都能自由替换或清空，锄头、浇水壶、镰刀也是背包物品，各初始 1 件，使用不消耗数量。选中空槽时空手，不会自动使用锄头。
- 背包内选择物品后点击「拿在手上」，或指定任意第 **1–8** 格；指定已占用栏位时会与原物品交换位置。快捷栏引用背包物品种类，数量跨堆叠汇总；整理不会改变绑定；物品耗尽后对应快捷格自动清空，选中该格时为空手，再次获得物品后可从背包重新放入快捷栏。布局按用户 ID 保存在当前浏览器，背包数量继续由服务端保存。右键快捷格或在背包详情中可移出快捷栏。旧存档一次性补发农具；背包满时保留原物品，腾出足够空格后自动领取。
- 机器加工需要先在快捷栏选中对应材料：小麦用于脱粒机，小麦种子用于石磨，面粉用于案板，面团用于烤炉。切换手持、打开背包、松开或移动会中断加工。
- 点击「打开背包」或按 **B** 查看背包；按 **B / Esc** 关闭。支持种子、收获、材料筛选，点击物品查看说明，「整理背包」会合并同类堆叠并排序。
- 每个用户有独立的 **24 格**背包，同类物品每格最多 **99 个**。首次打开时发放芜菁种子 12 个、木材 24 个、石头 16 个；刷新、断线或重启不会重复发放。同一用户在不同页面、不同房间的背包实时同步。
- **1 锄头**开垦 → **3 种子**播种（消耗 1 个种子）→ **2 浇水壶**浇水 → 等待 **60 秒** → **4 镰刀**收获（芜菁自动入包）。也可以先浇水再播种。用空格操作面前地块，或点击地块使用当前手持物品。
- 已播种的土地不能再次播种或用锄头覆盖；背包满时收获失败，作物留在田里。收获后的土地可继续播种。公共农场里的成熟作物由最先收获的玩家获得。
- 物品数量与成熟时间由服务端校验。背包随 `user_id` 存入数据库；删除用户也会删除其背包。运行时农田仍存于内存，重启服务或重置农田会清除作物，不返还已消耗的种子。

## 统一角色与 API

玩家和 NPC 都是 `users` 中的普通用户：`user_id`、`display_name`、`skin_id`、`active`、`created_at`、`last_seen`。背包统一通过 `user_inventories.user_id` 关联。服务端没有 `kind=npc`、专用 NPC 身份或专用游戏权限；NPC 服务只是操作普通用户的程序客户端。

同一用户在同一房间对应一个角色，角色 `id` 等于 `user_id`；同一角色同时只允许一条控制 WebSocket 连接，重复连接会收到 `User already connected` 错误并以关闭码 `1008` 拒绝。页面顶部的“观察模式”链接可打开任意数量的只读连接，查看农场动态及该用户背包。观察时点击顶部「背包」或按 **B** 打开只读背包，可筛选分类、查看物品数量和说明，内容随目标角色实时同步；观察/控制身份在 WebSocket 握手时绑定到连接；服务端动作入口会拒绝观察连接的所有修改操作（返回 `action_result`，`status: 403`），消息不能改变连接身份，也不占用控制连接名额。观察者会聚焦目标角色的当前位置；角色离线时使用数据库中该角色在当前房间的最后位置。原控制连接断开后即可重新连接。用户在不同房间的位置独立，背包共享。位置变更每秒合并后在后台批量写入 PostgreSQL，离开、断线及正常停服时保存最后坐标；移动广播不等待数据库，远端角色和观察视角使用短缓冲插值。

皮肤是独立的 `skin_id`，可供任何用户选择。`GET /api/skins` 返回 4 款农夫和 12 款住民皮肤；皮肤目录在 `webui/frontend/src/assets/skins.json`，其中配置素材前缀、文字高度和固定朝向。管理后台可直接更换任何角色的皮肤，在线页面立即同步。十二位住民只在数据库缺少记录时初始化，不覆盖已有名称、皮肤或启用状态。

| 接口 | 用途 |
| --- | --- |
| `GET /api/me` | 当前用户资料 |
| `PATCH /api/me` | 修改 `display_name`、`skin_id` |
| `GET /api/me/inventory` | 当前用户背包 |
| `POST /api/me/actions?room_id=meadow` | 执行游戏动作 |
| `GET /api/rooms/meadow` | 房间角色、农田和服务端时间 |
| `/ws/meadow?user_id=xinghe` | 浏览器与程序共用的实时连接 |

HTTP 请求使用 `X-User-Id: xinghe` 请求头，也兼容 `?user_id=xinghe`。HTTP 和 WebSocket 共用相同动作处理器及校验。动作示例：

```json
{"type":"move","x":256,"y":192,"facing":"down","moving":true}
{"type":"plot","x":8,"y":7,"action":"hoe"}
{"type":"plot","x":8,"y":7,"action":"seed"}
{"type":"plot","x":8,"y":7,"action":"water"}
{"type":"plot","x":8,"y":7,"action":"harvest"}
{"type":"inventory","action":"sort"}
{"type":"leave"}
```

HTTP 动作会在房间中保留角色，程序退出时可发送 `leave` 释放；只使用 WebSocket 的角色会在最后一个连接断开时移除。当前仍未实现登录鉴权，用户 ID 和请求头仅选择身份，不能作为凭据；接口与管理后台沿用可信本地访问方式。

## 数据存储

仅使用 PostgreSQL，必须配置 `POSTGRES_HOST`、`POSTGRES_USER`、`POSTGRES_PASSWORD`、`POSTGRES_DB`，端口由 `POSTGRES_PORT` 指定，默认 5432。Docker Compose 从根目录 `.env` 传入配置。配置缺失时启动失败，不再回退到 SQLite；原有 SQLite 文件不会被读取或删除。

启动时自动创建表，并用 `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` 为已有用户添加默认 `skin_id=farmer-0`，保留用户资料、背包和地图。背包修改通过 PostgreSQL 行锁串行化。

用户资料、背包物品和编辑器保存的静态地图持久化于数据库，重启后保留；角色位置按房间持久化到 PostgreSQL，移动时在后台每秒批量保存，离开和断线时立即尝试保存；保存失败会保留快照等待后台重试，不影响连接撤销与角色清理。地图工坊支持绘制耕地，与小路、水域一样自动拼接并持久保存，进入游戏即可直接播种、浇水；对预设耕地使用锄头不会将其还原为草地，需在工坊中擦除或改绘。游戏中临时开垦的耕地、浇水与作物状态仍保存在单进程内存，重启后重置。多进程部署前还需要共享房间状态与消息同步。

## 地块交互

地块交互通过统一状态机处理：未开垦 → 空耕地 → 已播种 → 可收获，收获后回到空耕地。成熟状态根据服务端时间和 `maturesAt` 推导；浇水为独立属性，先浇水后播种和先播种后浇水都支持，重复浇水不会延后成熟时间。

草地允许临时开垦和还原；小路、水域禁止耕种；工坊预设耕地直接允许种植且不能用锄头还原。前后端共用 `webui/frontend/src/assets/plot-rules.json` 中的地形能力、转换规则和提示。服务端通过 `webui/plots.py` 的纯函数生成转换结果，背包扣除或收获入包成功后提交地块，再进行广播；种子不足或背包已满时保持原状态。

工坊修改地形时，若任意房间的对应地块有作物，保存会被拒绝并提示地块坐标；空地块的临时开垦和浇水状态随地形修改清除并同步在线玩家。只修改地图名称或场景物件不影响耕种状态。耕种状态仍在单进程内存中，多进程共享和作物持久化尚未实现。

## 构建与检查

重建生产镜像：

```powershell
docker compose build webui
```

开发模式启动后，在容器中运行集成测试：

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec webui python -m unittest discover -s tests -v
```

测试使用真实 PostgreSQL 中独立的随机 schema 和独立服务，结束后只清理这些测试 schema，覆盖 HTTP 管理接口、参数校验、WebSocket 用户身份、在线改名、停用/删除断开连接与页面托管。测试包含地图校验、并发版本冲突、WebSocket 地图同步与重启持久化，以及背包堆叠、播种消耗、成熟收获、容量不足、多页面连接冲突与背包重启持久化，同时覆盖旧表升级、用户与 NPC 共用 API、在线换肤及重复连接拒绝。运行全部后端测试：`docker compose -f docker-compose.yml -f docker-compose.dev.yml run --rm --no-deps webui python -m unittest discover -s tests -v`。前端网格坐标回归测试可在 `webui/frontend` 目录运行 `npm test`。
## 像素素材

游戏采用原创 32×32 田园像素资源。图鉴：`/art/index.html`；完整素材包：`/art/little-acre-32px.zip`。513 个素材帧，包括 12 位 NPC、地形自动拼接、四配色四方向玩家农夫、作物、物件和 UI 图标。较大的木屋与树木使用 32×32 小块拼装。像素采样工具：`/tools/pixel-grid-tool.html`，支持网格对齐、面积平均与量化主色采样、误差可视化及结果导出。

绘制源文件：`webui/art/generate_assets.py`；说明：`webui/art/README.md`。安装 Pillow 后，在项目根目录运行 `python webui/art/generate_assets.py` 可重新生成图集、单张透明 PNG、预览和素材包。Pillow 只用于制作素材，不是游戏服务运行依赖。

## 小麦加工与烘焙

出生点附近有脱粒机、石磨、案板和烤炉，地图编辑器的「建筑」分类可放置、移动或删除这些设备。已有地图会在对应的一次性升级中补入设备，保留原有物件和地形；玩家删除后不会在重启时重新出现。

| 设备 | 原料 | 产物 | 长按时长 |
| --- | --- | --- | --- |
| 脱粒机 | 小麦 ×1 | 小麦种子 ×2、麦秆 ×1 | 10 秒 |
| 石磨 | 小麦种子 ×2 | 面粉 ×1 | 10 秒 |
| 案板 | 面粉 ×1 | 面团 ×1 | 10 秒 |
| 烤炉 | 面团 ×1 | 面包 ×1 | 15 秒 |

靠近设备后**按住空格或长按设备**。进度满格并经服务端确认后才扣材料并把产物放入背包。松开、移动、打开背包或切走窗口会中断，重新交互从零开始；原料不足、背包装不下或中断时不扣材料。观察模式不能操作设备。面包可在背包「食物」分类查看和食用，也可放入快捷栏后按空格进食。

案板以通用工作台接入，当前提供面粉 → 面团配方。配方和时间配置在 `webui/frontend/src/assets/thresher-rules.json`，机器与物品像素素材由 `python webui/art/generate_thresher.py` 生成。麦秆先留作后续材料。

## 进食与饱腹感

顶部栏左侧的餐盘显示「吃得饱饱 / 还不错 / 有点饿 / 饿了」四档感受，配套四张像素素材；不会常驻显示数值条。点击餐盘打开食物分类，在背包可查看精确饱腹感；观察模式同样显示目标角色的饱腹提示，点击后只读查看食物。

面包可在背包点击「吃一个面包」，或放到快捷栏后按空格进食。每次消耗一个、恢复 35 点，最高 100；95 点及以上先保留食物。首次建档饱腹感为 100。仅控制连接在线时由服务端计时，每分钟消耗 1 点；跨房间的多个连接只计一份在线时间，观察模式、离线期间不消耗，重连保留已累计的不足一分钟时长。饱腹感降到 0 后开始累计在线饥饿时长，默认持续 10 分钟会死亡；归零前没有额外劳作惩罚。

素材在 `webui/frontend/src/assets/satiety-{full,okay,low,hungry}.svg`，使用 24×24 的整数像素网格、暖色面包与浅绿陶盘，可随状态替换，不依赖字体符号。

### 饥饿死亡与复活

饱腹感为 0 时显示「极度饥饿」及距离死亡的剩余在线时间，进食会清空累计饥饿时长；离线和观察连接不推进计时。默认累计 600 秒死亡，通过环境变量 `STARVATION_DEATH_SECONDS` 配置（正整数秒，修改后重建服务）。饥饿时长、死亡状态和死亡时间存入 PostgreSQL，重连与服务重启不会复活角色。

死亡后禁止移动、耕作、加工、进食、整理背包和重置农田，释放正在操作的机器；背包、位置和账号启用状态保留。角色仍可连接或观察，页面显示死亡提示，背包只读。用户管理控制台 `/admin.html` 的角色列表显示「已死亡」，点击「复活」恢复满饱腹并清空饥饿计时，在线控制和观察页面实时同步；复活不会自动启用已停用账号。管理 API 为 `POST /api/admin/users/{user_id}/revive`，活着的角色返回 409，角色不存在返回 404。`GET /api/me` 和背包响应包含 `lifeState`、`starvationSeconds`、`starvationLimitSeconds`、`diedAt`；房间角色包含 `dead`。
