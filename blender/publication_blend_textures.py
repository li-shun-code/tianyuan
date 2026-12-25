"""Sanitize editable Blender sources: replace old packed images and remove nonessential external paths.
Run headless within the isolated publication candidate. No mesh or animation data is rewritten by modeling.
"""
from pathlib import Path
import bpy,hashlib,json,re
ROOT=Path(__file__).resolve().parent.parent
TEX=ROOT/'blender/textures'
mapping=json.loads((ROOT/'blender/legacy-image-hashes.json').read_text('utf-8'))
names=set(mapping.values())
counts={};external=[]
for p in sorted((ROOT/'blender/sources').glob('*.blend')):
 bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False)
 bpy.context.preferences.filepaths.save_version=0
 assert not bpy.data.libraries, 'External Blender library: '+p.name
 count=0;dirty=False
 for im in list(bpy.data.images):
  packed=im.packed_file
  old=hashlib.sha256(bytes(packed.data)).hexdigest() if packed else None
  file=Path(im.filepath.replace('\\','/')).name
  name=mapping.get(old)
  if not name:
   for entry in [file,im.name,re.sub(r'\.\d{3}$','',im.name)]:
    if entry in names:name=entry;break
  if im.users==0:
   bpy.data.images.remove(im,do_unlink=True);dirty=True;continue
  if name:
   replacement=TEX/name
   before=bytes(packed.data) if packed else b''
   new=replacement.read_bytes()
   if before!=new:
    space=im.colorspace_settings.name
    if packed:im.unpack(method='REMOVE')
    im.filepath=str(replacement);im.reload();im.colorspace_settings.name=space;im.pack()
    assert im.packed_file and hashlib.sha256(bytes(im.packed_file.data)).hexdigest()==hashlib.sha256(new).hexdigest(), (p.name,im.name)
    count+=1;dirty=True
   path='//../textures/'+name
  elif packed:
   path='//packed/'+re.sub(r'[^A-Za-z0-9_.-]+','_',im.name)
  elif im.source in {'GENERATED','VIEWER'}:continue
  else:
   external.append((p.name,im.name,im.source))
   continue
  if im.filepath!=path:im.filepath=path;dirty=True
  # All images whose original hashes were identified must have been replaced.
  im_hash=hashlib.sha256(bytes(im.packed_file.data)).hexdigest() if im.packed_file else None
  if im_hash in mapping:
   allowed=hashlib.sha256((TEX/mapping[im_hash]).read_bytes()).hexdigest()
   assert im_hash==allowed,(p.name,im.name)
 if dirty:bpy.ops.wm.save_as_mainfile(filepath=str(p))
 counts[p.name]=count
assert not external, 'Unexpected external images: '+str(external)
print('BLEND PACKED REPLACEMENTS',sum(counts.values()),counts)

