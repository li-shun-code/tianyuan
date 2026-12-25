export type ToolId = 'hand' | 'feed_scoop' | 'shovel' | 'water_bucket' | 'hoe';

export type WeatherType = 'sunny' | 'dusk_clear' | 'light_rain';

export type Species = 'pig' | 'chicken' | 'duck' | 'goose' | 'cow' | 'cat' | 'dog';

export type EggKind = 'chicken' | 'duck' | 'goose';

export type AnimalBehavior =
  | 'idle'
  | 'wander'
  | 'moving_to_target'
  | 'eating'
  | 'sleeping'
  | 'swimming'
  | 'following'
  | 'mousing'
  | 'patrol'
  | 'affection';

export interface Vec2 {
  x: number;
  z: number;
}

export interface ToolState {
  activeTool: ToolId;
  feedCharges: number; // 0..3
  shovelLoaded: boolean;
  waterCharges: number; // 0..3
}

export interface PlayerState {
  position: Vec2;
  yaw: number;
  pitch: number;
  stamina: number; // 0..100
}

export interface AnimalEntity {
  id: string;
  species: Species;
  name: string;
  position: Vec2;
  heading: number;
  behavior: AnimalBehavior;
  hunger: number; // 0 (full) .. 100 (starving)
  mood: number; // 0..100
  affection: number; // 0..100
  stateTimer: number;
  petCooldown: number;
  eggTimer: number; // poultry egg timer or cow milk cooldown
  targetPos?: Vec2;
}

export interface ManurePile {
  id: string;
  position: Vec2;
}

export interface DuckEgg {
  id: string;
  kind?: EggKind;
  position: Vec2;
}

export type SoilState = 'untilled' | 'tilled' | 'watered';

export interface CropGrowth {
  growthDays: number;
  fertilized: boolean;
}

export interface SoilPlot {
  id: string;
  position: Vec2;
  state: SoilState;
  crop?: CropGrowth;
}

export interface InventoryState {
  coins: number;
  seedPackets: number;
  feedStock: number;
  vegetables: number;
  chickenEggs: number;
  duckEggs: number;
  gooseEggs: number;
  freshMilk: number;
  compost: number;
  totalChoresDone: number;
}

export interface WorldState {
  day: number;
  timeMinutes: number; // 0..1439 (360 = 06:00)
  weather: WeatherType;
  player: PlayerState;
  tool: ToolState;
  troughFeed: number; // 0..100
  troughWater: number; // 0..100
  cowTroughFeed: number; // 0..100
  chickenGrain: number; // 0..100
  scatteredGrain: number; // 0..100
  petBowlFeed: number; // 0..100
  pigpenHygiene: number; // 0..100
  manurePiles: ManurePile[];
  duckEggs: DuckEgg[];
  soilPlots: SoilPlot[];
  animals: AnimalEntity[];
  inventory: InventoryState;
  nextEntitySeq: number;
}

export type ChoreTargetType =
  | 'feed_bin'
  | 'pig_trough'
  | 'cow_trough'
  | 'chicken_feeder'
  | 'duck_bank'
  | 'pet_bowl'
  | 'manure'
  | 'compost_pit'
  | 'well'
  | 'pond'
  | 'soil_plot'
  | 'duck_egg'
  | 'animal'
  | 'farmhouse_door'
  | 'market_box';

export interface ChoreAction {
  targetType: ChoreTargetType;
  targetId: string;
}

export type ChoreResultCode =
  | 'OK'
  | 'WRONG_TOOL'
  | 'EMPTY_TOOL'
  | 'TOOL_FULL'
  | 'LOW_STAMINA'
  | 'INVALID_TARGET'
  | 'COOLDOWN';

export interface ChoreResult {
  ok: boolean;
  code: ChoreResultCode;
  message: string;
  particleEffect?: 'grain' | 'water' | 'dirt' | 'heart' | 'sparkle';
  staminaDelta: number;
}

export interface AtmospherePalette {
  skyZenith: string;
  skyHorizon: string;
  fogColor: string;
  fogDensity: number;
  sunColor: string;
  sunIntensity: number;
  ambientColor: string;
  ambientIntensity: number;
  sunElevationRad: number;
}

export interface SaveEnvelopeV1 {
  schemaVersion: 1;
  savedAtIso: string;
  state: WorldState;
}
