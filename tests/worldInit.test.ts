import { describe, expect, it } from 'vitest';
import { createInitialWorldState, COURTYARD_BOUNDS } from '../src/simulation/worldInit';

describe('World Initialization', () => {
  it('creates Day 1 06:00 sunny courtyard with full stamina and empty handheld tools', () => {
    const state = createInitialWorldState();
    expect(state.day).toBe(1);
    expect(state.timeMinutes).toBe(360);
    expect(state.weather).toBe('sunny');
    expect(state.player.stamina).toBe(100);
    expect(state.tool.activeTool).toBe('hand');
    expect(state.tool.feedCharges).toBe(0);
    expect(state.tool.shovelLoaded).toBe(false);
    expect(state.tool.waterCharges).toBe(0);
  });

  it('spawns pigs, ducks, cat, dog, initial pigpen manure, and soil plots within courtyard bounds', () => {
    const state = createInitialWorldState();
    const speciesCounts = state.animals.reduce<Record<string, number>>((acc, a) => {
      acc[a.species] = (acc[a.species] ?? 0) + 1;
      return acc;
    }, {});

    expect(speciesCounts.pig).toBeGreaterThanOrEqual(2);
    expect(speciesCounts.duck).toBeGreaterThanOrEqual(3);
    expect(speciesCounts.cat).toBeGreaterThanOrEqual(1);
    expect(speciesCounts.dog).toBeGreaterThanOrEqual(1);
    expect(state.manurePiles.length).toBeGreaterThanOrEqual(1);
    expect(state.soilPlots.length).toBeGreaterThanOrEqual(4);

    for (const animal of state.animals) {
      expect(animal.position.x).toBeGreaterThanOrEqual(COURTYARD_BOUNDS.minX);
      expect(animal.position.x).toBeLessThanOrEqual(COURTYARD_BOUNDS.maxX);
      expect(animal.position.z).toBeGreaterThanOrEqual(COURTYARD_BOUNDS.minZ);
      expect(animal.position.z).toBeLessThanOrEqual(COURTYARD_BOUNDS.maxZ);
    }
  });
});
