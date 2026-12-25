"""Reject previously unprovenanced bitmaps, check licensed source hashes and inspect release GLBs."""
from pathlib import Path
import hashlib,json,struct
ROOT=Path(__file__).resolve().parent.parent
def sha(data):return hashlib.sha256(data).hexdigest()
old=json.loads((ROOT/'blender/legacy-image-hashes.json').read_text('utf-8'))
textures=ROOT/'public/textures/photographic'
count=0
for filename in ['sources.json','publication-sources.json']:
 for label,record in json.loads((textures/filename).read_text('utf-8')).items():
  assert record['license']=='CC0 1.0',label
  for item in record['maps'].values():
   raw=(textures/item['file']).read_bytes()
   assert len(raw)==item['size'] and sha(raw)==item['sha256'],item['file']
   count+=1
for base in ['blender/textures','public/textures']:
 for p in (ROOT/base).rglob('*'):
  if p.is_file() and p.suffix.lower() in {'.jpg','.png','.hdr'}:
   assert sha(p.read_bytes()) not in old, f'Excluded legacy bitmap: {p.name}'
n=0
for p in (ROOT/'public/models').glob('*.glb'):
 a=p.read_bytes();assert struct.unpack_from('<4sII',a)==(b'glTF',2,len(a))
 jlen=struct.unpack_from('<I',a,12)[0];j=json.loads(a[20:20+jlen]);binary=a[28+jlen:]
 for image in j.get('images',[]):
  assert 'bufferView' in image and 'uri' not in image,p.name
  v=j['bufferViews'][image['bufferView']];start=v.get('byteOffset',0)
  assert sha(binary[start:start+v['byteLength']]) not in old,(p.name,image.get('name'))
  n+=1
print(f'Publication check passed: {count} licensed photographic inputs, {n} embedded GLB images, no excluded legacy hashes.')

