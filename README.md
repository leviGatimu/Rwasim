# RWASIM — Rwanda Digital Twin

An AI-powered digital twin of Rwanda: a living simulation platform where policymakers
test decisions before implementing them in the real world.

**V1:** a realistic, agent-based traffic simulation of Kigali built on real
OpenStreetMap data — the permanent foundation every future module plugs into.

**V2 (Living City, in progress):** 20,000 synthetic citizens with homes (weighted by
the real 2022 census), jobs at ~1,900 real Kigali places (schools, hospitals, markets,
offices), and daily schedules. Traffic demand comes from people deciding when to leave —
morning rush emerges instead of being scripted. No real person is represented.

## Architecture

Three independent layers (see `CLAUDE.md` and `DESIGN.md`):

| Layer | Directory | Stack |
|---|---|---|
| Simulation engine (headless) | `engine/` | Python — agent-based vehicles, A* routing, traffic lights, scenarios |
| Backend API | `backend/` | FastAPI — REST controls + WebSocket tick streaming |
| Frontend | `frontend/` | Next.js, TypeScript, Tailwind, MapLibre GL, deck.gl |

Real Kigali road network, traffic signals, and district boundaries are fetched from
OpenStreetMap and cached in `data/`.

## Quick start

### 1. Backend (engine + API)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows (source .venv/bin/activate on Linux/Mac)
pip install -r requirements.txt
uvicorn app.main:app --port 8001
```

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env.local   # points the UI at http://localhost:8001
npm run dev
```

Open http://localhost:3000 — press **RUN SIMULATION**.

### Refresh OSM data (optional — a cached extract is committed)

```bash
cd data/scripts
python fetch_kigali.py
```

## Engine tests

```bash
cd engine
pip install -e . pytest
pytest
```

## Non-negotiable rules

- Every feature is simulation-driven, never hardcoded or faked.
- Rendering, simulation, and AI are independent layers; the engine runs headless.
- Modules are pluggable — new sectors must not require engine rewrites.
- AI is built and trained in-house. No external AI APIs.

Data © OpenStreetMap contributors, ODbL.
