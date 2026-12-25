# Proposal: First-Person Anime Pastoral Rural Life Simulator (MVP)

## Why
The user wants a realistic rural life simulator ("田园时光") modeled with Blender where players experience hands-on farm chores in first-person—raising pigs, ducks, cats, and dogs—with a vibrant Genshin Impact–inspired anime cel-shaded art style, built and verified entirely in the cloud without requiring local game engine installation.

## What Changes

### Goals & Success Criteria
- Deliver a reproducible cloud **Blender (`bpy`) modeling pipeline** that generates editable `.blend` source files and runtime `.glb` models for the farmhouse courtyard, 5 first-person handheld tools, and 4 stylized animal species (pig, duck, cat, dog), verified by an asset manifest.
- Deliver a playable browser-based **Web 3D first-person rural simulator** (Three.js + TypeScript + Vite) styled with cel-shading, rim lighting, bright atmospheric day-night skies, and stylized pond water.
- Implement authentic **first-person hands-on tool workflows** (Empty Hand, Feed Scoop, Shovel, Water Bucket, Hoe) requiring physical multi-step chores (e.g., scooping feed before pouring, shoveling manure into compost, drawing water from the well/pond, hoeing and watering soil plots) rather than abstract menu clicks.
- Simulate **distinct, realistic behaviors for pigs, ducks, cats, and dogs** driven by autonomous state machines coupled to hygiene, hunger, hydration, and player affection.
- Provide a **rural life cycle** (time-of-day, weather transitions, stamina, sleep-to-next-day) and resilient **versioned save/load persistence** backed by automated unit and integration tests.

### Scope (In-Scope)
- Procedural Blender Python (`bpy`) scripts producing `.blend` + `.glb` assets and an `assets-manifest.json` contract.
- Three.js + TypeScript + Vite Web 3D application with Genshin-inspired toon/cel-shading, rim lighting, day-night sky dome, directional sun/shadows, stylized water shader, and particle effects (grain scatter, water splash, dirt clods, affection hearts).
- First-person player movement (`WASD`), Pointer Lock camera look (with non-locked fallback/pause menu), world boundary/obstacle collision, reticle target inspection, and animated handheld viewmodels for 5 tools.
- Multi-step chores: feed bin -> pig trough / duck scatter / pet bowls; pigpen manure -> compost pit; well/pond -> water bucket -> trough / soil plots; hoe -> tilled soil -> watered soil.
- Four animal species with distinct routines: Pigs (rooting, eating, sleeping, dirtying pen), Ducks (waddling, pond swimming, egg laying), Cats (sunbathing, mousing, petting), Dogs (yard patrol, following player, petting/feeding).
- Day/night clock, weather states (Sunny, Light Rain, Golden Dusk), stamina + farmhouse sleep cycle, HUD + inventory summary, and versioned `localStorage` persistence.

### Non-Goals (Out-of-Scope)
- Native Unity or Unreal Engine executable builds (cloud sandbox cannot install or license Unity Editor).
- Multiplayer networking, NPC villagers/dialogue trees, village market economy, or full four-season crop growth cycles beyond basic till-and-water plots.
- Photorealistic PBR textures or high-poly character rigs requiring manual sculpting in this MVP (all `.blend` files remain editable for future manual refinement).

## Capabilities

### New Capabilities
- `blender-asset-pipeline`: Reproducible Blender (`bpy`) procedural modeling and `.blend`/`.glb` export pipeline with manifest validation, scale/pivot conventions, and stylized geometry.
- `anime-pastoral-rendering`: Genshin-inspired Web 3D cel-shaded rendering pipeline with toon gradient ramps, rim lighting, dynamic day-night sky/fog atmosphere, stylized water, and particle feedback.
- `first-person-tool-chore-system`: First-person movement, reticle targeting, animated handheld viewmodels, and physical multi-step chore execution across 5 tools with stamina tracking.
- `animal-ai-and-husbandry`: Autonomous animal state machines and interactive husbandry mechanics for pigs, ducks, cats, and dogs.
- `rural-life-cycle-and-persistence`: Day-night time progression, weather states, sleep recovery loop, and versioned save/load persistence with schema validation.

### Modified Capabilities
<!-- None: greenfield project -->

## Impact
- **New repository structure**:
  - `blender/` — Python (`bpy`) asset generator scripts, `.blend` outputs, and asset verification script.
  - `public/models/` — Exported `.glb` runtime assets and `assets-manifest.json`.
  - `src/engine/` — Three.js scene, cel-shader material factory, sky/lighting, water, and particle systems.
  - `src/player/` — First-person controller, raycast interaction, tool state, and viewmodel animator.
  - `src/simulation/` — Pure TypeScript deterministic simulation core (world clock, weather, chores, animal AI, save/load) decoupled from WebGL for strict TDD.
  - `src/ui/` — Minimalist pastoral HUD (reticle prompt, tool hotbar, stamina/clock/weather, save/pause controls).
  - `tests/` — Vitest unit and integration test suites covering simulation, tool chores, animal AI, persistence, and asset manifest integrity.
- **Core dependencies**: `three`, `@types/three`, `vite`, `typescript`, `vitest`, `eslint`, and cloud `blender` (`bpy`).

### Risks & Assumptions
- **Assumption:** Players access the simulator in a modern desktop browser supporting WebGL2 and Pointer Lock (with graceful click-drag camera fallback when Pointer Lock is declined or unavailable).
- **Assumption:** Cloud `apt-get` can install `blender` 3.4.1; if apt/network is restricted in the sandbox, a verified pure-Python GLTF/GLB procedural generator matching the exact same geometry/material/manifest contract serves as a fallback while keeping the `bpy` scripts ready for local Blender execution (explicitly disclosed if triggered).
- **Risk & Mitigation:** WebGL rendering cannot be unit-tested in headless Node without mocks. Mitigation: decouple all simulation logic (chores, tool states, animal AI, clock, weather, save schema) into pure TypeScript modules under `src/simulation/` with 100% deterministic Vitest coverage, and verify WebGL build + headless runtime startup cleanly.
