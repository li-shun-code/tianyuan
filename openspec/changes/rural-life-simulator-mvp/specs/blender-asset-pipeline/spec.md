# Spec Delta: Blender Asset Pipeline

## Purpose
Generates and validates reproducible Blender-authored 3D models (`.blend` sources and `.glb` runtime assets) and an asset manifest contract for the rural courtyard, handheld tools, and farm animals.

## ADDED Requirements

### Requirement: Procedural Blender Model and GLB Export
The asset pipeline SHALL execute Blender Python scripts to generate editable `.blend` source files and export corresponding `.glb` runtime models for all required scene, tool, and animal assets.

#### Scenario: Complete asset build succeeds
- **GIVEN** the Blender asset generation command is invoked with a clean output directory
- **WHEN** the pipeline builds the farmhouse, courtyard props, 5 handheld tools, and 4 animal species (pig, duck, cat, dog)
- **THEN** each asset exists as both a `.blend` source file and a non-empty `.glb` binary with valid glTF 2.0 header magic (`glTF`)

#### Scenario: Missing or invalid asset fails validation
- **GIVEN** an expected `.glb` asset listed in the manifest is missing or corrupted
- **WHEN** the asset verification script runs
- **THEN** verification exits with a non-zero status and reports the exact missing or malformed asset ID

### Requirement: Asset Scale, Pivot, and Manifest Contract
The asset pipeline MUST enforce consistent real-world metric scale (1 unit = 1 meter), ground-level bottom-center pivots for ground entities, handle-origin pivots for handheld tools, and emit an `assets-manifest.json` index.

#### Scenario: Manifest lists all required asset metadata
- **GIVEN** all `.glb` files are exported to `public/models/`
- **WHEN** `assets-manifest.json` is generated and validated
- **THEN** every entry specifies `id`, `category`, `glbPath`, `blendPath`, `triangleCount`, and `pivotConvention`, and total scene triangle budget remains within 50,000 triangles

#### Scenario: Triangle budget overflow is rejected
- **GIVEN** a generated asset causes the manifest total triangle count to exceed 50,000
- **WHEN** the manifest validator checks the build
- **THEN** validation fails with a budget-exceeded error identifying the offending asset
