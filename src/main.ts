import './style.css';
import type { WeatherType, WorldState } from './simulation/types';
import { createInitialWorldState } from './simulation/worldInit';
import { describeTargetHint, describeTargetDetail, executeChore, selectTool } from './simulation/choreEngine';
import { buySupply, emptyWaterBucket } from './simulation/farmCycle';
import { tickAnimals } from './simulation/animalAI';
import { tickClockAndWeather } from './simulation/clockWeather';
import { deserializeWorld, SAVE_STORAGE_KEY, serializeWorld } from './simulation/persistence';
import { SceneManager } from './engine/sceneManager';
import { FPSController } from './player/fpsController';
import { PastoralHUD } from './ui/hud';

async function bootstrap(): Promise<void> {
  const app = document.getElementById('app');
  if (!app) return;

  // Load persisted state safely
  let rawSave: string | null = null;
  try {
    rawSave = window.localStorage.getItem(SAVE_STORAGE_KEY);
  } catch {
    rawSave = null;
  }
  const loaded = deserializeWorld(rawSave);
  let worldState: WorldState = loaded.state;

  // Initialize Three.js WebGL2 renderer with graceful fallback
  let sceneManager: SceneManager;
  try {
    sceneManager = new SceneManager(app);
  } catch {
    app.innerHTML = `
      <div style="display:flex;height:100%;align-items:center;justify-content:center;background:#dff3ff;color:#2c3e50;padding:24px;text-align:center;">
        <div>
          <h2>当前浏览器不支持 WebGL 3D 渲染</h2>
          <p style="margin-top:8px;">请使用最新版 Chrome / Edge / Firefox 并开启硬件加速后重试。</p>
        </div>
      </div>
    `;
    return;
  }

  const loading=document.createElement('div');
  loading.className='farm-loading';loading.innerHTML='<strong>正在回到田园</strong><progress max="1" value="0"></progress><span>载入写实模型…</span>';
  app.append(loading);
  await sceneManager.loadAllAssets((loaded,total)=>{
    loading.querySelector('progress')!.value=loaded/total;
    loading.querySelector('span')!.textContent=`加载场景 ${loaded} / ${total}`;
  });
  loading.remove();

  const saveToStorage = (notify = false): void => {
    try {
      window.localStorage.setItem(SAVE_STORAGE_KEY, serializeWorld(worldState));
      if (notify) hud.showToast('已保存当前田园进度');
    } catch {
      if (notify) hud.showToast('浏览器本地存储不可用，未能保存');
    }
  };

  let controller!: FPSController;
  let playing=false;
  let bagOpen=false;

  const hud = new PastoralHUD(app, {
    onStartPlay: () => {
      playing=true;
      controller.setInputEnabled(true);
      controller.requestPointerLock();
      sceneManager.unlockAudio();
      hud.showToast('欢迎回到农家小院！试试用 [2] 食瓢去粮仓舀料喂动物吧');
    },
    onSelectTool: (tool) => {
      worldState = selectTool(worldState, tool);
      controller.setSelectedTool(tool);
    },
    onTouchMove:(x,y)=>controller.setTouchMove(x,y),
    onTouchInteract:()=>controller.interaction(),
    onBagOpen:()=>{bagOpen=true;controller.setInputEnabled(false);if(document.pointerLockElement)document.exitPointerLock();},
    onBagClose:()=>{bagOpen=false;controller.setInputEnabled(playing);},
    onEmptyBucket:()=>{
      const {nextState,result}=emptyWaterBucket(worldState);
      worldState=nextState;hud.showToast(result.message);if(result.ok)saveToStorage(false);
    },
    onToggleSound:()=>sceneManager.toggleAmbientSound(),
    onSaveNow: () => saveToStorage(true),
    onBuySupply: (pack) => {
      const { nextState, result } = buySupply(worldState, pack);
      worldState = nextState;
      hud.showToast(result.message);
      if (result.ok) saveToStorage(false);
    },
    onResetWorld: () => {
      worldState = createInitialWorldState();
      controller.position = { ...worldState.player.position };
      controller.yaw = worldState.player.yaw;
      controller.pitch = worldState.player.pitch;
      controller.setSelectedTool('hand');
      saveToStorage(false);
      hud.showToast('已重置为第 1 天清晨的农家小院');
    },
    onCycleWeather: () => {
      const next:WeatherType=worldState.weather==='light_rain'
        ? (worldState.timeMinutes>=1020&&worldState.timeMinutes<1170?'dusk_clear':'sunny')
        : 'light_rain';
      worldState={...worldState,weather:next};
      hud.showToast(next==='light_rain'?'下起淅沥小雨，菜地会自动浇透。':'雨停了，天色正在放晴。');
    },
  });

  if (loaded.recovered && loaded.reason) {
    hud.showToast(loaded.reason);
  }

  controller = new FPSController(
    sceneManager.renderer.domElement,
    worldState.player.position,
    worldState.player.yaw,
    worldState.player.pitch,
    {
      onSelectTool: (tool) => {
        worldState = selectTool(worldState, tool);
      },
      onInteract: () => {
        if (!playing || bagOpen) return false;
      const target = sceneManager.raycastTarget();
        if (!target) return false;
        const { nextState, result } = executeChore(worldState, target);
        worldState = nextState;
        if (result.ok && result.particleEffect) {
          sceneManager.playChoreFeedback(result.particleEffect, target);
        }
        hud.showToast(result.message);
        if (result.ok) {
          saveToStorage(false);
        }
        return result.ok;
      },
      onLockChange: () => {
        // Click-drag fallback remains active automatically when unlocked
      },
    },
  );

  controller.setSelectedTool(worldState.tool.activeTool);
  (window as unknown as Record<string, unknown>).__simDebug = {
    setPose: (x: number, z: number, yaw: number, pitch: number) => {
      controller.position = { x, z };
      controller.yaw = yaw;
      controller.pitch = pitch;
    },
    selectTool: (tool: Parameters<typeof selectTool>[1]) => {
      worldState = selectTool(worldState, tool);
      controller.setSelectedTool(tool);
    },
  };

  let lastTime = performance.now();
  let autoSaveElapsed = 0;

  const loop = (now: number): void => {
    const dt = Math.min(0.1, (now - lastTime) / 1000);
    lastTime = now;

    const active=playing&&!bagOpen&&!document.hidden;
    controller.update(dt, sceneManager.camera, sceneManager.viewmodelRig);
    worldState = {
      ...worldState,
      player: {
        ...worldState.player,
        position: { ...controller.position },
        yaw: controller.yaw,
        pitch: controller.pitch,
      },
    };

    if(active){worldState=tickClockAndWeather(worldState,dt);worldState=tickAnimals(worldState,dt);}
    sceneManager.syncWorldState(worldState,active?dt:0);
    sceneManager.updateAmbientSound(worldState,active?controller.travelledDistance:0,active?dt:0);

    const target = active ? sceneManager.raycastTarget() : null;
    const hint = target ? describeTargetHint(worldState, target) : null;
    hud.render(worldState, hint, target ? describeTargetDetail(worldState,target) : '');

    sceneManager.render();

    if(active) autoSaveElapsed += dt;
    if (autoSaveElapsed >= 15) {
      autoSaveElapsed = 0;
      saveToStorage(false);
    }

    requestAnimationFrame(loop);
  };

  window.addEventListener('pagehide',()=>{if(playing)saveToStorage(false);});
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){controller.clearInput();if(playing)saveToStorage(false);}
  });
  requestAnimationFrame(loop);
}

void bootstrap();
