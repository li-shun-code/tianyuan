/** Decode public CC0 source geometry and textures into ordinary glTF for Blender.
 * Uses the Meshopt/Basis decoders already installed with the project's Three.js.
 * This preserves actual source geometry, UVs, skeletons, animation clips, and material maps.
 */
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { deflateSync } from 'node:zlib';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
const require=createRequire(import.meta.url);
const basisDir=path.resolve('node_modules/three/examples/jsm/libs/basis');
const cjs=path.resolve('blender/reference/basis_transcoder.cjs');
fs.copyFileSync(path.join(basisDir,'basis_transcoder.js'),cjs);
const BasisFactory=require(cjs);
const basis=await BasisFactory({wasmBinary:fs.readFileSync(path.join(basisDir,'basis_transcoder.wasm'))});
basis.initializeBasis();
await MeshoptDecoder.ready;
function crc32(b){let c=0xffffffff;for(const v of b){c^=v;for(let n=0;n<8;n++)c=(c>>>1)^((c&1)?0xedb88320:0);}return (c^0xffffffff)>>>0;}
function pngChunk(type, data){let t=Buffer.from(type),h=Buffer.alloc(8),tail=Buffer.alloc(4);h.writeUInt32BE(data.length);t.copy(h,4);tail.writeUInt32BE(crc32(Buffer.concat([t,data])));return Buffer.concat([h,data,tail]);}
function pngEncode(rgba,w,h){let ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(w);ihdr.writeUInt32BE(h,4);ihdr[8]=8;ihdr[9]=6;const scan=Buffer.alloc(h*(w*4+1));for(let y=0;y<h;y++)Buffer.from(rgba.buffer,rgba.byteOffset+y*w*4,w*4).copy(scan,y*(w*4+1)+1);return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),pngChunk('IHDR',ihdr),pngChunk('IDAT',deflateSync(scan,{level:7})),pngChunk('IEND',Buffer.alloc(0))]);}
function decodeKtx(b){const file=new basis.KTX2File(new Uint8Array(b));try{if(!file.isValid()||!file.startTranscoding())throw Error('bad KTX2');const w=file.getWidth(),h=file.getHeight(),size=file.getImageTranscodedSizeInBytes(0,0,0,13);const rgba=new Uint8Array(size);if(!file.transcodeImage(rgba,0,0,0,13,0,-1,-1))throw Error('failed RGBA32 transcode');if(rgba.length!==w*h*4)throw Error('bad RGBA dimensions: '+[w,h,size]);return pngEncode(rgba,w,h);}finally{file.close();file.delete();}}
for(const f of process.argv.slice(2)){
  const bytes=fs.readFileSync(f);if(bytes.subarray(0,4).toString()!=='glTF')throw Error('not GLB');
  const jl=bytes.readUInt32LE(12),g=JSON.parse(bytes.subarray(20,20+jl).toString()),bin=bytes.subarray(28+jl);
  const parts=[];
  for(const view of g.bufferViews??[]){
    const ext=view.extensions?.EXT_meshopt_compression;
    if(ext){const out=new Uint8Array(ext.count*ext.byteStride);MeshoptDecoder.decodeGltfBuffer(out,ext.count,ext.byteStride,bin.subarray(ext.byteOffset??0,(ext.byteOffset??0)+ext.byteLength),ext.mode,ext.filter??'NONE');parts.push(Buffer.from(out));delete view.extensions.EXT_meshopt_compression;if(!Object.keys(view.extensions).length)delete view.extensions;}
    else parts.push(Buffer.from(bin.subarray(view.byteOffset??0,(view.byteOffset??0)+view.byteLength)));
  }
  for(const img of g.images??[]){if(img.mimeType==='image/ktx2'){parts[img.bufferView]=decodeKtx(parts[img.bufferView]);img.mimeType='image/png';}}
  for(const tex of g.textures??[]){if(tex.extensions?.KHR_texture_basisu){tex.source=tex.extensions.KHR_texture_basisu.source;delete tex.extensions.KHR_texture_basisu;if(!Object.keys(tex.extensions).length)delete tex.extensions;}}
  for(const key of ['extensionsUsed','extensionsRequired'])if(g[key]){g[key]=g[key].filter(x=>!['EXT_meshopt_compression','KHR_texture_basisu'].includes(x));if(!g[key].length)delete g[key];}
  let offset=0,segments=[];
  for(let i=0;i<parts.length;i++){const pad=(4-offset%4)%4;if(pad){segments.push(Buffer.alloc(pad));offset+=pad;}const v=g.bufferViews[i];v.buffer=0;v.byteOffset=offset;v.byteLength=parts[i].length;segments.push(parts[i]);offset+=parts[i].length;}
  const padding=(4-offset%4)%4;segments.push(Buffer.alloc(padding));offset+=padding;const data=Buffer.concat(segments);
  g.buffers=[{byteLength:offset}];let json=Buffer.from(JSON.stringify(g));if(json.length%4)json=Buffer.concat([json,Buffer.alloc(4-json.length%4,32)]);
  const hdr=Buffer.alloc(12),jh=Buffer.alloc(8),bh=Buffer.alloc(8);hdr.write('glTF');hdr.writeUInt32LE(2,4);hdr.writeUInt32LE(28+json.length+data.length,8);jh.writeUInt32LE(json.length);jh.write('JSON',4);bh.writeUInt32LE(data.length);bh.writeUInt32LE(0x004e4942,4);
  const out=f.replace(/\.(glb|pack)$/i,'-decoded.glb');fs.writeFileSync(out,Buffer.concat([hdr,jh,json,bh,data]));console.log(out,Math.round(data.length/1024),'KiB',g.animations?.map(x=>x.name),g.extensionsRequired);
}

