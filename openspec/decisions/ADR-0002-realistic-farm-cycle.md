# ADR 0002: Realistic rural visual assets and repeatable farm economy
 
Accepted after the user chose a realistic Blender direction and approved the initial pig/dog visual sample.

- Preserve the existing TypeScript/Three.js runtime and simulation rather than replace the whole app.
- Local Blender source and exported GLB/PBR assets are the source of truth for the main terrain, animal, plant, architecture and prop meshes. Use public CC0 realistic bases as documented, with species-specific animation and explicit real-world scales.
- Use geometry instancing for repeating assets, packed asset local loading with progress, and short-distance collision footprints. Asset triangle budget covers unique exported meshes, 340,000, not the number drawn per frame.
- Keep the saved V1 world key and migrate additively: inventory fields, chicken feed, crop growth and six relocated soil coordinates. Never wipe compatible older progress just to add a feature.
- Plant-water-grow-harvest-compost-market is tested through public simulation functions and actual UI operation. Day rollover and sleep share the same growth rule.
- Use desktop mouse/keyboard and touch controls; no real-device FPS claims. Source model proportions are not scans of a specific village; standing rest and whole-world photorealism are not claimed.

