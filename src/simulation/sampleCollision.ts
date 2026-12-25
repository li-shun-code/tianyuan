import type { Vec2 } from './types';
import { LANDMARKS } from './worldInit';

/** Matching the model footprints in the first-phase courtyard and pigpen. */
interface Footprint { x: number; z: number; halfX: number; halfZ: number }
const SAMPLE_SOLIDS: readonly Footprint[] = [
  { x: -3.10, z: -8.4, halfX: 2.19, halfZ: .15 },
  { x: 3.10, z: -8.4, halfX: 2.19, halfZ: .15 },
  { x: -5.0, z: -10.64, halfX: .13, halfZ: 2.27 },
  { x: 5.0, z: -10.64, halfX: .13, halfZ: 2.27 },
  { x: 0, z: -13, halfX: 5.1, halfZ: .13 },
  { x: -8.8, z: -5.6, halfX: .16, halfZ: 4.1 },
  { x: -8.8, z: 4.65, halfX: .16, halfZ: 3.15 },
  { x: 8.8, z: -5.6, halfX: .16, halfZ: 4.1 },
  { x: 8.8, z: 4.65, halfX: .16, halfZ: 3.15 },
  { x: -5.45, z: 7.8, halfX: 3.35, halfZ: .16 },
  { x: 5.45, z: 7.8, halfX: 3.35, halfZ: .16 },
  { x: -14.5, z: -7.5, halfX: 4.05, halfZ: .08 },
  { x: -14.5, z: -.5, halfX: 4.05, halfZ: .08 },
  { x: -18.5, z: -4, halfX: .08, halfZ: 3.55 },
  { x: -10.5, z: -5.5, halfX: .08, halfZ: 2.05 },
  { ...LANDMARKS.pigTrough, halfX: .30, halfZ: .76 },
  { x: -18.28, z: -4.50, halfX: .14, halfZ: .14 },
  { x: -14.12, z: -4.50, halfX: .14, halfZ: .14 },
  { x: -18.28, z: -7.10, halfX: .14, halfZ: .14 },
  { x: -14.12, z: -7.10, halfX: .14, halfZ: .14 },
  { x: -16.20, z: -7.16, halfX: 2.19, halfZ: .065 },
  { ...LANDMARKS.feedBin, halfX: .67, halfZ: .47 },
  { ...LANDMARKS.well, halfX: .84, halfZ: .73 },
  {x:5.9,z:-7.2,halfX:.41,halfZ:.36},
  {x:-10.12,z:-1.24,halfX:.07,halfZ:.07},{x:-10.12,z:2.24,halfX:.07,halfZ:.07},
  {x:10.12,z:-1.24,halfX:.07,halfZ:.07},{x:10.6,z:2.3,halfX:.07,halfZ:.07},
  {x:-9.7,z:12.1,halfX:.07,halfZ:.07},{x:3.84,z:6.62,halfX:.07,halfZ:.07},
  { ...LANDMARKS.marketBox, halfX: .55,halfZ:.34 },
  { x:6.5,z:1.9,halfX:.77,halfZ:.89 },
  { x:-15.0,z:1.5,halfX:4.5,halfZ:.08 },
  { x:-15.0,z:9.5,halfX:4.5,halfZ:.08 },
  { x:-19.5,z:5.5,halfX:.08,halfZ:4 },
  { x:-10.5,z:7.5,halfX:.08,halfZ:2 },
  { ...LANDMARKS.cowTrough,halfX:.94,halfZ:.38 },
  { x:14,z:-7.2,halfX:3.5,halfZ:.08 },
  { x:14,z:-.8,halfX:3.5,halfZ:.08 },
  { x:17.5,z:-4,halfX:.08,halfZ:3.1 },
  { x:10.5,z:-5.2,halfX:.08,halfZ:2.0 },
  { x:16,z:-5.6,halfX:.90,halfZ:.73 },
  { x:16,z:.2,halfX:5,halfZ:.08 },
  { x:21.2,z:4.6,halfX:.08,halfZ:4.1 },
  { x:16,z:10.2,halfX:5,halfZ:.08 },
];

function intersects(p: Vec2, r: Footprint, radius: number): boolean {
  return Math.abs(p.x - r.x) < r.halfX + radius && Math.abs(p.z - r.z) < r.halfZ + radius;
}

/** Substeps prevent tunneling even during low FPS; each axis can slide past a solid edge. */
export function moveAroundSampleSolids(start: Vec2, target: Vec2, radius = .21): Vec2 {
  const steps = Math.max(1, Math.ceil(Math.hypot(target.x - start.x, target.z - start.z) / .09));
  const dx = (target.x - start.x) / steps;
  const dz = (target.z - start.z) / steps;
  const pos = { ...start };
  for (let i = 0; i < steps; i++) {
    for (const delta of [{ x: dx, z: 0 }, { x: 0, z: dz }]) {
      const next = { x: pos.x + delta.x, z: pos.z + delta.z };
      const blocked = SAMPLE_SOLIDS.some((r) => {
        if (!intersects(next, r, radius)) return false;
        if (!intersects(pos, r, radius)) return true;
        // Old saves might already be inside a footprint. Allow only movement toward its nearest exit.
        const depth = (p: Vec2) => Math.min(r.halfX + radius - Math.abs(p.x - r.x), r.halfZ + radius - Math.abs(p.z - r.z));
        return depth(next) >= depth(pos);
      });
      if (!blocked) Object.assign(pos, next);
    }
  }
  return pos;
}

