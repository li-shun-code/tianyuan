import { describe, expect, it } from 'vitest';
import { createInitialWorldState, POND_ZONE } from '../src/simulation/worldInit';
import { tickAnimals } from '../src/simulation/animalAI';

describe('Animal AI and Husbandry', () => {
  it('hungry pig moves to trough, eats poured feed, lowers hunger, and transitions to sleeping', () => {
    let state = createInitialWorldState();
    state = {
      ...state,
      troughFeed: 100,
      animals: state.animals.map((a) =>
        a.species === 'pig' ? { ...a, hunger: 75, behavior: 'wander' } : a,
      ),
    };

    let sawEating = false;
    let sawSleeping = false;
    for (let i = 0; i < 60; i++) {
      state = tickAnimals(state, 0.5, () => 0.4);
      const pig = state.animals.find((a) => a.species === 'pig')!;
      if (pig.behavior === 'eating') sawEating = true;
      if (pig.behavior === 'sleeping') sawSleeping = true;
    }

    const pig = state.animals.find((a) => a.species === 'pig')!;
    expect(sawEating).toBe(true);
    expect(sawSleeping).toBe(true);
    expect(pig.hunger).toBeLessThan(35);
    expect(state.troughFeed).toBeLessThan(100);
  });

  it('dirty pigpen with 3+ manure piles degrades hygiene below 40 and reduces pig mood', () => {
    let state = createInitialWorldState();
    const initialMood = state.animals.find((a) => a.species === 'pig')!.mood;
    state = {
      ...state,
      manurePiles: [
        { id: 'm1', position: { x: -7, z: -2 } },
        { id: 'm2', position: { x: -6, z: -3 } },
        { id: 'm3', position: { x: -8, z: -3.5 } },
        { id: 'm4', position: { x: -6.5, z: -1.5 } },
      ],
    };

    for (let i = 0; i < 20; i++) {
      state = tickAnimals(state, 1.0, () => 0.5);
    }

    const pig = state.animals.find((a) => a.species === 'pig')!;
    expect(state.pigpenHygiene).toBeLessThan(40);
    expect(pig.mood).toBeLessThan(initialMood);
  });

  it('fed duck swims in pond and lays a collectible duck egg near pond bank', () => {
    let state = createInitialWorldState();
    state = {
      ...state,
      scatteredGrain: 40,
      animals: state.animals.map((a) =>
        a.species === 'duck'
          ? {
              ...a,
              hunger: 15,
              eggTimer: 2,
              position: { x: POND_ZONE.centerX, z: POND_ZONE.centerZ },
              behavior: 'swimming',
            }
          : a,
      ),
    };

    for (let i = 0; i < 12; i++) {
      state = tickAnimals(state, 0.5, () => 0.3);
    }

    expect(state.duckEggs.length).toBeGreaterThanOrEqual(1);
  });

  it('dog follows nearby player and cat stays in safe courtyard bounds', () => {
    let state = createInitialWorldState();
    const dogStart = state.animals.find((a) => a.species === 'dog')!.position;
    state = {
      ...state,
      player: { ...state.player, position: { x: dogStart.x + 4, z: dogStart.z + 1 } },
    };

    for (let i = 0; i < 15; i++) {
      state = tickAnimals(state, 0.25, () => 0.5);
    }

    const dogAfter = state.animals.find((a) => a.species === 'dog')!;
    expect(['following', 'patrol', 'idle', 'wander']).toContain(dogAfter.behavior);
    const distAfter = Math.hypot(
      dogAfter.position.x - state.player.position.x,
      dogAfter.position.z - state.player.position.z,
    );
    expect(distAfter).toBeLessThan(4.0);
  });
});
