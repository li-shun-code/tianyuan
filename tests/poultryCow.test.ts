import { describe, expect, it } from 'vitest';
import { createInitialWorldState } from '../src/simulation/worldInit';
import { executeChore, selectTool } from '../src/simulation/choreEngine';
import { tickAnimals } from '../src/simulation/animalAI';

describe('Chicken, Goose & Cow Husbandry', () => {
  it('spawns chickens, geese, and a cow in the initial courtyard', () => {
    const state = createInitialWorldState();
    expect(state.animals.some((a) => a.species === 'chicken')).toBe(true);
    expect(state.animals.some((a) => a.species === 'goose')).toBe(true);
    expect(state.animals.some((a) => a.species === 'cow')).toBe(true);
  });

  it('milks a satiated cow with an empty water bucket and rejects a water-filled bucket', () => {
    let state = selectTool(createInitialWorldState(), 'water_bucket');
    const cow = state.animals.find((a) => a.species === 'cow')!;

    // Filled bucket rejected
    const filled = executeChore({ ...state, tool: { ...state.tool, waterCharges: 2 } }, {
      targetType: 'animal',
      targetId: cow.id,
    });
    expect(filled.result.ok).toBe(false);
    expect(filled.result.code).toBe('TOOL_FULL');

    // Empty bucket milks cow
    const milked = executeChore(state, { targetType: 'animal', targetId: cow.id });
    expect(milked.result.ok).toBe(true);
    expect(milked.nextState.inventory.freshMilk).toBe(1);

    // Immediate second milking hits cooldown
    const second = executeChore(milked.nextState, { targetType: 'animal', targetId: cow.id });
    expect(second.result.ok).toBe(false);
    expect(second.result.code).toBe('COOLDOWN');
  });

  it('feeds cow trough and collects chicken/goose eggs into distinct inventory slots', () => {
    let state = selectTool(createInitialWorldState(), 'feed_scoop');
    state = executeChore(state, { targetType: 'feed_bin', targetId: 'feed_bin' }).nextState;
    const fedCow = executeChore(state, { targetType: 'cow_trough', targetId: 'cow_trough' });
    expect(fedCow.result.ok).toBe(true);
    expect(fedCow.nextState.cowTroughFeed).toBeGreaterThan(30);

    // Trigger chicken & goose egg lay
    state = {
      ...fedCow.nextState,
      animals: fedCow.nextState.animals.map((a) =>
        a.species === 'chicken' || a.species === 'goose' ? { ...a, hunger: 15, eggTimer: 0.5 } : a,
      ),
    };
    state = tickAnimals(state, 1.0, () => 0.4);
    const chickenEgg = state.duckEggs.find((e) => e.kind === 'chicken');
    const gooseEgg = state.duckEggs.find((e) => e.kind === 'goose');
    expect(chickenEgg).toBeDefined();
    expect(gooseEgg).toBeDefined();

    state = selectTool(state, 'hand');
    state = executeChore(state, { targetType: 'duck_egg', targetId: chickenEgg!.id }).nextState;
    state = executeChore(state, { targetType: 'duck_egg', targetId: gooseEgg!.id }).nextState;
    expect(state.inventory.chickenEggs).toBe(1);
    expect(state.inventory.gooseEggs).toBe(1);
  });
});
