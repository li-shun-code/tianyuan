import * as THREE from 'three';

export type RuralSurfaceKind =
  | 'meadow_grass'
  | 'courtyard_dirt'
  | 'pigpen_mud'
  | 'tilled_soil'
  | 'flagstone'
  | 'plaster'
  | 'grey_brick'
  | 'clay_tile'
  | 'wood_grain'
  | 'stone_masonry'
  | 'water_ripple'
  | 'foliage_leaves'
  | 'organic_fur'
  | 'feed_grain'
  | 'concrete_courtyard'
  | 'cream_stone_paint'
  | 'blue_color_steel'
  | 'blue_glazed_roof_tiles'
  | 'beige_floor_tiles'
  | 'white_marble_wall';

const PHOTO_TEXTURE_FILES: Partial<Record<RuralSurfaceKind, { albedo: string; bump: string }>> = {
  meadow_grass: { albedo: './textures/meadow_grass.jpg', bump: './textures/meadow_grass_bump.jpg' },
  courtyard_dirt: { albedo: './textures/courtyard_dirt.jpg', bump: './textures/courtyard_dirt_bump.jpg' },
  pigpen_mud: { albedo: './textures/courtyard_dirt.jpg', bump: './textures/courtyard_dirt_bump.jpg' },
  grey_brick: { albedo: './textures/grey_brick.jpg', bump: './textures/grey_brick_bump.jpg' },
  plaster: { albedo: './textures/plaster.jpg', bump: './textures/plaster_bump.jpg' },
  clay_tile: { albedo: './textures/clay_tile.jpg', bump: './textures/clay_tile_bump.jpg' },
  wood_grain: { albedo: './textures/wood_planks.jpg', bump: './textures/wood_planks_bump.jpg' },
  stone_masonry: { albedo: './textures/stone_masonry.jpg', bump: './textures/stone_masonry_bump.jpg' },
  flagstone: { albedo: './textures/stone_masonry.jpg', bump: './textures/stone_masonry_bump.jpg' },
  concrete_courtyard: { albedo: './textures/concrete_courtyard.jpg', bump: './textures/concrete_courtyard_bump.jpg' },
  cream_stone_paint: { albedo: './textures/cream_stone_paint.jpg', bump: './textures/cream_stone_paint_bump.jpg' },
  blue_color_steel: { albedo: './textures/blue_color_steel.jpg', bump: './textures/blue_color_steel_bump.jpg' },
  blue_glazed_roof_tiles: { albedo: './textures/blue_glazed_roof_tiles.jpg', bump: './textures/blue_glazed_roof_tiles_bump.jpg' },
  beige_floor_tiles: { albedo: './textures/beige_floor_tiles.jpg', bump: './textures/beige_floor_tiles_bump.jpg' },
  white_marble_wall: { albedo: './textures/white_marble_wall.jpg', bump: './textures/white_marble_wall_bump.jpg' },
};

const textureCache = new Map<string, THREE.Texture>();
const bumpCache = new Map<string, THREE.Texture>();
let sharedLoader: THREE.TextureLoader | null = null;

function getTextureLoader(): THREE.TextureLoader {
  if (!sharedLoader) sharedLoader = new THREE.TextureLoader();
  return sharedLoader;
}

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hashSeed(str: string): number {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function createNodeFallbackTexture(kind: RuralSurfaceKind, repeat: number, isBump: boolean): THREE.DataTexture {
  const size = 16;
  const data = new Uint8Array(size * size * 4);
  const rand = mulberry32(hashSeed(`${kind}:${isBump ? 'b' : 'c'}`));
  for (let i = 0; i < size * size; i++) {
    const v = Math.floor(110 + rand() * 80);
    data[i * 4] = v;
    data[i * 4 + 1] = isBump ? v : Math.min(255, v + 5);
    data[i * 4 + 2] = isBump ? v : Math.max(0, v - 8);
    data[i * 4 + 3] = 255;
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeat, repeat);
  tex.needsUpdate = true;
  return tex;
}

function paintCanvasTexture(kind: RuralSurfaceKind, isBump: boolean): HTMLCanvasElement {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return canvas;

  const rand = mulberry32(hashSeed(`${kind}:${isBump ? 'bump' : 'albedo'}`));
  const fillBase = (color: string) => {
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, size, size);
  };
  const addNoiseDots = (count: number, colors: string[], minR: number, maxR: number, alpha = 0.35) => {
    ctx.globalAlpha = alpha;
    for (let i = 0; i < count; i++) {
      ctx.fillStyle = colors[Math.floor(rand() * colors.length)];
      ctx.beginPath();
      ctx.arc(rand() * size, rand() * size, minR + rand() * (maxR - minR), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  };

  if (kind === 'feed_grain') {
    fillBase('#cca259');
    addNoiseDots(1800, ['#9e712b','#e5b963','#f2cc78','#c08c3d'], 1, 4.1, .95);
  } else if (kind === 'pigpen_mud') {
    fillBase(isBump ? '#767676' : '#9c825d');
    addNoiseDots(380, isBump ? ['#555', '#999', '#b0b0b0'] : ['#8f7757', '#bd9f72', '#806b50', '#d3b88c'], 3, 9, .24);
    ctx.strokeStyle = isBump ? 'rgba(215,215,215,0.4)' : 'rgba(196,169,108,0.48)';
    ctx.lineWidth = 1.4;
    for (let i = 0; i < 120; i++) {
      const x = rand() * size;
      const y = rand() * size;
      const ang = rand() * Math.PI * 2;
      const len = 5 + rand() * 9;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x + Math.cos(ang) * len, y + Math.sin(ang) * len);
      ctx.stroke();
    }
  } else if (kind === 'tilled_soil') {
    fillBase(isBump ? '#6a6a6a' : '#583f2a');
    const furrows = 8;
    const step = size / furrows;
    for (let i = 0; i < furrows; i++) {
      const y = i * step;
      const grad = ctx.createLinearGradient(0, y, 0, y + step);
      if (isBump) {
        grad.addColorStop(0, '#363636');
        grad.addColorStop(0.45, '#d4d4d4');
        grad.addColorStop(0.55, '#c4c4c4');
        grad.addColorStop(1, '#323232');
      } else {
        grad.addColorStop(0, '#3d2819');
        grad.addColorStop(0.45, '#705137');
        grad.addColorStop(0.55, '#66482f');
        grad.addColorStop(1, '#3a2617');
      }
      ctx.fillStyle = grad;
      ctx.fillRect(0, y, size, step);
    }
    addNoiseDots(280, isBump ? ['#ececec', '#2c2c2c'] : ['#4a3220', '#7e5f43'], 1, 3.2, 0.45);
  } else if (kind === 'water_ripple') {
    fillBase('#808080');
    for (let y = 0; y < size; y += 2) {
      for (let x = 0; x < size; x += 2) {
        const wave =
          Math.sin((x / size) * Math.PI * 6 + (y / size) * Math.PI * 2) * 0.5 +
          Math.cos((y / size) * Math.PI * 8 - (x / size) * Math.PI * 4) * 0.5;
        const v = Math.floor(128 + wave * 58);
        ctx.fillStyle = `rgb(${v},${v},${v})`;
        ctx.fillRect(x, y, 2, 2);
      }
    }
  } else {
    // Subtle organic hide/fur micro-grain
    fillBase(isBump ? '#808080' : '#d2c7b8');
    for (let i = 0; i < 900; i++) {
      const x = rand() * size;
      const y = rand() * size;
      const v = Math.floor(105 + rand() * 60);
      ctx.strokeStyle = `rgba(${v},${v},${v},0.35)`;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x + (rand() - 0.5) * 4, y + 3 + rand() * 4);
      ctx.stroke();
    }
  }

  return canvas;
}

export function createProceduralSurfaceTexture(
  kind: RuralSurfaceKind,
  repeat = 1,
  isBump = false,
): THREE.Texture {
  const key = `${kind}:${repeat}:${isBump ? 'bump' : 'color'}`;
  const store = isBump ? bumpCache : textureCache;
  const cached = store.get(key);
  if (cached) return cached;

  let tex: THREE.Texture;
  if (typeof document === 'undefined') {
    tex = createNodeFallbackTexture(kind, repeat, isBump);
  } else {
    const photo = PHOTO_TEXTURE_FILES[kind];
    if (photo) {
      const url = isBump ? photo.bump : photo.albedo;
      tex = getTextureLoader().load(url);
      if (!isBump) {
        tex.colorSpace = THREE.SRGBColorSpace;
      }
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(repeat, repeat);
      tex.anisotropy = 4;
    } else {
      const canvas = paintCanvasTexture(kind, isBump);
      const canvasTex = new THREE.CanvasTexture(canvas);
      if (!isBump) {
        canvasTex.colorSpace = THREE.SRGBColorSpace;
      }
      canvasTex.wrapS = THREE.RepeatWrapping;
      canvasTex.wrapT = THREE.RepeatWrapping;
      canvasTex.repeat.set(repeat, repeat);
      canvasTex.anisotropy = 4;
      canvasTex.needsUpdate = true;
      tex = canvasTex;
    }
  }

  store.set(key, tex);
  return tex;
}

let cachedFeatheredAlpha: THREE.Texture | null = null;
let cachedContactShadow: THREE.Texture | null = null;

export function createFeatheredRectAlpha(): THREE.Texture {
  if (cachedFeatheredAlpha) return cachedFeatheredAlpha;
  if (typeof document === 'undefined') {
    const tex = createNodeFallbackTexture('courtyard_dirt', 1, true);
    cachedFeatheredAlpha = tex;
    return tex;
  }
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const img = ctx.createImageData(size, size);
    const rand = mulberry32(948271);
    const feather = 0.14; // 14% soft border on each side
    for (let y = 0; y < size; y++) {
      const ny = y / (size - 1);
      const dy = Math.min(ny, 1 - ny);
      for (let x = 0; x < size; x++) {
        const nx = x / (size - 1);
        const dx = Math.min(nx, 1 - nx);
        const edge = Math.min(dx, dy);
        // Organic edge wobble using smooth low-frequency waves + micro jitter
        const wobble =
          (Math.sin(nx * 24 + ny * 9) * 0.018 +
            Math.cos(ny * 21 - nx * 11) * 0.016 +
            (rand() - 0.5) * 0.012);
        const t = Math.max(0, Math.min(1, (edge + wobble) / feather));
        const smooth = t * t * (3 - 2 * t);
        const v = Math.round(smooth * 255);
        const idx = (y * size + x) * 4;
        img.data[idx] = v;
        img.data[idx + 1] = v;
        img.data[idx + 2] = v;
        img.data[idx + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  cachedFeatheredAlpha = tex;
  return tex;
}

export function createSoftContactShadowTexture(): THREE.Texture {
  if (cachedContactShadow) return cachedContactShadow;
  if (typeof document === 'undefined') {
    const tex = createNodeFallbackTexture('courtyard_dirt', 1, true);
    cachedContactShadow = tex;
    return tex;
  }
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const cx = size / 2;
    const grad = ctx.createRadialGradient(cx, cx, size * 0.06, cx, cx, cx);
    grad.addColorStop(0.0, 'rgba(32, 26, 20, 0.85)');
    grad.addColorStop(0.45, 'rgba(36, 30, 22, 0.45)');
    grad.addColorStop(0.8, 'rgba(36, 30, 22, 0.12)');
    grad.addColorStop(1.0, 'rgba(36, 30, 22, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  cachedContactShadow = tex;
  return tex;
}

export function createRuralPbrMaterial(
  kind: RuralSurfaceKind,
  tintHex: number | string = 0xffffff,
  options: { repeat?: number; roughness?: number; metalness?: number; bumpScale?: number } = {},
): THREE.MeshStandardMaterial {
  const repeat = options.repeat ?? 1;
  const map = createProceduralSurfaceTexture(kind, repeat, false);
  const bumpMap = createProceduralSurfaceTexture(kind, repeat, true);
  return new THREE.MeshStandardMaterial({
    color: new THREE.Color(tintHex),
    map,
    bumpMap,
    bumpScale: options.bumpScale ?? 0.04,
    roughness: options.roughness ?? 0.88,
    metalness: options.metalness ?? 0.0,
    envMapIntensity: 0.72,
  });
}

function enhanceSingleMaterial(src: THREE.Material | null | undefined): THREE.MeshStandardMaterial {
  if (!src) {
    return createRuralPbrMaterial('courtyard_dirt', 0xc9b99e, { roughness: 0.9, bumpScale: 0.02 });
  }

  const holder = src as Partial<THREE.MeshStandardMaterial>;
  const matName = (src.name ?? '').toLowerCase();
  if (src instanceof THREE.MeshStandardMaterial && (matName.startsWith('painted_') || matName.startsWith('natural_'))) {
    if (src.map) src.map.anisotropy = 8;
    if (src.normalMap) src.normalMap.anisotropy = 4;
    return src;
  }

  // Preserve Blender-embedded photorealistic PBR textures (clay tiles, grey brick, plaster, wood, stone, alpha leaf cards)
  if (src instanceof THREE.MeshStandardMaterial && holder.map) {
    const palette: Partial<Record<string, RuralSurfaceKind>> = {
      weatheredpost: 'wood_grain', agedtroughwood: 'wood_grain', cedarplank: 'wood_grain', treebark: 'wood_grain',
      creamstonepaint: 'cream_stone_paint', culturalstoneplinth: 'stone_masonry', glazedbluerooftile: 'blue_glazed_roof_tiles',
    };
    const surface = palette[matName];
    if (surface) {
      const map = createProceduralSurfaceTexture(surface).clone();
      map.flipY = false;
      src.map = map;
      src.color.set('#ffffff');
      if (src.normalMap) src.normalScale.set(.42,.42);
      src.roughness = .9;
      src.needsUpdate = true;
    }
    holder.map.anisotropy = 4;
    if (matName.includes('leaf') || src.alphaTest > 0) {
      src.alphaTest = 0.42;
      src.transparent = false;
      src.side = THREE.DoubleSide;
      src.roughness = 0.72;
    } else {
      const isGlossyArch =
        matName.includes('polished') ||
        matName.includes('marble') ||
        matName.includes('glazed') ||
        matName.includes('tile');
      src.roughness = isGlossyArch ? Math.max(0.20, src.roughness) : Math.max(0.68, src.roughness);
      src.envMapIntensity = isGlossyArch ? 1.25 : 0.78;
      // Blender's glTF exporter converts Bump nodes to harsh tangent normal maps; drop or soften to avoid black blotches
      if (src.normalMap) {
        src.normalScale.set(.40,.40);
        src.needsUpdate = true;
      }
    }
    return src;
  }

  const baseColor =
    holder.color instanceof THREE.Color ? holder.color.clone() : new THREE.Color(0xd8cfc0);
  const isGlass = matName.includes('glass');
  const isMetal = matName.includes('iron') || matName.includes('brass') || (holder.metalness ?? 0) > 0.5;
  const isEye = matName.includes('eye');

  const mat = new THREE.MeshStandardMaterial({
    name: src.name ?? '',
    color: baseColor,
    roughness: isGlass ? 0.14 : typeof holder.roughness === 'number' ? holder.roughness : 0.84,
    metalness: isGlass ? 0.25 : typeof holder.metalness === 'number' ? holder.metalness : 0.0,
    envMapIntensity: isGlass || isMetal ? 1.35 : 0.75,
  });

  if (isGlass) {
    mat.color.set('#9ab4c7');
    mat.emissive.set('#6a8194');
    mat.emissiveIntensity = 0.24;
  } else if (!isMetal && !isEye) {
    // Attach subtle organic hide/feather/surface micro-grain bump to untextured Blender materials
    const isPlasterOrWall = matName.includes('plaster') || matName.includes('wall');
    if (isPlasterOrWall) {
      mat.map = createProceduralSurfaceTexture('plaster', 2, false);
      mat.bumpMap = createProceduralSurfaceTexture('plaster', 2, true);
      mat.bumpScale = 0.025;
    } else {
      mat.bumpMap = createProceduralSurfaceTexture('organic_fur', 2, true);
      mat.bumpScale = 0.015;
    }
  }

  if (!isGlass && holder.emissive instanceof THREE.Color && holder.emissive.getHex() !== 0) {
    mat.emissive = holder.emissive.clone();
    mat.emissiveIntensity = holder.emissiveIntensity ?? 0.25;
  }

  return mat;
}

export function applyRealisticRuralMaterials(root: THREE.Object3D): void {
  root.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) return;
    const matName = !Array.isArray(node.material) ? (node.material?.name ?? '').toLowerCase() : '';
    node.castShadow = true;
    node.receiveShadow = !matName.includes('leaf');
    if (Array.isArray(node.material)) {
      node.material = node.material.map((m) => enhanceSingleMaterial(m));
    } else {
      node.material = enhanceSingleMaterial(node.material);
    }
  });
}
