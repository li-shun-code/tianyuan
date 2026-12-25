"""Repack legacy texture buffers without changing any geometric, rig, or animation buffer."""
from pathlib import Path
import hashlib,json,struct
ROOT=Path(__file__).resolve().parent.parent
TEX=ROOT/'blender/textures'
def sha(a):return hashlib.sha256(a).hexdigest()
def parse(raw):
 magic,version,total=struct.unpack('<4sII',raw[:12]);assert magic==b'glTF' and version==2 and total==len(raw)
 off=12;chunks={}
 while off<len(raw):
  n,t=struct.unpack('<I4s',raw[off:off+8]);chunks[t]=raw[off+8:off+8+n];off+=8+n
 return json.loads(chunks[b'JSON']),chunks[b'BIN\x00']
def pack(j,parts):
 out=bytearray()
 for i,v in enumerate(j['bufferViews']):
  out.extend(b'\x00'*((-len(out))%4));v['byteOffset']=len(out);v['byteLength']=len(parts[i]);out.extend(parts[i])
 j['buffers'][0]['byteLength']=len(out)
 out.extend(b'\x00'*((-len(out))%4))
 meta=json.dumps(j,ensure_ascii=False,separators=(',',':')).encode('utf-8');meta+=b' '*((-len(meta))%4)
 return struct.pack('<4sII',b'glTF',2,28+len(meta)+len(out))+struct.pack('<I4s',len(meta),b'JSON')+meta+struct.pack('<I4s',len(out),b'BIN\x00')+out
def views(j,b):
 return [b[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']] for v in j['bufferViews']]
def main():
 mapping=json.loads((ROOT/'blender/legacy-image-hashes.json').read_text('utf-8'))
 changed=[];count=0
 for p in (ROOT/'public/models').glob('*.glb'):
  j,b=parse(p.read_bytes());assert len(j['buffers'])==1
  assert not any(v.get('extensions') for v in j['bufferViews']),'Unexpected compressed final model '+p.name
  original=views(j,b);parts=list(original);new_idxs=set()
  for img in j.get('images',[]):
   idx=img['bufferView'];name=mapping.get(sha(parts[idx]))
   if not name:continue
   raw=(TEX/name).read_bytes()
   if raw==parts[idx]:continue
   parts[idx]=raw;new_idxs.add(idx);count+=1
  if not new_idxs:continue
  old_geometry={i:sha(x) for i,x in enumerate(original) if i not in new_idxs}
  raw=pack(j,parts);j2,b2=parse(raw);actual=views(j2,b2)
  assert all(sha(actual[i])==h for i,h in old_geometry.items()),p.name
  assert all(sha(actual[i]) not in mapping for i in new_idxs),p.name
  p.write_bytes(raw);changed.append(p.name)
 print('GLB replacements:',count,'across',len(changed),changed)
if __name__=='__main__':main()

