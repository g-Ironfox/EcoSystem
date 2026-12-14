# Little Acre

Little Acre is a multiplayer farming game for exploring agent-based simulation, inspired by Stardew Valley's pixel art and Smallville's multi-agent architecture.

Players join the farm through a browser. NPCs run as separate Python processes. Both connect to the same FastAPI backend through WebSocket, using identical API calls for movement, farming, and machine operation. The game synchronizes crop growth, inventory, food processing, and hunger across all connected clients.

<p align="center">
  <img src="webui/art/reviews/topdown-refinement/game-after.png" alt="Little Acre farm interface" width="960" />
</p>

<p align="center"><sub>Farm interface showing characters, inventory, buildings, storage, processing facilities and farmland.</sub></p>

## Isolated Worlds

A room is an independent game world. Open `/admin.html` to create a room, then join at `/?room_id=meadow&user_id=farmer-001` (or enter the room ID on `/`). WebSockets use `/ws/{room_id}?user_id=...`; gameplay, map, and character HTTP endpoints require the `room_id` query parameter, except `/api/rooms/{room_id}` which takes it in the path. Set `NPC_ROOM` to an existing room before first startup or select a room in NPC Manager.

Each room has its own PostgreSQL schema for characters, inventory and nutrition, chests, positions, map revisions and plots. Online players and current machine jobs are room-local and transient. Static artwork and game rules are shared. Run a single WebUI worker; live game state is not synchronized between processes.

The room console can enable or disable a world and manage its characters and map. Reset or deletion requires the room to be disabled. On upgrade, back up PostgreSQL and stop the old WebUI before starting the new one: the first startup moves former shared state to `meadow`. Other rooms with saved positions retain those positions and character profiles, but start with fresh inventories, maps and storage. Legacy in-memory plots cannot be migrated.

Players and NPCs operate on a 72×48 tile grid rendered with Phaser. Each character has a name, skin, 24-slot inventory, hunger level, and position. Players in the same room see identical world state updated in real time.

The map includes farmhouse, paths, trees, fences, river decorations, storage chests, thresher, grinder, counter, and oven. Desktop and mobile clients use the same interaction rules: keyboard movement on desktop, tap-to-move on mobile.

<p align="center">
  <img src="webui/art/reviews/topdown-refinement/game-mobile-after.png" alt="Little Acre mobile interface" width="300" />
</p>

<p align="center"><sub>Mobile layout with toolbar at bottom.</sub></p>

## Farming

Tiles have server-managed state:

```
blocked   → cannot be tilled (paths, water)
untilled  → can be tilled but not yet plowed
empty     → tilled, no crop planted
planted   → seeded but not mature
mature    → ready to harvest
```

Basic farming flow:

```
select hoe → till land → plant seeds → water → wait 60s → harvest with scythe
```

Rules:
- Grass can be tilled with a hoe
- Pre-marked farmland can be planted or watered directly
- Paths and water cannot be tilled
- Turnip seeds grow turnips; wheat seeds grow wheat
- Crops must be watered after planting to start the 60-second growth timer
- Immature crops cannot be harvested
- Planted tiles cannot be re-tilled until harvested

Tile state transitions are enforced by a state machine shared between server logic and NPC test code.

## Wheat to Bread Chain

Current production chain:

```
Wheat
  │
  ▼
Thresher ──→ Wheat Seed ×2 + Straw ×1  (10s)
  │
  ▼
Grinder  ──→ Flour ×1                  (10s)
  │
  ▼
Counter  ──→ Dough ×1                  (10s)
  │
  ▼
Oven     ──→ Bread ×1                  (15s)
```

| Machine | Input | Output | Time |
| --- | --- | --- | --- |
| Thresher | Wheat ×1 | Wheat Seed ×2, Straw ×1 | 10s |
| Grinder | Wheat Seed ×2 | Flour ×1 | 10s |
| Counter | Flour ×1 | Dough ×1 | 10s |
| Oven | Dough ×1 | Bread ×1 | 15s |

Players complete this chain manually. NPCs use machines based on food demand.

## Machine Operation

Machine processing requires continuous interaction tracked by the server:

1. Character enters machine interaction range (64px)
2. Client sends \start\ message
3. Server validates machine type, distance, character movement, and input materials
4. Client sends \hold\ heartbeat every 200ms
5. Server accumulates progress based on received heartbeats
6. On completion, server deducts input and adds output to inventory

Operation expires if \hold\ heartbeat stops for 2 seconds. Single-occupancy machines prevent simultaneous processing by multiple characters.

## Inventory and Storage

Each character has a 24-slot inventory. Each slot stacks up to 99 identical items. Tools don't consume quantity. Seeds, crops, materials, and food occupy inventory slots. Hotbar selects the current tool or item.

Chests on the farm provide shared 192-slot storage. Each chest references a \storage_id\; different chests can reference different storage spaces. Chest transfers validate player-selected slot, chest contents, and available space. Bulk operations process each item individually; failed stacks don't affect other items.

## Hunger and Death

Characters accumulate hunger over time. At 100 hunger, the character dies and respawns at the farmhouse entrance with an empty stomach. Default starvation time: 10 minutes (configurable via \STARVATION_DEATH_SECONDS\).

Eating food reduces hunger. Current food values:

| Food | Hunger Reduction |
| --- | --- |
| Turnip | -5 |
| Bread | -20 |

## NPC System

NPC code is in the \
pc/\ directory. \service.py\ manages NPC lifecycle: each NPC connects through WebSocket, maintains connection, handles reconnection, and reports status to a health endpoint.

\arming.py\ contains WheatFarmer decision logic. WheatFarmer observes world state, checks inventory and hunger, plans next action (plant wheat, harvest wheat, use machines, eat food), and sends WebSocket messages identical to player actions.

WheatFarmer is deterministic Python code. The decision module is pluggable: any planning algorithm that reads world state and emits WebSocket messages can control an NPC.

NPCs and players use the same WebSocket API. The server cannot distinguish between player-initiated and NPC-initiated actions. This design allows testing NPC behavior against the same validation rules as player actions.

## Map Editor

The map editor at \/editor.html\ allows modifying tile types, placing machines and storage, and saving revisions to PostgreSQL.

Map document structure:

```json
{
  "grid": {
    "tile_grid": [[...], ...],
    "machine_grid": [[...], ...]
  },
  "storage_spaces": {
    "chest_1": {"capacity": 192}
  }
}
```

Changes are saved as revisions with timestamps. The admin panel can activate a specific revision. Active map state is loaded on service startup and when NPCs connect.

## Admin Panel

The admin panel at \/admin.html\ shows:
- Currently online users and NPCs
- User inventory and positions
- Storage contents
- Hunger and death status
- Map editor and revision history
- Database dump/restore

Admin panel has no authentication.

## Stack

**Backend**: FastAPI + WebSocket + PostgreSQL + Redis (NPC control)

**Frontend**: Phaser 3 + Vite + TypeScript

**NPC**: Python + WebSocketClient + WheatFarmer decision logic

**Deployment**: Docker Compose with hot reload for development

## Persistence

PostgreSQL stores:
- User profiles
- User inventory
- Hunger and death state
- Shared storage
- Map documents and revisions
- Player positions

Real-time tile state and machine tasks are in-memory room state. They are runtime data not written to map documents. After service restart, map documents, user profiles, inventory, and positions are restored; in-progress tile state and machine tasks are re-established.

Redis is started by Docker Compose but current \webui\ code doesn't call Redis API. WebSocket state is maintained by in-process room objects in FastAPI.

## Quick Start

### Docker Compose

Copy environment template:

```bash
cp .env.example .env
```

Set PostgreSQL password:

```dotenv
POSTGRES_USER=aagora
POSTGRES_PASSWORD=replace-with-a-strong-password
POSTGRES_DB=aagora
```

Adjust starvation death time (default: 10 minutes):

```dotenv
STARVATION_DEATH_SECONDS=600
```

Start services:

```bash
docker compose up -d --build
```

URLs:

```
Game:         http://localhost:8077/
Map Editor:   http://localhost:8077/editor.html
Admin Panel:  http://localhost:8077/admin.html
NPC Manager:  http://127.0.0.1:8078/
Health Check: http://localhost:8077/api/health
```

### Development Mode

Backend hot reload and frontend Vite server:

```bash
docker compose \
  -f docker-compose.yml \
  -f docker-compose.dev.yml \
  --profile frontend-dev \
  up -d --build
```

Development mode enables:
- Web service source code mounted into container
- Uvicorn \--reload\
- Frontend Vite server on port 5173
- Redis on host port 6380
- PostgreSQL on host port 5432

## NPC Configuration

Open `http://127.0.0.1:8078/` to edit individual NPCs. The unauthenticated manager binds to loopback only (`NPC_MANAGER_PORT`). Saving restarts just that resident. Create and enable destination rooms in the game admin panel first.

`.env.example` provides initial defaults only. Existing Redis settings survive container restarts. See [NPC operations](npc/README.md).

```dotenv
NPC_ROOM=meadow
NPC_COUNT=15
NPC_SPEED=40
NPC_TICK_HZ=10
NPC_RANDOM_SEED=0
```

- \NPC_ROOM\: Room NPCs join
- \NPC_COUNT\: Number of NPCs (0-15)
- \NPC_SPEED\: Movement speed in px/s
- \NPC_TICK_HZ\: Decision loop frequency (1-30)
- \NPC_RANDOM_SEED\: Seed for NPC random behavior

NPC service health endpoint (inside the NPC container):

```
http://localhost:9000/health
```

Health status shows expected NPCs, connected NPCs, connection state, current stage, position, and recent errors.

## Tests

Frontend tests at \webui/frontend\:

```bash
cd webui/frontend
pnpm install --frozen-lockfile
pnpm run build
pnpm test
```

Python tests cover:
- Tile state transitions
- Inventory stacking and atomicity
- Chest concurrent transfers
- Machine recipes, occupancy, and interruption
- User lifecycle
- WebSocket connection cleanup
- Hunger, death, and revival
- Map models and map editor
- NPC decisions and reconnection
- NPC integration with real WebSocket service

Lifecycle and integration tests require PostgreSQL and start real FastAPI service with WebSocket connections.

## Project Structure

```
.
├── docker-compose.yml
├── docker-compose.dev.yml
├── .env.example
├── webui/
│   ├── main.py                 # FastAPI, rooms, WebSocket, API
│   ├── database.py             # PostgreSQL connection
│   ├── plots.py                # Tile state machine
│   ├── inventory.py            # Inventory, storage, food rules
│   ├── machines.py             # Machine tasks and server timing
│   ├── nutrition.py            # Online time, hunger, death
│   ├── map_data.py             # Map model and starter machine
│   ├── positions.py            # Batch position persistence
│   ├── frontend/
│   │   ├── src/main.ts         # Game client
│   │   ├── src/editor.ts       # Map editor
│   │   ├── src/admin.ts        # Admin panel
│   │   └── tests/              # Frontend tests
│   └── tests/                  # Backend and integration tests
└── npc/
    ├── service.py              # NPC runtime and connection lifecycle
    ├── farming.py              # WheatFarmer decision layer
    ├── behavior.py             # NPC definitions and movement strategy
    └── tests/                  # NPC behavior and integration tests
```

## Scope

The system supports multiplayer farming with autonomous NPCs through a unified WebSocket API. NPCs use deterministic Python strategies (WheatFarmer); the decision module is pluggable. Movement stays within world bounds without obstacle pathfinding. Tile state and machine tasks are in room memory. Redis stores NPC settings and transient process status. Admin panel has no authentication.

## References

- **Stardew Valley**: Pixel art style, cozy farming mechanics (crop growth, crafting loops, seasonal patterns)
- **Generative Agents: Interactive Simulacra of Human Behavior** (Park et al., 2023): Multi-agent simulation where autonomous agents observe environment state, plan actions, and interact through shared interfaces
