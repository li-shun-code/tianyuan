import * as THREE from 'three';
import { SSAOPass } from 'three/examples/jsm/postprocessing/SSAOPass.js';

/** SSAO's material override ignores alpha masks. Exclude cutout leaves, glass and sky
 * from that depth-only pass so their opaque quad shapes cannot create dark halos. */
export class NatureSSAOPass extends SSAOPass {
  constructor(scene: THREE.Scene, camera: THREE.Camera, width: number, height: number, samples: number) {
    super(scene, camera, width, height, samples);
    this.ssaoMaterial.fragmentShader = this.ssaoMaterial.fragmentShader.replace(
      'vec3( 1.0 - occlusion )', 'vec3( 1.0 - occlusion * 0.55 )',
    );
  }

  override renderOverride(
    renderer: THREE.WebGLRenderer,
    overrideMaterial: THREE.Material,
    target: THREE.WebGLRenderTarget,
    clearColor?: THREE.ColorRepresentation,
    clearAlpha?: number,
  ): void {
    const hidden: THREE.Object3D[] = [];
    this.scene.traverseVisible(node => {
      if (!(node instanceof THREE.Mesh)) return;
      const materials = Array.isArray(node.material) ? node.material : [node.material];
      if (materials.some(m => m.transparent || m.alphaTest > 0 || m instanceof THREE.ShaderMaterial)) {
        node.visible = false;
        hidden.push(node);
      }
    });
    try {
      super.renderOverride(renderer, overrideMaterial, target, clearColor, clearAlpha);
    } finally {
      hidden.forEach(node => { node.visible = true; });
    }
  }
}
