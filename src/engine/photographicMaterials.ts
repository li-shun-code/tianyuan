import * as THREE from 'three';

/** Runtime surfaces are sourced locally from attribution-tracked, public-domain photographic PBR maps. */
export function createPhotoGround(
  name: 'pen_mud' | 'footpath' | 'road_concrete',
  repeatX: number,
  repeatY: number,
  tint: number,
  normalStrength: number,
): THREE.MeshStandardMaterial {
  const loader = new THREE.TextureLoader();
  const texture = (kind: string, color: boolean) => {
    const map = loader.load(`./textures/photographic/${name}_${kind}.jpg`);
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.repeat.set(repeatX, repeatY);
    map.anisotropy = 8;
    if (color) map.colorSpace = THREE.SRGBColorSpace;
    return map;
  };
  return new THREE.MeshStandardMaterial({
    color: tint,
    map: texture('diff', true),
    normalMap: texture('normal', false),
    normalScale: new THREE.Vector2(normalStrength, normalStrength),
    roughnessMap: texture('rough', false),
    roughness: 1,
    metalness: 0,
  });
}
