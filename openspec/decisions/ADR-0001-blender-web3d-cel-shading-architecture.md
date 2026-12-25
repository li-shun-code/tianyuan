# ADR-0001: Blender Procedural Pipeline + Three.js Cel-Shaded Web 3D Architecture

- **Status:** Accepted
- **Date:** 2026-12-25
- **Change:** `openspec/changes/rural-life-simulator-mvp/`

## Context
The project requires a first-person, hands-on rural life simulator with a Genshin Impact–inspired anime pastoral visual style and Blender-authored 3D models, built and verified entirely in a headless cloud Linux sandbox (4 GB root overlay, 8.2 GB workspace free, no Unity Editor or license activation). The architecture must also support strict TDD verification, clean separation between deterministic simulation and 3D rendering, and future manual asset refinement in Blender.

## Options Considered
1. **Option A — Blender (`bpy`) `.blend`/`.glb` Pipeline + Three.js + TypeScript + Vite (Decoupled Simulation Core):**
   - **Pros:** Runs and verifies end-to-end in cloud/browser with zero local installation; native `.glb` pipeline from Blender; custom cel-shading (`MeshToonMaterial` + gradient map + custom rim-light shader injection) delivers crisp Genshin-inspired anime visuals; pure TypeScript simulation core enables fast, deterministic Vitest TDD; `.blend` files remain editable by the user.
   - **Cons:** WebGL performance ceiling is lower than native desktop engines for ultra-dense foliage; requires disciplined draw-call and geometry budgeting.
2. **Option B — Unity C# Source Generation Without Cloud Editor:**
   - **Pros:** Native desktop runtime potential and Unity URP toon ecosystem.
   - **Cons:** Impossible to install, license, compile, or visually verify Unity Editor in the cloud sandbox; breaks zero-local-install goal and prevents end-to-end verification.
3. **Option C — React Three Fiber (R3F) + Heavy ECS Framework:**
   - **Pros:** Declarative JSX scene composition.
   - **Cons:** Adds React reconciliation overhead inside a 60 FPS first-person loop and increases bundle/testing complexity without clear gain for a focused MVP.

## Decision
We choose **Option A (Blender `bpy` `.blend`/`.glb` Pipeline + Vanilla Three.js + TypeScript + Vite with a Decoupled Simulation Core)** because it satisfies zero-local-install playability, enables authentic Blender modeling with `.blend` source preservation, achieves the Genshin-inspired cel-shaded look via Three.js toon/rim shaders, and guarantees strict TDD coverage of all game mechanics.

## Consequences
- **Positive:** Immediate browser playability, reproducible Blender asset generation, strict unit/integration testability of all chores and animal AI, and clean module boundaries.
- **Trade-offs / Risks:** Must enforce strict geometry/draw-call budgets (< 50k triangles total scene budget in MVP) and provide a graceful camera fallback if Pointer Lock is unavailable in embedded browser frames.
