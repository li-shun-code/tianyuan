# Design: First-Person Anime Pastoral Rural Life Simulator (MVP)

## Context
See `proposal.md` for motivation and scope, and `openspec/decisions/ADR-0001-blender-web3d-cel-shading-architecture.md` for the core architectural decision. All development, Blender asset generation, automated tests, and production builds execute in the cloud Linux sandbox and deliver a zero-install playable browser application.

## Goals / Non-Goals
**Goals:**
- Strict separation between pure TypeScript simulation logic (`src/simulation/`) and Three.js rendering/input (`src/engine/`, `src/player/`, `src/ui/`) so every chore, animal AI transition, weather rule, and save migration is deterministically unit-tested via Vitest.
- Authentic Blender (`bpy`) procedural modeling pipeline exporting both editable `.blend` sources and runtime `.glb` files governed by `public/models/assets-manifest.json`.
- Genshin Impact–inspired anime pastoral visuals using stepped toon gradients, custom rim lighting, warm directional sunlight, stylized pond water, and particle feedback.
- Tactile first-person tool gameplay (`WASD` + Pointer Lock + click-drag fallback + 5 animated handheld tools).

**Non-Goals:**
- Server-side backend, multiplayer sync, or native Unity/Unreal builds.
- Complex skeletal inverse kinematics (animal motion uses hierarchical bone/part transforms and procedural gait cycles on Blender-authored sub-meshes for crisp, lightweight WebGL performance).

## Architecture Overview

```text
+---------------------------+        +-----------------------------------+
|  Blender (bpy) Pipeline   |        |  Browser Runtime (Vite + Three.js)|
|  blender/generate_all.py  |        |                                   |
|  -> .blend + .glb         | -----> |  src/engine/ (Cel/Rim Renderer,   |
|  -> assets-manifest.json  |  GLB   |  Sky/Fog, Water, Particles)       |
+---------------------------+        +-----------------+-----------------+
                                                       ^
                                          reads state  |  emits actions
                                                       |
+---------------------------+        +-----------------+-----------------+
|  src/player/              | -----> |  src/simulation/ (Pure TS Core)   |
|  FPSController, Raycast,  | Chore  |  WorldState, ChoreEngine,         |
|  ViewmodelAnimator        | Action |  AnimalAI, ClockWeather, Storage  |
+---------------------------+        +-----------------------------------+
                                                       ^
                                                       | reads/saves
                                     +-----------------+-----------------+
                                     |  src/ui/ (Pastoral HUD & Menus)   |
                                     +-----------------------------------+
```

## Module & File Boundaries
- `blender/generate_assets.py`: Blender (`bpy`) script generating stylized low-to-mid poly `.blend` and `.glb` assets (farmhouse, courtyard fence/well/feed-bin/trough/compost/trees, 5 handheld tools, pig, duck, cat, dog, duck egg, manure pile) and writing `public/models/assets-manifest.json`.
- `blender/verify_assets.py`: Independent verifier checking `.blend`/`.glb` existence, glTF magic bytes, manifest schema, and triangle budget (<= 50,000).
- `src/simulation/types.ts`: Canonical state types (`WorldState`, `ToolId`, `ToolPayload`, `AnimalState`, `InteractableTarget`, `ChoreResult`, `SaveEnvelopeV1`).
- `src/simulation/worldInit.ts`: Deterministic Day 1 courtyard layout, interactable coordinates, initial animals (2 pigs, 3 ducks, 1 cat, 1 dog), and soil plots.
- `src/simulation/choreEngine.ts`: Pure reducer executing physical multi-step tool actions (`scoop_feed`, `pour_pig_trough`, `scatter_duck_grain`, `fill_pet_bowl`, `shovel_manure`, `dump_compost`, `draw_water`, `pour_water`, `till_soil`, `pet_animal`, `collect_egg`, `sleep_next_day`).
- `src/simulation/animalAI.ts`: Deterministic tick update for pig, duck, cat, and dog state machines, movement clamping, hunger/hygiene/mood/affection updates, manure & egg spawning.
- `src/simulation/clockWeather.ts`: Time-of-day progression, weather transitions, rain auto-watering, and atmosphere palette interpolation helper.
- `src/simulation/persistence.ts`: Versioned (`schemaVersion: 1`) serialize/deserialize/validate functions for `localStorage`.
- `src/engine/celMaterials.ts`: Converts loaded GLB materials into Genshin-inspired `MeshToonMaterial` with a 3-band DataTexture gradient map and injected Fresnel rim lighting.
- `src/engine/sceneManager.ts`: Loads `assets-manifest.json` + `.glb` models, builds stylized terrain/grass/pond water shader, dynamic sky dome, directional shadows, animal visual sync, and particle bursts.
- `src/player/fpsController.ts`: First-person movement (`WASD`), Pointer Lock + click-drag fallback look, AABB collision clamping, reticle raycast targeting, and 5-tool viewmodel animation state.
- `src/ui/hud.ts`: Minimalist Chinese pastoral HUD (crosshair + contextual action hint, 1–5 tool hotbar with payload badge, stamina bar, clock/weather/day, inventory & animal status panel, save/reset buttons).
- `src/main.ts`: Wires simulation core, Three.js engine, FPS controller, and HUD into the `requestAnimationFrame` loop with auto-save.

## Data Models & Interface Signatures

```ts
export type ToolId = 'hand' | 'feed_scoop' | 'shovel' | 'water_bucket' | 'hoe';
export type WeatherType = 'sunny' | 'dusk_clear' | 'light_rain';
export type Species = 'pig' | 'duck' | 'cat' | 'dog';

export interface ToolState {
  activeTool: ToolId;
  feedCharges: number;      // 0..3 (filled at feed_bin)
  shovelLoaded: boolean;    // true after scooping manure, cleared at compost_pit
  waterCharges: number;     // 0..3 (filled at well or pond)
}

export interface AnimalEntity {
  id: string;
  species: Species;
  name: string;
  position: { x: number; z: number };
  heading: number;
  behavior: 'idle' | 'wander' | 'moving_to_target' | 'eating' | 'sleeping' | 'swimming' | 'following' | 'mousing' | 'patrol' | 'affection';
  hunger: number;           // 0 (full) .. 100 (starving)
  mood: number;             // 0 .. 100
  affection: number;        // 0 .. 100
  stateTimer: number;
  petCooldown: number;
  eggTimer: number;         // ducks only
}

export interface ChoreAction {
  targetType: 'feed_bin' | 'pig_trough' | 'duck_bank' | 'pet_bowl' | 'manure' | 'compost_pit' | 'well' | 'pond' | 'soil_plot' | 'duck_egg' | 'animal' | 'farmhouse_door';
  targetId: string;
}

export interface ChoreResult {
  ok: boolean;
  code: 'OK' | 'WRONG_TOOL' | 'EMPTY_TOOL' | 'TOOL_FULL' | 'LOW_STAMINA' | 'INVALID_TARGET' | 'COOLDOWN';
  message: string;
  particleEffect?: 'grain' | 'water' | 'dirt' | 'heart' | 'sparkle';
  staminaDelta: number;
}

export function executeChore(state: WorldState, action: ChoreAction): { nextState: WorldState; result: ChoreResult };
export function tickAnimals(state: WorldState, dtSeconds: number, rng?: () => number): WorldState;
export function tickClockAndWeather(state: WorldState, dtSeconds: number): WorldState;
export function serializeWorld(state: WorldState): string;
export function deserializeWorld(raw: string | null): { state: WorldState; recovered: boolean; reason?: string };
```

## State Transitions & Data Flow
1. Player aims reticle at a world interactable (`raycast` within 3.2m reach) -> HUD renders live Chinese prompt computed from `(activeTool, toolPayload, target)`.
2. On Left-Click or `E` key, `fpsController` triggers viewmodel swing animation and calls `executeChore(worldState, action)`.
3. `executeChore` validates tool/payload/stamina purely and returns `{ nextState, result }`. If `result.ok`, `sceneManager` spawns matching cel-shaded particles (`grain`, `water`, `dirt`, `heart`, `sparkle`) and updates mesh visibility (trough fill, manure piles, eggs, tilled/watered soil).
4. Each frame, `tickClockAndWeather` and `tickAnimals` advance deterministic simulation time; `sceneManager` interpolates sky/sun/fog/water and animates animal meshes (waddle, trot, swim bob, sleep curl).
5. Auto-save persists `SaveEnvelopeV1` to `localStorage` every 15 seconds and immediately after sleep/manual save.

## Error Handling & Rollback
- **WebGL Unavailable**: `sceneManager` catches WebGL initialization errors and renders a clean diagnostic overlay without crashing the page.
- **Asset Load Failure**: If a `.glb` fails to load, `sceneManager` logs the asset ID and falls back to a tagged procedural cel-shaded mesh so gameplay never deadlocks.
- **Corrupted Save**: `deserializeWorld` validates JSON shape, `schemaVersion === 1`, finite numeric bounds, and required arrays; on any violation it falls back to `createInitialWorldState()` and sets `recovered: true`.
- **Blender Availability**: Primary build installs and runs cloud `blender --background --python blender/generate_assets.py`. If apt network is unavailable in the sandbox, fallback is explicitly documented and halted for user awareness rather than silently faking `.blend` files.

## Decisions & Alternatives Considered
- **Vanilla Three.js vs. React Three Fiber**: Chosen Vanilla Three.js for minimal overhead in a 60 FPS first-person loop and direct shader control; rejected R3F to avoid React reconciliation cost and extra dependency weight.
- **Procedural `bpy` + Editable `.blend` vs. Pure In-Code Three.js Primitives**: Chosen Blender `bpy` pipeline per user requirement ("建模使用blender进行建模"), ensuring genuine `.blend` and `.glb` files that the user can open and customize in Blender later.
- **Pure Functional Simulation Core vs. Tightly Coupled `Object3D` Logic**: Chosen pure TypeScript simulation core (`src/simulation/`) so Vitest can exhaustively test multi-step chores, animal AI, and save corruption without WebGL mocking.

## Risks / Trade-offs
- **First-person Pointer Lock in embedded preview iframes** → Mitigation: Support seamless click-drag camera look fallback whenever Pointer Lock is blocked or exited.
- **Anime aesthetic clarity with low-poly procedural meshes** → Mitigation: Use carefully sculpted multi-part Blender silhouettes (rounded snouts, floppy/pointed ears, tiled roofs, curved pond stones), vibrant pastel-saturated Genshin palette, 3-band cel ramp, rim lighting, and soft warm shadows.
