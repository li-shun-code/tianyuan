import type { ChoreResult, SoilPlot, WeatherType, WorldState } from './types';

export const GROWTH_DAYS = 2;
export const STARTING_SUPPLIES = { coins: 36, seedPackets: 8, feedStock: 30, vegetables: 0 };
const PRICES = { chickenEggs: 2, duckEggs: 3, gooseEggs: 4, freshMilk: 6, vegetables: 4 } as const;
export type SupplyPack = 'seeds' | 'feed';
export const SUPPLY_PACKS = { seeds: { count: 6, cost: 12 }, feed: { count: 12, cost: 18 } } as const;

export function weatherForDay(day: number): WeatherType {
  return (['sunny', 'sunny', 'light_rain', 'dusk_clear'] as const)[day % 4];
}

export function advanceGrowingDay(plots: SoilPlot[]): SoilPlot[] {
  return plots.map(plot => ({
    ...plot,
    state: plot.state === 'watered' ? 'tilled' : plot.state,
    crop: plot.crop ? {
      ...plot.crop,
      growthDays: Math.min(GROWTH_DAYS, plot.crop.growthDays + (plot.state === 'watered' ? 1 : 0)),
    } : undefined,
  }));
}

type Outcome = { nextState: WorldState; result: ChoreResult };
function fail(state: WorldState, code: ChoreResult['code'], message: string): Outcome {
  return { nextState: state, result: { ok: false, code, message, staminaDelta: 0 } };
}
export function handFarmPlot(state: WorldState, plot: SoilPlot): Outcome {
  if (plot.state === 'untilled') return fail(state, 'INVALID_TARGET', '先用 [5] 锄头翻土。');
  if (state.player.stamina < 2) return fail(state, 'LOW_STAMINA', '体力不足，回家休息吧。');
  const inventory = { ...state.inventory };
  let next: SoilPlot;
  let message: string;
  if (!plot.crop) {
    if (inventory.seedPackets <= 0) return fail(state, 'EMPTY_TOOL', '没有菜种，在背包补给处购买。');
    inventory.seedPackets--;
    next = { ...plot, crop: { growthDays: 0, fertilized: false } };
    message = '播下白菜种子。每天浇透水，过两个生长日即可收获。';
  } else if (plot.crop.growthDays >= GROWTH_DAYS) {
    const yieldCount = plot.crop.fertilized ? 5 : 3;
    inventory.vegetables += yieldCount;
    inventory.seedPackets++;
    next = { ...plot, state: 'tilled', crop: undefined };
    message = `收获白菜 +${yieldCount}、留种 +1，可在院门的收货箱出售。`;
  } else if (!plot.crop.fertilized && inventory.compost > 0) {
    inventory.compost--;
    next = { ...plot, crop: { ...plot.crop, fertilized: true } };
    message = '施入农家肥，本次成熟产量增加。';
  } else {
    return fail(state, 'COOLDOWN', plot.state === 'watered' ? '今天已经浇过水，明天再看长势。' : '缺水了，装水后用 [4] 浇水。');
  }
  inventory.totalChoresDone++;
  return {
    nextState: { ...state, inventory, player: { ...state.player, stamina: state.player.stamina - 2 },
      soilPlots: state.soilPlots.map(p => p.id === plot.id ? next : p) },
    result: { ok: true, code: 'OK', message, particleEffect: 'sparkle', staminaDelta: -2 },
  };
}

export function saleValue(inventory: WorldState['inventory']): number {
  return (Object.keys(PRICES) as (keyof typeof PRICES)[]).reduce((sum, key) => sum + PRICES[key] * inventory[key], 0);
}
export function sellProduce(state: WorldState): Outcome {
  if (state.tool.activeTool !== 'hand') return fail(state,'WRONG_TOOL','切换 [1] 空手出售农产品。');
  const value = saleValue(state.inventory);
  if (value <= 0) return fail(state, 'INVALID_TARGET', '收货箱里还没有可出售的鸡蛋、鸭蛋、鹅蛋、牛奶或白菜。');
  const inventory = { ...state.inventory, coins: state.inventory.coins + value, totalChoresDone: state.inventory.totalChoresDone + 1 };
  for (const key of Object.keys(PRICES) as (keyof typeof PRICES)[]) inventory[key] = 0;
  return { nextState: { ...state, inventory }, result: {
    ok: true, code: 'OK', message: `农产品已出售，收入 ${value} 文钱。`, staminaDelta: 0, particleEffect: 'sparkle'
  }};
}
export function buySupply(state: WorldState, pack: SupplyPack): Outcome {
  const { cost, count } = SUPPLY_PACKS[pack];
  if (state.inventory.coins < cost) return fail(state,'INVALID_TARGET','文钱不足，先出售收获的农产品。');
  const key = pack === 'seeds' ? 'seedPackets' : 'feedStock';
  return { nextState: { ...state, inventory: { ...state.inventory, coins: state.inventory.coins-cost,
    [key]: state.inventory[key] + count } },
    result: { ok: true, code:'OK', message: `购买${pack === 'seeds' ? '菜种' : '饲料'} +${count}`, staminaDelta: 0 } };
}


/** A deliberately discarded bucket must not leave the player unable to milk a cow. */
export function emptyWaterBucket(state: WorldState): Outcome {
  if(state.tool.waterCharges===0)return fail(state,'EMPTY_TOOL','水桶已经是空的。');
  return {nextState:{...state,tool:{...state.tool,waterCharges:0}},
    result:{ok:true,code:'OK',message:'已倒空水桶。',staminaDelta:0}};
}
