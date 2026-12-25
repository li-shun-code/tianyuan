from pathlib import Path
import sys,bpy,math,json,random
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import ROOT,SOURCES,MODELS,reset,genuine_meshes,export_asset
from realistic_phase2 import solid_material
def rice():
 reset();rng=random.Random(71)
 greens=[solid_material('Young rice leaf '+str(i),c,.86) for i,c in enumerate([(.16,.29,.072),(.27,.38,.085),(.36,.42,.095)])]
 straw=solid_material('Ripening grain panicle',(.48,.39,.12),.88)
 verts=[];faces=[];mats=[]
 # Each tuft uses authored mesh strips with a tapered folded midrib and drooping grain heads.
 for j in range(7):
    angle=j*2.39996;rad=.028+(j%3)*.019;cx=math.cos(angle)*rad;cy=math.sin(angle)*rad
    length=.56+rng.random()*.20;leafwidth=.025+rng.random()*.017
    for leaf in range(2):
      ang=angle+leaf*.8;start=len(verts)
      for k in range(7):
        t=k/6;h=length*t;out=.07*t+.20*t*t
        if leaf==1:h*=.82;out*=1.32
        w=leafwidth*math.sin(math.pi*(t*.94+.04))*(1-.38*t)
        x=cx+math.cos(ang)*out;y=cy+math.sin(ang)*out
        for side in [-1,0,1]:
          verts.append((x+math.sin(ang)*w*side,y-math.cos(ang)*w*side,h-(abs(side)*w*.35)))
      for k in range(6):
        for b in range(2):
          a=start+k*3+b;faces.append((a,a+1,a+4,a+3));mats.append(j%3)
    # Three-dimensional panicle silhouette, tapered angular grains at the tip.
    for k in range(5):
      t=k/4;center=Vector((cx+math.cos(angle)*(.035+.11*t*t),cy+math.sin(angle)*(.035+.11*t*t),length*.83+.13*t-.10*t*t))
      si=len(verts);r=.011*(1-.45*t)
      verts.extend([tuple(center+Vector((0,0,.016))),tuple(center+Vector((r,0,0))),tuple(center+Vector((0,r,0))),tuple(center+Vector((-r,0,0))),tuple(center+Vector((0,-r,0))),tuple(center-Vector((0,0,.016)))])
      for f in [(0,1,2),(0,2,3),(0,3,4),(0,4,1),(5,2,1),(5,3,2),(5,4,3),(5,1,4)]:faces.append(tuple(si+x for x in f));mats.append(3)
 me=bpy.data.meshes.new('Folded leaves and ripening grain');me.from_pydata(verts,[],faces);me.update()
 o=bpy.data.objects.new('Real scale rice clump',me);bpy.context.collection.objects.link(o)
 for m in greens+[straw]:m.use_backface_culling=False;me.materials.append(m)
 for p,idx in zip(me.polygons,mats):p.material_index=idx;p.use_smooth=True
 return export_asset('rice_clump','prop')
def optimize_export(id):
 reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/(id+'.blend')))
 bpy.ops.object.select_all(action='DESELECT')
 meshes=genuine_meshes()
 # Preserve editable file; only combine render-time objects in exported GLB.
 for o in meshes:o.select_set(True)
 bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join()
 bpy.ops.export_scene.gltf(filepath=str(MODELS/(id+'.glb')),export_format='GLB',export_materials='EXPORT',export_texcoords=True,export_normals=True,export_animations=False,export_image_format='AUTO')
e=rice();p=MODELS/'assets-manifest.json';m=json.loads(p.read_text('utf-8'));m['assets']=[v for v in m['assets'] if v['id']!=e['id']]+[e];m['totalTriangles']=sum(v['triangleCount'] for v in m['assets']);p.write_text(json.dumps(m,indent=2)+'\n','utf-8')
for id in ['farmhouse','village_house','market_box','manure_pile']:optimize_export(id)
print('Rice & batched render exports completed',m['totalTriangles'])

