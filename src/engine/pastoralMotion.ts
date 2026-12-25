import * as THREE from 'three';
import type { AnimalEntity, Species } from '../simulation/types';

export const AUTHORED_ANIMALS = new Set(['pig', 'dog', 'cow', 'chicken', 'duck', 'goose', 'cat']);
export type PastoralClip = 'Idle' | 'Walk' | 'Eat' | 'Rest' | 'Pet' | 'Swim';

/** A gait cycle has one known world-space stride; stationary states never advance it. */
export function choosePastoralClip(behavior: AnimalEntity['behavior'], distance: number): PastoralClip {
  if (behavior === 'swimming') return 'Swim';
  if (behavior === 'eating') return 'Eat';
  if (behavior === 'sleeping') return 'Rest';
  if (behavior === 'affection') return 'Pet';
  return distance > 0.0004 ? 'Walk' : 'Idle';
}

export function gaitRate(species: Species, distance: number, dt: number): number {
  // Authored pig walk travels 1 m/s in place; the normalized dog walk is slower.
  const nominalSpeed: Record<Species, number> = { pig:.922,dog:.90,cow:1.1,chicken:.70,duck:.60,goose:.85,cat:.85 };
  return dt > 0 ? Math.min(3.2, distance / dt / nominalSpeed[species]) : 0;
}

/** Each instance has its own cloned skeleton, mixer, active pose and measured travel. */
export class PastoralMotion {
  readonly mixer: THREE.AnimationMixer;
  private previousPosition: THREE.Vector2;
  private current?: THREE.AnimationAction;
  private currentName?: PastoralClip;
  private readonly actions = new Map<string, THREE.AnimationAction>();

  constructor(private readonly model: THREE.Group, clips: THREE.AnimationClip[], animal: AnimalEntity) {
    this.mixer = new THREE.AnimationMixer(model);
    for (const clip of clips) this.actions.set(clip.name, this.mixer.clipAction(clip));
    this.previousPosition = new THREE.Vector2(animal.position.x, animal.position.z);
    this.model.position.set(animal.position.x, 0, animal.position.z);
    this.model.rotation.y = animal.heading + Math.PI;
  }

  update(animal: AnimalEntity, dt: number): void {
    const distance = Math.hypot(this.previousPosition.x-animal.position.x,this.previousPosition.y-animal.position.z);
    this.previousPosition.set(animal.position.x, animal.position.z);
    const desired = choosePastoralClip(animal.behavior, distance);
    if (desired !== this.currentName) {
      const next = this.actions.get(desired);
      if (next) {
        next.reset().setEffectiveWeight(1).setEffectiveTimeScale(1).play();
        if (this.current) this.current.crossFadeTo(next, 0.16, false);
        this.current = next;
        this.currentName = desired;
      }
    }
    if (this.currentName === 'Walk') {
      this.current?.setEffectiveTimeScale(gaitRate(animal.species, distance, dt));
    }
    this.mixer.update(dt);
    const swimming = animal.behavior==='swimming';
    const y=swimming ? (animal.species==='goose' ? -.15 : -.095) : 0;
    this.model.position.set(animal.position.x,THREE.MathUtils.lerp(this.model.position.y,y,Math.min(1,dt*8)),animal.position.z);
    // Blender's positive Y nose exports facing glTF negative Z.
    const target = animal.heading + Math.PI;
    const turn = Math.atan2(Math.sin(target - this.model.rotation.y), Math.cos(target - this.model.rotation.y));
    this.model.rotation.y += turn * Math.min(1, dt * 12);
  }
}

