from pathlib import Path
import bpy,sys,math,json,random
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import ROOT,REF,MODELS,SOURCES,reset,export_asset,genuine_meshes
from realistic_phase2 import solid_material,static_prop
rng=random.Random(56)
def tray(kind):
 reset()
 bamboo=solid_material('Dry split bamboo',(.33,.23,.10),.88)
 pale=solid_material('Polished rattan weave',(.46,.32,.14),.92)
 corn=[solid_material('Dried yellow maize '+str(i),v,.64) for i,v in enumerate([(.74,.44,.07),(.85,.56,.12),(.69,.35,.043),(.82,.48,.08)])]
 chili=[solid_material('Dried scarlet chili '+str(i),v,.71) for i,v in enumerate([(.46,.028,.015),(.57,.044,.018),(.29,.020,.012)])]
 stem=solid_material('Dry stalk',(.19,.17,.056),.94)
 def ring(name,radius,z,width,mat):
    bpy.ops.mesh.primitive_torus_add(major_segments=60,minor_segments=6,location=(0,0,z),major_radius=radius,minor_radius=width)
    o=bpy.context.object;o.name=name;o.data.materials.append(mat)
 def mesh(name,verts,faces,mat):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);me.materials.append(mat)
    for p in me.polygons:p.use_smooth=True
    return o
 # Interleaved curved circular wicker strips and radiating ties rather than a solid disk.
 for i in range(1,16):ring('Woven circular reed',.031*i,.032+.0018*i,.010,bamboo if i%3 else pale)
 for j in range(24):
    a=j*math.tau/24;verts=[];faces=[]
    for i in range(15):
      r=.032+.032*i;z=.039+.0018*i+.008*(-1)**i
      for sign in [-1,1]:verts.append((math.cos(a)*r-math.sin(a)*.012*sign,math.sin(a)*r+math.cos(a)*.012*sign,z))
    for i in range(14):
      k=i*2;faces.append((k,k+1,k+3,k+2))
    mesh('Radiating basket straps',verts,faces,pale)
 ring('Woven rim lower',.516,.073,.031,bamboo)
 ring('Woven rim upper',.516,.112,.022,pale)
 def ellipsoid(loc,scale,mat,name='maize kernel'):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=6,ring_count=4,radius=1,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
 if kind=='corn':
    for i in range(5):
      a=i*math.tau/5+.15;x=math.cos(a)*.26;y=math.sin(a)*.26;axis=Vector((math.cos(a+1.3),math.sin(a+1.3),.035))
      lateral=Vector((-axis.y,axis.x,0));up=axis.cross(lateral)
      center=Vector((x,y,.12))
      body=center;ellipsoid(body,(.055,.055,.055),corn[0],'Corn cob end')
      for row in range(6):
        factor=.80+.20*math.sin((row+.5)*math.pi/6)
        for col in range(7):
          theta=col*math.tau/7+row*.10
          point=center+axis*((row-2.5)*.033)+lateral*(math.cos(theta)*.036*factor)+up*(math.sin(theta)*.036*factor)
          ellipsoid(point,(.016,.016,.016),rng.choice(corn))
 else:
    for i in range(14):
      theta=i*2.399963;r=.14+.20*(i%5)/4;cx=math.cos(theta)*r;cy=math.sin(theta)*r;angle=theta+.6;verts=[];faces=[]
      for k in range(11):
        t=k/10;rad=.021*(.3+.7*math.sin(math.pi*t))*(1-.66*t);px=cx+math.cos(angle)*(.22*t-.11);py=cy+math.sin(angle)*(.22*t-.11)+.06*t*t
        for j in range(8):
          a=j*math.tau/8;rr=rad*(1+.08*math.sin(k*1.7+j*.8))
          verts.append((px-math.sin(angle)*math.cos(a)*rr,py+math.cos(angle)*math.cos(a)*rr,.102+math.sin(a)*rr+.014*t*t))
      for k in range(10):
        for j in range(8):faces.append((k*8+j,k*8+(j+1)%8,(k+1)*8+(j+1)%8,(k+1)*8+j))
      mesh('Wrinkled dry pepper',verts,faces,rng.choice(chili))
      ellipsoid((cx-math.cos(angle)*.119,cy-math.sin(angle)*.119,.11),(.009,.025,.009),stem,'Pepper stem')
 # Render as one object to avoid hundreds of drawcalls.
 bpy.ops.object.select_all(action='DESELECT');meshes=genuine_meshes()
 for o in meshes:o.select_set(True)
 bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join()
 return export_asset('drying_'+kind,'prop')
entries=[tray('corn'),tray('chili'),static_prop('woodland_tree','alder-decoded.glb',height=6.6),
         static_prop('woodland_pine','pine-decoded.glb',height=8.5)]
m=json.loads((MODELS/'assets-manifest.json').read_text('utf-8'))
for e in entries:m['assets']=[v for v in m['assets'] if v['id']!=e['id']]+[e]
m['totalTriangles']=sum(v['triangleCount'] for v in m['assets']);(MODELS/'assets-manifest.json').write_text(json.dumps(m,indent=2)+'\n','utf-8')
print('DETAILS',[(e['id'],e['triangleCount']) for e in entries],m['totalTriangles'])

