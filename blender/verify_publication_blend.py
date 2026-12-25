"""Independent check after saving sanitized Blender sources, run with Blender headless."""
from pathlib import Path
import bpy,json,hashlib
ROOT=Path(__file__).resolve().parent.parent
old=json.loads((ROOT/'blender/legacy-image-hashes.json').read_text('utf-8'))
n=0;srcs=0
for p in sorted((ROOT/'blender/sources').glob('*.blend')):
 bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False)
 assert not bpy.data.libraries,p.name
 for im in bpy.data.images:
  if im.users==0 or im.source in ['GENERATED','VIEWER']:continue
  assert im.packed_file and len(im.packed_file.data)>0,(p.name,im.name,'missing packed image')
  assert hashlib.sha256(bytes(im.packed_file.data)).hexdigest() not in old,(p.name,im.name,'excluded old image')
  assert im.filepath.startswith('//') or not Path(im.filepath).is_absolute(),(p.name,im.name,'absolute path')
  n+=1
 srcs+=1
print('Independent BLEND publication verification:',srcs,'files,',n,'packed images, no external libraries/legacy input.')


