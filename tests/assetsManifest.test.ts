import { describe, expect, it } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

interface ManifestEntry {
  id: string;
  category: 'architecture' | 'prop' | 'tool' | 'animal';
  glbPath: string;
  blendPath: string;
  triangleCount: number;
  pivotConvention: 'bottom_center' | 'handle_origin';
}

interface AssetsManifest {
  generator: string;
  totalTriangles: number;
  maxTriangleBudget: number;
  assets: ManifestEntry[];
}

const ROOT = resolve(__dirname, '..');
const MANIFEST_PATH = resolve(ROOT, 'public/models/assets-manifest.json');

const REQUIRED_IDS = [
  'farmhouse',
  'pigpen_fence',
  'feed_bin',
  'pig_trough',
  'well',
  'compost_pit',
  'pet_bowl',
  'tree_pastoral',
  'manure_pile',
  'duck_egg',
  'tool_hand',
  'tool_feed_scoop',
  'tool_shovel',
  'tool_water_bucket',
  'tool_hoe',
  'animal_pig',
  'animal_chicken',
  'animal_duck',
  'animal_goose',
  'animal_cow',
  'animal_cat',
  'animal_dog', 'firewood_stack','sign_pig','sign_cow','sign_chicken','sign_pond','sign_garden','sign_market',
  'farm_paving','courtyard_shell','garden_trellis','grass_tuft',
];

describe('Blender Asset Pipeline & Manifest Contract', () => {
  it('generates a valid assets-manifest.json with all required Blender assets', () => {
    expect(existsSync(MANIFEST_PATH)).toBe(true);
    const manifest = JSON.parse(readFileSync(MANIFEST_PATH, 'utf-8')) as AssetsManifest;
    const ids = new Set(manifest.assets.map((a) => a.id));
    for (const requiredId of REQUIRED_IDS) {
      expect(ids.has(requiredId), `Missing required asset: ${requiredId}`).toBe(true);
    }
  });

  it('exports valid glTF 2.0 GLB binaries and editable .blend sources within the 370k unique asset budget', () => {
    const manifest = JSON.parse(readFileSync(MANIFEST_PATH, 'utf-8')) as AssetsManifest;
    let computedTotal = 0;

    for (const entry of manifest.assets) {
      expect(entry.triangleCount).toBeGreaterThan(0);
      computedTotal += entry.triangleCount;

      const expectedPivot = entry.category === 'tool' ? 'handle_origin' : 'bottom_center';
      expect(entry.pivotConvention).toBe(expectedPivot);

      const glbPath = resolve(ROOT, 'public', entry.glbPath.replace(/^\/+/, ''));
      expect(existsSync(glbPath), `Missing GLB: ${glbPath}`).toBe(true);
      const glbMagic = readFileSync(glbPath).subarray(0, 4).toString('ascii');
      expect(glbMagic).toBe('glTF');

      const blendPath = resolve(ROOT, entry.blendPath);
      expect(existsSync(blendPath), `Missing .blend: ${blendPath}`).toBe(true);
      const blendHead = readFileSync(blendPath).subarray(0, 7);
      const isBlender =
        blendHead.toString('ascii') === 'BLENDER' ||
        (blendHead[0] === 0x1f && blendHead[1] === 0x8b);
      expect(isBlender, `Invalid .blend header for ${entry.id}`).toBe(true);
    }

    expect(manifest.totalTriangles).toBe(computedTotal);
    expect(computedTotal).toBeLessThanOrEqual(370_000);
  });
});
