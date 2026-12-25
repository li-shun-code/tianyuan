import type { SaveEnvelopeV1, WorldState } from './types';
import { createInitialWorldState } from './worldInit';
import { STARTING_SUPPLIES, GROWTH_DAYS } from './farmCycle';

export const SAVE_STORAGE_KEY = 'nongcun_rural_sim_save_v1';

export function serializeWorld(state: WorldState): string {
  const envelope: SaveEnvelopeV1 = {
    schemaVersion: 1,
    savedAtIso: new Date().toISOString(),
    state,
  };
  return JSON.stringify(envelope);
}

function isValidWorldState(candidate: unknown): candidate is WorldState {
  if (!candidate || typeof candidate !== 'object') return false;
  const s = candidate as Partial<WorldState>;
  return (
    typeof s.day === 'number' &&
    Number.isFinite(s.day) &&
    s.day >= 1 &&
    typeof s.timeMinutes === 'number' &&
    Number.isFinite(s.timeMinutes) &&
    typeof s.weather === 'string' &&
    !!s.player &&
    typeof s.player.stamina === 'number' &&
    !!s.tool &&
    Array.isArray(s.animals) &&
    Array.isArray(s.soilPlots) &&
    Array.isArray(s.manurePiles) &&
    Array.isArray(s.duckEggs) &&
    !!s.inventory
  );
}

export function deserializeWorld(raw: string | null): {
  state: WorldState;
  recovered: boolean;
  reason?: string;
} {
  if (!raw) {
    return { state: createInitialWorldState(), recovered: false };
  }
  try {
    const parsed = JSON.parse(raw) as Partial<SaveEnvelopeV1>;
    if (parsed.schemaVersion !== 1 || !isValidWorldState(parsed.state)) {
      return {
        state: createInitialWorldState(),
        recovered: true,
        reason: '存档版本不兼容或字段缺失，已重置为第 1 天初始农院',
      };
    }
    // Additive V1 migration: old farm saves retain every existing product and animal.
    const state = parsed.state;
    if (!Number.isFinite(state.chickenGrain)) state.chickenGrain=30;
    for (const [key, fallback] of Object.entries(STARTING_SUPPLIES)) {
      const field = key as keyof typeof STARTING_SUPPLIES;
      if (!Number.isFinite(state.inventory[field]) || state.inventory[field] < 0) state.inventory[field] = fallback;
    }
    state.soilPlots = state.soilPlots.map(plot => {
      // Relocate only the six old farm beds that overlapped the concrete village road.
      if (/^soil_[1-6]$/.test(plot.id)) {
        if (Math.abs(plot.position.z-11.8)<.01) plot={...plot,position:{...plot.position,z:13}};
        else if(Math.abs(plot.position.z-14.2)<.01) plot={...plot,position:{...plot.position,z:15.3}};
      }
      if (!plot.crop || !Number.isFinite(plot.crop.growthDays)) return { ...plot, crop: undefined };
      return { ...plot, crop: { growthDays: Math.max(0, Math.min(GROWTH_DAYS, Math.floor(plot.crop.growthDays))),
        fertilized: plot.crop.fertilized === true } };
    });
    return { state, recovered: false };
  } catch {
    return {
      state: createInitialWorldState(),
      recovered: true,
      reason: '存档 JSON 已损坏，已自动恢复为第 1 天初始农院',
    };
  }
}
