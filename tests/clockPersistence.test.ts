import { describe, expect, it } from 'vitest';
import { createInitialWorldState } from '../src/simulation/worldInit';
import { computeAtmospherePalette, tickClockAndWeather } from '../src/simulation/clockWeather';
import { deserializeWorld, serializeWorld } from '../src/simulation/persistence';

describe('Clock, Weather & Versioned Persistence', () => {
  it('advances time of day and auto-waters tilled plots during light rain', () => {
    let state = createInitialWorldState();
    state = {
      ...state,
      weather: 'light_rain',
      soilPlots: state.soilPlots.map((p, idx) => (idx === 0 ? { ...p, state: 'tilled' } : p)),
    };

    const next = tickClockAndWeather(state, 10);
    expect(next.timeMinutes).toBeGreaterThan(state.timeMinutes);
    expect(next.soilPlots[0].state).toBe('watered');
  });

  it('computes distinct anime atmosphere palettes for morning, golden dusk, and rain', () => {
    const morning = computeAtmospherePalette(480, 'sunny');
    const dusk = computeAtmospherePalette(1050, 'dusk_clear');
    const rain = computeAtmospherePalette(600, 'light_rain');

    expect(morning.skyZenith).not.toBe(dusk.skyZenith);
    expect(dusk.sunIntensity).toBeLessThan(morning.sunIntensity);
    expect(rain.fogDensity).toBeGreaterThan(morning.fogDensity);
  });

  it('serializes and restores complete world state accurately', () => {
    const state = createInitialWorldState();
    state.day = 3;
    state.inventory.duckEggs = 4;
    state.soilPlots[0].state = 'watered';

    const raw = serializeWorld(state);
    const loaded = deserializeWorld(raw);

    expect(loaded.recovered).toBe(false);
    expect(loaded.state.day).toBe(3);
    expect(loaded.state.inventory.duckEggs).toBe(4);
    expect(loaded.state.soilPlots[0].state).toBe('watered');
  });

  it('recovers safely to Day 1 default world on malformed JSON or unsupported schema version', () => {
    const badJson = deserializeWorld('{broken json');
    expect(badJson.recovered).toBe(true);
    expect(badJson.state.day).toBe(1);

    const wrongVersion = deserializeWorld(JSON.stringify({ schemaVersion: 99, state: {} }));
    expect(wrongVersion.recovered).toBe(true);
    expect(wrongVersion.state.day).toBe(1);
  });
});
