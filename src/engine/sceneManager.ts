import * as THREE from 'three';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { PastoralMotion, AUTHORED_ANIMALS } from './pastoralMotion';
import { ChoreAudio } from './choreAudio';
import { Water } from 'three/examples/jsm/objects/Water.js';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { NatureSSAOPass } from './natureAO';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import type { ChoreAction, ChoreResult, ToolId, WorldState } from '../simulation/types';
import { GROWTH_DAYS } from '../simulation/farmCycle';
import { computeAtmospherePalette } from '../simulation/clockWeather';
import { CHICKEN_ZONE, LANDMARKS, PASTURE_ZONE, PIGPEN_ZONE, POND_ZONE } from '../simulation/worldInit';
import {
  applyRealisticRuralMaterials,
  createFeatheredRectAlpha,
  createProceduralSurfaceTexture,
  createRuralPbrMaterial,
  createSoftContactShadowTexture,
} from './celMaterials';
import { createPhotoGround } from './photographicMaterials';
import { INTERACT_REACH } from '../player/fpsController';

interface Particle {
  mesh: THREE.Mesh;
  vel: THREE.Vector3;
  life: number;
  billboard?: boolean;
}

export class SceneManager {
  public readonly scene: THREE.Scene;
  public readonly camera: THREE.PerspectiveCamera;
  public readonly renderer: THREE.WebGLRenderer;
  public readonly viewmodelRig: THREE.Group;

  private readonly loader = new GLTFLoader();
  private readonly templates = new Map<string, THREE.Group>();
  private readonly clips = new Map<string, THREE.AnimationClip[]>();
  private readonly motions = new Map<string, PastoralMotion>();
  private readonly animalContactShadows = new Map<string, THREE.Mesh>();
  private readonly audio = new ChoreAudio();
  private readonly occluders: THREE.Object3D[] = [];
  private actionPoint?: THREE.Vector3;
  private grainFeedback?: { delay: number; target: THREE.Vector3; refill: boolean };
  private readonly grainMat = new THREE.MeshStandardMaterial({ color: 0xe4b25d, roughness: .9 });
  private readonly grainGeo = new THREE.SphereGeometry(.025, 7, 5);
  private readonly interactables: THREE.Object3D[] = [];
  private readonly raycaster = new THREE.Raycaster();

  private readonly animalMeshes = new Map<string, THREE.Group>();
  private readonly manureMeshes = new Map<string, THREE.Object3D>();
  private readonly eggMeshes = new Map<string, THREE.Object3D>();
  private readonly soilMeshes = new Map<string, THREE.Group>();
  private readonly cropMeshes = new Map<string, THREE.Group>();
  private chickenGrainMesh!: THREE.Mesh;
  private readonly toolMeshes = new Map<ToolId, THREE.Group>();

  private sunLight!: THREE.DirectionalLight;
  private bounceLight!: THREE.DirectionalLight;
  private hemiLight!: THREE.HemisphereLight;
  private skyMat!: THREE.ShaderMaterial;
  private contactShadowTex!: THREE.Texture;
  private skyEnvTex!: THREE.Texture;
  private hasPhotoSky = false;
  private composer: EffectComposer | null = null;
  private pondWater!: Water;
  private pondWaterBump!: THREE.Texture;
  private troughGrainMesh!: THREE.Mesh;
  private cowGrainMesh!: THREE.Mesh;
  private petGrainMesh!: THREE.Mesh;
  private scatteredGrainMesh!: THREE.Mesh;
  private rainLines!: THREE.LineSegments;
  private rainDrops: { x:number; y:number; z:number; speed:number; length:number }[] = [];
  private wetness=0;
  private readonly wetGround: { material:THREE.MeshStandardMaterial; base:THREE.Color; roughness:number }[] = [];
  private readonly indoorLights: {light:THREE.PointLight; power:number}[] = [];
  private readonly porchGlow: THREE.MeshStandardMaterial[] = [];
  private atmosphereReady=false;
  private particles: Particle[] = [];
  private elapsed = 0;

  constructor(container: HTMLElement) {
    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(0xcbdce8, 0.0075);

    this.camera = new THREE.PerspectiveCamera(64, window.innerWidth / window.innerHeight, 0.08, 220);
    this.viewmodelRig = new THREE.Group();
    this.camera.add(this.viewmodelRig);
    this.scene.add(this.camera);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, matchMedia('(pointer: coarse)').matches ? 1.55 : 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = .95;

    container.appendChild(this.renderer.domElement);
    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
      if (this.composer) {
        this.composer.setSize(window.innerWidth, window.innerHeight);
      }
    });

    this.contactShadowTex = createSoftContactShadowTexture();
    this.bakeSkyEnvironment();
    this.buildSkyAndLights();
    this.buildTerrainAndPond();
    this.buildRainSystem();
    this.setupPostProcessing();
  }

  private setupPostProcessing(): void {
    try {
      const w = window.innerWidth;
      const h = window.innerHeight;
      const composer = new EffectComposer(this.renderer);
      composer.addPass(new RenderPass(this.scene, this.camera));
      const ssao = new NatureSSAOPass(this.scene, this.camera, w, h, matchMedia('(pointer: coarse)').matches ? 16 : 24);
      // SSAOPass compares normalized depth; the near-zero threshold represents centimetres, not metres.
      ssao.kernelRadius = .43;
      ssao.minDistance = .00012;
      ssao.maxDistance = .003;
      composer.addPass(ssao);
      composer.addPass(new OutputPass());
      this.composer = composer;
    } catch {
      this.composer = null;
    }
  }

  public async loadAllAssets(onProgress?: (loaded: number, total: number) => void): Promise<void> {
    let loaded = 0;
    try {
      const hdr = await new RGBELoader().loadAsync('./textures/photographic/clear_sky.hdr');
      hdr.mapping = THREE.EquirectangularReflectionMapping;
      this.skyMat.uniforms.uPhotoSky.value = hdr;
      this.hasPhotoSky = true;
      const generator = new THREE.PMREMGenerator(this.renderer);
      const baked = generator.fromEquirectangular(hdr);
      this.skyEnvTex = baked.texture;
      this.scene.environment = this.skyEnvTex;
      this.scene.environmentIntensity = .44;
      generator.dispose();
    } catch (err) {
      console.warn('Real sky unavailable; using the existing dynamic sky', err);
    }
    const ids = [
      'farmhouse',
      'pigpen_fence',
      'feed_bin',
      'pig_trough',
      'well',
      'compost_pit',
      'pet_bowl',
      'tree_pastoral',
      'bamboo_rural',
      'meadow_patch',
      'manure_pile',
      'duck_egg',
      'tool_hand',
      'tool_feed_scoop',
      'tool_shovel',
      'tool_water_bucket',
      'tool_hoe',
      'animal_pig',
      'animal_chicken',
      'animal_duck',
      'animal_goose',
      'animal_cow',
      'animal_cat',
      'animal_dog',
      'courtyard_pottery',
      'pig_shelter',
      'porch_decor',
      'coop_real', 'pond_reeds', 'pond_rock', 'woodland_tree', 'hay_bale',
      'electric_tricycle', 'cabbage_crop', 'village_house', 'market_box', 'valley_terrain', 'rice_clump',
      'drying_corn', 'drying_chili', 'woodland_pine', 'soil_bed', 'firewood_stack',
      'sign_pig','sign_cow','sign_chicken','sign_pond','sign_garden','sign_market',
      'farm_paving','courtyard_shell','garden_trellis','grass_tuft',
    ];

    await Promise.all(
      ids.map(async (id) => {
        try {
          const gltf = await this.loader.loadAsync(`./models/${id}.glb`);
          const root = gltf.scene;
          applyRealisticRuralMaterials(root);
          root.traverse((n) => {
            if (!(n instanceof THREE.Mesh)) return;
            const mats = Array.isArray(n.material) ? n.material : [n.material];
            for (const m of mats) {
              if (!(m instanceof THREE.MeshStandardMaterial)) continue;
              const nm = (m.name ?? '').toLowerCase();
              if (
                nm.includes('glass') ||
                nm.includes('glazed') ||
                nm.includes('polished') ||
                nm.includes('marble') ||
                nm.includes('steel') ||
                nm.includes('chrome') ||
                nm.includes('solar') ||
                nm.includes('brass') ||
                nm.includes('bronze')
              ) {
                m.envMap = this.skyEnvTex;
                // The actual balcony panes show the interior/sky, not a solid painted blue block.
                if (nm.includes('balconyglass') || nm.includes('modernwindowglass')) {
                  m.transparent = true;
                  m.opacity = nm.includes('balcony') ? .35 : .55;
                  m.depthWrite = false;
                }
                m.needsUpdate = true;
              }
            }
          });
          this.templates.set(id, root);
          if (gltf.animations.length) this.clips.set(id, gltf.animations);
        } catch (error) {
          console.error('Failed to load asset', id, error);
          const fallback = new THREE.Group();
          const box = new THREE.Mesh(
            new THREE.BoxGeometry(0.6, 0.6, 0.6),
            createRuralPbrMaterial('wood_grain', 0x8b6a48),
          );
          box.position.y = 0.3;
          fallback.add(box);
          this.templates.set(id, fallback);
        } finally { onProgress?.(++loaded, ids.length); }
      }),
    );

    this.scene.add(this.cloneAsset('valley_terrain'));
    const paving = this.cloneAsset('farm_paving');
    this.scene.add(paving);
    paving.traverse(node => { if (node instanceof THREE.Mesh) node.castShadow = false; });
    paving.traverse(node => {
      if (!(node instanceof THREE.Mesh)) return;
      const materials = Array.isArray(node.material) ? node.material : [node.material];
      for (const m of materials) if (m instanceof THREE.MeshStandardMaterial) this.trackWetGround(m);
    });
    const shell = this.cloneAsset('courtyard_shell');
    this.scene.add(shell);
    this.occluders.push(shell);
    shell.traverse(node => {
      if (!(node instanceof THREE.Mesh)) return;
      const materials = Array.isArray(node.material) ? node.material : [node.material];
      for (const m of materials) {
        if (m instanceof THREE.MeshStandardMaterial && /gate lantern warm glass/i.test(m.name)) {
          m.emissive.set('#e29b4b');
          m.emissiveIntensity = 0;
          this.porchGlow.push(m);
        }
      }
    });
    for (const x of [-2.15, 2.15]) {
      this.addContactShadow(x, 7.8, .85, .85, .30, .028);
      const light = new THREE.PointLight(0xffb16b, 0, 4, 2);
      light.position.set(x, 2.57, 7.8);
      this.scene.add(light);
      this.indoorLights.push({light, power: 1.5});
    }
    this.populateStaticCourtyard();
    this.populateNaturalPlanting();
    this.buildViewmodelTools();
  }

  private cloneAsset(id: string): THREE.Group {
    const tpl = this.templates.get(id);
    if (!tpl) return new THREE.Group();
    return this.clips.has(id) ? cloneSkinned(tpl) as THREE.Group : tpl.clone(true);
  }

  private tagInteractable(obj: THREE.Object3D, action: ChoreAction): void {
    obj.traverse((child) => {
      child.userData.choreAction = action;
    });
    this.interactables.push(obj);
  }

  private untagInteractable(obj: THREE.Object3D): void {
    const i=this.interactables.indexOf(obj);if(i>=0)this.interactables.splice(i,1);
  }

  private bakeSkyEnvironment(): void {
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    pmrem.compileEquirectangularShader();
    const envScene = new THREE.Scene();
    const envGeo = new THREE.SphereGeometry(20, 24, 16);
    const envMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      vertexShader: `
        varying vec3 vDir;
        void main() {
          vDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        varying vec3 vDir;
        void main() {
          vec3 d = normalize(vDir);
          vec3 skyZenith = vec3(0.36, 0.59, 0.82);
          vec3 skyHorizon = vec3(0.86, 0.92, 0.96);
          vec3 groundWarm = vec3(0.68, 0.62, 0.50);
          vec3 col = d.y >= 0.0
            ? mix(skyHorizon, skyZenith, pow(d.y, 0.55))
            : mix(skyHorizon * 0.92, groundWarm, clamp(-d.y * 2.2, 0.0, 1.0));
          float sun = max(dot(d, normalize(vec3(0.45, 0.68, 0.35))), 0.0);
          col += vec3(1.0, 0.95, 0.85) * pow(sun, 12.0) * 0.45;
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    envScene.add(new THREE.Mesh(envGeo, envMat));
    const rt = pmrem.fromScene(envScene, 0.04);
    this.skyEnvTex = rt.texture;
    envGeo.dispose();
    envMat.dispose();
    pmrem.dispose();
  }

  private addContactShadow(x: number, z: number, rx: number, rz = rx, opacity = 0.34, y = 0.028): void {
    const mat = new THREE.MeshBasicMaterial({
      map: this.contactShadowTex,
      transparent: true,
      opacity,
      depthWrite: false,
    });
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(rx * 2, rz * 2), mat);
    quad.rotation.x = -Math.PI / 2;
    quad.position.set(x, y, z);
    this.scene.add(quad);
  }

  private buildBambooDryingBasket(x: number, z: number, kind: 'corn' | 'chili'): void {
    const tray=this.cloneAsset('drying_'+kind);
    tray.position.set(x,.015,z);tray.rotation.y=kind==='chili'?.36:-.12;
    this.scene.add(tray);this.addContactShadow(x,z,.58,.58,.25,.024);
  }

  private buildElectricTricycle(x: number, z: number, ry = 0): void {
    const trike = this.cloneAsset('electric_tricycle');
    trike.position.set(x, 0, z); trike.rotation.y = ry;
    this.scene.add(trike); this.occluders.push(trike);
    this.addContactShadow(x,z,1.2,.86,.28);
  }

  private buildSkyAndLights(): void {
    const skyGeo = new THREE.SphereGeometry(150, 32, 20);
    this.skyMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uZenith: { value: new THREE.Color('#457DB5') },
        uHorizon: { value: new THREE.Color('#C8DCEB') },
        uSunDir: { value: new THREE.Vector3(0.45, 0.68, 0.35).normalize() },
        uSunColor: { value: new THREE.Color('#FFF5E2') },
        uPhotoSky: { value: null },
        uDayPhoto: { value: 0.0 },
      },
      vertexShader: `
        varying vec3 vWorldDir;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldDir = normalize(wp.xyz);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uZenith;
        uniform vec3 uHorizon;
        uniform vec3 uSunDir;
        uniform vec3 uSunColor;
        uniform sampler2D uPhotoSky;
        uniform float uDayPhoto;
        varying vec3 vWorldDir;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
        }
        float noise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          vec2 u = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
            u.y
          );
        }
        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 4; i++) {
            v += a * noise(p);
            p *= 2.02;
            a *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 dir = normalize(vWorldDir);
          float h = clamp(dir.y, 0.0, 1.0);
          vec3 col = mix(uHorizon, uZenith, pow(h, 0.38));

          // Soft realistic atmospheric clouds on upper hemisphere
          if (dir.y > 0.04) {
            vec2 uv = dir.xz / (dir.y + 0.22) * 1.45;
            float c = fbm(uv + vec2(1.7, -0.8));
            float cloudMask = smoothstep(0.60, 0.79, c) * smoothstep(0.045, 0.20, dir.y);
            vec3 cloudCol = mix(uHorizon * 1.06, vec3(0.98, 0.91, 0.81), 0.83);
            col = mix(col, cloudCol, cloudMask * 0.62);
          }

          // Subtle sun halo & disc
          float sunAmt = max(dot(dir, normalize(uSunDir)), 0.0);
          col += uSunColor * pow(sunAmt, 16.0) * 0.22;
          col += uSunColor * smoothstep(0.997, 0.9995, sunAmt) * 0.85;
          if (uDayPhoto > 0.005) {
            vec2 uv = vec2(atan(dir.z, dir.x) / 6.2831853 + 0.5, asin(clamp(dir.y,-1.0,1.0)) / 3.1415927 + 0.5);
            vec3 photographed = texture2D(uPhotoSky, uv).rgb;
            photographed = min(photographed * .76, vec3(3.0));
            col = mix(col, photographed, uDayPhoto * smoothstep(-.025,.06,dir.y));
          }

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    this.scene.add(new THREE.Mesh(skyGeo, this.skyMat));

    this.hemiLight = new THREE.HemisphereLight(0xe4edf5, 0x9b9081, 1.10);
    this.scene.add(this.hemiLight);

    // Warm sunlit ground/sky bounce fill from opposite the sun to eliminate crushed black shadows
    this.bounceLight = new THREE.DirectionalLight(0xffefd8, 0.40);
    this.bounceLight.position.set(-18, 12, -16);
    this.scene.add(this.bounceLight);

    this.sunLight = new THREE.DirectionalLight(0xfff5e2, 2.4);
    this.sunLight.position.set(18, 26, 16);
    this.sunLight.castShadow = true;
    const shadowSize = matchMedia('(pointer: coarse)').matches ? 1536 : 3072;
    this.sunLight.shadow.mapSize.set(shadowSize, shadowSize);
    this.sunLight.shadow.camera.near = 2;
    this.sunLight.shadow.camera.far = 75;
    const d = 31;
    this.sunLight.shadow.camera.left = -d;
    this.sunLight.shadow.camera.right = d;
    this.sunLight.shadow.camera.top = d;
    this.sunLight.shadow.camera.bottom = -d;
    this.sunLight.shadow.bias = -0.0004;
    this.sunLight.shadow.normalBias = .012;
    this.scene.add(this.sunLight);

    // Bright contemporary LED ceiling light in living hall + bedroom & kitchen fill lights
    const hallLight = new THREE.PointLight(0xfff4df, 3.6, 16, 1.3);
    hallLight.position.set(0, 3.1, LANDMARKS.farmhouse.z - 0.4);
    this.scene.add(hallLight);this.indoorLights.push({light:hallLight,power:3.6});

    const bedLight = new THREE.PointLight(0xfff1d8, 1.8, 9, 1.4);
    bedLight.position.set(-3.5, 2.9, LANDMARKS.farmhouse.z - 0.8);
    this.scene.add(bedLight);this.indoorLights.push({light:bedLight,power:1.8});

    const kitchenLight = new THREE.PointLight(0xfff8eb, 2.2, 9, 1.4);
    kitchenLight.position.set(3.6, 2.9, LANDMARKS.farmhouse.z - 1.0);
    this.scene.add(kitchenLight);this.indoorLights.push({light:kitchenLight,power:2.2});
    for(const x of [-1.5,1.5]){const light=new THREE.PointLight(0xffab56,0,7,1.7);light.position.set(x,2.30,LANDMARKS.farmhouse.z+2.6);this.scene.add(light);this.indoorLights.push({light,power:2.0});}
    this.scene.traverse(o=>{if(o instanceof THREE.Light)o.layers.enable(1);});
  }

  private buildTerrainAndPond(): void {
    // Terrain is now a baked Blender GLB loaded with the other assets.

    // Soft feathered alpha mask so dirt, mud, and lane patches blend organically into grass
    const featheredAlpha = createFeatheredRectAlpha();
    const makeFeatheredGroundMat = (
      kind: 'courtyard_dirt' | 'pigpen_mud',
      tint: number,
      repeat: number,
      bumpScale = 0.05,
    ) => {
      const m = createPhotoGround(kind === 'pigpen_mud' ? 'pen_mud' : 'footpath', repeat, repeat, tint, .85 + bumpScale);
      m.alphaMap = featheredAlpha;
      m.transparent = true;
      m.depthWrite = false;
      return m;
    };

    // West outdoor Pigpen damp mud floor
    const pigW = PIGPEN_ZONE.maxX - PIGPEN_ZONE.minX + 1.4;
    const pigD = PIGPEN_ZONE.maxZ - PIGPEN_ZONE.minZ + 1.4;
    const pigFloor = new THREE.Mesh(
      new THREE.PlaneGeometry(pigW, pigD),
      makeFeatheredGroundMat('pigpen_mud', 0xcab9a7, 4.0, .042),
    );
    pigFloor.rotation.x = -Math.PI / 2;
    pigFloor.position.set((PIGPEN_ZONE.minX + PIGPEN_ZONE.maxX) / 2, 0.02, (PIGPEN_ZONE.minZ + PIGPEN_ZONE.maxZ) / 2);
    pigFloor.receiveShadow = true;
    this.scene.add(pigFloor);this.trackWetGround(pigFloor.material);

    // West outdoor Cow pen packed straw/earth floor
    const cowW = PASTURE_ZONE.maxX - PASTURE_ZONE.minX + 1.4;
    const cowD = PASTURE_ZONE.maxZ - PASTURE_ZONE.minZ + 1.4;
    const cowFloor = new THREE.Mesh(
      new THREE.PlaneGeometry(cowW, cowD),
      makeFeatheredGroundMat('courtyard_dirt', 0xe2d6b6, 4.0, 0.05),
    );
    cowFloor.rotation.x = -Math.PI / 2;
    cowFloor.position.set((PASTURE_ZONE.minX + PASTURE_ZONE.maxX) / 2, 0.018, (PASTURE_ZONE.minZ + PASTURE_ZONE.maxZ) / 2);
    cowFloor.receiveShadow = true;
    this.scene.add(cowFloor);this.trackWetGround(cowFloor.material);

    // East outdoor Chicken run dirt floor
    const chW = CHICKEN_ZONE.maxX - CHICKEN_ZONE.minX + 1.4;
    const chD = CHICKEN_ZONE.maxZ - CHICKEN_ZONE.minZ + 1.4;
    const chickenFloor = new THREE.Mesh(
      new THREE.PlaneGeometry(chW, chD),
      makeFeatheredGroundMat('courtyard_dirt', 0xecdfc7, 4.0, 0.05),
    );
    chickenFloor.rotation.x = -Math.PI / 2;
    chickenFloor.position.set((CHICKEN_ZONE.minX + CHICKEN_ZONE.maxX) / 2, 0.018, (CHICKEN_ZONE.minZ + CHICKEN_ZONE.maxZ) / 2);
    chickenFloor.receiveShadow = true;
    this.scene.add(chickenFloor);this.trackWetGround(chickenFloor.material);

    // Outdoor Stone-Lined Village Pond (outside the courtyard wall on the east side!)
    const pondBank = new THREE.Mesh(
      new THREE.RingGeometry(POND_ZONE.radius - 0.15, POND_ZONE.radius + 0.85, 36),
      createPhotoGround('footpath', 5, 5, 0xd5ccb0, .7),
    );
    pondBank.rotation.x = -Math.PI / 2;
    pondBank.position.set(POND_ZONE.centerX, 0.022, POND_ZONE.centerZ);
    pondBank.receiveShadow = true;
    this.scene.add(pondBank);this.trackWetGround(pondBank.material);

    // Textured Blender rocks and reeds are populated after assets load.

    // Reflective sky-tinted pond & irrigation canal water (uses PMREM Sky IBL for natural sky/cloud reflections)
    this.pondWaterBump = createProceduralSurfaceTexture('water_ripple', 4, true);
    const waterMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#577f72'),
      roughness: 0.20,
      metalness: 0.14,
      envMap: this.skyEnvTex,
      envMapIntensity: 2.4,
      bumpMap: this.pondWaterBump,
      bumpScale: 0.022,
      transparent: true,
      opacity: 0.92,
    });
    // Real local scenery reflections with moving, multi-frequency water normals.
    const waterNormals = new THREE.TextureLoader().load('./textures/realistic/pond-normal.png');
    waterNormals.wrapS = waterNormals.wrapT = THREE.RepeatWrapping;
    this.pondWater = new Water(new THREE.CircleGeometry(POND_ZONE.radius,64), {
      textureWidth:matchMedia('(pointer: coarse)').matches?256:512,textureHeight:matchMedia('(pointer: coarse)').matches?256:512,waterNormals,waterColor:0x374d3d,
      sunColor:0xffe4bc,sunDirection:new THREE.Vector3(.45,.68,.35).normalize(),
      distortionScale:2.25,fog:true,clipBias:.003,
    });
    this.pondWater.material.uniforms.size.value=3.4;
    this.pondWater.material.fragmentShader=this.pondWater.material.fragmentShader.replace('float rf0 = 0.3;', 'float rf0 = 0.085;');
    this.pondWater.rotation.x=-Math.PI/2;
    this.pondWater.position.set(POND_ZONE.centerX,.04,POND_ZONE.centerZ);
    this.pondWater.receiveShadow=true;
    this.tagInteractable(this.pondWater,{targetType:'pond',targetId:'pond'});
    this.scene.add(this.pondWater);

    // Wooden duck ramp sloping into the outdoor pond
    const rampMat = createRuralPbrMaterial('wood_grain', 0xcfb590, { repeat: 2, roughness: 0.86 });
    const duckRamp = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.08, 2.2), rampMat);
    duckRamp.position.set(POND_ZONE.centerX - 1.2, 0.14, POND_ZONE.centerZ - POND_ZONE.radius + 0.1);
    duckRamp.rotation.x = 0.12;
    duckRamp.castShadow = true;
    duckRamp.receiveShadow = true;
    this.scene.add(duckRamp);

    // Unobstructed natural water surface, no flat geometric lily silhouettes.

    // Duck & poultry feeding stone slab at the outdoor pond edge
    const bankStone = new THREE.Mesh(
      new THREE.CylinderGeometry(0.62, 0.7, 0.1, 16),
      createRuralPbrMaterial('stone_masonry', 0xb6b3aa, { repeat: 1, roughness: 0.9, bumpScale: 0.04 }),
    );
    bankStone.position.set(LANDMARKS.duckBank.x, 0.05, LANDMARKS.duckBank.z);
    bankStone.receiveShadow = true;
    bankStone.castShadow = true;
    this.tagInteractable(bankStone, { targetType: 'duck_bank', targetId: 'duck_bank' });
    this.scene.add(bankStone);

    this.scatteredGrainMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(0.42, 0.5, 0.05, 14),
      new THREE.MeshStandardMaterial({ color: 0xd9a83e, roughness: 0.88 }),
    );
    this.scatteredGrainMesh.position.set(LANDMARKS.duckBank.x, 0.11, LANDMARKS.duckBank.z);
    this.scatteredGrainMesh.visible = false;
    this.scene.add(this.scatteredGrainMesh);

    // Courtyard brick walls, wooden gate, vegetable garden, irrigation ditch & terraced rice fields
    this.buildFarmlandAndVillage(waterMat);
    // Near-field grass is populated from optimized Blender assets once assets finish loading.
  }

  private buildFarmlandAndVillage(waterMat: THREE.MeshStandardMaterial): void {
    const ridgeMat = createPhotoGround('pen_mud', 9, 3, 0xbab195, .65);
    const stoneMat = createRuralPbrMaterial('stone_masonry', 0xc2c3be, { repeat: 2, roughness: 0.9 });
    // Bed and climbing plants are real Blender asset instances placed after loading.
    for (const [bx,bz,,,kind] of this.gardenBeds) {
      if (kind !== 'cabbage') continue;
      for (let r=-1;r<=1;r++) for (let c=-3;c<=3;c++) this.gardenCabbages.push([bx+c*.46,bz+r*.56]);
    }

    // 2. Stone-lined Irrigation Ditch (农田水渠) & Wooden Plank Bridge (木板小桥) at z = 19.6
    const ditchWater = new THREE.Mesh(new THREE.PlaneGeometry(52, 1.8), waterMat);
    ditchWater.rotation.x = -Math.PI / 2;
    ditchWater.position.set(0, 0.035, 19.6);
    this.scene.add(ditchWater);

    for (const sz of [-1.05, 1.05]) {
      const bank = new THREE.Mesh(new THREE.BoxGeometry(52, 0.22, 0.36), stoneMat);
      bank.position.set(0, 0.11, 19.6 + sz);
      bank.receiveShadow = true;
      this.scene.add(bank);
    }

    // Contemporary concrete bridge with low concrete parapets crossing the irrigation canal
    const bridgeConcreteMat = createPhotoGround('road_concrete', 2, 2, 0xe1ded8, .65);
    const bridgeDeck = new THREE.Mesh(new THREE.BoxGeometry(3.1, 0.18, 2.8), bridgeConcreteMat);
    bridgeDeck.position.set(0, 0.24, 19.6);
    bridgeDeck.castShadow = true;
    bridgeDeck.receiveShadow = true;
    this.scene.add(bridgeDeck);
    for (const sx of [-1.45, 1.45]) {
      const parapet = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.48, 2.75), bridgeConcreteMat);
      parapet.position.set(sx, 0.52, 19.6);
      parapet.castShadow = true;
      parapet.receiveShadow = true;
      this.scene.add(parapet);
    }

    // Detailed village homes are cloned from an optimized Blender asset after loading.

    // 3. Expansive Terraced Golden-Green Rice Paddies / Wheat Fields (连片稻田/麦田)
    const paddyPlots: [number, number, number, number][] = [
      [-14.0, 24.4, 21.0, 6.2],
      [14.0, 24.4, 21.0, 6.2],
      [14.0, 14.8, 16.5, 6.4],
      [-23.5, 14.8, 6.5, 6.4],
    ];
    const paddyMat = createPhotoGround('pen_mud', 10, 4, 0x91866a, .55);
    const stalkPlacements: { x: number; z: number; s: number; ry: number; color: number }[] = [];
    const cropPalette = [0xd4be5c, 0xc4b04e, 0xa4b34b, 0xdec868, 0x8ea446];

    for (const [px, pz, pw, pd] of paddyPlots) {
      const plot = new THREE.Mesh(new THREE.PlaneGeometry(pw, pd), paddyMat);
      plot.rotation.x = -Math.PI / 2;
      plot.position.set(px, 0.02, pz);
      plot.receiveShadow = true;
      this.scene.add(plot);

      // Earthen field ridges (田埂) framing each paddy
      for (const dz of [-pd / 2, pd / 2]) {
        const ridge = new THREE.Mesh(new THREE.BoxGeometry(pw + 0.5, 0.2, 0.48), ridgeMat);
        ridge.position.set(px, 0.1, pz + dz);
        ridge.receiveShadow = true;
        this.scene.add(ridge);
      }
      for (const dx of [-pw / 2, pw / 2]) {
        const ridge = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.2, pd + 0.5), ridgeMat);
        ridge.position.set(px + dx, 0.1, pz);
        ridge.receiveShadow = true;
        this.scene.add(ridge);
      }

      // Dense, lush rows of golden-green rice/wheat sheaves (3x density for full harvest canopy)
      const cols = Math.floor(pw / 0.56);
      const rows = Math.floor(pd / 0.56);
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const sx = px - pw * 0.46 + (c / Math.max(1, cols - 1)) * pw * 0.92 + (((r * 13 + c * 7) % 5) - 2) * 0.045;
          const sz = pz - pd * 0.45 + (r / Math.max(1, rows - 1)) * pd * 0.90 + (((r * 7 + c * 11) % 5) - 2) * 0.04;
          stalkPlacements.push({
            x: sx,
            z: sz,
            s: 0.92 + ((r * 17 + c * 11) % 6) * 0.06,
            ry: ((r * 31 + c * 19) % 10) * 0.6,
            color: cropPalette[(r + c) % cropPalette.length],
          });
        }
      }
    }

    this.ricePlacements = stalkPlacements.map(p => ({ x:p.x, z:p.z, scale:p.s, yaw:p.ry, color:p.color }));
  }

  private ricePlacements: { x:number; z:number; scale:number; yaw:number; color:number }[] = [];
  private gardenCabbages: [number,number][] = [];
  private readonly gardenBeds: [number,number,number,number,'cabbage'|'trellis'][] = [
    [-12.8,12.2,3.6,2.0,'cabbage'], [-12.8,15.2,3.6,2.0,'trellis'], [-6.3,17.2,6.2,2.0,'trellis'],
  ];
  private readonly villageHomes=[[-34,-28,.2,.72],[-18,-36,-.1,.66],[16,-34,.15,.77],[36,-26,-.25,.62],[-38,28,.4,.72],[38,26,-.35,.68]];
  private valleyBaseHeight(x:number,z:number): number {
    const t = THREE.MathUtils.clamp((Math.hypot(x,z-3)-32)/26,0,1);
    const base=8+5*Math.sin(x*.038)*Math.cos(z*.047)+2.7*Math.sin(x*.13+z*.081)+1.4*Math.cos(x*.24-z*.14);
    const ridge=9*Math.exp(-Math.pow((Math.hypot((x+4)*.8,z+75)-24)/20,2));
    return Math.max(0,(base+ridge)*t*t*(3-2*t));
  }

  private valleyHeight(x:number,z:number):number {
    let v=this.valleyBaseHeight(x,z);
    for(const [hx,hz] of this.villageHomes){
      const weight=1-THREE.MathUtils.smoothstep(Math.hypot(x-hx,z-hz),5.9,9.5);
      v=THREE.MathUtils.lerp(v,this.valleyBaseHeight(hx,hz),weight);
    }
    return v;
  }

  private instanceAsset(id:string, placements:{x:number; y:number; z:number; scale:number; yaw:number; color?:number}[], castShadow=false): void {
    const template=this.templates.get(id);
    if (!template || !placements.length) return;
    template.updateMatrixWorld(true);
    const dummy=new THREE.Object3D();
    template.traverse(node=>{
      if (!(node instanceof THREE.Mesh)) return;
      const geometry=node.geometry.clone().applyMatrix4(node.matrixWorld);
      const instance=new THREE.InstancedMesh(geometry,node.material,placements.length);
      const color = new THREE.Color();
      placements.forEach((p,i)=>{
        dummy.position.set(p.x,p.y,p.z);dummy.rotation.set(0,p.yaw,0);dummy.scale.setScalar(p.scale);dummy.updateMatrix();
        instance.setMatrixAt(i,dummy.matrix);
        if (p.color!==undefined) instance.setColorAt(i,color.setHex(p.color));
      });
      instance.instanceMatrix.needsUpdate=true;
      instance.castShadow=castShadow;instance.receiveShadow=true;this.scene.add(instance);
    });
  }

  private populateNaturalPlanting(): void {
    this.instanceAsset('rice_clump',this.ricePlacements.map(p=>({...p,y:.02,scale:p.scale*.83})));
    for (const [x,z,w,d,kind] of this.gardenBeds) {
      const bed = this.cloneAsset('soil_bed');
      bed.position.set(x,.012,z);
      bed.scale.set(w/1.68,.85,d/1.68);
      this.scene.add(bed);
      if (kind === 'trellis') {
        const count = Math.floor(w/1.15);
        for (let i=0;i<count;i++) {
          const frame=this.cloneAsset('garden_trellis');
          frame.position.set(x+(i-(count-1)/2)*1.15,.08,z);
          this.scene.add(frame);
        }
      }
    }
    this.instanceAsset('cabbage_crop',this.gardenCabbages.map(([x,z],i)=>({x,y:.11,z,scale:.65,yaw:i*1.47})),true);
    // A natural layered skyline: different scales/species and contour height, not floating at y=0.
    const trees: {x:number;y:number;z:number;scale:number;yaw:number}[]=[];
    const homes=this.villageHomes;
    for (let i=0;i<365;i++) {
      const ang=i*2.3999632;
      const dist=34+(i%6)*7.5+Math.sin(i*1.89)*5;
      const x=Math.cos(ang)*dist,z=3+Math.sin(ang)*dist;
      const laneOffset=Math.max(0,z-25.37);
      const laneX=3.9*Math.sin(laneOffset*.065)+.007*laneOffset*laneOffset;
      if(z>23 && Math.abs(x-laneX)<3.4)continue;
      if(homes.some(([hx,hz])=>Math.hypot(x-hx,z-hz)<7.0))continue;
      trees.push({x,z,y:this.valleyHeight(x,z)-.08,scale:.63+(i%7)*.14,yaw:ang});
    }
    this.instanceAsset('woodland_tree',trees.filter((_,i)=>i%5!==0));
    this.instanceAsset('woodland_pine',trees.filter((_,i)=>i%5===0));
    // Layers of compact younger woodland around the winding lane and open hills.
    const saplings: {x:number;y:number;z:number;scale:number;yaw:number}[]=[];
    for (let i=0;i<115;i++) {
      const ang=i*2.39996;
      const r=33+(i%7)*3.8;
      const x=Math.cos(ang)*r,z=3+Math.sin(ang)*r;
      const t=Math.max(0,z-25.37),road=3.9*Math.sin(t*.065)+.007*t*t;
      if (z>23&&Math.abs(x-road)<3.6||homes.some(([hx,hz])=>Math.hypot(x-hx,z-hz)<6.4))continue;
      saplings.push({x,y:this.valleyHeight(x,z)-.06,z,scale:.30+(i%5)*.049,yaw:ang});
    }
    this.instanceAsset('woodland_tree',saplings);
    for (const [x,z,ry,scale] of homes) {
      const h=this.cloneAsset('village_house');
      const ground=this.valleyBaseHeight(x,z);
      h.position.set(x,ground+.025,z);h.scale.setScalar(scale);h.rotation.y=ry;
      h.traverse(n=>{if(n instanceof THREE.Mesh)n.castShadow=false;});this.scene.add(h);
    }
    const rocks=[], reeds=[];
    for(let i=0;i<28;i++){
      const ang=i*Math.PI*2/28+.05*Math.sin(i);
      const r=POND_ZONE.radius+.18+(i%4)*.08;
      rocks.push({x:POND_ZONE.centerX+Math.cos(ang)*r,z:POND_ZONE.centerZ+Math.sin(ang)*r,y:.015,scale:.64+(i%4)*.21,yaw:ang});
    }
    for (const ang of [.25,.76,1.4,2.0,4.7,5.45]) {
      const r=POND_ZONE.radius+.44;
      reeds.push({x:POND_ZONE.centerX+Math.cos(ang)*r,z:POND_ZONE.centerZ+Math.sin(ang)*r,y:0,scale:.8+.20*Math.sin(ang),yaw:ang});
    }
    this.instanceAsset('pond_rock',rocks,true);
    this.instanceAsset('pond_reeds',reeds,true);

    // Reuse real textured, Blender-normalized botanical meshes with shared GPU instances.
    const grass = this.templates.get('meadow_patch');
    if (grass) {
      const placements: THREE.Matrix4[] = [];
      const proxy = new THREE.Object3D();
      let n = 0;
      const patch = (x: number, z: number, scale: number) => {
        const a = (n++ * 1.6180339887) % 6.2831853;
        proxy.position.set(x, .014, z);
        proxy.rotation.set(0, a, 0);
        proxy.scale.set(scale, scale, scale);
        proxy.updateMatrix();
        placements.push(proxy.matrix.clone());
      };
      for (let i=0; i<24; i++) {
        const z = -12.2 + i * .87;
        if (Math.abs(z) > 1.8) {
          patch(-9.23 - .26 * Math.sin(i*1.7), z, .72+.16*Math.sin(i));
          patch(9.24 + .24 * Math.sin(i*1.4), z, .65+.18*Math.cos(i));
        }
      }
      for (let i=0; i<15; i++) {
        const x = -19.6 + i * .70;
        if (x < -11.0) {
          patch(x, -8.25 - .22*Math.sin(i), .56+.15*Math.cos(i));
          patch(x, .12 + .16*Math.sin(i), .51+.14*Math.sin(i));
        }
      }
      grass.updateMatrixWorld(true);
      grass.traverse((node) => {
        if (!(node instanceof THREE.Mesh)) return;
        const geom = node.geometry.clone().applyMatrix4(node.matrixWorld);
        const instanced = new THREE.InstancedMesh(geom, node.material, placements.length);
        for (let i=0;i<placements.length;i++) instanced.setMatrixAt(i, placements[i]);
        instanced.instanceMatrix.needsUpdate = true;
        instanced.receiveShadow = true;
        instanced.castShadow = false;
        this.scene.add(instanced);
      });
    }
    // Grass is geometry with individual curved blades, not scaled planar sheets.
    const tufts: {x:number;y:number;z:number;scale:number;yaw:number}[]=[];
    const addTuft=(x:number,z:number,i:number)=>tufts.push({x,z,y:this.valleyHeight(x,z)+.011,scale:.62+.57*(.5+.5*Math.sin(i*4.123)),yaw:i*2.39996});
    for(let i=0;i<35;i++) {
      const x=-22+i*1.28;
      if(Math.abs(x)>2.7) {
        addTuft(x,12.05+.22*Math.sin(i*1.4),i);
        addTuft(x,7.65+.25*Math.sin(i*2.1),i+10);
      }
    }
    for(let i=0;i<28;i++) {
      const z=-12.5+i*.70;
      if(Math.abs(z)>2.0) {
        addTuft(-9.18-.36*Math.sin(i*1.7),z,i+100);
        addTuft(9.18+.34*Math.sin(i*1.8),z,i+130);
      }
    }
    for(let i=0;i<96;i++){
      const a=i*2.39996,r=29+(i%9)*1.4;
      const x=Math.cos(a)*r,z=3+Math.sin(a)*r;
      if(homes.some(([hx,hz])=>Math.hypot(x-hx,z-hz)<5)||z>8&&Math.abs(x)<3)continue;
      addTuft(x,z,i+200);
    }
    this.instanceAsset('grass_tuft',tufts);
    const bambooPlacements = [[-18.8,-10.5,.63],[-8.0,-16.5,.8],[9.7,-16.8,.62],[21.3,-10.3,.68]];
    for (const [x,z,scale] of bambooPlacements) {
      const bamboo = this.cloneAsset('bamboo_rural');
      bamboo.position.set(x,0,z);
      bamboo.scale.setScalar(scale);
      bamboo.rotation.y = x *.39;
      this.scene.add(bamboo);
    }
  }

  private buildAnimalShelter(x:number,z:number,w:number,d:number,h:number):void{
    const shed=this.cloneAsset('pig_shelter');shed.position.set(x,0,z);
    shed.scale.set(w/4.45,h/2.5,d/2.65);this.scene.add(shed);
  }

  private populateStaticCourtyard(): void {
    // 1. Large 3-bay enterable Chinese farmhouse (inside courtyard)
    const house = this.cloneAsset('farmhouse');
    house.position.set(LANDMARKS.farmhouse.x, 0, LANDMARKS.farmhouse.z);
    house.traverse((n) => { if (n.name.startsWith('CoupletGold')) n.visible = false; });
    this.scene.add(house);
    this.occluders.push(house);
    const lanterns = this.cloneAsset('porch_decor');
    lanterns.position.set(0, 0, LANDMARKS.farmhouse.z + 2.26);
    this.scene.add(lanterns);
    lanterns.traverse(n=>{
      if(!(n instanceof THREE.Mesh))return;
      const materials=Array.isArray(n.material)?n.material:[n.material];
      for(const material of materials){
        if(material instanceof THREE.MeshStandardMaterial && /lantern|silk/i.test(material.name)){
          material.emissive.set('#a44013');material.emissiveIntensity=0;this.porchGlow.push(material);
        }
      }
    });
    for (const [x, z, rotation] of [[-2.4, -7.4, .08], [2.5, -7.4, -.12], [-7.7, -1.12, Math.PI/2]]) {
      const planters = this.cloneAsset('courtyard_pottery');
      planters.position.set(x, 0, z);
      planters.rotation.y = rotation;
      this.scene.add(planters);
    }

    // Physically modeled cut ends, split bark and stacked logs from Blender rather than runtime cylinders.
    const woodPile=this.cloneAsset('firewood_stack');
    woodPile.position.set(5.9,0,-7.2);woodPile.rotation.y=Math.PI/2;this.scene.add(woodPile);
    const signPlacements: [string,number,number,number][]=[
      ['pig',-10.12,-1.24,0],['cow',-10.12,2.24,Math.PI],
      ['chicken',10.12,-1.24,0],['pond',10.6,2.3,Math.PI],
      ['garden',-9.7,12.1,0],['market',3.84,6.62,Math.PI],
    ];
    for(const [id,x,z,yaw] of signPlacements){
      const sign=this.cloneAsset('sign_'+id);sign.position.set(x,0,z);sign.rotation.y=yaw;this.scene.add(sign);
    }

    // Interactive farmhouse doorway trigger (resting inside/at doorway advances to next morning)
    const doorTrigger = new THREE.Mesh(
      new THREE.BoxGeometry(1.7, 2.3, 0.7),
      new THREE.MeshBasicMaterial({ visible: false }),
    );
    doorTrigger.position.set(LANDMARKS.farmhouseDoor.x, 1.15, LANDMARKS.farmhouseDoor.z);
    this.tagInteractable(doorTrigger, { targetType: 'farmhouse_door', targetId: 'farmhouse_door' });
    this.scene.add(doorTrigger);

    // 2. West Outdoor PIGPEN (猪圈) + contemporary blue color-steel shed + fences
    const pigShelter = this.cloneAsset('pig_shelter');
    pigShelter.position.set(-16.2, 0, -5.8);
    this.scene.add(pigShelter);
    const pigFenceCoords: [number, number, number][] = [
      [-17.5, -7.5, 0], [-15.5, -7.5, 0], [-13.5, -7.5, 0], [-11.5, -7.5, 0],
      [-17.5, -0.5, 0], [-15.5, -0.5, 0], [-13.5, -0.5, 0], [-11.5, -0.5, 0],
      [-18.5, -6.5, Math.PI / 2], [-18.5, -4.5, Math.PI / 2], [-18.5, -2.5, Math.PI / 2], [-18.5, -1.2, Math.PI / 2],
      [-10.5, -6.5, Math.PI / 2], [-10.5, -4.5, Math.PI / 2],
    ];
    for (const [fx, fz, rot] of pigFenceCoords) {
      const f = this.cloneAsset('pigpen_fence');
      f.position.set(fx, 0, fz);
      f.rotation.y = rot;
      this.scene.add(f);
      this.occluders.push(f);
    }

    // 3. West Outdoor COW PEN (牛圈) + contemporary blue color-steel shed + hay bale + fences
    this.buildAnimalShelter(-16.8, 7.6, 5.0, 3.4, 2.7);
    const hayStack = this.cloneAsset('hay_bale');
    hayStack.position.set(-18.3,0,3.2);hayStack.rotation.y=.22;
    this.scene.add(hayStack);
    const cowFenceCoords: [number, number, number][] = [
      [-18.5, 1.5, 0], [-16.5, 1.5, 0], [-14.5, 1.5, 0], [-12.5, 1.5, 0],
      [-18.5, 9.5, 0], [-16.5, 9.5, 0], [-14.5, 9.5, 0], [-12.5, 9.5, 0], [-11.2, 9.5, 0],
      [-19.5, 2.5, Math.PI / 2], [-19.5, 4.5, Math.PI / 2], [-19.5, 6.5, Math.PI / 2], [-19.5, 8.5, Math.PI / 2],
      [-10.5, 6.5, Math.PI / 2], [-10.5, 8.5, Math.PI / 2],
    ];
    for (const [fx, fz, rot] of cowFenceCoords) {
      const f = this.cloneAsset('pigpen_fence');
      f.position.set(fx, 0, fz);
      f.rotation.y = rot;
      this.scene.add(f);
      this.occluders.push(f);
    }

    // 4. East Outdoor CHICKEN COOP & RUN (鸡圈) + wooden coop house
    const coop = this.cloneAsset('coop_real');coop.position.set(16.0,0,-5.6);coop.rotation.y=Math.PI;
    this.scene.add(coop);this.occluders.push(coop);
    const chickFeeder = this.cloneAsset('pig_trough');
    chickFeeder.position.set(LANDMARKS.chickenFeeder.x,0,LANDMARKS.chickenFeeder.z);
    chickFeeder.scale.set(.54,.66,.54);this.tagInteractable(chickFeeder,{targetType:'chicken_feeder',targetId:'chicken_feeder'});this.scene.add(chickFeeder);
    this.chickenGrainMesh=new THREE.Mesh(new THREE.SphereGeometry(1,18,8),new THREE.MeshStandardMaterial({color:0xcfa755,map:createProceduralSurfaceTexture('feed_grain'),roughness:.95}));
    this.chickenGrainMesh.scale.set(.32,.045,.10);this.chickenGrainMesh.position.set(LANDMARKS.chickenFeeder.x,.18,LANDMARKS.chickenFeeder.z);this.scene.add(this.chickenGrainMesh);
    const chickenFenceCoords: [number, number, number][] = [
      [11.5, -7.2, 0], [13.5, -7.2, 0], [15.5, -7.2, 0], [16.8, -7.2, 0],
      [11.5, -0.8, 0], [13.5, -0.8, 0], [15.5, -0.8, 0], [16.8, -0.8, 0],
      [17.5, -6.2, Math.PI / 2], [17.5, -4.2, Math.PI / 2], [17.5, -2.2, Math.PI / 2],
      [10.5, -6.2, Math.PI / 2], [10.5, -4.2, Math.PI / 2],
    ];
    for (const [fx, fz, rot] of chickenFenceCoords) {
      const f = this.cloneAsset('pigpen_fence');
      f.position.set(fx, 0, fz);
      f.rotation.y = rot;
      f.scale.set(1, 0.85, 1);
      this.scene.add(f);
      this.occluders.push(f);
    }

    // 5. East Outdoor DUCK/GOOSE PEN (鸭鹅圈) bordering the outdoor pond
    this.buildAnimalShelter(13.2, 1.0, 2.2, 1.6, 1.4);
    const duckFenceCoords: [number, number, number][] = [
      [11.5, 0.2, 0], [13.5, 0.2, 0], [15.5, 0.2, 0], [17.5, 0.2, 0], [19.5, 0.2, 0],
      [21.2, 1.6, Math.PI / 2], [21.2, 3.6, Math.PI / 2], [21.2, 5.6, Math.PI / 2], [21.2, 7.6, Math.PI / 2],
      [11.5, 10.2, 0], [13.5, 10.2, 0], [15.5, 10.2, 0], [17.5, 10.2, 0], [19.5, 10.2, 0],
    ];
    for (const [fx, fz, rot] of duckFenceCoords) {
      const f = this.cloneAsset('pigpen_fence');
      f.position.set(fx, 0, fz);
      f.rotation.y = rot;
      f.scale.set(1, 0.78, 1);
      this.scene.add(f);
      this.occluders.push(f);
    }

    // Feed bin (courtyard)
    const feedBin = this.cloneAsset('feed_bin');
    feedBin.position.set(LANDMARKS.feedBin.x, 0, LANDMARKS.feedBin.z);
    this.tagInteractable(feedBin, { targetType: 'feed_bin', targetId: 'feed_bin' });
    this.scene.add(feedBin);

    // Pig trough (in west pigpen)
    const pigTrough = this.cloneAsset('pig_trough');
    pigTrough.position.set(LANDMARKS.pigTrough.x, 0, LANDMARKS.pigTrough.z);
    pigTrough.rotation.y = Math.PI / 2;
    this.tagInteractable(pigTrough, { targetType: 'pig_trough', targetId: 'pig_trough' });
    this.scene.add(pigTrough);

    this.troughGrainMesh = new THREE.Mesh(
      new THREE.SphereGeometry(1, 22, 12),
      new THREE.MeshStandardMaterial({ color: 0xe3bc72, map: createProceduralSurfaceTexture('feed_grain'), roughness: .96 }),
    );
    this.troughGrainMesh.position.set(LANDMARKS.pigTrough.x, .23, LANDMARKS.pigTrough.z);
    this.troughGrainMesh.scale.set(.20,.055,.61);
    this.scene.add(this.troughGrainMesh);

    // Cow trough (in west cow pen)
    const cowTrough = this.cloneAsset('pig_trough');
    cowTrough.position.set(LANDMARKS.cowTrough.x, 0, LANDMARKS.cowTrough.z);
    cowTrough.scale.set(1.25, 1.25, 1.25);
    this.tagInteractable(cowTrough, { targetType: 'cow_trough', targetId: 'cow_trough' });
    this.scene.add(cowTrough);

    this.cowGrainMesh = new THREE.Mesh(
      new THREE.BoxGeometry(1.5, 0.18, 0.5),
      new THREE.MeshStandardMaterial({ color: 0xb7b86a, roughness: 0.9 }),
    );
    this.cowGrainMesh.position.set(LANDMARKS.cowTrough.x, 0.28, LANDMARKS.cowTrough.z);
    this.scene.add(this.cowGrainMesh);

    // Stone well (courtyard)
    const well = this.cloneAsset('well');
    well.position.set(LANDMARKS.well.x, 0, LANDMARKS.well.z);
    this.tagInteractable(well, { targetType: 'well', targetId: 'well' });
    this.scene.add(well);

    // Compost pit (outside west pigpen)
    const compost = this.cloneAsset('compost_pit');
    compost.position.set(LANDMARKS.compostPit.x, 0, LANDMARKS.compostPit.z);
    this.tagInteractable(compost, { targetType: 'compost_pit', targetId: 'compost_pit' });
    this.scene.add(compost);

    // Pet bowl (courtyard)
    const bowl = this.cloneAsset('pet_bowl');
    bowl.position.set(LANDMARKS.petBowl.x, 0, LANDMARKS.petBowl.z);
    this.tagInteractable(bowl, { targetType: 'pet_bowl', targetId: 'pet_bowl' });
    this.scene.add(bowl);

    this.petGrainMesh = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, 0.14, 0.05, 12),
      new THREE.MeshStandardMaterial({ color: 0xb88042, roughness: 0.88 }),
    );
    this.petGrainMesh.position.set(LANDMARKS.petBowl.x, 0.13, LANDMARKS.petBowl.z);
    this.scene.add(this.petGrainMesh);

    // Realistic rural broadleaf trees framing the homestead, pens, and farmland
    const treeCoords: [number, number, number, number][] = [
      [-13.5, -13.5, .91, 0.3],
      [11.5, -13.2, .96, 1.4],
      [-21.5, -9.5, 1.20, 2.1],
      [21.5, -8.5, .91, 0.9],
      [22.5, 9.5, 1.18, 2.4],
      [-22.5, 10.5, 1.20, 3.1],
      [-7.2, -15.5, 1.10, 4.2],
      [7.2, -15.2, 1.16, 2.7],
      [-24.0, 22.0, 1.28, 1.7],
      [24.5, 22.5, 1.25, 0.4],
    ];
    for (const [tx, tz, sc, ry] of treeCoords) {
      const tree = this.cloneAsset('tree_pastoral');
      tree.position.set(tx, 0, tz);
      tree.rotation.y = ry;
      tree.scale.setScalar(sc);
      this.scene.add(tree);
      this.addContactShadow(tx, tz, 2.5 * sc, 2.5 * sc, 0.34, 0.025);
    }

    // Lived-in contemporary courtyard details: bamboo drying baskets + blue rural electric tricycle (农用电动三轮车)
    this.buildBambooDryingBasket(-3.3, -2.5, 'corn');
    this.buildBambooDryingBasket(-4.7, -1.6, 'chili');
    this.buildElectricTricycle(6.5, 1.9, -0.40);

    const market = this.cloneAsset('market_box');market.position.set(LANDMARKS.marketBox.x,0,LANDMARKS.marketBox.z);market.rotation.y=Math.PI;
    this.tagInteractable(market,{targetType:'market_box',targetId:'market_box'});this.scene.add(market);

    // Grounded contact shadow decals (soft AO) under courtyard & interior fixtures
    this.addContactShadow(LANDMARKS.well.x, LANDMARKS.well.z, 1.35, 1.35, 0.34, 0.028);
    this.addContactShadow(LANDMARKS.feedBin.x, LANDMARKS.feedBin.z, 0.95, 0.85, 0.30, 0.028);
    this.addContactShadow(LANDMARKS.petBowl.x, LANDMARKS.petBowl.z, 0.55, 0.55, 0.25, 0.028);
    this.addContactShadow(LANDMARKS.compostPit.x, LANDMARKS.compostPit.z, 1.45, 1.25, 0.32, 0.028);
    this.addContactShadow(5.9, -7.2, 0.95, 0.75, 0.28, 0.028);
    this.addContactShadow(-18.2, 3.2, 1.15, 1.15, 0.32, 0.028);
    // Farmhouse porch step & interior furniture grounded AO (floor is at y = 0.22 inside farmhouse)
    this.addContactShadow(0, LANDMARKS.farmhouse.z + 3.2, 2.1, 0.95, 0.28, 0.028);
    this.addContactShadow(0, LANDMARKS.farmhouse.z - 0.15, 1.15, 1.15, 0.24, 0.232);
    this.addContactShadow(-3.5, LANDMARKS.farmhouse.z - 0.9, 1.45, 1.15, 0.26, 0.232);
    this.addContactShadow(3.6, LANDMARKS.farmhouse.z - 1.5, 1.15, 0.85, 0.24, 0.232);
  }

  private buildViewmodelTools(): void {
    const map: Record<ToolId, string> = {
      hand: 'tool_hand',
      feed_scoop: 'tool_feed_scoop',
      shovel: 'tool_shovel',
      water_bucket: 'tool_water_bucket',
      hoe: 'tool_hoe',
    };
    for (const [toolId, assetId] of Object.entries(map) as [ToolId, string][]) {
      const mesh = this.cloneAsset(assetId);
      // Authored Blender +Y translates to glTF -Z, so every tool points into the scene.
      mesh.rotation.y = 0;
      mesh.traverse((n) => {n.layers.set(1);if(n instanceof THREE.Mesh){n.castShadow=false;n.receiveShadow=false;}});
      mesh.visible = false;
      this.viewmodelRig.add(mesh);
      this.toolMeshes.set(toolId, mesh);
    }
  }

  private trackWetGround(material: THREE.MeshStandardMaterial):void {
    if (!this.wetGround.some(entry => entry.material === material)) this.wetGround.push({material,base:material.color.clone(),roughness:material.roughness});
  }

  public unlockAudio():void { this.audio.unlock(); }
  public toggleAmbientSound():boolean { return this.audio.toggle(); }
  public updateAmbientSound(state: WorldState, distance:number, dt:number):void {
    const {x,z}=state.player.position;
    this.audio.update(distance,state.weather==='light_rain',Math.abs(x)<8.9&&z<8&&z>-13?'paving':'soil',dt);
  }

  private buildRainSystem(): void {
    const count=matchMedia('(pointer: coarse)').matches?360:660;
    const positions=new Float32Array(count*6);
    for(let i=0;i<count;i++){
      this.rainDrops.push({x:(Math.random()-.5)*18,y:Math.random()*12,z:(Math.random()-.5)*18,speed:12+Math.random()*5,length:.13+Math.random()*.20});
    }
    const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.BufferAttribute(positions,3).setUsage(THREE.DynamicDrawUsage));
    const mat=new THREE.LineBasicMaterial({color:0xc6e2ec,transparent:true,opacity:0,depthWrite:false});
    this.rainLines=new THREE.LineSegments(geo,mat);
    this.rainLines.visible=false;this.rainLines.frustumCulled=false;this.scene.add(this.rainLines);
  }

  private updateRain(dt:number,raining:boolean):void {
    this.wetness+=(Number(raining)-this.wetness)*Math.min(1,dt*(raining?1.8:.28));
    this.rainLines.visible=this.wetness>.025;
    (this.rainLines.material as THREE.LineBasicMaterial).opacity=.54*this.wetness;
    for(const surface of this.wetGround){
      surface.material.color.copy(surface.base).multiplyScalar(1-.27*this.wetness);
      surface.material.roughness=THREE.MathUtils.lerp(surface.roughness,.37,this.wetness);
    }
    if(!this.rainLines.visible)return;
    const attr=this.rainLines.geometry.getAttribute('position') as THREE.BufferAttribute;
    const camera=this.camera.position;
    this.rainDrops.forEach((drop,i)=>{
      drop.y-=dt*drop.speed;drop.x+=dt*.32;
      if(drop.y<.09){drop.y=11+Math.random();drop.x=(Math.random()-.5)*18;drop.z=(Math.random()-.5)*18;}
      if(drop.x>9)drop.x-=18;
      const x=camera.x+drop.x,z=camera.z+drop.z;
      // Rain cannot appear inside the covered farmhouse volume.
      const underRoof=Math.abs(x)<5.30&&z>-13.35&&z<-7.7&&drop.y<6.5;
      const y=underRoof?-50:drop.y;
      attr.setXYZ(i*2,x,y,z);
      attr.setXYZ(i*2+1,x-.035,y+drop.length,z+.015);
    });
    attr.needsUpdate=true;
  }

  public syncWorldState(state: WorldState, dt: number): void {
    this.elapsed += dt;

    // 1. Natural Atmosphere & Sky
    const pal = computeAtmospherePalette(state.timeMinutes, state.weather);
    const alpha=this.atmosphereReady?Math.min(1,dt*2.6):1;
    this.atmosphereReady=true;
    this.skyMat.uniforms.uZenith.value.lerp(new THREE.Color(pal.skyZenith),alpha);
    this.skyMat.uniforms.uHorizon.value.lerp(new THREE.Color(pal.skyHorizon),alpha);
    this.skyMat.uniforms.uSunColor.value.lerp(new THREE.Color(pal.sunColor),alpha);
    const hour=state.timeMinutes/60;
    const sunAzimuth=THREE.MathUtils.lerp(.65,2.5,Math.max(0,Math.min(1,(hour-6)/13)));
    const sunPos=new THREE.Vector3(Math.cos(sunAzimuth)*Math.cos(pal.sunElevationRad)*34,
      Math.sin(pal.sunElevationRad)*34+5,Math.sin(sunAzimuth)*Math.cos(pal.sunElevationRad)*34);
    this.sunLight.position.lerp(sunPos,alpha);
    this.skyMat.uniforms.uSunDir.value.copy(this.sunLight.position).normalize();
    if (this.scene.fog instanceof THREE.FogExp2) {
      this.scene.fog.color.lerp(new THREE.Color(pal.fogColor),alpha);
      this.scene.fog.density=THREE.MathUtils.lerp(this.scene.fog.density,pal.fogDensity,alpha);
    }
    this.sunLight.color.lerp(new THREE.Color(pal.sunColor),alpha);
    this.sunLight.intensity=THREE.MathUtils.lerp(this.sunLight.intensity,pal.sunIntensity,alpha);
    this.hemiLight.color.lerp(new THREE.Color(pal.ambientColor),alpha);
    this.hemiLight.intensity=THREE.MathUtils.lerp(this.hemiLight.intensity,Math.max(.27,pal.ambientIntensity*.79),alpha);
    const photo=this.hasPhotoSky&&state.weather==='sunny'?Math.min(.86,Math.max(0,(pal.sunIntensity-1.05)/1.7)):0;
    this.skyMat.uniforms.uDayPhoto.value=THREE.MathUtils.lerp(this.skyMat.uniforms.uDayPhoto.value,photo,alpha);
    this.scene.environmentIntensity=THREE.MathUtils.lerp(this.scene.environmentIntensity,Math.max(.05,Math.min(.37,pal.sunIntensity*.13)),alpha);
    this.bounceLight.intensity=THREE.MathUtils.lerp(this.bounceLight.intensity,Math.max(.08,pal.sunIntensity*.075),alpha);
    // Interior and porch lamps gradually turn on at twilight; daytime windows no longer glow.
    const night=1-THREE.MathUtils.smoothstep(hour,5.6,6.8)+THREE.MathUtils.smoothstep(hour,17.8,19.4);
    const lamplight=Math.min(1,night);
    for(const item of this.indoorLights)item.light.intensity=THREE.MathUtils.lerp(item.light.intensity,item.power*lamplight,alpha);
    for(const material of this.porchGlow)material.emissiveIntensity=THREE.MathUtils.lerp(material.emissiveIntensity,lamplight*.85,alpha);

    // Animated water ripples
    this.pondWater.position.y = 0.04 + Math.sin(this.elapsed * 1.8) * 0.005;
    this.pondWaterBump.offset.set(this.elapsed * 0.03, this.elapsed * 0.02);
    this.pondWater.material.uniforms.time.value=this.elapsed*.58;
    this.pondWater.material.uniforms.sunDirection.value.copy(this.sunLight.position).normalize();
    this.pondWater.material.uniforms.sunColor.value.set(pal.sunColor).multiplyScalar(Math.min(.85,pal.sunIntensity*.38));

    // Actual falling streaks and darkened, increasingly reflective wet ground.
    this.updateRain(dt,state.weather==='light_rain');

    // 2. Active tool viewmodel & payload visibility
    for (const [toolId, group] of this.toolMeshes.entries()) {
      group.visible =
        toolId === 'hand'
          ? state.tool.activeTool === 'hand' && Boolean(this.viewmodelRig.userData.isSwinging)
          : state.tool.activeTool === toolId;
      if (toolId === 'feed_scoop') {
        const fill = group.getObjectByName('GrainFill');
        if (fill) {fill.visible = state.tool.feedCharges > 0;fill.scale.y=.60+.40*state.tool.feedCharges/3;}
      } else if (toolId === 'shovel') {
        const dirt = group.getObjectByName('DirtLoad');
        if (dirt) dirt.visible = state.tool.shovelLoaded;
      } else if (toolId === 'water_bucket') {
        const water = group.getObjectByName('WaterFill');
        if (water) {
          water.visible = state.tool.waterCharges > 0;
          water.position.y=-(3-state.tool.waterCharges)*.046;
          if(water instanceof THREE.Mesh && water.material instanceof THREE.MeshStandardMaterial && water.material.normalMap){
            water.material.normalMap.offset.set(this.elapsed*.024,this.elapsed*.018);
          }
        }
      }
    }

    // 3. Feed indicators
    this.troughGrainMesh.visible = state.troughFeed > 2;
    this.troughGrainMesh.scale.y = .024 + .056 * state.troughFeed / 100;
    this.troughGrainMesh.position.y = .20 + this.troughGrainMesh.scale.y;
    this.cowGrainMesh.visible = state.cowTroughFeed > 2;
    this.petGrainMesh.visible = state.petBowlFeed > 2;
    this.scatteredGrainMesh.visible = state.scatteredGrain > 2;

    // 4. Soil plots (furrowed dark soil PBR)
    for (const plot of state.soilPlots) {
      let mesh = this.soilMeshes.get(plot.id);
      if (!mesh) {
        mesh=this.cloneAsset('soil_bed');
        mesh.position.set(plot.position.x,.013,plot.position.z);
        mesh.traverse(node=>{if(node instanceof THREE.Mesh && node.material instanceof THREE.MeshStandardMaterial)node.material=node.material.clone();});
        this.tagInteractable(mesh,{targetType:'soil_plot',targetId:plot.id});this.scene.add(mesh);this.soilMeshes.set(plot.id,mesh);
      }
      const color=plot.state==='untilled'?'#b8aa94':plot.state==='tilled'?'#886951':'#624b3a';
      mesh.traverse(node=>{if(node instanceof THREE.Mesh && node.material instanceof THREE.MeshStandardMaterial){
        node.material.color.set(color);node.material.roughness=plot.state==='watered'?.66:.94;
      }});
    }

      // Grounded animated growth indicators are real Blender cabbage instances.
    for (const plot of state.soilPlots) {
      let group=this.cropMeshes.get(plot.id);
      if (!plot.crop) {
        if (group) { this.untagInteractable(group);this.scene.remove(group);this.cropMeshes.delete(plot.id); }
        continue;
      }
      if (!group) {
        group=new THREE.Group();
        const offsets=[[-.43,-.44],[.43,-.44],[0,.05],[-.43,.48],[.43,.48]];
        for(let i=0;i<offsets.length;i++){
          const crop=this.cloneAsset('cabbage_crop');
          crop.position.set(offsets[i][0],0,offsets[i][1]);crop.rotation.y=i*2.24;group.add(crop);
        }
        group.position.set(plot.position.x,.08,plot.position.z);
        this.tagInteractable(group,{targetType:'soil_plot',targetId:plot.id});this.scene.add(group);this.cropMeshes.set(plot.id,group);
      }
      const size=plot.crop.growthDays>=GROWTH_DAYS?1:plot.crop.growthDays===1?.61:.25;
      group.children.forEach((crop,i)=>{crop.scale.setScalar(size*.82);crop.visible=plot.crop?.fertilized===true||i<3;});
    }
    this.chickenGrainMesh.visible=state.chickenGrain>1;
    this.chickenGrainMesh.scale.y=.012+state.chickenGrain*.00035;

    // 5. Manure piles
    const liveManureIds = new Set(state.manurePiles.map((m) => m.id));
    for (const [id, mesh] of this.manureMeshes.entries()) {
      if (!liveManureIds.has(id)) {
        this.untagInteractable(mesh);this.scene.remove(mesh);
        this.manureMeshes.delete(id);
      }
    }
    for (const m of state.manurePiles) {
      if (!this.manureMeshes.has(m.id)) {
        const mesh = this.cloneAsset('manure_pile');
        mesh.position.set(m.position.x, 0, m.position.z);
        this.tagInteractable(mesh, { targetType: 'manure', targetId: m.id });
        this.scene.add(mesh);
        this.manureMeshes.set(m.id, mesh);
      }
    }

    // 6. Collectible eggs (chicken / duck / goose)
    const liveEggIds = new Set(state.duckEggs.map((e) => e.id));
    for (const [id, mesh] of this.eggMeshes.entries()) {
      if (!liveEggIds.has(id)) {
        this.untagInteractable(mesh);this.scene.remove(mesh);
        this.eggMeshes.delete(id);
      }
    }
    for (const e of state.duckEggs) {
      if (!this.eggMeshes.has(e.id)) {
        const mesh = this.cloneAsset('duck_egg');
        mesh.position.set(e.position.x, 0, e.position.z);
        const scale = e.kind === 'goose' ? 1.35 : e.kind === 'chicken' ? 0.85 : 1.05;
        mesh.scale.setScalar(scale);
        this.tagInteractable(mesh, { targetType: 'duck_egg', targetId: e.id });
        this.scene.add(mesh);
        this.eggMeshes.set(e.id, mesh);
      }
    }

    // 7. Animals (pig, chicken, duck, goose, cow, cat, dog)
    for (const animal of state.animals) {
      let mesh = this.animalMeshes.get(animal.id);
      if (!mesh) {
        mesh = this.cloneAsset(`animal_${animal.species}`);
        this.tagInteractable(mesh, { targetType: 'animal', targetId: animal.id });
        this.scene.add(mesh);
        this.animalMeshes.set(animal.id, mesh);
        const clips = this.clips.get('animal_' + animal.species);
        if (clips && AUTHORED_ANIMALS.has(animal.species)) this.motions.set(animal.id, new PastoralMotion(mesh, clips, animal));
      }
      const motion = this.motions.get(animal.id);
      if (motion) {
        motion.update(animal, dt);
        let shadow = this.animalContactShadows.get(animal.id);
        if (!shadow) {
          const mat = new THREE.MeshBasicMaterial({ map: this.contactShadowTex, transparent: true, opacity: .32, depthWrite: false });
          shadow = new THREE.Mesh(new THREE.PlaneGeometry(animal.species === 'cow' ? 1.0 : animal.species === 'pig' ? .98 : animal.species === 'goose' ? .50 : .42, animal.species === 'cow' ? 2.4 : animal.species === 'pig' ? 1.52 : animal.species === 'dog' || animal.species === 'cat' ? .87 : .48), mat);
          shadow.rotation.x = -Math.PI / 2;
          this.scene.add(shadow);
          this.animalContactShadows.set(animal.id, shadow);
        }
        shadow.visible=animal.behavior!=='swimming';
        shadow.position.set(animal.position.x, .031, animal.position.z);
        shadow.rotation.z = motion ? mesh.rotation.y : animal.heading;
        continue;
      }
      const isMoving =
        animal.behavior === 'wander' ||
        animal.behavior === 'moving_to_target' ||
        animal.behavior === 'following' ||
        animal.behavior === 'patrol' ||
        animal.behavior === 'mousing';
      const bob =
        animal.behavior === 'swimming'
          ? Math.sin(this.elapsed * 3.2 + animal.position.x) * 0.025 - 0.05
          : animal.behavior === 'affection'
            ? Math.abs(Math.sin(this.elapsed * 9)) * 0.1
            : isMoving
              ? Math.abs(Math.sin(this.elapsed * 6.5 + animal.position.z)) * 0.035
              : 0;
      const sleepDrop =
        animal.behavior === 'sleeping' && (animal.species === 'cat' || animal.species === 'dog') ? -0.04 : 0;
      mesh.position.set(animal.position.x, bob + sleepDrop, animal.position.z);
      mesh.rotation.y = animal.heading;
      mesh.scale.y = animal.behavior === 'sleeping' ? 0.72 : 1.0;
    }

    // 8. Particles
    if (this.grainFeedback) {
      this.grainFeedback.delay -= dt;
      if (this.grainFeedback.delay <= 0) {
        const feedback = this.grainFeedback;
        this.grainFeedback = undefined;
        this.pourGrain(feedback.target, feedback.refill);
      }
    }
    this.updateParticles(dt);
  }

  public raycastTarget(): ChoreAction | null {
    this.raycaster.setFromCamera(new THREE.Vector2(0, 0), this.camera);
    this.raycaster.far = INTERACT_REACH;
    this.actionPoint = undefined;
    const hits = this.raycaster.intersectObjects(this.interactables, true);
    const isVisible=(object:THREE.Object3D):boolean=>{
      for(let node:THREE.Object3D|null=object;node;node=node.parent)if(!node.visible)return false;
      return true;
    };
    const blockingHit = this.raycaster.intersectObjects(this.occluders, true).find((hit) => isVisible(hit.object));
    for (const hit of hits) {
      if (!isVisible(hit.object)) continue;
      if (blockingHit && blockingHit.distance < hit.distance - .025) return null;
      let curr: THREE.Object3D | null = hit.object;
      while (curr) {
        if (curr.userData?.choreAction) {
          this.actionPoint = hit.point.clone();
          return curr.userData.choreAction as ChoreAction;
        }
        curr = curr.parent;
      }
    }
    return null;
  }

  public playChoreFeedback(kind: NonNullable<ChoreResult['particleEffect']>, action: ChoreAction): void {
    if (kind === 'grain' && this.actionPoint) {
      this.audio.unlock();
      this.grainFeedback = { delay: .23, target: this.actionPoint.clone(), refill: action.targetType === 'feed_bin' };
    } else if (kind === 'heart' && this.actionPoint) {
      const shape = new THREE.Shape();
      shape.moveTo(0, -.045);
      shape.bezierCurveTo(-.085, .006, -.048, .067, 0, .025);
      shape.bezierCurveTo(.048, .067, .085, .006, 0, -.045);
      const geometry = new THREE.ShapeGeometry(shape, 12);
      for (let i = 0; i < 5; i++) {
        const material = new THREE.MeshBasicMaterial({ color: i % 2 ? 0xefac93 : 0xe17b79, transparent: true, opacity: .9, side: THREE.DoubleSide, depthWrite: false });
        const mesh = new THREE.Mesh(geometry.clone(), material);
        mesh.position.copy(this.actionPoint).add(new THREE.Vector3((Math.random()-.5)*.28, .09, (Math.random()-.5)*.28));
        this.scene.add(mesh);
        this.particles.push({ mesh, vel: new THREE.Vector3((Math.random()-.5)*.18, .55 + Math.random()*.23, (Math.random()-.5)*.18), life: 1.1, billboard: true });
      }
      geometry.dispose();
    } else {
      this.spawnParticles(kind, this.actionPoint?.clone(), action);
    }
  }

  private pourGrain(target: THREE.Vector3, refill: boolean): void {
    this.audio.grain();
    this.viewmodelRig.updateWorldMatrix(true, true);
    const scoop = this.toolMeshes.get('feed_scoop');
    const hand = scoop ? new THREE.Vector3(0, .055, -.235).applyMatrix4(scoop.matrixWorld) : this.camera.position.clone();
    const source = refill ? target : hand;
    const goal = refill ? hand : target;
    const duration = .43;
    for (let i = 0; i < 18; i++) {
      const m = new THREE.Mesh(this.grainGeo, this.grainMat);
      m.position.copy(source);
      m.scale.set(.75, .55, 1.15);
      this.scene.add(m);
      const vel = goal.clone().sub(source).multiplyScalar(1 / duration);
      vel.y += 5.2 * duration / 2;
      vel.x += (Math.random() - .5) * .35;
      vel.z += (Math.random() - .5) * .35;
      this.particles.push({ mesh: m, vel, life: duration });
    }
  }

  public spawnParticles(kind: NonNullable<ChoreResult['particleEffect']>, point?: THREE.Vector3, action?: ChoreAction): void {
    this.audio.unlock();
    if(kind==='water')this.audio.water();
    else if(kind==='dirt')this.audio.dirt();
    else this.audio.pickup();
    const origin=point??new THREE.Vector3(0,-.15,-1.2).applyMatrix4(this.camera.matrixWorld);
    const colors={grain:0xd9a83e,water:0xa6d9de,dirt:0x654728,heart:0xd96b7c,sparkle:0xe7d39a};
    const water=kind==='water';const dirt=kind==='dirt';
    const count=water?22:dirt?12:6;
    for(let i=0;i<count;i++){
      const mat=new THREE.MeshStandardMaterial({color:colors[kind],roughness:water?.16:.91,
        transparent:true,opacity:water?.67:.87,depthWrite:!water,metalness:water?.15:0});
      const mesh=new THREE.Mesh(new THREE.SphereGeometry(water?.019:dirt?.034:.024,7,5),mat);
      mesh.position.copy(origin).add(new THREE.Vector3((Math.random()-.5)*.12,.05,(Math.random()-.5)*.12));
      const vel=new THREE.Vector3((Math.random()-.5)*(water?1.2:.75),.35+Math.random()*(dirt?1.5:.65),(Math.random()-.5)*1.0);
      if(water&&action?.targetType!=='well'&&action?.targetType!=='pond'){
        this.viewmodelRig.updateWorldMatrix(true,true);
        const bucket=this.toolMeshes.get('water_bucket');
        if(bucket){const source=new THREE.Vector3(0,-.08,-.29).applyMatrix4(bucket.matrixWorld);mesh.position.copy(source);
          vel.copy(origin).sub(source).multiplyScalar(1/.39);vel.y+=1.0;vel.x+=(Math.random()-.5)*.22;}
      }
      this.scene.add(mesh);
      this.particles.push({mesh,vel,life:water?.43:.48+Math.random()*.22});
    }
  }

  private updateParticles(dt: number): void {
    const alive: Particle[] = [];
    for (const p of this.particles) {
      p.life -= dt;
      if (p.life <= 0) {
        this.scene.remove(p.mesh);
        if (p.mesh.geometry !== this.grainGeo) p.mesh.geometry.dispose();
        if (p.mesh.geometry !== this.grainGeo) (p.mesh.material as THREE.Material).dispose();
        continue;
      }
      if (!p.billboard) p.vel.y -= 5.2 * dt;
      p.mesh.position.addScaledVector(p.vel, dt);
      if (p.billboard) {
        p.mesh.quaternion.copy(this.camera.quaternion);
        (p.mesh.material as THREE.MeshBasicMaterial).opacity = Math.min(.9, p.life * 2);
        p.mesh.scale.setScalar(.8 + (1.1-p.life)*.25);
      } else if (p.mesh.geometry !== this.grainGeo) p.mesh.scale.setScalar(Math.max(.05, p.life));
      alive.push(p);
    }
    this.particles = alive;
  }

  public render(): void {
    this.camera.layers.set(0);
    if (this.composer) this.composer.render();
    else this.renderer.render(this.scene,this.camera);
    // Draw only the first-person viewmodel over the world depth buffer.
    const oldClear=this.renderer.autoClear;
    const oldShadow=this.renderer.shadowMap.autoUpdate;
    this.renderer.autoClear=false;
    this.renderer.shadowMap.autoUpdate=false;
    this.renderer.clearDepth();
    this.camera.layers.set(1);
    this.renderer.render(this.scene,this.camera);
    this.camera.layers.set(0);
    this.renderer.autoClear=oldClear;
    this.renderer.shadowMap.autoUpdate=oldShadow;
  }
}


