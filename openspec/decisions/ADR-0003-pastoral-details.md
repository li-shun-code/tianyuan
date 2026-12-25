# ADR-0003 — polish the existing farm instead of enlarging the map

## Context
The player accepted the realistic Blender direction. Runtime evaluation found invisible tool heads, fence/viewmodel clipping, elongated road UVs, signpost occlusion, submerged well shaft exposed, houses embedded in the slope, and an inventory dialog that did not stop time/input.

## Decision
Keep the existing three-bay homestead, farm economy and v1 save schema. Give the tools a dedicated renderer layer and authored meshes; use shared real props and sculpted terrain pads. Bind low-impact visual and audio changes to actual world state, pause simulation while inventory is open, and display only contextual animal and farm information. All five tools retain the original actions and keyboard bindings. Existing offline local save loading remains compatible; no new API or paid model.

## Acceptance
Build, lint, Vitest, editable BLEND and GLB manifest verification, then actual production browser interaction for the real farming routes and touch input. Do not infer sustained FPS or native mobile validation from short desktop samples. Local Web Audio foley is synthesized and is not human/animal recording. Distant houses are scenery; animal rest remains a relaxed standing pose. No published deployment for this phase.

