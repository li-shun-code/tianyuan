from pathlib import Path
import sys,bpy,math,random,json
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import ROOT,MODELS,SOURCES,reset,export_asset,surface
from realistic_phase2 import solid_material
rng=random.Random(8)
def landbed():
 reset();N=24;verts=[];faces=[]
 # Shallow furrows, irregular soft edges, weathered dirt UV; not rectangular slabs on the road.
 for iy in range(N+1):
  for ix in range(N+1):
   u=ix/N;v=iy/N;x=(u-.5)*1.68;y=(v-.5)*1.68
   edge=min(u,1-u,v,1-v);a=min(1,edge*9)
   border=.024*math.sin(ix*.7+iy*.81)
   if ix in (0,N):x+=border
   if iy in (0,N):y+=border
   height=(.035+.046*(.5+.5*math.sin(y*15.3))+.012*math.sin(x*7+y*11)+rng.uniform(-.009,.009))*a
   verts.append((x,y,max(.005,height)))
 for iy in range(N):
  for ix in range(N):
   a=iy*(N+1)+ix;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Uneven turned topsoil');me.from_pydata(verts,[],faces);me.update()
 o=bpy.data.objects.new('Garden soil bed',me);bpy.context.collection.objects.link(o)
 mat=solid_material('Organic soil',(.42,.26,.12),.94);surface(mat,'courtyard_dirt.jpg','phase2_dirt_normal.png',.94)
 me.materials.append(mat);uv=me.uv_layers.new()
 for p in me.polygons:
  p.use_smooth=True
  for idx in p.loop_indices:
   v=me.vertices[me.loops[idx].vertex_index].co;uv.data[idx].uv=(v.x*1.38,v.y*1.38)
 return export_asset('soil_bed','prop')
def cabbage():
 reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/'cabbage_crop.blend'));bpy.context.preferences.filepaths.save_version=0
 colors=[(.12,.28,.055),(.18,.35,.065),(.26,.40,.10)]
 mats=[solid_material('Outer leafy greens '+str(i),v,.77) for i,v in enumerate(colors)]
 vein=solid_material('Cabbage leaf veins',(.38,.51,.17),.76)
 for j in range(9):
  a=j*2.399963;length=.20+rng.random()*.07;width=.075+rng.random()*.02
  verts=[];faces=[]
  for i in range(12):
   t=i/11;r=.026+t*length
   for k in range(9):
    side=(k-4)/4;w=width*(.16+.84*math.sin(math.pi*t**.82))*side
    x=math.cos(a)*r-math.sin(a)*w;y=math.sin(a)*r+math.cos(a)*w
    z=.035+.105*math.sin(math.pi*t*.92)-.023*abs(side)**1.6+.010*math.sin(t*25+side*5)*abs(side)
    verts.append((x,y,max(.019,z)))
  for i in range(11):
   for k in range(8):
    f=i*9+k;faces.append((f,f+1,f+10,f+9))
  me=bpy.data.meshes.new('Crinkled basal leaf');me.from_pydata(verts,[],faces);me.update()
  o=bpy.data.objects.new('Basal leaf '+str(j),me);bpy.context.collection.objects.link(o);me.materials.append(mats[j%3])
  for p in me.polygons:p.use_smooth=True
  # Fine raised leaf vein, three-dimensional line.
  c=bpy.data.curves.new('Leaf central vein','CURVE');c.dimensions='3D';c.resolution_u=1;c.bevel_depth=.0019;c.bevel_resolution=1
  spline=c.splines.new('POLY');spline.points.add(10)
  for i,p in enumerate(spline.points):
   t=i/10;r=.026+t*length;z=.037+.105*math.sin(math.pi*t*.92);p.co=(math.cos(a)*r,math.sin(a)*r,z,1)
  ob=bpy.data.objects.new('Raised leaf vein',c);bpy.context.collection.objects.link(ob);c.materials.append(vein)
  bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.convert(target='MESH')
 return export_asset('cabbage_crop','prop')
p=MODELS/'assets-manifest.json';m=json.loads(p.read_text('utf-8'))
for fn in [landbed,cabbage]:
 e=fn();m['assets']=[x for x in m['assets'] if x['id']!=e['id']]+[e]
m['totalTriangles']=sum(e['triangleCount'] for e in m['assets']);p.write_text(json.dumps(m,indent=2)+'\n','utf-8')
print('Soil and crop leaves exported',m['totalTriangles'])

