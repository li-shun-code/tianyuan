import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { createInitialWorldState, LANDMARKS } from '../src/simulation/worldInit';
import { tickAnimals } from '../src/simulation/animalAI';
import { choosePastoralClip, gaitRate } from '../src/engine/pastoralMotion';
import { moveAroundSampleSolids } from '../src/simulation/sampleCollision';
import { serializeWorld, deserializeWorld } from '../src/simulation/persistence';

describe('Pastoral vertical slice', () => {
  it.each(['pig', 'dog', 'cow', 'chicken', 'duck', 'goose', 'cat'])('exports real skin, UV/PBR textures and all five clips for %s', (species) => {
    const blob = readFileSync('public/models/animal_' + species + '.glb');
    const json = JSON.parse(blob.subarray(20, 20 + blob.readUInt32LE(12)).toString('utf8')) as {
      skins: { joints: number[] }[];
      animations: { name: string }[];
      meshes: { primitives: { attributes: Record<string, number> }[] }[];
      materials: { pbrMetallicRoughness?: { baseColorTexture?: unknown }; normalTexture?: unknown }[];
    };
    expect(json.skins[0].joints.length).toBeGreaterThanOrEqual(12);
    expect(json.animations.map((a) => a.name).sort()).toEqual(['Eat', 'Idle', 'Pet', 'Rest', ...(species==='duck'||species==='goose'?['Swim']:[]), 'Walk']);
    expect(json.meshes.some((m) => m.primitives.some((p) => 'TEXCOORD_0' in p.attributes && 'WEIGHTS_0' in p.attributes))).toBe(true);
    expect(json.materials.some(m => m.pbrMetallicRoughness?.baseColorTexture && m.normalTexture)).toBe(true);
  });
  it('keeps stride distance consistent rather than bobbing a stationary animal', () => {
    expect(choosePastoralClip('wander', 0)).toBe('Idle');
    expect(choosePastoralClip('wander', .052)).toBe('Walk');
    expect(gaitRate('pig', .0922, .1)).toBeCloseTo(1);
    expect(gaitRate('dog', .09, .1)).toBeCloseTo(1);
    expect(choosePastoralClip('eating', 0)).toBe('Eat');
  });
  it('allows the actual west exit but not through the solid wall, trough or fence', () => {
    expect(moveAroundSampleSolids({ x: 2, z: -7 }, { x: 2, z: -9 }).z).toBeGreaterThan(-8.4);
    expect(moveAroundSampleSolids({ x: 0, z: -7 }, { x: 0, z: -9 }).z).toBeCloseTo(-9);
    expect(moveAroundSampleSolids({ x: -7.5, z: 0 }, { x: -10, z: 0 }).x).toBeCloseTo(-10);
    expect(moveAroundSampleSolids({ x: -7, z: -3 }, { x: -10, z: -3 }).x).toBeGreaterThan(-8.5);
    expect(moveAroundSampleSolids({ x: -9, z: -5 }, { x: -12, z: -5 }).x).toBeGreaterThan(-10.5);
    expect(moveAroundSampleSolids({ x: -9, z: -3.2 }, { x: -13, z: -3.2 }).x).toBeGreaterThan(-11.6);
  });
  it('assigns the two hungry pigs separate feeding lanes and conserves persisted state', () => {
    let state = createInitialWorldState();
    state.troughFeed = 100;
    state.animals = state.animals.map(a => a.species === 'pig' ? { ...a, hunger: 90 } : a);
    let bothEating = false;
    for (let i = 0; i < 85; i++) {
      state = tickAnimals(state, .1, () => .5);
      const pigs = state.animals.filter(a => a.species === 'pig');
      if (pigs.every(a => a.behavior === 'eating')) {
        bothEating = true;
        expect(pigs[0].position.x).toBeCloseTo(LANDMARKS.pigTrough.x - .92);
        expect(Math.abs(pigs[0].position.z - pigs[1].position.z)).toBeCloseTo(.96);
        expect(pigs.every(a => a.heading === Math.PI / 2)).toBe(true);
      }
    }
    expect(bothEating).toBe(true);
    const restored = deserializeWorld(serializeWorld(state));
    expect(restored.recovered).toBe(false);
    expect(restored.state.troughFeed).toBe(state.troughFeed);
  });

  it('keeps wandering pig roots clear of the authored shed support posts across multiple random runs', () => {
    const posts = [[-18.28,-4.5],[-14.12,-4.5],[-18.28,-7.1],[-14.12,-7.1]];
    for (let seed = 1; seed < 5; seed++) {
      let state = createInitialWorldState();
      let r=seed;
      const rng=() => ((r=(Math.imul(r,1664525)+1013904223)>>>0)/4294967296);
      for (let i=0;i<600;i++) {
        state=tickAnimals(state,.1,rng);
        for (const pig of state.animals.filter(a=>a.species==='pig')) {
          for (const [x,z] of posts) {
            expect(Math.hypot(pig.position.x-x,pig.position.z-z)).toBeGreaterThanOrEqual(.64);
          }
        }
      }
    }
  });
});


