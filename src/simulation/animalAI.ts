import { moveAroundSampleSolids } from './sampleCollision';
import type { AnimalEntity, Vec2, WorldState } from './types';
import { CHICKEN_ZONE, COURTYARD_BOUNDS, LANDMARKS, PASTURE_ZONE, PIGPEN_ZONE, POND_ZONE } from './worldInit';

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

function moveToward(pos: Vec2, target: Vec2, speed: number, dt: number): { pos: Vec2; heading: number; arrived: boolean } {
  const dx = target.x - pos.x;
  const dz = target.z - pos.z;
  const dist = Math.hypot(dx, dz);
  if (dist < 0.05) {
    return { pos: { ...pos }, heading: Math.atan2(dx, dz), arrived: true };
  }
  const step = Math.min(dist, speed * dt);
  return {
    pos: {
      x: pos.x + (dx / dist) * step,
      z: pos.z + (dz / dist) * step,
    },
    heading: Math.atan2(dx, dz),
    arrived: dist - step < 0.25,
  };
}

function clampToCourtyard(pos: Vec2): Vec2 {
  const x = clamp(pos.x, COURTYARD_BOUNDS.minX + 0.8, COURTYARD_BOUNDS.maxX - 0.8);
  let z = clamp(pos.z, COURTYARD_BOUNDS.minZ + 0.8, COURTYARD_BOUNDS.maxZ - 0.8);
  if (x > -5.4 && x < 5.4 && z > -13.6 && z < -6.2) {
    z = -6.1;
  }
  return { x, z };
}

function clampDogToYard(pos: Vec2): Vec2 {
  const p = clampToCourtyard(pos);
  // The dog stays around the outdoor courtyard, rather than teleporting inside the farmhouse.
  return { x: clamp(p.x, -8.35, 8.35), z: clamp(p.z, -6.25, 7.35) };
}

function clampToPigpen(pos: Vec2): Vec2 {
  return {
    x: clamp(pos.x, PIGPEN_ZONE.minX + .75, LANDMARKS.pigTrough.x - .89),
    z: clamp(pos.z, PIGPEN_ZONE.minZ + 0.6, PIGPEN_ZONE.maxZ - 0.6),
  };
}

const SHELTER_POSTS = [
  { x: -18.28, z: -4.50 },
  { x: -14.12, z: -4.50 },
  { x: -18.28, z: -7.10 },
  { x: -14.12, z: -7.10 },
] as const;

/** Route around the authored shed posts before taking the normal short movement step. */
function pigWaypoint(pos: Vec2, target: Vec2): Vec2 {
  const dx = target.x - pos.x, dz = target.z - pos.z;
  const length = Math.hypot(dx, dz);
  if (length < .2) return target;
  const ux = dx / length, uz = dz / length;
  for (const post of SHELTER_POSTS) {
    const px = post.x - pos.x, pz = post.z - pos.z;
    const along = px * ux + pz * uz;
    if (along <= 0 || along >= length || Math.abs(px * uz - pz * ux) >= .85) continue;
    const candidates = [-1, 1].map((side) => clampToPigpen({
      x: post.x + ux * .38 + side * -uz * 1.06,
      z: post.z + uz * .38 + side * ux * 1.06,
    }));
    return candidates.sort((a,b) => 
      (Math.hypot(pos.x-a.x, pos.z-a.z) + Math.hypot(target.x-a.x, target.z-a.z)) -
      (Math.hypot(pos.x-b.x, pos.z-b.z) + Math.hypot(target.x-b.x, target.z-b.z))
    )[0];
  }
  return target;
}

function clampToPasture(pos: Vec2): Vec2 {
  return {
    x: clamp(pos.x, PASTURE_ZONE.minX + 0.8, PASTURE_ZONE.maxX - 0.8),
    z: clamp(pos.z, PASTURE_ZONE.minZ + 0.8, PASTURE_ZONE.maxZ - 0.8),
  };
}

export function tickAnimals(state: WorldState, dtSeconds: number, rng: () => number = Math.random): WorldState {
  const dt = Math.max(0, Math.min(dtSeconds, 2.0));
  let troughFeed = state.troughFeed;
  let troughWater = state.troughWater;
  let cowTroughFeed = state.cowTroughFeed;
  let scatteredGrain = state.scatteredGrain;
  let chickenGrain = state.chickenGrain;
  let petBowlFeed = state.petBowlFeed;
  let nextSeq = state.nextEntitySeq;
  const manurePiles = [...state.manurePiles];
  const duckEggs = [...state.duckEggs];

  const targetHygiene = clamp(100 - manurePiles.length * 22, 10, 100);
  const pigpenHygiene =
    state.pigpenHygiene > targetHygiene
      ? Math.max(targetHygiene, state.pigpenHygiene - dt * 12)
      : Math.min(targetHygiene, state.pigpenHygiene + dt * 8);

  const animals: AnimalEntity[] = state.animals.map((raw) => {
    const a: AnimalEntity = {
      ...raw,
      position: { ...raw.position },
      petCooldown: Math.max(0, raw.petCooldown - dt),
      stateTimer: Math.max(0, raw.stateTimer - dt),
      hunger: clamp(raw.hunger + dt * 0.45, 0, 100),
    };

    if (a.behavior === 'affection') {
      if (a.stateTimer <= 0) a.behavior = 'idle';
      return a;
    }

    if (a.species === 'pig') {
      if (pigpenHygiene < 40 || troughWater < 7) {
        a.mood = clamp(a.mood - dt * 1.4, 0, 100);
      } else {
        a.mood = clamp(a.mood + dt * 0.2, 0, 100);
      }

      if (a.behavior === 'sleeping') {
        if (a.stateTimer <= 0 || a.hunger > 55) {
          a.behavior = 'wander';
          a.stateTimer = 4;
        }
        return a;
      }

      if (a.behavior === 'eating') {
        if (troughFeed > 0 && a.hunger > 15) {
          const bite = Math.min(troughFeed, dt * 5.8);
          troughFeed = clamp(troughFeed - bite, 0, 100);
          // Drinking alongside feed consumption is separate from the stored grain level.
          troughWater = clamp(troughWater - dt * .36, 0, 100);
          a.hunger = clamp(a.hunger - bite * 1.4, 0, 100);
          a.mood = clamp(a.mood + dt * 2.5, 0, 100);
        } else {
          a.behavior = a.hunger <= 20 ? 'sleeping' : 'wander';
          a.stateTimer = a.behavior === 'sleeping' ? 10 : 4;
          if (manurePiles.length < 6 && rng() < 0.25) {
            manurePiles.push({
              id: `manure_${nextSeq++}`,
              position: clampToPigpen({
                x: a.position.x + (rng() - 0.5) * 1.2,
                z: a.position.z + (rng() - 0.5) * 1.2,
              }),
            });
          }
        }
        return a;
      }

      if (a.hunger > 50 && troughFeed > 0) {
        a.behavior = 'moving_to_target';
        const lane = a.id.endsWith('1') ? -.48 : .48;
        const target = { x: LANDMARKS.pigTrough.x - .92, z: LANDMARKS.pigTrough.z + lane };
        const moved = moveToward(a.position, pigWaypoint(a.position, target), .92, dt);
        a.position = clampToPigpen(moveAroundSampleSolids(a.position, moved.pos, .57));
        a.heading = moved.heading;
        if (Math.hypot(target.x - a.position.x, target.z - a.position.z) < .17) {
          a.position = target;
          a.heading = Math.PI / 2;
          a.behavior = 'eating';
          a.stateTimer = 5;
        }
        return a;
      }

      if (!a.targetPos || a.stateTimer <= 0) {
        a.behavior = 'wander';
        a.targetPos = clampToPigpen({
          x: PIGPEN_ZONE.minX + 1 + rng() * (PIGPEN_ZONE.maxX - PIGPEN_ZONE.minX - 2),
          z: PIGPEN_ZONE.minZ + 1 + rng() * (PIGPEN_ZONE.maxZ - PIGPEN_ZONE.minZ - 2),
        });
        a.stateTimer = 4 + rng() * 4;
      }
      const moved = moveToward(a.position, pigWaypoint(a.position, a.targetPos), .9, dt);
      a.position = clampToPigpen(moveAroundSampleSolids(a.position, moved.pos, .57));
      a.heading = moved.heading;
      return a;
    }

    if (a.species === 'chicken') {
      if (a.hunger < 48 && duckEggs.length < 10) {
        a.eggTimer = Math.max(0, a.eggTimer - dt);
        if (a.eggTimer <= 0) {
          duckEggs.push({
            id: `egg_${nextSeq++}`,
            kind: 'chicken',
            position: clampToCourtyard({ x: a.position.x + 0.25, z: a.position.z }),
          });
          a.eggTimer = 40;
        }
      }
      if (a.hunger > 40 && chickenGrain > 0) {
        a.behavior = 'moving_to_target';
        const target={x:LANDMARKS.chickenFeeder.x+.40,z:LANDMARKS.chickenFeeder.z+(a.id.endsWith('1')?-.15:.15)};
        const moved = moveToward(a.position, target, 1.35, dt);
        a.position = clampToCourtyard(moved.pos);
        a.heading = moved.heading;
        if (moved.arrived) {
          a.behavior = 'eating';
          a.heading=-Math.PI/2;
          const peck = Math.min(chickenGrain, dt * 8);
          chickenGrain = clamp(chickenGrain - peck, 0, 100);
          a.hunger = clamp(a.hunger - peck * 1.6, 0, 100);
        }
        return a;
      }
      if (!a.targetPos || a.stateTimer <= 0) {
        a.behavior = 'wander';
        a.targetPos = {
          x: CHICKEN_ZONE.minX + 0.8 + rng() * (CHICKEN_ZONE.maxX - CHICKEN_ZONE.minX - 1.6),
          z: CHICKEN_ZONE.minZ + 0.8 + rng() * (CHICKEN_ZONE.maxZ - CHICKEN_ZONE.minZ - 1.6),
        };
        a.stateTimer = 3 + rng() * 3;
      }
      const moved = moveToward(a.position, a.targetPos, 1.35, dt);
      a.position = clampToCourtyard(moveAroundSampleSolids(a.position,moved.pos,.14));
      a.heading = moved.heading;
      return a;
    }

    if (a.species === 'duck' || a.species === 'goose') {
      const eggKind = a.species === 'goose' ? 'goose' : 'duck';
      if (a.hunger < 45 && duckEggs.length < 10) {
        a.eggTimer = Math.max(0, a.eggTimer - dt);
        if (a.eggTimer <= 0) {
          const angle = rng() * Math.PI * 2;
          duckEggs.push({
            id: `egg_${nextSeq++}`,
            kind: eggKind,
            position: {
              x: POND_ZONE.centerX + Math.cos(angle) * (POND_ZONE.radius + 0.55),
              z: POND_ZONE.centerZ + Math.sin(angle) * (POND_ZONE.radius + 0.55),
            },
          });
          a.eggTimer = 45;
        }
      }

      if (a.hunger > 40 && scatteredGrain > 0) {
        // Every duck/goose approaches a separate point on the wide feeding stone rather than stacking.
        const lane = ({duck_1:[.37,-.45],duck_2:[.37,.40],duck_3:[-.38,-.27],goose_1:[-.48,.40],goose_2:[.15,.70]} as Record<string,number[]>)[a.id]??[0,0];
        const target={x:LANDMARKS.duckBank.x+lane[0],z:LANDMARKS.duckBank.z+lane[1]};
        const wasInWater=Math.hypot(a.position.x-POND_ZONE.centerX,a.position.z-POND_ZONE.centerZ)<POND_ZONE.radius-.15;
        const moved = moveToward(a.position,target,wasInWater?1.15:1.35,dt);
        a.position = clampToCourtyard(moved.pos);
        a.heading = moved.heading;
        a.behavior = Math.hypot(a.position.x-POND_ZONE.centerX,a.position.z-POND_ZONE.centerZ)<POND_ZONE.radius-.15?'swimming':'moving_to_target';
        if (moved.arrived) {
          a.heading=Math.atan2(LANDMARKS.duckBank.x-a.position.x,LANDMARKS.duckBank.z-a.position.z);
          a.behavior = 'eating';
          const peck = Math.min(scatteredGrain, dt * 10);
          scatteredGrain = clamp(scatteredGrain - peck, 0, 100);
          a.hunger = clamp(a.hunger - peck * 1.5, 0, 100);
          a.mood = clamp(a.mood + dt * 2, 0, 100);
        }
        return a;
      }

      if (!a.targetPos || a.stateTimer <= 0) {
        const goSwim = rng() < (a.species === 'duck' ? 0.65 : 0.45);
        const angle = rng() * Math.PI * 2;
        const r = goSwim ? rng() * (POND_ZONE.radius - 0.6) : POND_ZONE.radius + .40+rng()*.36;
        a.targetPos = clampToCourtyard({
          x: clamp(POND_ZONE.centerX + Math.cos(angle)*r,11.2,20.75),
          z: clamp(POND_ZONE.centerZ + Math.sin(angle)*r,.70,9.72),
        });
        a.behavior = goSwim ? 'swimming' : a.species === 'goose' ? 'patrol' : 'wander';
        a.stateTimer = 4 + rng() * 4;
      }
      const moved = moveToward(a.position, a.targetPos, a.behavior === 'swimming' ? 1.0 : 1.2, dt);
      a.position = clampToCourtyard(moved.pos);
      a.heading = moved.heading;
      const distPond = Math.hypot(a.position.x - POND_ZONE.centerX, a.position.z - POND_ZONE.centerZ);
      a.behavior = distPond < POND_ZONE.radius - 0.2 ? 'swimming' : a.species === 'goose' ? 'patrol' : 'wander';
      return a;
    }

    if (a.species === 'cow') {
      a.eggTimer = Math.max(0, a.eggTimer - dt);
      if (a.hunger > 45 && cowTroughFeed > 0) {
        a.behavior = 'moving_to_target';
        const target={x:LANDMARKS.cowTrough.x-1.30,z:LANDMARKS.cowTrough.z};
        const moved = moveToward(a.position, target, 1.1, dt);
        a.position = clampToPasture(moved.pos);
        a.heading = moved.heading;
        if (moved.arrived) {
          a.behavior = 'eating';
          a.heading=Math.PI/2;
          const bite = Math.min(cowTroughFeed, dt * 12);
          cowTroughFeed = clamp(cowTroughFeed - bite, 0, 100);
          a.hunger = clamp(a.hunger - bite * 1.5, 0, 100);
          a.mood = clamp(a.mood + dt * 2, 0, 100);
        }
        return a;
      }
      if (!a.targetPos || a.stateTimer <= 0) {
        a.behavior = rng() < 0.35 ? 'idle' : 'wander';
        a.targetPos = clampToPasture({
          x: PASTURE_ZONE.minX + 1 + rng() * (PASTURE_ZONE.maxX - PASTURE_ZONE.minX - 2),
          z: PASTURE_ZONE.minZ + 1 + rng() * (PASTURE_ZONE.maxZ - PASTURE_ZONE.minZ - 2),
        });
        a.stateTimer = 5 + rng() * 5;
      }
      if (a.behavior === 'wander') {
        const moved = moveToward(a.position, a.targetPos, 0.75, dt);
        a.position = clampToPasture(moveAroundSampleSolids(a.position,moved.pos,.43));
        a.heading = moved.heading;
      }
      return a;
    }

    if (a.species === 'cat') {
      if (a.hunger > 55 && petBowlFeed > 0) {
        const moved = moveToward(a.position, LANDMARKS.petBowl, 1.8, dt);
        a.position = clampToCourtyard(moved.pos);
        a.heading = moved.heading;
        if (moved.arrived) {
          a.behavior = 'eating';
          const bite = Math.min(petBowlFeed, dt * 10);
          petBowlFeed = clamp(petBowlFeed - bite, 0, 100);
          a.hunger = clamp(a.hunger - bite * 1.6, 0, 100);
        } else {
          a.behavior = 'moving_to_target';
        }
        return a;
      }

      if (a.stateTimer <= 0) {
        const roll = rng();
        if (roll < 0.45) {
          a.behavior = 'sleeping';
          a.stateTimer = 7;
        } else if (roll < 0.7) {
          a.behavior = 'mousing';
          a.targetPos = clampToCourtyard({ x: -1 + rng() * 6, z: -4.5 + rng() * 5 });
          a.stateTimer = 4;
        } else {
          a.behavior = 'wander';
          a.targetPos = clampToCourtyard({ x: -2 + rng() * 7, z: -5 + rng() * 6 });
          a.stateTimer = 5;
        }
      }
      if ((a.behavior === 'wander' || a.behavior === 'mousing') && a.targetPos) {
        const moved = moveToward(a.position, a.targetPos, a.behavior === 'mousing' ? 2.1 : 1.0, dt);
        a.position = clampToCourtyard(moveAroundSampleSolids(a.position,moved.pos,.12));
        a.heading = moved.heading;
      }
      return a;
    }

    // Dog
    if (a.hunger > 60 && petBowlFeed > 0) {
      const moved = moveToward(a.position, LANDMARKS.petBowl, 2.2, dt);
      a.position = clampDogToYard(moveAroundSampleSolids(a.position, moved.pos, .22));
      a.heading = moved.heading;
      if (moved.arrived) {
        a.behavior = 'eating';
        const bite = Math.min(petBowlFeed, dt * 12);
        petBowlFeed = clamp(petBowlFeed - bite, 0, 100);
        a.hunger = clamp(a.hunger - bite * 1.5, 0, 100);
      } else {
        a.behavior = 'moving_to_target';
      }
      return a;
    }

    const playerDist = Math.hypot(
      state.player.position.x - a.position.x,
      state.player.position.z - a.position.z,
    );
    if (playerDist > 2.2 && playerDist < 8.5) {
      a.behavior = 'following';
      const moved = moveToward(a.position, state.player.position, 2.5, dt);
      a.position = clampDogToYard(moveAroundSampleSolids(a.position, moved.pos, .22));
      a.heading = moved.heading;
      return a;
    }

    if (playerDist <= 2.2) {
      a.behavior = 'idle';
      a.heading = Math.atan2(state.player.position.x - a.position.x, state.player.position.z - a.position.z);
      a.targetPos = undefined;
      a.stateTimer = 2;
      return a;
    }

    if (!a.targetPos || a.stateTimer <= 0) {
      a.behavior = 'patrol';
      a.targetPos = clampDogToYard({ x: -2 + rng() * 8, z: -3 + rng() * 12 });
      a.stateTimer = 5 + rng() * 4;
    }
    const moved = moveToward(a.position, a.targetPos, 1.5, dt);
    a.position = clampDogToYard(moveAroundSampleSolids(a.position, moved.pos, .22));
    a.heading = moved.heading;
    return a;
  });

  return {
    ...state,
    troughFeed,
    troughWater,
    cowTroughFeed,
    scatteredGrain,
    chickenGrain,
    petBowlFeed,
    pigpenHygiene,
    manurePiles,
    duckEggs,
    animals,
    nextEntitySeq: nextSeq,
  };
}
