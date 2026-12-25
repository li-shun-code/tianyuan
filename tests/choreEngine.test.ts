import { describe, expect, it } from 'vitest';
import { createInitialWorldState } from '../src/simulation/worldInit';
import { executeChore, selectTool } from '../src/simulation/choreEngine';

describe('First-Person Tool & Chore Engine', () => {
  it('completes multi-step pig feeding: scoop feed from bin then pour into trough', () => {
    let state = selectTool(createInitialWorldState(), 'feed_scoop');

    // Trying to pour before scooping fails cleanly without stamina loss
    const emptyPour = executeChore(state, { targetType: 'pig_trough', targetId: 'pig_trough' });
    expect(emptyPour.result.ok).toBe(false);
    expect(emptyPour.result.code).toBe('EMPTY_TOOL');
    expect(emptyPour.nextState.player.stamina).toBe(100);

    // Scoop feed at feed_bin
    const scooped = executeChore(state, { targetType: 'feed_bin', targetId: 'feed_bin' });
    expect(scooped.result.ok).toBe(true);
    expect(scooped.nextState.tool.feedCharges).toBe(3);

    // Pour feed into pig trough
    state = scooped.nextState;
    const poured = executeChore(state, { targetType: 'pig_trough', targetId: 'pig_trough' });
    expect(poured.result.ok).toBe(true);
    expect(poured.result.particleEffect).toBe('grain');
    expect(poured.nextState.tool.feedCharges).toBe(2);
    expect(poured.nextState.troughFeed).toBeGreaterThan(0);
    expect(poured.nextState.player.stamina).toBeLessThan(100);
  });

  it('scatters grain for ducks and refills pet bowl using loaded feed scoop', () => {
    let state = selectTool(createInitialWorldState(), 'feed_scoop');
    state = executeChore(state, { targetType: 'feed_bin', targetId: 'feed_bin' }).nextState;

    const scattered = executeChore(state, { targetType: 'duck_bank', targetId: 'duck_bank' });
    expect(scattered.result.ok).toBe(true);
    expect(scattered.nextState.scatteredGrain).toBeGreaterThan(0);

    const bowl = executeChore(scattered.nextState, { targetType: 'pet_bowl', targetId: 'pet_bowl' });
    expect(bowl.result.ok).toBe(true);
    expect(bowl.nextState.petBowlFeed).toBeGreaterThan(0);
  });

  it('shovels manure from pigpen into compost pit and improves hygiene', () => {
    let state = selectTool(createInitialWorldState(), 'shovel');
    const manureId = state.manurePiles[0].id;
    const initialHygiene = state.pigpenHygiene;

    const scooped = executeChore(state, { targetType: 'manure', targetId: manureId });
    expect(scooped.result.ok).toBe(true);
    expect(scooped.nextState.tool.shovelLoaded).toBe(true);
    expect(scooped.nextState.manurePiles.find((m) => m.id === manureId)).toBeUndefined();

    const dumped = executeChore(scooped.nextState, { targetType: 'compost_pit', targetId: 'compost_pit' });
    expect(dumped.result.ok).toBe(true);
    expect(dumped.nextState.tool.shovelLoaded).toBe(false);
    expect(dumped.nextState.inventory.compost).toBe(1);
    expect(dumped.nextState.pigpenHygiene).toBeGreaterThan(initialHygiene);
  });

  it('enforces hoe tilling then filled-bucket watering on vegetable soil plots', () => {
    let state = createInitialWorldState();
    const plotId = state.soilPlots[0].id;

    // Empty bucket rejected with actionable message
    state = selectTool(state, 'water_bucket');
    const emptyWater = executeChore(state, { targetType: 'soil_plot', targetId: plotId });
    expect(emptyWater.result.ok).toBe(false);
    expect(emptyWater.result.code).toBe('EMPTY_TOOL');

    // Hoe tills the plot
    state = selectTool(state, 'hoe');
    const tilled = executeChore(state, { targetType: 'soil_plot', targetId: plotId });
    expect(tilled.result.ok).toBe(true);
    expect(tilled.nextState.soilPlots[0].state).toBe('tilled');

    // Draw water at well, then water the tilled plot
    state = selectTool(tilled.nextState, 'water_bucket');
    const drawn = executeChore(state, { targetType: 'well', targetId: 'well' });
    expect(drawn.result.ok).toBe(true);
    expect(drawn.nextState.tool.waterCharges).toBe(3);

    const watered = executeChore(drawn.nextState, { targetType: 'soil_plot', targetId: plotId });
    expect(watered.result.ok).toBe(true);
    expect(watered.result.particleEffect).toBe('water');
    expect(watered.nextState.soilPlots[0].state).toBe('watered');
    expect(watered.nextState.tool.waterCharges).toBe(2);
  });

  it('blocks heavy tool chores when stamina is too low', () => {
    let state = selectTool(createInitialWorldState(), 'hoe');
    state = { ...state, player: { ...state.player, stamina: 2 } };
    const res = executeChore(state, { targetType: 'soil_plot', targetId: state.soilPlots[0].id });
    expect(res.result.ok).toBe(false);
    expect(res.result.code).toBe('LOW_STAMINA');
  });

  it('pets cat/dog with empty hand, rejects petting with shovel, and collects duck eggs', () => {
    let state = createInitialWorldState();
    const cat = state.animals.find((a) => a.species === 'cat')!;

    // Wrong tool on cat
    const wrongTool = executeChore(selectTool(state, 'shovel'), { targetType: 'animal', targetId: cat.id });
    expect(wrongTool.result.ok).toBe(false);
    expect(wrongTool.result.code).toBe('WRONG_TOOL');

    // Pet with empty hand
    const petted = executeChore(state, { targetType: 'animal', targetId: cat.id });
    expect(petted.result.ok).toBe(true);
    expect(petted.result.particleEffect).toBe('heart');
    const updatedCat = petted.nextState.animals.find((a) => a.id === cat.id)!;
    expect(updatedCat.affection).toBeGreaterThan(cat.affection);

    // Immediate second pet hits cooldown
    const spamPet = executeChore(petted.nextState, { targetType: 'animal', targetId: cat.id });
    expect(spamPet.result.ok).toBe(false);
    expect(spamPet.result.code).toBe('COOLDOWN');

    // Collect spawned duck egg
    state = {
      ...petted.nextState,
      duckEggs: [{ id: 'egg_1', position: { x: 6, z: 4 } }],
    };
    const collected = executeChore(state, { targetType: 'duck_egg', targetId: 'egg_1' });
    expect(collected.result.ok).toBe(true);
    expect(collected.nextState.inventory.duckEggs).toBe(1);
    expect(collected.nextState.duckEggs).toHaveLength(0);
  });

  it('sleeps at farmhouse door to advance day, restore stamina, and dry watered soil', () => {
    let state = createInitialWorldState();
    state = {
      ...state,
      timeMinutes: 1120,
      player: { ...state.player, stamina: 15 },
      soilPlots: state.soilPlots.map((p, idx) => (idx === 0 ? { ...p, state: 'watered' } : p)),
    };

    const slept = executeChore(state, { targetType: 'farmhouse_door', targetId: 'farmhouse_door' });
    expect(slept.result.ok).toBe(true);
    expect(slept.nextState.day).toBe(2);
    expect(slept.nextState.timeMinutes).toBe(360);
    expect(slept.nextState.player.stamina).toBe(100);
    expect(slept.nextState.soilPlots[0].state).toBe('tilled');
  });
});
