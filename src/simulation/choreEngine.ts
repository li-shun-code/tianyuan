import type { ChoreAction, ChoreResult, ToolId, WorldState } from './types';
import { advanceGrowingDay, GROWTH_DAYS, handFarmPlot, saleValue, sellProduce, weatherForDay } from './farmCycle';

const STAMINA_COST = {
  scoopFeed: 2,
  pourFeed: 4,
  shovelManure: 7,
  dumpCompost: 3,
  drawWater: 3,
  pourWater: 4,
  tillSoil: 8,
  milkCow: 5,
  collectEgg: 1,
  pet: 1,
} as const;

export function selectTool(state: WorldState, tool: ToolId): WorldState {
  if (state.tool.activeTool === tool) return state;
  return {
    ...state,
    tool: { ...state.tool, activeTool: tool },
  };
}

function fail(state: WorldState, code: ChoreResult['code'], message: string): { nextState: WorldState; result: ChoreResult } {
  return {
    nextState: state,
    result: { ok: false, code, message, staminaDelta: 0 },
  };
}

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

export function describeTargetHint(state: WorldState, action: ChoreAction): string {
  const { activeTool, feedCharges, shovelLoaded, waterCharges } = state.tool;
  switch (action.targetType) {
    case 'feed_bin':
      return activeTool === 'feed_scoop'
        ? feedCharges >= 3
          ? '食瓢已装满饲料'
          : '点击 / [E] 舀满饲料'
        : '切换 [2] 食瓢 来舀饲料';
    case 'pig_trough':
      if (activeTool === 'feed_scoop') {
        return state.troughFeed >= 95 ? '猪槽还满，稍后再添' : feedCharges > 0 ? '点击 / [E] 往猪槽倒猪食' : '食瓢空了，先去粮仓舀料';
      }
      if (activeTool === 'water_bucket') {
        return state.troughWater >= 95 ? '饮水槽已满' : waterCharges > 0 ? '点击 / [E] 往猪槽添饮水' : '水桶空了，先去水井或塘边打水';
      }
      return '切换 [2] 食瓢喂猪 或 [4] 水桶添水';
    case 'cow_trough':
      return activeTool === 'feed_scoop'
        ? feedCharges > 0
          ? '点击 / [E] 给牛槽添精草料'
          : '食瓢空了，先去粮仓舀料'
        : '切换 [2] 食瓢 给奶牛添料';
    case 'chicken_feeder':
      return activeTool === 'feed_scoop' && feedCharges > 0 ? '[E] 给鸡槽加谷粒' : '用 [2] 装饲料喂鸡';
    case 'duck_bank':
      return activeTool === 'feed_scoop'
        ? feedCharges > 0
          ? '点击 / [E] 撒谷粒喂鸭鹅'
          : '食瓢空了，先去粮仓舀料'
        : '切换 [2] 食瓢 撒谷喂鸭鹅';
    case 'pet_bowl':
      return activeTool === 'feed_scoop'
        ? feedCharges > 0
          ? '点击 / [E] 给猫狗食盆添食'
          : '食瓢空了，先去粮仓舀料'
        : '切换 [2] 食瓢 给猫狗添食';
    case 'manure':
      return activeTool === 'shovel'
        ? shovelLoaded
          ? '铁锹已铲满，请倒进堆肥坑'
          : '点击 / [E] 铲起猪圈污物'
        : '切换 [3] 铁锹 清理猪圈';
    case 'compost_pit':
      return activeTool === 'shovel' && shovelLoaded
        ? '点击 / [E] 倒入堆肥坑'
        : '用 [3] 铁锹 铲起猪圈污物后再来倒';
    case 'well':
    case 'pond':
      return activeTool === 'water_bucket'
        ? waterCharges >= 3
          ? '水桶已经装满清水'
          : '点击 / [E] 打满一桶清水'
        : '切换 [4] 水桶 打水';
    case 'soil_plot': {
      const plot = state.soilPlots.find((p) => p.id === action.targetId);
      if (!plot) return '菜地';
      if (plot.state !== 'untilled' && activeTool === 'hand') {
        if (!plot.crop) return state.inventory.seedPackets ? '点击 / [E] 播种白菜' : '菜种用完了，在背包购买';
        if (plot.crop.growthDays >= GROWTH_DAYS) return '点击 / [E] 收获白菜';
        if (!plot.crop.fertilized && state.inventory.compost > 0) return '点击 / [E] 施农家肥（增加产量）';
        return `白菜生长 ${plot.crop.growthDays}/${GROWTH_DAYS} 日 · ${plot.state === 'watered' ? '今日已浇水' : '用 [4] 浇水'}`;
      }
      if (plot.state === 'untilled') {
        return activeTool === 'hoe' ? '点击 / [E] 用锄头翻土松地' : '切换 [5] 锄头 翻土';
      }
      if (plot.state === 'tilled') {
        return activeTool === 'water_bucket'
          ? waterCharges > 0
            ? '点击 / [E] 给菜地浇水'
            : '水桶空了，先去水井打水'
          : '切换 [4] 水桶 浇水润土';
      }
      return '菜地已浇透水，湿润肥沃';
    }
    case 'duck_egg': {
      const egg = state.duckEggs.find((e) => e.id === action.targetId);
      const label = egg?.kind === 'chicken' ? '鸡蛋' : egg?.kind === 'goose' ? '大鹅蛋' : '鸭蛋';
      return activeTool === 'hand' ? `点击 / [E] 拾取新鲜${label}` : `切换 [1] 空手 拾取${label}`;
    }
    case 'animal': {
      const animal = state.animals.find((a) => a.id === action.targetId);
      const name = animal ? animal.name : '小动物';
      if (animal?.species === 'cow' && activeTool === 'water_bucket') {
        return waterCharges === 0
          ? `点击 / [E] 用空水桶给 ${name} 挤鲜牛奶`
          : '先在背包倒空水桶，再挤牛奶';
      }
      return activeTool === 'hand'
        ? `点击 / [E] 抚摸 ${name}`
        : animal?.species === 'cow'
          ? `切换 [1] 空手抚摸 或 [4] 空水桶挤牛奶`
          : `切换 [1] 空手 抚摸 ${name}`;
    }
    case 'market_box':
      return activeTool === 'hand' ? `[E] 收货箱 · 出售全部农产品（${saleValue(state.inventory)} 文）` : '切换 [1] 空手出售';
    case 'farmhouse_door':
      return activeTool === 'hand' ? '点击 / [E] 进屋休息至次日清晨（恢复体力）' : '切换 [1] 空手 进屋休息';
  }
}

export function describeTargetDetail(state: WorldState, action: ChoreAction): string {
  const pct=(n:number)=>Math.round(n)+'%';
  switch(action.targetType){
    case 'animal': {
      const animal=state.animals.find(a=>a.id===action.targetId);
      if(!animal)return '';
      const hunger=animal.hunger<25?'吃饱了':animal.hunger>65?'饿了':'食欲正常';
      const activity={idle:'休息',wander:'散步',moving_to_target:'赶去进食',eating:'进食',sleeping:'睡觉',swimming:'游水',following:'跟着你',mousing:'探索',patrol:'巡游',affection:'亲近你'}[animal.behavior];
      const milk=animal.species==='cow'&&state.tool.activeTool==='water_bucket' ? (animal.eggTimer>0?' · 稍后可挤奶':animal.hunger>65?' · 先喂饱':' · 可挤奶') : '';
      return hunger+' · '+activity+' · 亲密 '+Math.round(animal.affection)+milk;
    }
    case 'feed_bin':return '粮箱库存 '+state.inventory.feedStock+' 份';
    case 'pig_trough':return '猪食 '+pct(state.troughFeed)+' · 饮水 '+pct(state.troughWater);
    case 'cow_trough':return '草料 '+pct(state.cowTroughFeed);
    case 'chicken_feeder':return '谷粒 '+pct(state.chickenGrain);
    case 'duck_bank':return '谷粒 '+pct(state.scatteredGrain);
    case 'pet_bowl':return '猫狗食盆 '+pct(state.petBowlFeed);
    case 'soil_plot':{
      const plot=state.soilPlots.find(p=>p.id===action.targetId);
      if(!plot)return '';
      if(!plot.crop)return plot.state==='untilled'?'未开垦':'可播种 · 菜种 '+state.inventory.seedPackets;
      return (plot.crop.growthDays>=GROWTH_DAYS?'白菜成熟':'白菜 '+plot.crop.growthDays+'/'+GROWTH_DAYS+' 日')+' · '+(plot.state==='watered'?'已浇水':'待浇水')+(plot.crop.fertilized?' · 已施肥':'');
    }
    case 'market_box':return '可售 '+saleValue(state.inventory)+' 文 · 现有 '+state.inventory.coins+' 文';
    default:return '';
  }
}

export function executeChore(state: WorldState, action: ChoreAction): { nextState: WorldState; result: ChoreResult } {
  const { activeTool, feedCharges, shovelLoaded, waterCharges } = state.tool;
  const stamina = state.player.stamina;

  const checkStamina = (cost: number): boolean => stamina >= cost;

  switch (action.targetType) {
    case 'feed_bin': {
      if (activeTool !== 'feed_scoop') {
        return fail(state, 'WRONG_TOOL', '请先切换到 [2] 食瓢 再舀取饲料');
      }
      if (feedCharges >= 3) {
        return fail(state, 'TOOL_FULL', '食瓢已经装满饲料了');
      }
      if (!checkStamina(STAMINA_COST.scoopFeed)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍门口休息恢复');
      }
      const amount = Math.min(3 - feedCharges, state.inventory.feedStock);
      if (amount <= 0) return fail(state,'EMPTY_TOOL','粮箱空了，在背包购买饲料。');
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.scoopFeed, 0, 100) },
          inventory: { ...state.inventory, feedStock: state.inventory.feedStock - amount },
          tool: { ...state.tool, feedCharges: feedCharges + amount },
        },
        result: {
          ok: true,
          code: 'OK',
          message: `舀取饲料（可用 ${feedCharges + amount} 次）`,
          particleEffect: 'grain',
          staminaDelta: -STAMINA_COST.scoopFeed,
        },
      };
    }

    case 'pig_trough': {
      if (activeTool === 'feed_scoop') {
        if (state.troughFeed >= 95) return fail(state,'TOOL_FULL','猪槽还很满，等猪吃一些再添。');
        if (feedCharges <= 0) {
          return fail(state, 'EMPTY_TOOL', '食瓢是空的，请先去粮仓舀饲料');
        }
        if (!checkStamina(STAMINA_COST.pourFeed)) {
          return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
        }
        return {
          nextState: {
            ...state,
            player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pourFeed, 0, 100) },
            tool: { ...state.tool, feedCharges: feedCharges - 1 },
            troughFeed: clamp(state.troughFeed + 45, 0, 100),
            inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
          },
          result: {
            ok: true,
            code: 'OK',
            message: '把香喷喷的猪食倒进了猪槽，猪群闻声过来了！',
            particleEffect: 'grain',
            staminaDelta: -STAMINA_COST.pourFeed,
          },
        };
      }
      if (activeTool === 'water_bucket') {
        if (state.troughWater >= 95) return fail(state,'TOOL_FULL','饮水槽已经满了。');
        if (waterCharges <= 0) {
          return fail(state, 'EMPTY_TOOL', '水桶空了，请先去水井或水塘打水');
        }
        if (!checkStamina(STAMINA_COST.pourWater)) {
          return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
        }
        return {
          nextState: {
            ...state,
            player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pourWater, 0, 100) },
            tool: { ...state.tool, waterCharges: waterCharges - 1 },
            troughWater: clamp(state.troughWater + 45, 0, 100),
            inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
          },
          result: {
            ok: true,
            code: 'OK',
            message: '给猪槽添了清凉饮水',
            particleEffect: 'water',
            staminaDelta: -STAMINA_COST.pourWater,
          },
        };
      }
      return fail(state, 'WRONG_TOOL', '请切换 [2] 食瓢喂猪 或 [4] 水桶添水');
    }

    case 'cow_trough': {
      if (state.cowTroughFeed >= 95) return fail(state,'TOOL_FULL','牛槽里还有很多草料。');
      if (activeTool !== 'feed_scoop') {
        return fail(state, 'WRONG_TOOL', '请先切换到 [2] 食瓢 给牛槽添草料');
      }
      if (feedCharges <= 0) {
        return fail(state, 'EMPTY_TOOL', '食瓢是空的，请先去粮仓舀料');
      }
      if (!checkStamina(STAMINA_COST.pourFeed)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pourFeed, 0, 100) },
          tool: { ...state.tool, feedCharges: feedCharges - 1 },
          cowTroughFeed: clamp(state.cowTroughFeed + 50, 0, 100),
          inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
        },
        result: {
          ok: true,
          code: 'OK',
          message: '给牛槽添了香甜精料，花斑奶牛哞哞走过来了！',
          particleEffect: 'grain',
          staminaDelta: -STAMINA_COST.pourFeed,
        },
      };
    }

    case 'chicken_feeder': {
      if (activeTool !== 'feed_scoop') return fail(state,'WRONG_TOOL','切换 [2] 食瓢喂鸡。');
      if (feedCharges <= 0) return fail(state,'EMPTY_TOOL','食瓢没有饲料。');
      if (!checkStamina(STAMINA_COST.pourFeed)) return fail(state,'LOW_STAMINA','体力不足。');
      if (state.chickenGrain >= 95) return fail(state,'TOOL_FULL','鸡槽里的谷粒还很多。');
      return {
        nextState: { ...state, chickenGrain:clamp(state.chickenGrain+45,0,100),tool:{...state.tool,feedCharges:feedCharges-1},
          player:{...state.player,stamina:stamina-STAMINA_COST.pourFeed},inventory:{...state.inventory,totalChoresDone:state.inventory.totalChoresDone+1}},
        result: {ok:true,code:'OK',message:'给鸡槽添了谷粒。',particleEffect:'grain',staminaDelta:-STAMINA_COST.pourFeed}
      };
    }
    case 'duck_bank': {
      if (state.scatteredGrain >= 95) return fail(state,'TOOL_FULL','塘岸还有谷粒，等鸭鹅吃一些。');
      if (activeTool !== 'feed_scoop') {
        return fail(state, 'WRONG_TOOL', '请先切换到 [2] 食瓢 撒谷喂鸭鹅');
      }
      if (feedCharges <= 0) {
        return fail(state, 'EMPTY_TOOL', '食瓢是空的，请先去粮仓舀谷粒');
      }
      if (!checkStamina(STAMINA_COST.pourFeed)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pourFeed, 0, 100) },
          tool: { ...state.tool, feedCharges: feedCharges - 1 },
          scatteredGrain: clamp(state.scatteredGrain + 45, 0, 100),
          inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
        },
        result: {
          ok: true,
          code: 'OK',
          message: '在院边塘岸撒了一把谷粒，鸭鹅欢快地跑来啄食！',
          particleEffect: 'grain',
          staminaDelta: -STAMINA_COST.pourFeed,
        },
      };
    }

    case 'pet_bowl': {
      if (state.petBowlFeed >= 95) return fail(state,'TOOL_FULL','食盆还很满。');
      if (activeTool !== 'feed_scoop') {
        return fail(state, 'WRONG_TOOL', '请先切换到 [2] 食瓢 给猫狗食盆添食');
      }
      if (feedCharges <= 0) {
        return fail(state, 'EMPTY_TOOL', '食瓢空了，先去粮仓舀料');
      }
      if (!checkStamina(STAMINA_COST.pourFeed)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pourFeed, 0, 100) },
          tool: { ...state.tool, feedCharges: feedCharges - 1 },
          petBowlFeed: clamp(state.petBowlFeed + 50, 0, 100),
          inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
        },
        result: {
          ok: true,
          code: 'OK',
          message: '给猫狗食盆添满了口粮',
          particleEffect: 'grain',
          staminaDelta: -STAMINA_COST.pourFeed,
        },
      };
    }

    case 'manure': {
      if (activeTool !== 'shovel') {
        return fail(state, 'WRONG_TOOL', '请切换到 [3] 铁锹 来铲除猪圈污物');
      }
      if (shovelLoaded) {
        return fail(state, 'TOOL_FULL', '铁锹已经铲满了，先倒进院边的堆肥坑');
      }
      if (!checkStamina(STAMINA_COST.shovelManure)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍门口休息恢复');
      }
      const exists = state.manurePiles.some((m) => m.id === action.targetId);
      if (!exists) {
        return fail(state, 'INVALID_TARGET', '此处已清理干净');
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.shovelManure, 0, 100) },
          tool: { ...state.tool, shovelLoaded: true },
          manurePiles: state.manurePiles.filter((m) => m.id !== action.targetId),
          pigpenHygiene: clamp(state.pigpenHygiene + 12, 0, 100),
        },
        result: {
          ok: true,
          code: 'OK',
          message: '一铲铲起污物！现在去倒进堆肥坑吧',
          particleEffect: 'dirt',
          staminaDelta: -STAMINA_COST.shovelManure,
        },
      };
    }

    case 'compost_pit': {
      if (activeTool !== 'shovel') {
        return fail(state, 'WRONG_TOOL', '请手持 [3] 铁锹 操作堆肥坑');
      }
      if (!shovelLoaded) {
        return fail(state, 'EMPTY_TOOL', '铁锹是空的，先去猪圈铲除污物');
      }
      if (!checkStamina(STAMINA_COST.dumpCompost)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.dumpCompost, 0, 100) },
          tool: { ...state.tool, shovelLoaded: false },
          pigpenHygiene: clamp(state.pigpenHygiene + 8, 0, 100),
          inventory: {
            ...state.inventory,
            compost: state.inventory.compost + 1,
            totalChoresDone: state.inventory.totalChoresDone + 1,
          },
        },
        result: {
          ok: true,
          code: 'OK',
          message: '成功倒入堆肥坑，猪圈更干净了（农家肥 +1）',
          particleEffect: 'dirt',
          staminaDelta: -STAMINA_COST.dumpCompost,
        },
      };
    }

    case 'well':
    case 'pond': {
      if (activeTool !== 'water_bucket') {
        return fail(state, 'WRONG_TOOL', '请先切换到 [4] 水桶 再打水');
      }
      if (waterCharges >= 3) {
        return fail(state, 'TOOL_FULL', '水桶已经装满清水了');
      }
      if (!checkStamina(STAMINA_COST.drawWater)) {
        return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.drawWater, 0, 100) },
          tool: { ...state.tool, waterCharges: 3 },
        },
        result: {
          ok: true,
          code: 'OK',
          message: '打满了一桶清澈甘甜的清水（可浇水 3 次）',
          particleEffect: 'water',
          staminaDelta: -STAMINA_COST.drawWater,
        },
      };
    }

    case 'soil_plot': {
      const plot = state.soilPlots.find((p) => p.id === action.targetId);
      if (!plot) {
        return fail(state, 'INVALID_TARGET', '未找到对应的菜地');
      }
      if (activeTool === 'hand') return handFarmPlot(state, plot);
      if (activeTool === 'hoe') {
        if (plot.state !== 'untilled') {
          return fail(state, 'INVALID_TARGET', '这块菜地已经翻过土了');
        }
        if (!checkStamina(STAMINA_COST.tillSoil)) {
          return fail(state, 'LOW_STAMINA', '体力不足，请回农舍门口休息恢复');
        }
        return {
          nextState: {
            ...state,
            player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.tillSoil, 0, 100) },
            soilPlots: state.soilPlots.map((p) => (p.id === plot.id ? { ...p, state: 'tilled' } : p)),
            inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
          },
          result: {
            ok: true,
            code: 'OK',
            message: '挥锄松土完成！接下来可以用 [4] 水桶 浇水',
            particleEffect: 'dirt',
            staminaDelta: -STAMINA_COST.tillSoil,
          },
        };
      }
      if (activeTool === 'water_bucket') {
        if (waterCharges <= 0) {
          return fail(state, 'EMPTY_TOOL', '水桶是空的，请先去水井或水塘打水');
        }
        if (plot.state === 'untilled') {
          return fail(state, 'INVALID_TARGET', '土地还板结着，先用 [5] 锄头 翻土吧');
        }
        if (plot.state === 'watered') {
          return fail(state, 'INVALID_TARGET', '这块菜地已经浇透水了');
        }
        if (!checkStamina(STAMINA_COST.pourWater)) {
          return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
        }
        return {
          nextState: {
            ...state,
            player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pourWater, 0, 100) },
            tool: { ...state.tool, waterCharges: waterCharges - 1 },
            soilPlots: state.soilPlots.map((p) => (p.id === plot.id ? { ...p, state: 'watered' } : p)),
            inventory: { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 },
          },
          result: {
            ok: true,
            code: 'OK',
            message: '清泉滋润了翻好的菜地，泥土散发清香',
            particleEffect: 'water',
            staminaDelta: -STAMINA_COST.pourWater,
          },
        };
      }
      return fail(state, 'WRONG_TOOL', '请用 [5] 锄头 翻土或 [4] 水桶 浇水');
    }

    case 'duck_egg': {
      if (activeTool !== 'hand') {
        return fail(state, 'WRONG_TOOL', '请切换到 [1] 空手 拾取禽蛋');
      }
      const egg = state.duckEggs.find((e) => e.id === action.targetId);
      if (!egg) {
        return fail(state, 'INVALID_TARGET', '禽蛋已被收进篮子');
      }
      const kind = egg.kind ?? 'duck';
      const inv = { ...state.inventory, totalChoresDone: state.inventory.totalChoresDone + 1 };
      let label = '鸭蛋';
      if (kind === 'chicken') {
        inv.chickenEggs += 1;
        label = '鸡蛋';
      } else if (kind === 'goose') {
        inv.gooseEggs += 1;
        label = '大鹅蛋';
      } else {
        inv.duckEggs += 1;
      }
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.collectEgg, 0, 100) },
          duckEggs: state.duckEggs.filter((e) => e.id !== action.targetId),
          inventory: inv,
        },
        result: {
          ok: true,
          code: 'OK',
          message: `拾起一颗温热的新鲜${label}！（${label} +1）`,
          particleEffect: 'sparkle',
          staminaDelta: -STAMINA_COST.collectEgg,
        },
      };
    }

    case 'animal': {
      const animal = state.animals.find((a) => a.id === action.targetId);
      if (!animal) {
        return fail(state, 'INVALID_TARGET', '小动物跑开了');
      }

      // Cow milking with empty Water Bucket (4)
      if (animal.species === 'cow' && activeTool === 'water_bucket') {
        if (waterCharges > 0) {
          return fail(state, 'TOOL_FULL', '水桶里装着水，请先浇掉水再挤牛奶');
        }
        if (animal.hunger > 65) {
          return fail(state, 'INVALID_TARGET', `${animal.name} 饿了，先去牛槽添些饲料吧`);
        }
        if (animal.eggTimer > 0) {
          return fail(state, 'COOLDOWN', `${animal.name} 刚挤过奶，等一会儿再来吧`);
        }
        if (!checkStamina(STAMINA_COST.milkCow)) {
          return fail(state, 'LOW_STAMINA', '体力不足，请回农舍休息');
        }
        const nextAnimals = state.animals.map((a) =>
          a.id === animal.id
            ? {
                ...a,
                eggTimer: 35,
                behavior: 'affection' as const,
                stateTimer: 2.5,
                affection: clamp(a.affection + 5, 0, 100),
              }
            : a,
        );
        return {
          nextState: {
            ...state,
            player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.milkCow, 0, 100) },
            animals: nextAnimals,
            inventory: {
              ...state.inventory,
              freshMilk: state.inventory.freshMilk + 1,
              totalChoresDone: state.inventory.totalChoresDone + 1,
            },
          },
          result: {
            ok: true,
            code: 'OK',
            message: `挤了一桶香浓温热的鲜牛奶！（鲜牛奶 +1）`,
            particleEffect: 'sparkle',
            staminaDelta: -STAMINA_COST.milkCow,
          },
        };
      }

      if (activeTool !== 'hand') {
        return fail(state, 'WRONG_TOOL', '请先切换到 [1] 空手 抚摸动物，或用 [2] 食瓢 投喂食槽/食盆');
      }
      if (animal.petCooldown > 0) {
        return fail(state, 'COOLDOWN', `${animal.name} 刚刚被摸得很开心，过会儿再摸吧`);
      }
      const nextAnimals = state.animals.map((a) =>
        a.id === animal.id
          ? {
              ...a,
              behavior: 'affection' as const,
              stateTimer: 2.5,
              petCooldown: 8,
              affection: clamp(a.affection + 8, 0, 100),
              mood: clamp(a.mood + 10, 0, 100),
            }
          : a,
      );
      return {
        nextState: {
          ...state,
          player: { ...state.player, stamina: clamp(stamina - STAMINA_COST.pet, 0, 100) },
          animals: nextAnimals,
        },
        result: {
          ok: true,
          code: 'OK',
          message: `轻轻抚摸了 ${animal.name}，它开心地蹭了蹭你（好感度 +8）`,
          particleEffect: 'heart',
          staminaDelta: -STAMINA_COST.pet,
        },
      };
    }

    case 'market_box':
      return sellProduce(state);
    case 'farmhouse_door': {
      if (activeTool !== 'hand') {
        return fail(state, 'WRONG_TOOL', '请先收起工具切换到 [1] 空手 再进屋休息');
      }
      const nextDay = state.day + 1;
      return {
        nextState: {
          ...state,
          day: nextDay,
          timeMinutes: 360,
          weather: weatherForDay(nextDay),
          player: { ...state.player, stamina: 100 },
          soilPlots: advanceGrowingDay(state.soilPlots),
          animals: state.animals.map((a) => (a.species === 'cow' ? { ...a, eggTimer: 0 } : a)),
        },
        result: {
          ok: true,
          code: 'OK',
          message: `一夜好眠！第 ${nextDay} 天清晨 06:00，体力已完全恢复`,
          particleEffect: 'sparkle',
          staminaDelta: 100 - stamina,
        },
      };
    }
  }
}
