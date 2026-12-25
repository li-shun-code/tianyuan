# Spec Delta: Realistic Rural PBR Rendering

## Purpose
Renders the 3D rural courtyard, animals, and first-person tools in a grounded, realistic Chinese countryside PBR style with textured materials, natural day-night sunlight, reflective pond water, instanced foliage, and tactile particle feedback.

## ADDED Requirements

### Requirement: Realistic PBR Materials and Procedural Surface Textures
The renderer SHALL apply physically-based (`MeshStandardMaterial`) shading with procedural surface textures (wood grain, brick/plaster, clay roof tiles, earth/grass, and organic coat/feather roughness) to scene, animal, and handheld tool meshes.

#### Scenario: PBR material enhancement on loaded GLB models
- **GIVEN** a `.glb` asset is loaded into the scene
- **WHEN** the material processor enhances embedded materials for realistic rendering
- **THEN** each mesh uses `MeshStandardMaterial` preserving its base color while applying appropriate roughness, metalness, and procedural surface bump/albedo detail

#### Scenario: Missing or uncolored material fallback
- **GIVEN** a mesh node has no embedded material or base color
- **WHEN** the material processor binds it to the scene
- **THEN** the renderer assigns a safe neutral PBR fallback material without throwing a runtime exception

### Requirement: Natural Day-Night Atmosphere and Reflective Pond Water
The renderer MUST smoothly interpolate sky gradient colors, directional sunlight angle, ambient hemisphere bounce, distance haze, and animated reflective pond water based on the current in-game time of day and weather state.

#### Scenario: Atmosphere updates across morning, dusk, and rain
- **GIVEN** the world clock advances from Morning (08:00) to Golden Dusk (17:30) or switches to Light Rain
- **WHEN** the atmosphere controller computes lighting parameters
- **THEN** sun elevation, sky zenith/horizon colors, and haze tint transition smoothly to match the active time-of-day and weather palette

#### Scenario: WebGL context creation failure degrades gracefully
- **GIVEN** the browser environment does not support WebGL2
- **WHEN** the application initializes the renderer
- **THEN** the UI displays a clear Chinese diagnostic message explaining WebGL is unavailable instead of crashing silently
