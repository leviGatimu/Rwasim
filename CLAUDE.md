# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**Rwanda Digital Twin** — an AI-powered simulation platform for the Rwandan government to test policy decisions (road closures, construction, infrastructure changes) in a living simulation before implementing them in reality. Read `DESIGN.md` for the full V1 design document; it is the source of truth for scope and features.

This is greenfield: no code exists yet. The V1 goal is deliberately narrow — **a realistic, agent-based traffic simulation of Kigali** — but the architecture must be built as the permanent foundation that every future module (economy, healthcare, energy, etc.) plugs into. Do not take shortcuts that only work for traffic.

## Key Directives (override anything that conflicts in DESIGN.md)

- **AI is built and trained in-house.** Do NOT integrate OpenAI or any external AI API. The plan is to train our own models (traffic prediction, policy reasoning). Design AI-facing interfaces so our own models slot in; where DESIGN.md mentions "OpenAI API or local LLM", read it as "our own trained models".
- Every feature must be simulation-driven, never hardcoded or faked. Animations reflect real simulation state.
- Rendering, simulation, and AI are three independent layers with clean boundaries. The simulation engine must run headless (no rendering dependency).
- Modules are pluggable: new government sectors get added without rewriting the engine.
- Performance is a first-class requirement (high FPS map, many independent vehicle agents), equal to visuals.

## Planned Architecture

Three-layer separation:

1. **Rendering / Frontend** — Next.js + React + TypeScript + Tailwind, Three.js / React Three Fiber for 3D, MapLibre GL for the map. Strategy-game feel, dark professional theme (NASA / Bloomberg Terminal aesthetic, glassmorphism, no playful colors).
2. **Simulation Engine** — Python (Rust later for hot paths). Agent-based: each vehicle is an independent agent with routing (A*/Dijkstra over the road graph), reacting to closures, lights, and congestion. Tick-based updates; scenario system saves/loads parameter sets; timeline controls (pause, speed multipliers, step).
3. **Backend / Data** — Node.js API layer + Python microservices (FastAPI), PostgreSQL + PostGIS for geospatial data, Redis. Road network and geography sourced from OpenStreetMap; synthetic population generation.

Core V1 features (see DESIGN.md for detail): interactive 3D Kigali map, clickable districts with stats panels, road editing (close/lanes/speed/lights), configurable traffic lights, live vehicle simulation with automatic rerouting, analytics dashboard, heatmaps, saved scenarios (rush hour, rain, road construction, etc.).

## Conventions

- When a decision isn't covered here or in DESIGN.md, prefer the choice that keeps the engine modular and headless-testable over the locally convenient one.
- Update this file as real build/test/run commands come into existence — none exist yet.
