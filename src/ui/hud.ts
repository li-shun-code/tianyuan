import type { ToolId, WeatherType, WorldState } from '../simulation/types';
import { formatClock } from '../simulation/clockWeather';
import { SUPPLY_PACKS, type SupplyPack } from '../simulation/farmCycle';

export interface HudCallbacks {
  onStartPlay: () => void;
  onSelectTool: (tool: ToolId) => void;
  onSaveNow: () => void;
  onResetWorld: () => void;
  onCycleWeather: () => void;
  onBuySupply: (pack: SupplyPack) => void;
  onTouchMove: (x:number,y:number)=>void;
  onTouchInteract: ()=>void;
  onBagOpen: ()=>void;
  onBagClose: ()=>void;
  onEmptyBucket: ()=>void;
  onToggleSound: ()=>boolean;
}

const WEATHER_LABELS: Record<WeatherType, string> = {
  sunny: '☀️ 晴',
  dusk_clear: '🌇 暮',
  light_rain: '🌧️ 雨',
};

const TOOL_META: { id: ToolId; key: string; icon: string; label: string }[] = [
  { id: 'hand', key: '1', icon: '✋', label: '空手' },
  { id: 'feed_scoop', key: '2', icon: '🥣', label: '木食瓢' },
  { id: 'shovel', key: '3', icon: '⛏️', label: '大铁锹' },
  { id: 'water_bucket', key: '4', icon: '🪣', label: '木水桶' },
  { id: 'hoe', key: '5', icon: '🌾', label: '农用锄' },
];

export class PastoralHUD {
  private readonly root: HTMLDivElement;
  private readonly clockEl: HTMLSpanElement;
  private readonly weatherBtn: HTMLButtonElement;
  private readonly staminaFill: HTMLDivElement;
  private readonly activeToolLabelEl: HTMLDivElement;
  private readonly statsEl: HTMLDivElement;
  private readonly bagDrawerEl: HTMLDivElement;
  private readonly reticleEl: HTMLDivElement;
  private readonly hintEl: HTMLDivElement;
  private readonly toastEl: HTMLDivElement;
  private readonly overlayEl: HTMLDivElement;
  private readonly slotEls = new Map<ToolId, HTMLButtonElement>();
  private toastTimer: number | null = null;
  private latestStats = '';
  private readonly detailEl: HTMLDivElement;
  private readonly interactBtn: HTMLButtonElement;
  private readonly emptyBucketBtn: HTMLButtonElement;

  constructor(parent: HTMLElement, callbacks: HudCallbacks) {
    this.root = document.createElement('div');
    this.root.className = 'hud-root';
    this.root.innerHTML = `
      <div class="hud-status-minimal">
        <span id="hud-clock">第 1 天 · 06:00</span>
        <button id="hud-weather" class="weather-mini" title="点击切换天气">☀️ 晴</button>
        <div class="stamina-mini" title="体力">
          <div id="hud-stamina-fill" class="stamina-mini-fill" style="width:100%"></div>
        </div>
      </div>

      <button id="hud-bag-toggle" class="bag-mini-btn" title="农院背包与存档 (Tab)">🎒</button>

      <div id="hud-bag-drawer" class="bag-drawer hidden">
        <div class="bag-header">
          <span>🌾 农院收获与存档</span>
          <button id="hud-bag-close" class="bag-close">✕</button>
        </div>
        <div id="hud-stats" class="stat-grid"></div>
        <p class="farm-pause-note">背包打开时，时间与动物活动暂停。</p>
        <p class="farm-supply-note">菜地：翻土 → 空手播种 → 浇水 → 两个生长日 → 收获。院门收货箱出售。</p>
        <div class="hud-actions">
          <button id="hud-buy-seeds" class="btn-dark">菜种×6 · 12文</button>
          <button id="hud-buy-feed" class="btn-dark">饲料×12 · 18文</button>
        </div>
        <div class="hud-actions">
          <button id="hud-empty-bucket" class="btn-dark">倒空水桶</button>
          <button id="hud-sound" class="btn-dark" aria-pressed="false">环境声：关</button>
        </div>
        <div class="hud-actions">
          <button id="hud-save" class="btn-dark">保存进度</button>
          <button id="hud-reset" class="btn-dark">重置存档</button>
        </div>
      </div>

      <div class="reticle-wrap">
        <div id="hud-reticle" class="reticle"></div>
        <div id="hud-hint" class="reticle-hint" style="display:none"></div>
        <div id="hud-target-detail" class="reticle-detail"></div>
      </div>

      <div id="hud-toast" class="toast"></div>

      <div class="touch-controls"><div id="farm-joystick" class="farm-joystick" role="button" aria-label="移动摇杆"><div id="farm-stick"></div></div><button id="farm-interact" class="farm-interact">互动</button></div>
      <div class="hotbar-dock">
        <div id="hud-active-tool-label" class="active-tool-caption">空手 · 抚摸 / 拾取</div>
        <div id="hud-hotbar" class="hotbar"></div>
      </div>

      <div id="hud-overlay" class="overlay">
        <div class="welcome-card">
          <h1>🏡 田园时光</h1>
          <p>第一人称乡村生活。照料小动物、种菜收获、经营自家的农院，慢慢度过每个日出日落。</p>
          <div class="controls-list">
            <div class="pc-controls"><strong>WASD</strong> 走动 ｜ <strong>鼠标</strong> 环顾视角 ｜ <strong>1–5 / 滚轮</strong> 切换工具 ｜ <strong>左键 / E</strong> 互动</div>
            <div class="pc-controls"><strong>Tab</strong> 查看收获与存档，背包内暂停时间</div>
            <div class="mobile-controls">左侧摇杆移动 · 右侧拖动视角 · 点击工具和互动按钮</div>
          </div>
          <button id="hud-start" class="btn-start">进入农家小院</button>
        </div>
      </div>
    `;

    parent.appendChild(this.root);

    this.clockEl = this.root.querySelector('#hud-clock')!;
    this.weatherBtn = this.root.querySelector('#hud-weather')!;
    this.staminaFill = this.root.querySelector('#hud-stamina-fill')!;
    this.activeToolLabelEl = this.root.querySelector('#hud-active-tool-label')!;
    this.statsEl = this.root.querySelector('#hud-stats')!;
    this.bagDrawerEl = this.root.querySelector('#hud-bag-drawer')!;
    this.reticleEl = this.root.querySelector('#hud-reticle')!;
    this.hintEl = this.root.querySelector('#hud-hint')!;
    this.detailEl = this.root.querySelector('#hud-target-detail')!;
    this.interactBtn = this.root.querySelector('#farm-interact')!;
    this.emptyBucketBtn = this.root.querySelector('#hud-empty-bucket')!;
    this.toastEl = this.root.querySelector('#hud-toast')!;
    this.overlayEl = this.root.querySelector('#hud-overlay')!;

    const joystick=this.root.querySelector<HTMLDivElement>('#farm-joystick')!;
    const stick=this.root.querySelector<HTMLDivElement>('#farm-stick')!;
    let pointer:number|null=null;
    const move=(e:PointerEvent)=>{
      const r=joystick.getBoundingClientRect();const radius=r.width*.38;
      const dx=e.clientX-r.x-r.width/2,dy=e.clientY-r.y-r.height/2;const m=Math.max(radius,Math.hypot(dx,dy));
      stick.style.transform=`translate(${dx/m*radius}px,${dy/m*radius}px)`;
      callbacks.onTouchMove(dx/m,-dy/m);
    };
    joystick.addEventListener('pointerdown',e=>{e.preventDefault();pointer=e.pointerId;joystick.setPointerCapture(pointer);move(e);});
    joystick.addEventListener('pointermove',e=>{if(e.pointerId===pointer)move(e);});
    for(const type of ['pointerup','pointercancel','lostpointercapture'] as const)joystick.addEventListener(type,e=>{
      if(e.pointerId===pointer){pointer=null;stick.style.transform='';callbacks.onTouchMove(0,0);}
    });
    this.root.querySelector('#farm-interact')!.addEventListener('click',callbacks.onTouchInteract);
    const toggleBag=()=>{
      const isOpen = !this.bagDrawerEl.classList.toggle('hidden');
      this.root.classList.toggle('bag-open',isOpen);
      if(isOpen){pointer=null;stick.style.transform='';callbacks.onTouchMove(0,0);callbacks.onBagOpen();}
      else callbacks.onBagClose();
    };
    const hotbar = this.root.querySelector('#hud-hotbar')!;
    for (const meta of TOOL_META) {
      const btn = document.createElement('button');
      btn.className = 'slot';
      btn.title = `${meta.label} [${meta.key}]`;
      btn.innerHTML = `<span class="slot-key">${meta.key}</span><span class="slot-icon">${meta.icon}</span><span class="slot-count"></span>`;
      btn.addEventListener('click', () => callbacks.onSelectTool(meta.id));
      hotbar.appendChild(btn);
      this.slotEls.set(meta.id, btn);
    }

    this.root.querySelector('#hud-start')!.addEventListener('click', () => {
      this.overlayEl.classList.add('hidden');
      callbacks.onStartPlay();
    });
    this.root.querySelector('#hud-bag-toggle')!.addEventListener('click', () => {
      toggleBag();
    });
    this.root.querySelector('#hud-bag-close')!.addEventListener('click', () => { if(!this.bagDrawerEl.classList.contains('hidden'))toggleBag(); });
    window.addEventListener('keydown', (e) => {
      if ((e.code === 'Tab'||(e.code==='Escape'&&!this.bagDrawerEl.classList.contains('hidden'))) && !e.repeat && this.overlayEl.classList.contains('hidden')) {
        e.preventDefault();
        toggleBag();
      }
    });
    this.root.querySelector('#hud-save')!.addEventListener('click', callbacks.onSaveNow);
    this.emptyBucketBtn.addEventListener('click', callbacks.onEmptyBucket);
    const soundBtn=this.root.querySelector<HTMLButtonElement>('#hud-sound')!;
    soundBtn.addEventListener('click',()=>{
      const enabled=callbacks.onToggleSound();
      soundBtn.textContent=enabled?'环境声：开':'环境声：关';
      soundBtn.setAttribute('aria-pressed',String(enabled));
    });
    this.root.querySelector('#hud-reset')!.addEventListener('click', () => { if (window.confirm('确定重新开始？当前本地进度将被替换。')) callbacks.onResetWorld(); });
    this.weatherBtn.addEventListener('click', callbacks.onCycleWeather);
    this.root.querySelector('#hud-buy-seeds')!.addEventListener('click', () => callbacks.onBuySupply('seeds'));
    this.root.querySelector('#hud-buy-feed')!.addEventListener('click', () => callbacks.onBuySupply('feed'));
  }

  public showToast(msg: string): void {
    this.toastEl.textContent = msg;
    this.toastEl.classList.add('show');
    if (this.toastTimer !== null) window.clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => {
      this.toastEl.classList.remove('show');
    }, 2600);
  }

  public render(state: WorldState, targetHint: string | null, targetDetail = ''): void {
    this.clockEl.textContent = `第 ${state.day} 天 · ${formatClock(state.timeMinutes)}`;
    this.weatherBtn.textContent = WEATHER_LABELS[state.weather];
    this.staminaFill.style.width = `${Math.round(state.player.stamina)}%`;

    const inv = state.inventory;
    const stats = `
      <div>文钱 <strong>${inv.coins}</strong></div><div>菜种 <strong>${inv.seedPackets}</strong></div>
      <div>粮箱 <strong>${inv.feedStock}</strong></div><div>白菜 <strong>${inv.vegetables}</strong></div>
      <div>🥚 鸡蛋 <strong>${inv.chickenEggs}</strong></div>
      <div>🦆 鸭蛋 <strong>${inv.duckEggs}</strong></div>
      <div>🦢 鹅蛋 <strong>${inv.gooseEggs}</strong></div>
      <div>🥛 鲜奶 <strong>${inv.freshMilk}</strong></div>
      <div>🐷 猪圈卫生 <strong>${Math.round(state.pigpenHygiene)}%</strong></div>
      <div>🌱 农家肥 <strong>${inv.compost}</strong></div>
    `;

    if(stats!==this.latestStats){this.statsEl.innerHTML=stats;this.latestStats=stats;}
    this.emptyBucketBtn.disabled=state.tool.waterCharges===0;
    for (const pack of ['seeds','feed'] as const) {
      const btn = this.root.querySelector<HTMLButtonElement>(`#hud-buy-${pack}`)!;
      btn.disabled = inv.coins < SUPPLY_PACKS[pack].cost;
    }
    if (targetHint) {
      this.reticleEl.classList.add('active');
      this.hintEl.style.display = 'block';
      this.hintEl.textContent = targetHint;
      this.detailEl.textContent=targetDetail;
      this.detailEl.hidden=!targetDetail;
      this.interactBtn.classList.add('target-ready');
    } else {
      this.reticleEl.classList.remove('active');
      this.hintEl.style.display = 'none';
      this.detailEl.hidden=true;
      this.interactBtn.classList.remove('target-ready');
    }

    for (const meta of TOOL_META) {
      const btn = this.slotEls.get(meta.id)!;
      const isSelected = state.tool.activeTool === meta.id;
      btn.classList.toggle('selected', isSelected);

      const countEl = btn.querySelector('.slot-count')!;
      let detail = '';
      if (meta.id === 'feed_scoop') {
        countEl.textContent = state.tool.feedCharges > 0 ? `${state.tool.feedCharges}` : '';
        detail = `木食瓢 · 饲料 ${state.tool.feedCharges}/3`;
      } else if (meta.id === 'shovel') {
        countEl.textContent = state.tool.shovelLoaded ? '●' : '';
        detail = state.tool.shovelLoaded ? '大铁锹 · 已铲污物' : '大铁锹';
      } else if (meta.id === 'water_bucket') {
        countEl.textContent = state.tool.waterCharges > 0 ? `${state.tool.waterCharges}` : '';
        detail = state.tool.waterCharges > 0 ? `木水桶 · 清水 ${state.tool.waterCharges}/3` : '木水桶 · 空桶(可打水/挤奶)';
      } else if (meta.id === 'hoe') {
        countEl.textContent = '';
        detail = '农用锄 · 翻土松地';
      } else {
        countEl.textContent = '';
        detail = '空手 · 抚摸 / 拾取';
      }
      if (isSelected) {
        this.activeToolLabelEl.textContent = detail;
      }
    }
  }
}
