"""Phase 2: edit, rig and animate CC0 base meshes in Blender; all generated GLBs retain editable .blend source.
The four static animal bases are locally skinned, not advertised as pre-existing motion captures.
"""
import bpy, math, sys, json, random
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import (ROOT, REF, SOURCES, MODELS, TEX, reset, genuine_meshes,
    natural_material, place, bounds, export_asset, remove_nla, set_pose, pose_clip, track, surface, planar_uv, use_action, img)
from math import sin,cos,pi
def clamp(x):return max(0,min(1,x))
def smooth(x):x=clamp(x);return x*x*(3-2*x)
def decimate(o,target):
    o.data.calc_loop_triangles();count=len(o.data.loop_triangles)
    if count<=target:return
    bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new('Game resolution','DECIMATE');mod.ratio=target/count
    bpy.ops.object.modifier_apply(modifier=mod.name)
def cow():
    reset();bpy.ops.import_scene.gltf(filepath=str(REF/'cow-source-decoded.glb'))
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    for o in list(bpy.context.scene.objects):
        if o.type=='MESH' and not len(o.data.materials):bpy.data.objects.remove(o,do_unlink=True)
    meshes=genuine_meshes()
    for m in bpy.data.materials:natural_material(m,True)
    actions={a.name:a for a in bpy.data.actions};remove_nla(arm);set_pose(arm);arm.data.pose_position='REST'
    place(meshes,height=1.44,rotate=True);arm.data.pose_position='POSE'
    idle=actions['idle'];walk=actions['walk'];eat=pose_clip(arm,'Eat',actions['graze'],3.8,.50,'cow')
    rest=pose_clip(arm,'Rest',idle,4,.32,'cow',True)
    pet=pose_clip(arm,'Pet',idle,2.4,.7,'cow')
    remove_nla(arm)
    for name,action in [('Idle',idle),('Walk',walk),('Eat',eat),('Rest',rest),('Pet',pet)]:track(arm,name,action)
    return export_asset('animal_cow','animal')
def static_animal(kind,src,height):
    reset();bpy.ops.import_scene.gltf(filepath=str(REF/src))
    meshes=genuine_meshes()
    lo,hi=bounds(meshes);extent=hi-lo
    assert len(meshes)==1
    o=meshes[0];world=o.matrix_world.copy()
    o.parent=None;o.matrix_world=Matrix.Identity(4)
    scale=height/extent.z;center=Vector(((hi.x+lo.x)/2,(hi.y+lo.y)/2,lo.z))
    transform=Matrix.Rotation(pi,4,'Z')@Matrix.Scale(scale,4)@Matrix.Translation(-center)@world
    o.data.transform(transform);o.name=kind+' coat mesh'
    for m in bpy.data.materials:natural_material(m,True)
    decimate(o,13500 if kind=='cat' else 11200)
    for p in o.data.polygons:p.use_smooth=True
    W,L,H=extent.x*scale,extent.y*scale,height
    # Coordinates are authored against each measured orthographic silhouette:
    # x is the original left-to-right fraction, y is nose-to-tail, z is ground-to-top.
    def c(x,y,z):return Vector(((.5-x)*W,(.5-y)*L,z*H))
    ad=bpy.data.armatures.new(kind.capitalize()+' anatomy');arm=bpy.data.objects.new(kind.capitalize()+' skeleton',ad);bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active=arm;arm.select_set(True);o.select_set(False);bpy.ops.object.mode_set(mode='EDIT')
    specs={}
    def bone(name,head,tail,parent=None):
        p,q=c(*head),c(*tail);b=ad.edit_bones.new(name);b.head=p;b.tail=q
        if parent:b.parent=ad.edit_bones[parent]
        specs[name]=(p,q)
    cat=kind=='cat';cx=.36 if cat else .5
    if cat:
        bone('Body',(cx,.59,.51),(cx,.32,.57))
        bone('Neck',(cx,.32,.57),(cx,.19,.72),'Body')
        bone('Head',(cx,.19,.72),(cx,.03,.77),'Neck')
        bone('Tail',(cx,.72,.56),(.57,.86,.32),'Body')
        bone('TailTip',(.57,.86,.32),(.90,.96,.36),'Tail')
        for side,x in [('L',.22),('R',.51)]:
            for pair,v,mid,foot in [('Front',.28,.25,.19),('Hind',.65,.72,.64)]:
                prefix=pair+side
                bone(prefix+'Upper',(x,v,.43),(x,mid,.18),'Body')
                bone(prefix+'Lower',(x,mid,.18),(x,foot,.045),prefix+'Upper')
                bone(prefix+'Foot',(x,foot,.045),(x,foot-.07,.02),prefix+'Lower')
    else:
        base={'chicken':(.32,.58,.16,.80,.52,.20,.34,.75,.68),
              'duck':(.29,.56,.20,.81,.54,.16,.28,.77,.39),
              'goose':(.24,.57,.18,.86,.46,.18,.28,.79,.39)}[kind]
        nv,nz,hv,hz,lv,kz,hipz,tv,tz=base
        bone('Body',(.5,.58,.42),(.5,.36,.56))
        bone('Neck',(.5,nv,nz),(.5,hv,hz),'Body')
        bone('Head',(.5,hv,hz),(.5,.02,min(.92,hz+.05)),'Neck')
        bone('Tail',(.5,tv-.10,tz-.08),(.5,.97,tz+.14),'Body')
        for side,x in [('L',.27),('R',.73)]:
            bone(side+'Upper',(x,lv,hipz),(x,lv,kz),'Body')
            bone(side+'Lower',(x,lv,kz),(x,lv-.02,.045),side+'Upper')
            bone(side+'Foot',(x,lv-.02,.045),(x,lv-.15,.018),side+'Lower')
            bone('Wing'+side,(x,.37,.54),(x,.72,.43),'Body')
    bpy.ops.object.mode_set(mode='OBJECT')
    # Weight by anatomical region, then by closest bones within that region (no body-to-foot bleed).
    groups={n:o.vertex_groups.new(name=n) for n in specs}
    def distance(p,name):
        a,b=specs[name];v=b-a;t=clamp((p-a).dot(v)/v.length_squared);return (p-a-v*t).length
    def assign(weights,region,p,amount):
        if amount<=1e-5:return
        vals=sorted((distance(p,n),n) for n in region)[:2]
        raw=[(1/max(.013*H,d)**3,n) for d,n in vals];total=sum(v for v,n in raw)
        for v,n in raw:weights[n]=weights.get(n,0)+amount*v/total
    for vtx in o.data.vertices:
        p=vtx.co;nx=.5-p.x/W; ny=.5-p.y/L;nz=p.z/H
        w={};remaining=1.0
        if cat:
            tail=smooth((ny-.68)/.19)*smooth((.60-nz)/.2)
            tail=max(tail,smooth((nx-.65)/.19)*smooth((ny-.54)/.22))
            assign(w,['Tail','TailTip'],p,tail);remaining*=1-tail
            head=smooth((.39-ny)/.20)*smooth((nz-.48)/.22)
            assign(w,['Neck','Head'],p,remaining*head);remaining*=1-head
            leg=smooth((.43-nz)/.19)
            side='L' if nx<cx else 'R';pair='Front' if ny<.46 else 'Hind';pref=pair+side
            assign(w,[pref+'Upper',pref+'Lower',pref+'Foot'],p,remaining*leg);remaining*=1-leg
        else:
            head=smooth((.40-ny)/.24)*smooth((nz-(.47 if kind=='chicken' else .42))/.24)
            assign(w,['Head','Neck'],p,head);remaining*=1-head
            tail=smooth((ny-.73)/.20)*smooth((nz-.29)/.24)
            assign(w,['Tail'],p,remaining*tail);remaining*=1-tail
            cutoff=.31 if kind=='chicken' else .25
            leg=smooth((cutoff-nz)/(cutoff-.11))
            side='L' if nx<.5 else 'R'
            assign(w,[side+'Upper',side+'Lower',side+'Foot'],p,remaining*leg);remaining*=1-leg
            wing=.4*smooth((abs(nx-.5)-.16)/.30)*smooth((nz-.25)/.18)
            assign(w,['Wing'+side],p,remaining*wing);remaining*=1-wing
        w['Body']=remaining
        top=sorted(w.items(),key=lambda pair:-pair[1])[:4];sm=sum(n for _,n in top)
        for name,value in top:
            if value>1e-5:groups[name].add([vtx.index],value/sm,'REPLACE')
    skin=o.modifiers.new('Anatomy skin','ARMATURE');skin.object=arm;o.parent=arm
    arm.animation_data_create()
    def angle(name,axis,amt):
        pb=arm.pose.bones.get(name)
        if pb:
            local=pb.bone.matrix_local.to_3x3().inverted()@Vector(axis)
            pb.rotation_quaternion=pb.rotation_quaternion@Quaternion(local,amt)
    clips=[('Idle',3.6),('Walk',.85 if cat else .65),('Eat',2.2),('Rest',4.0),('Pet',2.0)]
    if kind in ('duck','goose'):clips.append(('Swim',1.1))
    for name,seconds in clips:
        action=bpy.data.actions.new(name);use_action(arm,action)
        for i in range(25):
            t=i/24;ph=t*2*pi;frame=1+round(seconds*24*i/24)
            set_pose(arm)
            lifts=0
            angle('Tail',(0,0,1),.055*sin(ph));angle('Neck',(1,0,0),.025*sin(ph))
            if name=='Walk':
                lifts=.008*H*(1-cos(2*ph))
                for side,phase in [('L',ph),('R',ph+pi)]:
                    prefs=[(side,phase)] if not cat else [('Front'+side,phase),('Hind'+side,phase+pi)]
                    for pref,p in prefs:
                        amp=.34 if cat else .38
                        a=amp*sin(p);k=.32*max(0,sin(p))
                        angle(pref+'Upper',(1,0,0),a)
                        angle(pref+'Lower',(1,0,0),-k)
                        angle(pref+'Foot',(1,0,0),-a+k)
                angle('Head',(1,0,0),.07*sin(ph))
                angle('Neck',(1,0,0),-.10*sin(ph))
            elif name=='Eat':
                down=(1-cos(ph*2))*.5
                angle('Neck',(1,0,0),-.38*down if cat else -.58*down)
                angle('Head',(1,0,0),-.18*down)
            elif name=='Rest':
                angle('Neck',(1,0,0),-.13+.012*sin(ph))
                angle('Head',(1,0,0),.07)
                lifts=.004*H*sin(ph)
            elif name=='Pet':
                angle('Head',(0,0,1),.16*sin(ph))
                angle('Tail',(0,0,1),.23*sin(2*ph))
                angle('TailTip',(0,0,1),.20*sin(2*ph))
            elif name=='Swim':
                for side,p in [('L',ph),('R',ph+pi)]:
                    angle(side+'Upper',(1,0,0),.68+.24*sin(p))
                    angle(side+'Lower',(1,0,0),-.56+.20*sin(p))
                angle('Neck',(1,0,0),.02*sin(ph));lifts=.008*H*sin(ph)
            pb=arm.pose.bones['Body'];pb.location=pb.bone.matrix_local.to_3x3().inverted()@Vector((0,0,lifts))
            for pb in arm.pose.bones:
                pb.keyframe_insert('location',frame=frame,group=pb.name);pb.keyframe_insert('rotation_quaternion',frame=frame,group=pb.name)
        arm.animation_data.action=None;set_pose(arm);track(arm,name,action)
    return export_asset('animal_'+kind,'animal')
def static_prop(id,filename,height=None,length=None,target=None,rotate=False):
    reset();bpy.ops.import_scene.gltf(filepath=str(REF/filename))
    meshes=genuine_meshes()
    for m in bpy.data.materials:natural_material(m)
    if target:
        for o in meshes:decimate(o,target)
    place(meshes,height=height,length=length,rotate=rotate)
    return export_asset(id,'prop')
def open_existing(id):
    reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/(id+'.blend')));bpy.context.preferences.filepaths.save_version=0
def solid_material(name,color,rough=.8,metal=0):
    m=bpy.data.materials.new('Natural_'+name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    return m
def cube(name,xyz,dimensions,mat,bevel=.02):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz);o=bpy.context.object;o.name=name;o.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bevel:
        mod=o.modifiers.new('Soft manufactured edges','BEVEL');mod.width=bevel;mod.segments=2;bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.materials.append(mat);return o
def cylinder(name,xyz,r,length,mat,axis='Z'):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=r,depth=length,location=xyz)
    o=bpy.context.object;o.name=name;o.data.materials.append(mat)
    if axis=='X':o.rotation_euler.y=pi/2
    if axis=='Y':o.rotation_euler.x=pi/2
    return o
def farmhouse():
    open_existing('farmhouse')
    texmap={'creamstonepaint':('cream_stone_paint.jpg','phase2_cream_normal.png',.85),
        'culturalstoneplinth':('stone_masonry.jpg','phase2_stone_normal.png',.90),
        'glazedbluerooftile':('blue_glazed_roof_tiles.jpg','phase2_roof_normal.png',.52),
        'glazedroofridge':('blue_glazed_roof_tiles.jpg','phase2_roof_normal.png',.60),
        'interiorwhitewall':('plaster.jpg','phase2_plaster_normal.png',.9),
        'polishedfloortile':('beige_floor_tiles.jpg','phase2_tile_normal.png',.65),
        'marbletvwall':('white_marble_wall.jpg','phase2_marble_normal.png',.47),
        'graniteStep'.lower():('stone_masonry.jpg','phase2_stone_normal.png',.83),
        'newchineseoak':('wood_planks.jpg','real_wood_normal.png',.75),
        'walnuttrim':('wood_planks.jpg','real_wood_normal.png',.82),
    }
    for m in list(bpy.data.materials):
        key=m.name.lower()
        if key in texmap:
            surface(m,*texmap[key])
            # Retain existing carefully aligned facade UV layout for architectural seams.
        else:natural_material(m)
    # Details grounded in typical contemporary Chinese rural brick villas: drainage, deep window sills,
    # aluminium security bars, individual AC conduit and dark trim, plus realistic red paper couplets.
    grey=solid_material('Painted drainpipe',(.20,.26,.28),.65)
    sill=solid_material('Granite sill',(.30,.32,.32),.86)
    bar=solid_material('Stainless security grille',(.44,.46,.47),.5,.55)
    for x in (-4.98,4.98):
        cylinder('Rain downpipe',(x,-1.99,3.43),.044,6.70,grey)
        cylinder('Drain shoe',(x,-2.10,.25),.047,.23,grey,'Y')
    for x in (-3.0,3.0):
        cube('Deep drip sill',(x,-1.99,1.19),(2.04,.39,.09),sill,.018)
        for i in range(7):
            cylinder('Fine window security rod',(x-.83+i*.275,-1.985,1.99),.014,1.46,bar)
        for z in (1.57,2.40):
            cylinder('Horizontal security rail',(x,-2.0,z),.018,1.86,bar,'X')
    # Print rather than floating text; the paper texture is a local generated calligraphy raster.
    for o in genuine_meshes():
        if o.name.startswith('CoupletGold'):o.hide_render=True;o.hide_set(True)
        if o.name.startswith('CoupletSide') or o.name=='CoupletTop':
            nm='couplet-horizontal.png' if o.name=='CoupletTop' else ('couplet-left.png' if o.location.x<0 else 'couplet-right.png')
            m=bpy.data.materials.new('Natural_chunlian_'+o.name);m.use_nodes=True
            n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=img(nm);bs=m.node_tree.nodes.get('Principled BSDF');m.node_tree.links.new(n.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.86
            o.data.materials.clear();o.data.materials.append(m)
            uv=o.data.uv_layers.active or o.data.uv_layers.new()
            for poly in o.data.polygons:
                for idx in poly.loop_indices:
                    v=o.data.vertices[o.data.loops[idx].vertex_index].co
                    mn=Vector([min(vv.co[k] for vv in o.data.vertices) for k in range(3)]);mx=Vector([max(vv.co[k] for vv in o.data.vertices) for k in range(3)])
                    uv.data[idx].uv=((v.x-mn.x)/max(.001,mx.x-mn.x),(v.z-mn.z)/max(.001,mx.z-mn.z))
    for o in list(bpy.context.scene.objects):
        if o.name.startswith('CoupletGold'):bpy.data.objects.remove(o,do_unlink=True)
    return export_asset('farmhouse','architecture')
def village_house():
    open_existing('farmhouse')
    # Use exported detailed villa geometry, strip interior objects for distant use while retaining real roof,
    # windows, AC and cornice. Bake down to one small set of material batches.
    keep=('wall','pier','roof','tile','cornice','deck','molding','pillar','column','win','doorframe','doorleaf','balcony','plinth','hip','ridge','step','security','rain downpipe','sill')
    for o in list(genuine_meshes()):
        if not any(k in o.name.lower() for k in keep) or any(k in o.name.lower() for k in ('marblefeature','inner','partition','kitchen','bed','interior')):
            bpy.data.objects.remove(o,do_unlink=True)
    for o in genuine_meshes():
        for mat in o.data.materials:
            if mat:natural_material(mat)
    return export_asset('village_house','architecture')
def service_prop(id,category):
    open_existing(id)
    for m in bpy.data.materials:
        nm=m.name.lower()
        if any(v in nm for v in ('handle','stave','post','timber','wood')):
            surface(m,'wood_planks.jpg','real_wood_normal.png',.83)
            for o in genuine_meshes():
                if m in o.data.materials[:]:planar_uv(o,1.3 if category=='prop' else 4)
        elif 'dirt' in nm or 'humus' in nm:
            surface(m,'courtyard_dirt.jpg','phase2_dirt_normal.png',.95)
            for o in genuine_meshes():
                if m in o.data.materials[:]:planar_uv(o,3)
        elif 'forgediron' in nm or 'ironhoop' in nm:
            natural_material(m)
            for n in m.node_tree.nodes:
                if n.type=='BSDF_PRINCIPLED':
                    n.inputs['Roughness'].default_value=.61;n.inputs['Metallic'].default_value=.62
        else:natural_material(m)
    return export_asset(id,category)
def manure():
    reset();mat=solid_material('Earthy organic compost',(.085,.060,.037),.96)
    rng=random.Random(42)
    for i in range(6):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=1,location=(rng.uniform(-.12,.12),rng.uniform(-.105,.105),.045+rng.uniform(0,.018)))
        o=bpy.context.object;o.name='Irregular compact organic fragment'
        o.scale=(rng.uniform(.06,.10),rng.uniform(.045,.08),rng.uniform(.045,.075));o.data.materials.append(mat)
        for v in o.data.vertices:v.co*=rng.uniform(.82,1.16)
        for p in o.data.polygons:p.use_smooth=True
    return export_asset('manure_pile','prop')
def market_box():
    reset();wood=solid_material('Wooden produce box',(.37,.22,.10));surface(wood,'wood_planks.jpg','real_wood_normal.png',.88)
    steel=solid_material('Nails',(.24,.22,.20),.68,.5)
    cube('Crate floor',(0,0,.10),(1.05,.64,.13),wood)
    for x in [-.50,.50]:
        for j in range(3):cube('Vented side plank',(x,0,.18+j*.14),(.055,.64,.105),wood,.008)
    for y in [-.30,.30]:
        for j in range(3):cube('Vented face plank',(0,y,.18+j*.14),(1.05,.05,.105),wood,.009)
    for x in [-.52,.52]:
        for y in [-.32,.32]:cube('Crate corner batten',(x,y,.29),(.08,.08,.49),wood,.009)
    # Local text plate in game world, on wood texture
    sign=solid_material('Produce delivery sign',(.68,.53,.32))
    sign.use_nodes=True;node=sign.node_tree.nodes.new('ShaderNodeTexImage');node.image=img('market-sign.png')
    sign.node_tree.links.new(node.outputs['Color'],sign.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
    o=cube('收货箱牌',(0,-.339,.39),(.73,.02,.19),sign,.006);uv=o.data.uv_layers.active
    for p in o.data.polygons:
        for idx in p.loop_indices:
            v=o.data.vertices[o.data.loops[idx].vertex_index].co
            uv.data[idx].uv=(v.x/.73+.5,v.z/.19+.5)
    for ob in genuine_meshes():
        if wood in ob.data.materials[:]:planar_uv(ob,3)
    return export_asset('market_box','prop')
def terrain():
    reset()
    # Blender authored continuous valley surface: walkable farm level, sculpted undulating ridges rising
    # past play area. Layered hills broaden the background without runtime geometry synthesis.
    size=200;steps=128;verts=[];faces=[]
    def h(x,z):
        d=math.hypot(x,z-3);blend=smooth((d-32)/26)
        base=8+5*sin(x*.038)*cos(z*.047)+2.7*sin(x*.13+z*.081)+1.4*cos(x*.24-z*.14)
        ridge=9.0*math.exp(-((math.hypot((x+4)*.8,z+75)-24)/20)**2)
        return max(0,(base+ridge)*blend)
    for iy in range(steps+1):
        for ix in range(steps+1):
            x=-size/2+size*ix/steps;z=-size/2+size*iy/steps
            verts.append((x,-z,h(x,z)))
    for iy in range(steps):
        for ix in range(steps):
            a=iy*(steps+1)+ix;faces.append((a,a+steps+1,a+steps+2,a+1))
    mesh=bpy.data.meshes.new('Sculpted rural valley');mesh.from_pydata(verts,[],faces);mesh.update()
    o=bpy.data.objects.new('Blender hillside terrain',mesh);bpy.context.collection.objects.link(o)
    m=solid_material('Weathered grassland',(.26,.37,.18));surface(m,'meadow_grass.jpg','phase2_meadow_normal.png',.96);mesh.materials.append(m)
    uv=mesh.uv_layers.new()
    for p in mesh.polygons:
        p.use_smooth=True
        for idx in p.loop_indices:
            v=mesh.vertices[mesh.loops[idx].vertex_index].co;uv.data[idx].uv=(v.x*.38,v.y*.38)
    return export_asset('valley_terrain','prop')
def main():
    manifest=json.loads((MODELS/'assets-manifest.json').read_text('utf-8'));entries=[]
    jobs=[lambda:cow(),lambda:static_animal('chicken','hen.glb',.47),lambda:static_animal('duck','duck.glb',.44),
           lambda:static_animal('goose','goose.glb',.81),lambda:static_animal('cat','cat.glb',.43),
           lambda:static_prop('coop_real','coop-decoded.glb',height=1.67),
           lambda:static_prop('well','well-decoded.glb',height=1.95),
           lambda:static_prop('pond_reeds','cattails-decoded.glb',height=.91),
           lambda:static_prop('pond_rock','pond-rock-decoded.glb',length=.69),
           lambda:static_prop('woodland_tree','far-tree-decoded.glb',height=5.4),
           lambda:static_prop('hay_bale','hay-decoded.glb',length=1.20),
           lambda:static_prop('electric_tricycle','tricycle.glb',length=2.05,target=13500),
           lambda:static_prop('cabbage_crop','cabbage.glb',height=.32,target=3200),
           farmhouse,village_house,manure,market_box,terrain]
    for id in ['pigpen_fence','compost_pit','pet_bowl','tool_shovel','tool_water_bucket','tool_hoe']:
        jobs.append(lambda id=id:service_prop(id,'tool' if id.startswith('tool') else 'prop'))
    for job in jobs:
        entry=job();entries.append(entry);print('PHASE2_ASSET',entry['id'],entry['triangleCount'],flush=True)
        manifest['assets']=[e for e in manifest['assets'] if e['id']!=entry['id']]+[entry]
        manifest['totalTriangles']=sum(e['triangleCount'] for e in manifest['assets'])
        manifest['maxTriangleBudget']=340000
        (MODELS/'assets-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf-8')
if __name__=='__main__':main()

