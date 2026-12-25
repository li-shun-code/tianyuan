"""Realistic terrain architecture and foliage, authored as editable Blender meshes.
All visual mesh exports preserve the previous interaction layout and collision footprints."""
import sys,math,json,random,bpy,bmesh
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import ROOT,MODELS,SOURCES,TEX,reset,export_asset,genuine_meshes
from realistic_phase2 import solid_material,decimate,open_existing
from pastoral_phase1 import mesh_obj,tapered,ellipsoid,apply
from math import sin,cos,pi
PHOTO=ROOT/'public/textures/photographic'
# Manifest uses checked CC0 URLs; no runtime fetch. A previous texture is a deterministic offline fallback.
records=json.loads((PHOTO/'sources.json').read_text('utf-8'))
rng=random.Random(237)

def material(name,colour,rough=.85,metal=0):
    return solid_material(name,colour,rough,metal)
def image(path,linear=False):
    im=bpy.data.images.load(str(path),check_existing=True)
    im.colorspace_settings.name='Non-Color' if linear else 'sRGB'
    return im
def maps(m,paths,normal_strength=.8):
    m.use_nodes=True
    nt=m.node_tree;bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    for slot in ['Base Color','Roughness','Normal']:
        for link in list(bs.inputs[slot].links):nt.links.remove(link)
    # Retain material but replace its older maps. Old unused nodes are removed before packing.
    for node in list(nt.nodes):
        if node.type not in {'BSDF_PRINCIPLED','OUTPUT_MATERIAL'}:nt.nodes.remove(node)
    tx=nt.nodes.new('ShaderNodeTexImage');tx.image=image(paths['diff']);nt.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
    if 'rough' in paths:
        r=nt.nodes.new('ShaderNodeTexImage');r.image=image(paths['rough'],True);nt.links.new(r.outputs['Color'],bs.inputs['Roughness'])
    if 'normal' in paths:
        tx=nt.nodes.new('ShaderNodeTexImage');tx.image=image(paths['normal'],True)
        n=nt.nodes.new('ShaderNodeNormalMap');n.inputs['Strength'].default_value=normal_strength
        nt.links.new(tx.outputs['Color'],n.inputs['Color']);nt.links.new(n.outputs['Normal'],bs.inputs['Normal'])
    return m
def photo(name,label,rough=.85,normal=.78):
    m=material(name,(.52,.48,.40),rough)
    sources=records[label]['maps']
    return maps(m,{k:PHOTO/v['file'] for k,v in sources.items()},normal)
def uv_project(ob,meters=1.6,offset=(0,0),longaxis=None):
    """Texture aspect set in metres, not per object dimensions; UV follows the physical grain."""
    me=ob.data;uv=me.uv_layers.active or me.uv_layers.new(name='Photographic world scale')
    axes=[0,1,2]
    for p in me.polygons:
        n=p.normal;major=max(axes,key=lambda i:abs(n[i]))
        pairs=[i for i in axes if i!=major]
        if longaxis in pairs:pairs=[i for i in pairs if i!=longaxis]+[longaxis]
        for i in p.loop_indices:
            v=me.vertices[me.loops[i].vertex_index].co
            uv.data[i].uv=(v[pairs[0]]/meters+offset[0],v[pairs[1]]/meters+offset[1])
def box(name,loc,dim,mat,bevel=.008,uv_scale=1.5,offset=(0,0),longaxis=None,rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name
    o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        mod=o.modifiers.new('Rounded worn edges','BEVEL');mod.width=bevel;mod.segments=1;apply(o,mod)
        # Keep solid faces planar.
        wn=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');wn.keep_sharp=True;apply(o,wn)
    if mat:o.data.materials.append(mat)
    uv_project(o,uv_scale,offset,longaxis)
    o.rotation_euler.z=rot
    return o
def merge_export(id,category):
    """Save editable source first, join only render export by material batches."""
    entry=export_asset(id,category)
    bpy.ops.object.select_all(action='DESELECT')
    meshes=genuine_meshes()
    # No skinning or animations in geometry created here.
    for o in meshes:o.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join()
    bpy.ops.export_scene.gltf(filepath=str(MODELS/(id+'.glb')),export_format='GLB',
         export_materials='EXPORT',export_texcoords=True,export_normals=True,export_animations=False,export_image_format='AUTO')
    return entry
def set_world_tex(o,mat,meters=1.5):
    o.data.materials.clear();o.data.materials.append(mat);uv_project(o,meters)
def to_world(x,z,h):return (x,-z,h)

def paving():
    reset()
    yard=photo('Paving yard photographic concrete','yard_concrete',.91,.88)
    road=photo('Paving village road photographic concrete','road_concrete',.92,.85)
    joint=material('Paving compressed dark expansion joint',(.10,.09,.075),.98)
    # Poured slabs of varied lengths, shallow physical expansion gaps and gently rounded edges.
    def slab_grid(tag,cx,cz,w,d,nx,nz,mat,height):
        box(tag+' continuous concrete bed',to_world(cx,cz,.004),(w,d,.01),joint,0,2.0)
        xs=[-w/2+i*w/nx for i in range(nx+1)]
        zs=[-d/2+i*d/nz for i in range(nz+1)]
        for i in range(1,nx):xs[i]+=rng.uniform(-.05,.05)
        for i in range(1,nz):zs[i]+=rng.uniform(-.06,.06)
        for r in range(nz):
            for c in range(nx):
                a,b=xs[c],xs[c+1];u,v=zs[r],zs[r+1]
                dx,dz=b-a,v-u;top=height+rng.uniform(-.0015,.0015)
                o=box(tag+' cast slab',to_world(cx+(a+b)/2,cz+(u+v)/2,top-.012),
                      (dx-.012,dz-.012,.024),mat,.004,2.1,(rng.random(),rng.random()))
    slab_grid('Courtyard',0,-2.6,17.8,21.4,6,8,yard,.025)
    # Roads use transverse expansion lines (one full-width section), avoiding regular tile carpet.
    slab_grid('Village road',0,9.9,46,3.8,12,1,road,.024)
    slab_grid('Farm lane',0,17.6,3.4,15.6,1,5,road,.031)
    return merge_export('farm_paving','prop')

def shell():
    reset();plaster=photo('Courtyard weathered white plaster','plaster',.89,.72);brick=photo('Courtyard old grey brick','brick',.93,.8)
    tile=material('Blue black clay curved coping',(.041,.064,.080),.50,.05)
    tile2=material('Blue black varied clay coping',(.061,.080,.087),.53,.02)
    mortar=material('Darkened mortar',(.14,.15,.14),.95)
    metal=material('Black wrought iron',(.042,.044,.039),.57,.6)
    screw=material('Weathered iron hinges',(.17,.14,.10),.67,.5)
    bulb=material('Gate lantern warm glass',(.28,.22,.12),.36,.03)
    bs=bulb.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(.85,.32,.075,1);bs.inputs['Emission Strength'].default_value=0
    walls=[(-5.45,7.8,6.7,0),(5.45,7.8,6.7,0),(-8.8,-5.6,8.2,pi/2),(-8.8,4.65,6.3,pi/2),(8.8,-5.6,8.2,pi/2),(8.8,4.65,6.3,pi/2)]
    h=1.38
    for x,z,length,angle in walls:
        def loc(a,b,c):
            return to_world(x+a*cos(angle)-b*sin(angle),z+a*sin(angle)+b*cos(angle),c)
        # Main wall and stone footing retain old footprints; UV repetitions are world-scaled.
        box('Grey brick damp-proof skirting',loc(0,0,.16),(length+.025,.35,.32),brick,.007,1.8,(rng.random(),0),rot=-angle)
        box('Plastered masonry wall',loc(0,0,.80),(length,.32,1.00),plaster,.013,2.2,(rng.random(),rng.random()),rot=-angle)
        box('Stone coping support',loc(0,0,1.29),(length+.06,.42,.08),mortar,.007,1.8,rot=-angle)
        # Actual double-pitched curved tile profile, small gaps between individual fired clay tiles.
        count=math.ceil(length/.34);step=length/count
        verts=[];faces=[];mats=[]
        profile=[(-.25,1.32),(-.18,1.385),(-.08,1.415),(0,1.435),(.08,1.415),(.18,1.385),(.25,1.32)]
        for i in range(count):
            start=len(verts);a=-length/2+i*step+.005;b=a+step-.010
            wobble=rng.uniform(-.004,.004)
            for q in (a,b):
                for u,k in profile:verts.append(loc(q,u,k+wobble))
            for j in range(len(profile)-1):
                faces.append((start+j,start+j+1,start+j+1+len(profile),start+j+len(profile)));mats.append(i%5==0)
            faces.append(tuple(range(start,start+len(profile))));mats.append(i%5==0)
            faces.append(tuple(reversed(range(start+len(profile),start+2*len(profile)))));mats.append(i%5==0)
        o=mesh_obj('Individually laid clay coping tiles',verts,faces,tile)
        o.data.materials.append(tile2)
        for p,k in zip(o.data.polygons,mats):p.material_index=int(k)
        # Small structural pilasters break long monotonous wall planes.
        for a in [-length/2+.26,0,length/2-.26]:
            box('Plastered structural pier',loc(a,0,.77),(.26,.405,1.0),plaster,.012,1.2,(rng.random(),0),rot=-angle)
            box('Pier stone base',loc(a,0,.15),(.30,.43,.29),brick,.011,1.4,rot=-angle)
    for sx in [-1,1]:
        x=sx*2.15;z=7.8
        for zz,dim,mat in [(0.15,(.61,.61,.30),brick),(1.25,(.55,.55,1.92),plaster),(2.25,(.67,.68,.10),mortar),(2.34,(.70,.70,.09),tile)]:
            box('Gate pillar',to_world(x,z,zz),dim,mat,.015,1.6)
        # Six-sided metal lamp frame with real inset panes and pitched rain cap.
        box('Lamp bottom metal frame',to_world(x,z,2.42),(.31,.31,.055),metal,.008)
        box('Lamp glass',to_world(x,z,2.585),(.245,.245,.28),bulb,.015)
        for dx in [-.13,.13]:
            for dz in [-.13,.13]:box('Lamp corner mullion',to_world(x+dx,z+dz,2.586),(.021,.021,.31),metal,.003)
        box('Lamp roof',to_world(x,z,2.76),(.34,.34,.06),metal,.012)
        # Gate leaves are swung outward around their actual hinges. They remain clear of wide center entry.
        ax=-sx*.24;az=.97
        def gate(a,b,c):return to_world(x+ax*a-az*b,z+az*a+ax*b,c)
        yaw=math.atan2(-az,ax)
        for zz in [.20,1.54]:
            box('Gate long horizontal rail',gate(.86,0,zz),(1.68,.055,.06),metal,.006,rot=yaw)
        for a in [.05,1.65]:
            box('Gate vertical edge frame',gate(a,0,.89),(.055,.055,1.47),metal,.006,rot=yaw)
        for n in range(8):
            a=.17+n*.194
            top=1.62+.10*sin(n*pi/7)
            box('Gate wrought vertical bar',gate(a,0,(top+.23)/2),(.024,.024,top-.23),metal,.003,rot=yaw)
            # Finials with a blunt small pyramid, aged iron.
            bpy.ops.mesh.primitive_cone_add(vertices=4,radius1=.036,depth=.09,location=gate(a,0,top+.043))
            fin=bpy.context.object;fin.name='Gate finial';fin.data.materials.append(metal)
        for zz in [.40,1.32]:
            box('Physical gate hinge',gate(.02,-.037,zz),(.15,.085,.085),screw,.008,rot=yaw)
    return merge_export('courtyard_shell','architecture')

def fence():
    reset();wood=photo('Fence weathered real lumber','wood',.92,.82)
    dark=material('Old oxidized nail heads',(.13,.105,.079),.65,.55)
    # Reuse existing 2 m segment and 3-post footprint. The new chamfered board edges and nail heads
    # are real geometry, but small details share one render mesh.
    for j,x in enumerate([-.95,0,.95]):
        top=1.16+(.018,-.015,.010)[j]
        box('Weathered rounded fence post',(x,0,top/2),(.124,.138,top),wood,.013,.86,(j*.18,j*.11),longaxis=2)
        box('Cut post end grain',(x,0,top+.004),(.115,.130,.009),wood,.004,.72,(.12+j*.11,.23))
    for i,z in enumerate([.28,.62,.94]):
        box('Horizontal split timber rail',(0,.039,z),(2.02,.074,.115),wood,.012,1.17,(.13+i*.16,.21),longaxis=0)
        for x in [-.95,0,.95]:
            for dy in [-.006,.086]:
                bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=.0095,depth=.008,location=(x,dy,z+.012),rotation=(pi/2,0,0))
                o=bpy.context.object;o.name='Recessed iron nail';o.data.materials.append(dark)
    return merge_export('pigpen_fence','prop')

def trellis():
    reset()
    bamboo=material('Sun-bleached bamboo',(.29,.24,.095),.9)
    ring=material('Bamboo joints and twine',(.14,.12,.055),.93)
    greens=[material('Bean foliage '+str(i),v,.79) for i,v in enumerate([(.052,.125,.018),(.085,.196,.028),(.12,.25,.045),(.21,.32,.074)])]
    for m in greens:m.use_backface_culling=False
    stalk=material('Climbing bean stalk',(.135,.20,.04),.86)
    # 1.2 m wide modular trellis section, used as a Blender asset rather than faceted green spheres.
    for x in [-.48,.48]:
        for sy in [-1,1]:
            ob=tapered('Split bamboo support',[(x,sy*.40,.02),(x,sy*.22,.84),(x,0,1.65)],[.023,.021,.017],bamboo,9,0)
            for z in [.31,.66,.99,1.32]:
                yy=sy*.40*(1-z/1.65)
                bpy.ops.mesh.primitive_torus_add(major_segments=9,minor_segments=4,location=(x,yy,z),major_radius=.022,minor_radius=.0028)
                bpy.context.object.data.materials.append(ring)
    tapered('Top bamboo cross rail',[(-.6,0,1.60),(.60,0,1.61)],[.022,.019],bamboo,9,0)
    # Authored curved leaf blades, petioles, hanging long beans and winding climbing vines.
    verts=[];faces=[];matids=[]
    for side in [-1,1]:
        for x in [-.45,0,.45]:
            coords=[]
            for j in range(12):
                t=j/11;coords.append((x+.055*sin(t*pi*6),side*.33*(1-t)+.055*cos(t*pi*5),.13+1.45*t))
            tapered('Trailing vine',coords,[.007*(1-.57*j/11) for j in range(12)],stalk,6,0)
            for j in range(1,11):
                t=j/11
                for leaf in [-1,1]:
                    p=Vector(coords[j]);az=rng.uniform(-pi,pi);length=rng.uniform(.115,.235);width=length*rng.uniform(.27,.43)
                    forward=Vector((cos(az),sin(az),rng.uniform(-.35,.38))).normalized()
                    lateral=Vector((-sin(az),cos(az),.07)).normalized()
                    root=p+forward*.025;start=len(verts)
                    for k in range(6):
                        q=k/5;center=root+forward*(length*q)+Vector((0,0,.036*sin(pi*q)-.055*q*q))
                        wid=width*(.13+.87*sin(pi*q**.8))
                        for lr in [-1,0,1]:
                            verts.append(tuple(center+lateral*wid*lr+Vector((0,0,-.011*abs(lr)*sin(pi*q)))))
                    for k in range(5):
                        for lr in range(2):
                            a=start+k*3+lr;faces.append((a,a+1,a+4,a+3));matids.append(rng.randrange(4))
            for j in [4,6,8]:
                p=Vector(coords[j])+Vector((.05,side*.055,0))
                tapered('Hanging green bean',[tuple(p),tuple(p+Vector((.018,.012,-.095))),tuple(p+Vector((.035,.016,-.205)))],[.010,.009,.005],greens[1],8,0)
    ob=mesh_obj('Curved broad leaves with raised center fold',verts,faces,greens[0])
    for m in greens[1:]:ob.data.materials.append(m)
    for p,k in zip(ob.data.polygons,matids):p.material_index=k
    return merge_export('garden_trellis','prop')

def grass_tuft():
    reset();greens=[material('Meadow varied blade '+str(i),c,.83) for i,c in enumerate([(.064,.15,.025),(.10,.21,.039),(.16,.27,.055),(.23,.30,.09),(.27,.25,.09)])]
    for m in greens:m.use_backface_culling=False
    verts=[];faces=[];indices=[]
    for i in range(62):
        a=rng.random()*math.tau;r=.30*math.sqrt(rng.random());cx=r*cos(a);cy=r*sin(a)
        az=rng.random()*math.tau;length=rng.uniform(.13,.46);w=rng.uniform(.012,.025);bend=rng.uniform(.065,.22)
        start=len(verts);mi=rng.choices(range(5),[4,6,5,2,1])[0]
        for j in range(6):
            t=j/5;xx=cx+cos(az)*bend*t*t;yy=cy+sin(az)*bend*t*t;zz=length*(t-.13*t**3)
            width=w*(.16+.84*(1-t)**.66)
            for s in [-1,0,1]:verts.append((xx-sin(az)*s*width,yy+cos(az)*s*width,zz-.005*abs(s)*(1-t)))
        for j in range(5):
            for k in range(2):
                a=start+j*3+k;faces.append((a,a+1,a+4,a+3));indices.append(mi)
    ob=mesh_obj('Individual curved meadow blades',verts,faces,greens[0])
    for mat in greens[1:]:ob.data.materials.append(mat)
    for p,mi in zip(ob.data.polygons,indices):p.material_index=mi
    return export_asset('grass_tuft','prop')

def terrain():
    open_existing('valley_terrain')
    for old in list(genuine_meshes()):
        if old.name.startswith('Winding approach lane'):bpy.data.objects.remove(old,do_unlink=True)
    o=genuine_meshes()[0]
    sources=records['grass']['maps']
    m=material('Landscape photographic leaf and grass ground',(.4,.5,.3),.94)
    maps(m,{'diff':TEX/'phase4_grass_lush.jpg','normal':PHOTO/sources['normal']['file'],'rough':PHOTO/sources['rough']['file']},.48)
    o.data.materials.clear();o.data.materials.append(m)
    # Continue the lane visually into the existing valley, following the *actual* ground mesh.
    # The playable boundary and collision remain unchanged; this is a background path.
    deps=bpy.context.evaluated_depsgraph_get()
    bvh=BVHTree.FromObject(o,deps)
    vertices=[];polys=[];longitudinal=[]
    for i in range(161):
        z=25.37+i*.255;t=z-25.37
        x=3.9*sin(t*.065)+.007*t*t
        width=1.68-.52*min(1,t/18)
        for j in range(7):
            a=j/6*2-1;px=x+a*width
            hit,_,_,_=bvh.ray_cast(Vector((px,-z,90)),Vector((0,0,-1)),180)
            h=hit.z if hit else 0
            vertices.append((px,-z,h+.041+(.01*(1-abs(a)))))
            longitudinal.append(((a+1)*width/1.8,z/1.8))
    for i in range(160):
        for j in range(6):
            a=i*7+j;polys.append((a,a+7,a+8,a+1))
    lane=mesh_obj('Winding approach lane continued into valley',vertices,polys,photo('Distant gravel worn lane','road_concrete',.93,.38))
    uv=lane.data.uv_layers.new(name='Continuous lane metres')
    for entry in lane.data.loops:uv.data[entry.index].uv=longitudinal[entry.vertex_index]
    return export_asset('valley_terrain','prop')

def facade():
    open_existing('farmhouse')
    # Preserve the exact existing shell and interior. Improve the facade with actual photographic plaster.
    m=next(m for m in bpy.data.materials if 'creamstonepaint' in m.name.lower())
    paths={'diff':TEX/'phase4_facade_diff.jpg','normal':TEX/'phase4_facade_normal.png','rough':PHOTO/records['plaster']['maps']['rough']['file']}
    maps(m,paths,.66)
    # Door panels use material with actual worn bronze rather than uniformly flat dark brown.
    for material_ in bpy.data.materials:
        n=material_.name.lower()
        if 'glass' in n:
            bs=material_.node_tree.nodes.get('Principled BSDF')
            if 'railing' in n:
                bs.inputs['Base Color'].default_value=(.085,.15,.17,1);bs.inputs['Roughness'].default_value=.14
                bs.inputs['Metallic'].default_value=.12;bs.inputs['Alpha'].default_value=.33
            elif 'window' in n:
                bs.inputs['Base Color'].default_value=(.085,.13,.14,1);bs.inputs['Roughness'].default_value=.16
                bs.inputs['Metallic'].default_value=.20;bs.inputs['Alpha'].default_value=.55
            material_.surface_render_method='DITHERED'
        elif 'bronze' in n:
            bs=material_.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Roughness'].default_value=.64;bs.inputs['Metallic'].default_value=.23
    aluminum=material('Anodised balcony frames',(.075,.092,.094),.32,.55)
    curtain=material('Upstairs warm linen curtain',(.40,.35,.26),.94)
    # Separate reflected panes from matte curtain/interior instead of opaque bright blue slabs.
    for sx in [-1,1]:
        for i in range(4):
            x=sx*3.25+(i-1.5)*.96
            box('Balcony vertical glass mullion',(x,-3.405,4.24),(.036,.065,.84),aluminum,.004)
        box('Balcony top metal handrail',(sx*3.25,-3.405,4.68),(2.94,.071,.055),aluminum,.006)
        box('Balcony lower metal channel',(sx*3.25,-3.405,3.81),(2.94,.055,.058),aluminum,.006)
    for center,width,z,h in [(-3.22,1.64,5.1,1.42),(0,2.04,4.78,2.04),(3.22,1.64,5.1,1.42)]:
        verts=[];faces=[];count=40
        for i in range(count+1):
            t=i/count;x=center-width/2+t*width
            y=-1.83+.04*sin(t*math.tau*10)+.016*sin(t*math.tau*20)
            verts.extend([(x,y,z-h*.47),(x,y,z+h*.47)])
        for i in range(count):faces.append((2*i,2*i+1,2*i+3,2*i+2))
        mesh_obj('Folded linen upstairs curtain',verts,faces,curtain)
    return merge_export('farmhouse','architecture')

def village():
    open_existing('village_house')
    m=next((m for m in bpy.data.materials if 'creamstonepaint' in m.name.lower()),None)
    if m:maps(m,{'diff':TEX/'phase4_facade_diff.jpg','normal':TEX/'phase4_facade_normal.png'},.58)
    for m in bpy.data.materials:
        if 'glass' in m.name.lower():
            bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.065,.105,.12,1);bs.inputs['Roughness'].default_value=.25;bs.inputs['Metallic'].default_value=.18
    return merge_export('village_house','architecture')

def main():
    p=MODELS/'assets-manifest.json';m=json.loads(p.read_text('utf-8'))
    entries=[paving(),shell(),fence(),trellis(),grass_tuft(),terrain(),facade(),village()]
    for e in entries:m['assets']=[v for v in m['assets'] if v['id']!=e['id']]+[e]
    m['totalTriangles']=sum(v['triangleCount'] for v in m['assets']);m['maxTriangleBudget']=370000
    p.write_text(json.dumps(m,indent=2)+'\n','utf-8')
    print('PHASE4',[(e['id'],e['triangleCount']) for e in entries],m['totalTriangles'])
if __name__=='__main__':main()

