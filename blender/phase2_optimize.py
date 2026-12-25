from pathlib import Path
import json,sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import MODELS,SOURCES,reset,export_asset,genuine_meshes
from realistic_phase2 import decimate
p=MODELS/'assets-manifest.json';m=json.loads(p.read_text('utf-8'))
for id,target in [('drying_corn',13000),('drying_chili',9000)]:
 reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/(id+'.blend')));bpy.context.preferences.filepaths.save_version=0
 for o in genuine_meshes():decimate(o,target)
 entry=export_asset(id,'prop');m['assets']=[e for e in m['assets'] if e['id']!=id]+[entry]
m['totalTriangles']=sum(e['triangleCount'] for e in m['assets']);p.write_text(json.dumps(m,indent=2)+'\n','utf-8');print('Updated total',m['totalTriangles'])

