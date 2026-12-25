import { describe, expect, it } from 'vitest';
import { clampPlayerMovement, computeViewmodelSwing } from '../src/player/fpsController';
import { COURTYARD_BOUNDS } from '../src/simulation/worldInit';

describe('First-Person Controller & Viewmodel Physics', () => {
  it('clamps player position inside world bounds, allows walking into farmhouse interior, and blocks solid walls', () => {
    const outsideFar = clampPlayerMovement({ x: 99, z: -99 });
    expect(outsideFar.x).toBeLessThanOrEqual(COURTYARD_BOUNDS.maxX);
    expect(outsideFar.z).toBeGreaterThanOrEqual(COURTYARD_BOUNDS.minZ);

    // Walking straight through the open front doorway into the 3-bay farmhouse hall is allowed
    const insideHall = clampPlayerMovement({ x: 0, z: -10.2 });
    expect(insideHall.x).toBeCloseTo(0, 3);
    expect(insideHall.z).toBeCloseTo(-10.2, 3);

    // Attempting to walk through a solid front wall pier is blocked
    const solidWall = clampPlayerMovement({ x: -3.0, z: -8.25 });
    expect(solidWall.z).toBeGreaterThanOrEqual(-8.05);
  });

  it('computes smooth swing arc for first-person tool usage animation', () => {
    const rest = computeViewmodelSwing(0);
    const mid = computeViewmodelSwing(0.5);
    const end = computeViewmodelSwing(1.0);
    expect(rest.pitchOffset).toBeCloseTo(0, 5);
    expect(Math.abs(mid.pitchOffset)).toBeGreaterThan(0.2);
    expect(end.pitchOffset).toBeCloseTo(0, 5);
  });
});
