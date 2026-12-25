# Realistic sample assets

Editable Blender source and GLB are produced locally by realistic_assets.py. The animal and vegetation base meshes are CC0, not scans made by us.

- Pig: https://tevy.dev/models/pig (v1 LOD0, CC0 1.0; rig and idle/walk retained, rooting motion retargeted to the raised trough).
- Dog: https://mint.gg/free-3d-models/shiba-inu-dog (free animated GLB, CC0 1.0; golden spitz-type model adapted to Dahhuang, not an exact Chinese village dog scan).
- Apple tree: https://tevy.dev/models/apple-tree (v1 LOD1, CC0).
- Bamboo: https://tevy.dev/models/bamboo-clump (v1 LOD1, CC0).
- Meadow grass: https://tevy.dev/models/meadow-grass-patch (v1 LOD1, CC0).
- Sky: https://polyhaven.com/a/farm_field_puresky (Poly Haven, CC0).
- Existing props were edited in Blender. All early bitmap inputs with unspecified provenance have since been replaced for the public release; see Public release audit below.

Meshes, images and rigs are separately editable in .blend. Source files are in blender/reference; no paid inference or external runtime requests. Standing rest is a relaxed pose rather than a fully authored lying-down animation; this stage prioritizes tested walk, eat and pet states.

## Phase 2: additional CC0 base meshes and local Blender work
- Dairy cow: https://tevy.dev/models/dairy-cow (v2 LOD0; original rig/idle/walk, grazing retarget and relaxed rest).
- Brown farm hen: https://mint.gg/free-3d-models/farm-hen
- White Pekin duck: https://mint.gg/free-3d-models/white-pekin-duck
- White goose: https://mint.gg/free-3d-models/white-goose
- Calico cat: https://mint.gg/free-3d-models/calico-cat
  These four Mint base meshes are static CC0. Their skin weights, anatomical bones and clips were authored locally in Blender; no paid rigging pack or external inference was used.
- Electric cargo tricycle: https://mint.gg/free-3d-models/electric-cargo-tricycle (static scenery)
- Napa cabbage: https://mint.gg/free-3d-models/napa-cabbage (outer planted leaves and veins authored locally in Blender)
- Village well: https://tevy.dev/models/village-well (LOD1)
- Chicken coop: https://tevy.dev/models/chicken-coop (v2 LOD1)
- Cattail clump: https://tevy.dev/models/cattail-clump (v1 LOD1)
- Limestone boulder: https://tevy.dev/models/limestone-boulder-medium (v1 LOD1)
- Square straw bale: https://tevy.dev/models/square-straw-bale (LOD1)
- Grey alder and Scots pine: https://tevy.dev/models/grey-alder / https://tevy.dev/models/scots-pine (v1 LOD2), approximate woodland types, not a survey of a real village.
 
Locally authored edits: farmhouse facade, downpipes, window grilles, Chinese couplets; terrain and soil beds, separate rice leaves and panicles, vegetable root leaves, woven drying trays, individual corn kernels and curved peppers, produce crate, weathered tools and compost pieces. Normal textures are derived from existing local materials, plant/crop placement and water reflections use GPU instancing and rendering. Both source meshes and packed editable BLEND files are retained. Rendering exports can combine materials/meshes to minimize draw calls while source files remain editable.


## Phase 3: local authored details
All five first-person props were edited in Blender (continuous anatomical glove and individual bent fingers, fabric normals, weathered wood, concave spade, forged hoe, hollow bucket/water level). Six wood-and-printed-wayfinding boards and a split firewood stack are also local Blender models. Reuse the previous licensed wood and cloth textures; signage and glove variation are generated from those local textures. `phase3_grounding.py` sculpts flat pads into the existing Blender valley terrain and grounds the previously imported well at its real surface rather than its subterranean shaft. No new third-party source or inference service. The entire pipeline (`npm run assets:build`) rebuilds the preceding source stages before the final detail pass. It is not a scan, and the distant village remains scenery. 


### Phase 4: photographic relief and light

The following Poly Haven material and sky datasets are CC0. The byte lengths, SHA-256s and individual original files are listed in `public/textures/photographic/sources.json`. All maps are loaded locally. Colour grading of the leafy grass photograph and combination of the existing cream-stone facade pattern with photographed plaster are reproducible in `phase4_facade_textures.py`. No paid generation service or remote model is required.
- [concrete_floor_02](https://polyhaven.com/a/concrete_floor_02)
- [concrete_floor_01](https://polyhaven.com/a/concrete_floor_01)
- [brown_mud_02](https://polyhaven.com/a/brown_mud_02)
- [leafy_grass](https://polyhaven.com/a/leafy_grass)
- [grass_path_3](https://polyhaven.com/a/grass_path_3)
- [weathered_brown_planks](https://polyhaven.com/a/weathered_brown_planks)
- [white_plaster_rough_01](https://polyhaven.com/a/white_plaster_rough_01)
- [brick_wall_08](https://polyhaven.com/a/brick_wall_08)
- [rustig_koppie_puresky](https://polyhaven.com/a/rustig_koppie_puresky)

## Public release audit

The public build replaces legacy raster materials with recorded public-domain photography or fresh local artwork, preserving model geometry and animations. Former image digests in `legacy-image-hashes.json` contain no old image bytes. `publication_textures.py` creates replacement colors/heightmaps, `publication_glb_textures.py` preserves the other GLB buffers exactly, and `publication_blend_textures.py` repacks editable Blender sources.
Additional Poly Haven photographic inputs (CC0, exact sizes and SHA-256 in `public/textures/photographic/publication-sources.json`):
- https://polyhaven.com/a/stone_wall
- https://polyhaven.com/a/grey_roof_01
- https://polyhaven.com/a/white_marble
- https://polyhaven.com/a/marble_tiles

Original local artwork: branch mask, cloth and fur textures, floral quilt, landscape illustration, signboard/couplet layout and procedural foley. Font files are not included; rendered labels are raster images. Source references and baked/decoded CC0 models retain their original licenses. Runtime MIT notice: `public/THIRD_PARTY_NOTICES.txt`.
