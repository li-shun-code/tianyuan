import * as THREE from 'three';
import type { ToolId, Vec2 } from '../simulation/types';
import { moveAroundSampleSolids } from '../simulation/sampleCollision';
import { COURTYARD_BOUNDS, POND_ZONE } from '../simulation/worldInit';

export const PLAYER_EYE_HEIGHT = 1.62;
export const PLAYER_MOVE_SPEED = 3.2;
const RUN_SPEED = 4.6;
const TOOL_ORDER: ToolId[] = ['hand', 'feed_scoop', 'shovel', 'water_bucket', 'hoe'];
export const INTERACT_REACH = 3.5;

export function clampPlayerMovement(pos: Vec2): Vec2 {
  let x = Math.max(COURTYARD_BOUNDS.minX + 0.6, Math.min(COURTYARD_BOUNDS.maxX - 0.6, pos.x));
  let z = Math.max(COURTYARD_BOUNDS.minZ + 0.6, Math.min(COURTYARD_BOUNDS.maxZ - 0.6, pos.z));

  // Walkable 3-bay farmhouse (center X=0, Z=-10.2; front wall at Z=-8.4 with open doorway |X|<=0.88)
  // Block solid left/right front wall segments, side walls, and back wall while allowing walking inside!
  if (z < -8.05 && z > -8.75 && Math.abs(x) > 0.86 && Math.abs(x) < 5.35) {
    z = pos.z >= -8.4 ? -8.05 : -8.75;
  }
  if (z <= -8.75 && z >= -13.45) {
    // Inside or behind the house: block solid side walls & back wall
    if (Math.abs(x) < 5.35 && Math.abs(x) > 4.45) {
      x = x < 0 ? -4.45 : 4.45;
    }
    if (Math.abs(x) < 5.35 && z < -12.65) {
      z = -12.65;
    }
  }

  // Keep player out of deep pond center (allow standing right at the bank)
  const dx = x - POND_ZONE.centerX;
  const dz = z - POND_ZONE.centerZ;
  const distPond = Math.hypot(dx, dz);
  const minPondDist = POND_ZONE.radius - 0.35;
  if (distPond < minPondDist && distPond > 0.001) {
    x = POND_ZONE.centerX + (dx / distPond) * minPondDist;
    z = POND_ZONE.centerZ + (dz / distPond) * minPondDist;
  }

  return { x, z };
}

export function computeViewmodelSwing(progress01: number): { pitchOffset: number; zOffset: number; rollOffset: number } {
  const t = Math.max(0, Math.min(1, progress01));
  const arc = Math.sin(t * Math.PI);
  return {
    pitchOffset: -arc * 0.72,
    zOffset: -arc * 0.14,
    rollOffset: arc * 0.24,
  };
}

export interface FPSInputCallbacks {
  onSelectTool: (tool: ToolId) => void;
  onInteract: () => boolean;
  onLockChange: (locked: boolean) => void;
}

export class FPSController {
  public yaw: number;
  public pitch: number;
  public position: Vec2;
  public isPointerLocked = false;

  private keys = new Set<string>();
  private isDragging = false;
  private dragDistance=0;
  private touchX=0;private touchY=0;
  private lookPointer:number|null=null;
  private inputEnabled = false;
  public travelledDistance = 0;
  private bobStrength = 0;
  private floorHeight = 0;
  private selectedTool: ToolId='hand';
  private lastDragX = 0;
  private lastDragY = 0;
  private swingTime = 0;
  private readonly swingDuration = .55;
    private walkBobPhase = 0;

  private readonly domElement: HTMLElement;
  private readonly callbacks: FPSInputCallbacks;

  constructor(domElement: HTMLElement, initialPos: Vec2, initialYaw: number, initialPitch: number, callbacks: FPSInputCallbacks) {
    this.domElement = domElement;
    this.position = { ...initialPos };
    this.yaw = initialYaw;
    this.pitch = initialPitch;
    this.callbacks = callbacks;
    this.bindEvents();
  }

  public requestPointerLock(): void {
    if (matchMedia('(pointer: coarse)').matches) return;
    try {
      if (typeof this.domElement.requestPointerLock === 'function') {
        const lock = this.domElement.requestPointerLock();
        if (lock) void lock.catch(() => undefined);
      }
    } catch {
      // Graceful fallback to click-drag look
    }
  }

  public setInputEnabled(enabled: boolean): void {
    this.inputEnabled = enabled;
    if (!enabled) this.clearInput();
  }
  public setTouchMove(x:number,y:number):void {
    if (!this.inputEnabled) return;
    this.touchX=x;this.touchY=y;
  }
  public clearInput():void {this.keys.clear();this.touchX=0;this.touchY=0;this.isDragging=false;this.lookPointer=null;}
  public setSelectedTool(tool:ToolId):void {this.selectedTool=tool;}
  public interaction():void {if(this.inputEnabled && this.swingTime<=0 && this.callbacks.onInteract())this.triggerSwing();}

  public triggerSwing(): void {
    this.swingTime = this.swingDuration;
  }

  public update(dt: number, camera: THREE.PerspectiveCamera, viewmodelRig: THREE.Group): void {
    const forwardX = -Math.sin(this.yaw);
    const forwardZ = -Math.cos(this.yaw);
    const rightX = Math.cos(this.yaw);
    const rightZ = -Math.sin(this.yaw);

    let moveX = 0;
    let moveZ = 0;
    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) {
      moveX += forwardX;
      moveZ += forwardZ;
    }
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) {
      moveX -= forwardX;
      moveZ -= forwardZ;
    }
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) {
      moveX += rightX;
      moveZ += rightZ;
    }
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) {
      moveX -= rightX;
      moveZ -= rightZ;
    }

    moveX += rightX*this.touchX + forwardX*this.touchY;
    moveZ += rightZ*this.touchX + forwardZ*this.touchY;
    const len = this.inputEnabled ? Math.hypot(moveX, moveZ) : 0;
    const before = { ...this.position };
    if (len > 0.001) {
      const speed = (this.keys.has('ShiftLeft')||this.keys.has('ShiftRight')?RUN_SPEED:PLAYER_MOVE_SPEED) * dt * Math.min(1,len);
      this.position = clampPlayerMovement(moveAroundSampleSolids(this.position, {
        x: this.position.x + (moveX / len) * speed,
        z: this.position.z + (moveZ / len) * speed,
      }));
    }
    const distance = Math.hypot(this.position.x-before.x,this.position.z-before.z);
    this.travelledDistance = distance;
    this.walkBobPhase += distance * 4.4;
    const pace = dt > 0 ? Math.min(1,distance/(PLAYER_MOVE_SPEED*dt)) : 0;
    this.bobStrength += (pace - this.bobStrength) * Math.min(1,dt*13);
    // Raise eye height smoothly when traversing the porch and interior floor.
    const inHouse = Math.abs(this.position.x)<5.1 && this.position.z < -7.72 && this.position.z > -13.05;
    const raised = inHouse ? .22 : 0;
    this.floorHeight += (raised - this.floorHeight)*Math.min(1, dt*12);
    const bobY = Math.sin(this.walkBobPhase) * .025 * this.bobStrength;
    camera.position.set(this.position.x, PLAYER_EYE_HEIGHT + this.floorHeight + bobY, this.position.z);
    camera.rotation.order = 'YXZ';
    camera.rotation.y = this.yaw;
    camera.rotation.x = this.pitch;

    let swingProgress = 0;
    if (this.swingTime > 0) {
      this.swingTime = Math.max(0, this.swingTime - dt);
      swingProgress = 1 - this.swingTime / this.swingDuration;
    }
    const swing = computeViewmodelSwing(swingProgress);
    const idleBob = Math.sin(this.walkBobPhase * .5) * .015 * this.bobStrength;
    viewmodelRig.userData.isSwinging = this.swingTime > 0;
    const longTool = this.selectedTool === 'hoe' || this.selectedTool === 'shovel';
    const bucket = this.selectedTool === 'water_bucket';
    const pour = this.selectedTool==='feed_scoop'||bucket;
    const reach = this.selectedTool==='hand' ? 1.45 : longTool ? 1.22 : 1;
    const sway = Math.cos(this.walkBobPhase*.5) * .015 * this.bobStrength;
    const y = bucket ? -.16 : longTool ? -.24 : -.30;
    viewmodelRig.position.set(.34+sway, y+idleBob, -.60+swing.zOffset*reach);
    // Visible tool head is forward of the grip. Bucket tips inward instead of disappearing off screen.
    viewmodelRig.rotation.set((longTool?.22:.10)+swing.pitchOffset*reach, longTool?.30:.12, .03+swing.rollOffset*(pour?2.7:1.0));
    viewmodelRig.scale.setScalar(1.01);
  }

  private bindEvents(): void {
    window.addEventListener('keydown', (e) => {
      if (!this.inputEnabled) return;
      this.keys.add(e.code);
      if (/^Digit[1-5]$/.test(e.code)) {this.selectedTool=TOOL_ORDER[Number(e.code.slice(-1))-1];this.callbacks.onSelectTool(this.selectedTool);}
      if (e.code === 'KeyE' && !e.repeat) this.interaction();
    });

    window.addEventListener('blur', () => this.clearInput());
    window.addEventListener('keyup', (e) => {
      this.keys.delete(e.code);
    });

    document.addEventListener('pointerlockchange', () => {
      this.isPointerLocked = document.pointerLockElement === this.domElement;
      this.callbacks.onLockChange(this.isPointerLocked);
    });

    document.addEventListener('mousemove', (e) => {
      if (!this.inputEnabled) return;
      if (this.isPointerLocked) {
        this.yaw -= e.movementX * 0.0022;
        this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch - e.movementY * 0.0022));
      } else if (this.isDragging) {
        const dx = e.clientX - this.lastDragX;
        const dy = e.clientY - this.lastDragY;
        this.dragDistance+=Math.hypot(dx,dy);
        this.lastDragX = e.clientX;
        this.lastDragY = e.clientY;
        this.yaw -= dx * 0.004;
        this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch - dy * 0.004));
      }
    });

    this.domElement.addEventListener('mousedown', (e) => {
      if (!this.inputEnabled) return;
      if (e.button === 0 && this.isPointerLocked) {
        if (this.swingTime <= 0 && this.callbacks.onInteract()) this.triggerSwing();
      } else if (e.button === 0 && !this.isPointerLocked) {
        this.isDragging = true;
        this.dragDistance=0;
        this.lastDragX = e.clientX;
        this.lastDragY = e.clientY;
      }
    });

    window.addEventListener('mouseup', () => {
      if (this.isDragging && this.dragDistance<4) this.interaction();
      this.isDragging = false;
    });
    this.domElement.addEventListener('pointerdown', e=>{
      if(!this.inputEnabled || e.pointerType!=='touch')return;
      if(this.lookPointer!==null)return;
      e.preventDefault();this.lookPointer=e.pointerId;
      this.lastDragX=e.clientX;this.lastDragY=e.clientY;
      this.domElement.setPointerCapture(e.pointerId);
    });
    this.domElement.addEventListener('pointermove', e=>{
      if(e.pointerId!==this.lookPointer)return;
      this.yaw-=(e.clientX-this.lastDragX)*.005;
      this.pitch=Math.max(-1.25,Math.min(1.25,this.pitch-(e.clientY-this.lastDragY)*.005));
      this.lastDragX=e.clientX;this.lastDragY=e.clientY;
    });
    for(const type of ['pointerup','pointercancel'] as const)this.domElement.addEventListener(type,e=>{
      if(e.pointerId===this.lookPointer)this.lookPointer=null;
    });

    window.addEventListener(
      'wheel',
      (e) => {
        if (!this.inputEnabled || (e.target !== this.domElement && !this.isPointerLocked) || Math.abs(e.deltaY) < 8) return;
        const wheelIdx=(TOOL_ORDER.indexOf(this.selectedTool)+(e.deltaY>0?1:-1)+TOOL_ORDER.length)%TOOL_ORDER.length;
        this.selectedTool=TOOL_ORDER[wheelIdx];this.callbacks.onSelectTool(this.selectedTool);
      },
      { passive: true },
    );
  }
}
