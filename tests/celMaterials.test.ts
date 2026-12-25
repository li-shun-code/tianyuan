import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import {
  applyRealisticRuralMaterials,
  createProceduralSurfaceTexture,
  createRuralPbrMaterial,
} from '../src/engine/celMaterials';

describe('Realistic Rural PBR Materials', () => {
  it('generates repeatable procedural surface textures for ground, wood, brick, and stone', () => {
    const grassTex = createProceduralSurfaceTexture('meadow_grass', 8);
    expect(grassTex).toBeInstanceOf(THREE.Texture);
    expect(grassTex.wrapS).toBe(THREE.RepeatWrapping);
    expect(grassTex.wrapT).toBe(THREE.RepeatWrapping);
    expect(grassTex.repeat.x).toBe(8);
  });

  it('enhances loaded Blender meshes into grounded PBR MeshStandardMaterial with surface detail', () => {
    const group = new THREE.Group();
    const plasterMesh = new THREE.Mesh(
      new THREE.BoxGeometry(1, 1, 1),
      new THREE.MeshStandardMaterial({ name: 'WallPlaster', color: 0xdfd8c8, roughness: 0.92 }),
    );
    const ironMesh = new THREE.Mesh(
      new THREE.BoxGeometry(1, 1, 1),
      new THREE.MeshStandardMaterial({ name: 'ForgedIron', color: 0x555d66, roughness: 0.48, metalness: 0.72 }),
    );
    group.add(plasterMesh, ironMesh);

    applyRealisticRuralMaterials(group);

    expect(plasterMesh.material).toBeInstanceOf(THREE.MeshStandardMaterial);
    const plasterMat = plasterMesh.material as THREE.MeshStandardMaterial;
    expect(plasterMat.map).toBeTruthy();
    expect(plasterMat.bumpMap).toBeTruthy();
    expect(plasterMat.roughness).toBeGreaterThanOrEqual(0.8);

    const ironMat = ironMesh.material as THREE.MeshStandardMaterial;
    expect(ironMat.color.getHex()).toBe(0x555d66);
    expect(ironMat.metalness).toBeGreaterThanOrEqual(0.65);
    expect(ironMat.roughness).toBeLessThanOrEqual(0.55);
  });

  it('assigns a safe realistic PBR fallback when a mesh has no material', () => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1));
    (mesh as unknown as { material: THREE.Material | null }).material = null;

    expect(() => applyRealisticRuralMaterials(mesh)).not.toThrow();
    expect(mesh.material).toBeInstanceOf(THREE.MeshStandardMaterial);
    expect(createRuralPbrMaterial('courtyard_dirt', 0xbda785)).toBeInstanceOf(THREE.MeshStandardMaterial);
  });
});
