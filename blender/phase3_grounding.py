"""Grounding corrections for the existing farm boundary. No new playable map area.
The terrain and well are authored in Blender, with house pads sculpted into the terrain mesh."""
from pathlib import Path
import sys,json,math,bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import ROOT,REF,MODELS,SOURCES,reset,export_asset,genuine_meshes,natural_material
from realistic_phase2 import solid_material

HOMES=[(-34,-28),(-18,-36),(16,-34),(36,-26),(-38,28),(38,26)]
def smooth(v):
    v=max(0,min(1,v));return v*v*(3-2*v)
def base(x,z):
    blend=smooth((math.hypot(x,z-3)-32)/26)
    hills=8+5*math.sin(x*.038)*math.cos(z*.047)+2.7*math.sin(x*.13+z*.081)+1.4*math.cos(x*.24-z*.14)
    ridge=9*math.exp(-((math.hypot((x+4)*.8,z+75)-24)/20)**2)
    return max(0,(hills+ridge)*blend)
def ground(x,z):
    v=base(x,z)
    for hx,hz in HOMES:
        a=1-smooth((math.hypot(x-hx,z-hz)-5.9)/3.6)
        v=v*(1-a)+base(hx,hz)*a
    return v

def terrain():
    reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/'valley_terrain.blend'))
    bpy.context.preferences.filepaths.save_version=0
    o=next(o for o in genuine_meshes() if 'terrain' in o.name.lower())
    for v in o.data.vertices:
        v.co.z=ground(v.co.x,-v.co.y)
    o.data.update()
    return export_asset('valley_terrain','prop')

def well():
    reset();bpy.ops.import_scene.gltf(filepath=str(REF/'well-decoded.glb'))
    for m in bpy.data.materials:natural_material(m)
    # The reference includes a long underground shaft. Ground the surface, not the deepest vertex.
    root=bpy.data.objects.new('Well surface origin',None);bpy.context.collection.objects.link(root)
    for o in list(bpy.context.scene.objects):
        if o!=root and o.parent is None and o.type in {'MESH','EMPTY'}:o.parent=root
    root.scale=(.72,.72,.72)
    # The ground plane otherwise closes the well opening. A dark water surface sits above the yard plane,
    # below the dressed rim, while the original lower shaft stays underground.
    mat=solid_material('Well deep shaded water',(.023,.045,.043),.25,.09)
    bpy.ops.mesh.primitive_circle_add(vertices=40,radius=.44,fill_type='NGON',location=(0,0,.045))
    o=bpy.context.object;o.name='Shaded water within well mouth';o.data.materials.append(mat)
    return export_asset('well','prop')
p=MODELS/'assets-manifest.json';m=json.loads(p.read_text('utf-8'))
for e in [terrain(),well()]:
    m['assets']=[x for x in m['assets'] if x['id']!=e['id']]+[e]
m['totalTriangles']=sum(e['triangleCount'] for e in m['assets'])
p.write_text(json.dumps(m,indent=2)+'\n','utf-8')
print('Phase 3 terrain and well',m['totalTriangles'])

