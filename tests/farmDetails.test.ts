import { describe,expect,it } from 'vitest';
import { createInitialWorldState } from '../src/simulation/worldInit';
import { describeTargetDetail,executeChore,selectTool } from '../src/simulation/choreEngine';
import { emptyWaterBucket } from '../src/simulation/farmCycle';
import { tickAnimals } from '../src/simulation/animalAI';

describe('farm maintenance details',()=>{
  it('does not consume charges or stamina attempting to fill already full animal feeders',()=>{
    const initial={...createInitialWorldState(),troughFeed:100,cowTroughFeed:100,chickenGrain:100,scatteredGrain:100,petBowlFeed:100};
    const state=selectTool({...initial,tool:{...initial.tool,feedCharges:3}},'feed_scoop');
    for(const type of ['pig_trough','cow_trough','chicken_feeder','duck_bank','pet_bowl'] as const){
      const result=executeChore(state,{targetType:type,targetId:type});
      expect(result.result.code).toBe('TOOL_FULL');
      expect(result.nextState).toEqual(state);
    }
  });
  it('allows a filled bucket to be emptied, preserving inventory and permitting milking',()=>{
    const initial=createInitialWorldState();
    const state=selectTool({...initial,tool:{...initial.tool,waterCharges:3}},'water_bucket');
    const emptied=emptyWaterBucket(state);
    expect(emptied.result.ok).toBe(true);
    expect(emptied.nextState.tool.waterCharges).toBe(0);
    expect(emptied.nextState.inventory).toEqual(state.inventory);
    expect(executeChore(emptied.nextState,{targetType:'animal',targetId:'cow_1'}).result.ok).toBe(true);
    expect(emptyWaterBucket(emptied.nextState).result.ok).toBe(false);
  });
  it('supplies contextual crop and animal information from actual state',()=>{
    const state=createInitialWorldState();
    expect(describeTargetDetail(state,{targetType:'animal',targetId:'dog_1'})).toContain('亲密 55');
    expect(describeTargetDetail(state,{targetType:'soil_plot',targetId:'soil_1'})).toBe('未开垦');
    expect(describeTargetDetail(state,{targetType:'feed_bin',targetId:'feed_bin'})).toContain('30');
  });
  it('keeps the water supply bounded and consumes some water during actual pig feeding',()=>{
    const initial=createInitialWorldState();
    const state={...initial,troughFeed:80,animals:initial.animals.map(a=>a.id==='pig_1'?{...a,behavior:'eating' as const,hunger:90}:a)};
    const next=tickAnimals(state,.5,()=>.5);
    expect(next.troughWater).toBeLessThan(state.troughWater);
    expect(next.troughWater).toBeGreaterThanOrEqual(0);
  });
  it('routes hungry swimming waterfowl toward individual positions, preserving swimming motion while in the pond',()=>{
    const initial=createInitialWorldState();
    const state={...initial,scatteredGrain:90,animals:initial.animals.map(a=>a.species==='duck'?{...a,hunger:72}:a)};
    const next=tickAnimals(state,.05,()=>.5);
    expect(next.animals.find(a=>a.id==='duck_1')?.behavior).toBe('swimming');
    expect(next.animals.find(a=>a.id==='duck_2')?.behavior).toBe('swimming');
    expect(next.animals.find(a=>a.id==='duck_1')?.heading).not.toEqual(next.animals.find(a=>a.id==='duck_2')?.heading);
  });
});

