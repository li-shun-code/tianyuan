# Tasks: First-Person Anime Pastoral Rural Life Simulator (MVP)

## 1. Project Scaffolding & Toolchain Setup
- [x] 1.1 Initialize Vite + TypeScript + Three.js + Vitest + ESLint project configuration (`package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `eslint.config.js`) and verify `npm test` and `npm run lint` run cleanly on a baseline check (Spec: `anime-pastoral-rendering`, Modules: `package.json`, `vite.config.ts`).

## 2. Blender Procedural Asset Pipeline
- [x] 2.1 Install cloud Blender and implement `blender/generate_assets.py` (`bpy`) to procedurally build and export `.blend` sources and `.glb` models (farmhouse, courtyard props, 5 handheld tools, pig, chicken, duck, goose, cow, cat, dog, egg, manure pile) plus `public/models/assets-manifest.json` (Spec: `blender-asset-pipeline`, Modules: `blender/generate_assets.py`, `public/models/`).
- [x] 2.2 Implement `blender/verify_assets.py` and Vitest manifest integrity tests (`tests/assetsManifest.test.ts`) verifying all `.blend`/`.glb` files, glTF magic headers, pivot conventions, and total triangle budget <= 50,000, and verify both pass (Spec: `blender-asset-pipeline`, Modules: `blender/verify_assets.py`, `tests/assetsManifest.test.ts`).

## 3. Pure Simulation Core (TDD)
- [x] 3.1 Implement canonical simulation types and deterministic Day 1 courtyard initialization (`src/simulation/types.ts`, `src/simulation/worldInit.ts`) with unit tests verifying initial coordinates, animals, and soil plots (Spec: `rural-life-cycle-and-persistence`, Modules: `src/simulation/types.ts`, `src/simulation/worldInit.ts`, `tests/worldInit.test.ts`).
- [x] 3.2 Implement `src/simulation/choreEngine.ts` covering all 5 handheld tools and multi-step physical chores (scoop/pour feed, shovel/dump manure, draw/pour water, till soil, milk cow, pet/collect eggs, sleep recovery, stamina/wrong-tool/empty-tool errors) and verify full unit test coverage in `tests/choreEngine.test.ts` and `tests/poultryCow.test.ts` (Spec: `first-person-tool-chore-system`, Modules: `src/simulation/choreEngine.ts`, `tests/choreEngine.test.ts`).
- [x] 3.3 Implement `src/simulation/animalAI.ts` for pig, chicken, duck, goose, cow, cat, and dog state machines with deterministic tests in `tests/animalAI.test.ts` and `tests/poultryCow.test.ts` (Spec: `animal-ai-and-husbandry`, Modules: `src/simulation/animalAI.ts`, `tests/animalAI.test.ts`).
- [x] 3.4 Implement `src/simulation/clockWeather.ts` and `src/simulation/persistence.ts` (day-night clock, weather states, rain auto-watering, versioned save/load, corrupted-save recovery) and verify unit tests in `tests/clockPersistence.test.ts` (Spec: `rural-life-cycle-and-persistence`, Modules: `src/simulation/clockWeather.ts`, `src/simulation/persistence.ts`, `tests/clockPersistence.test.ts`).

## 4. Genshin-Style Cel-Shaded 3D Engine & First-Person Controls
- [x] 4.1 Implement `src/engine/celMaterials.ts` (3-band toon gradient ramp + Fresnel rim-light injection + missing-material fallback) and verify material factory unit tests in `tests/celMaterials.test.ts` (Spec: `anime-pastoral-rendering`, Modules: `src/engine/celMaterials.ts`, `tests/celMaterials.test.ts`).
- [x] 4.2 Implement `src/engine/sceneManager.ts` (GLB loader with procedural cel fallback, stylized terrain/grass, animated pond water shader, dynamic day-night sky/sun/fog, animal mesh animation sync, cel-shaded particle bursts, WebGL error fallback) and verify TypeScript compile & build succeed (Spec: `anime-pastoral-rendering`, Modules: `src/engine/sceneManager.ts`).
- [x] 4.3 Implement `src/player/fpsController.ts` (`WASD` movement, AABB courtyard/structure collision clamping, Pointer Lock + click-drag fallback look, 3.5m reticle raycast targeting, animated 5-tool first-person viewmodel) with controller boundary tests in `tests/fpsController.test.ts` (Spec: `first-person-tool-chore-system`, Modules: `src/player/fpsController.ts`, `tests/fpsController.test.ts`).

## 5. Pastoral HUD, Main Integration & End-to-End Verification
- [x] 5.1 Implement `src/ui/hud.ts` and `src/main.ts` wiring the live simulation loop, contextual Chinese reticle prompts, 1–5 tool hotbar with payload indicators, stamina/clock/weather/animal status HUD, auto-save/manual save/reset controls, and verify `npm run build` succeeds cleanly (Spec: `first-person-tool-chore-system`, `rural-life-cycle-and-persistence`, Modules: `src/ui/hud.ts`, `src/main.ts`).
- [x] 5.2 Run full integration test suite (`npm test`), asset verifier (`python3 blender/verify_assets.py`), linter (`npm run lint`), production build (`npm run build`), and verify served app loads with HTTP 200 and zero build errors (Spec: all 5 capabilities, Modules: `tests/`, `dist/`).

## Workflow follow-up
- Complete code review and Exit gate checks before final delivery.
- Sync specs and archive the OpenSpec change after confirmed delivery.
