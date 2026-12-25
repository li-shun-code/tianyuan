"""Phase-one art assets: rigged painted village pig/dog, hand-carved scoop,
and courtyard pottery. Source geometry, color attributes and clips live in .blend.
Run with Blender 4.5: blender -b -t 4 --python blender/pastoral_phase1.py
"""
from __future__ import annotations
import bpy, bmesh, json, math, random, sys
from mathutils import Vector
from mathutils.noise import noise_vector
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'blender'))
from generate_assets import clear_scene, add_beveled_box, add_cyl, add_sphere, add_organic_loft, export_asset
from math import sin,cos,pi,sqrt,atan2,acos
rng=random.Random(20261225)
bpy.context.preferences.filepaths.save_version=0

def rgb(hex_code):
    vals=[int(hex_code[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v<0.04045 else ((v+.055)/1.055)**2.4 for v in vals)

def mix(a,b,t):
    t=max(0,min(1,t)); return tuple((1-t)*p+t*q for p,q in zip(a,b))

def smooth(a,b,x):
    t=max(0,min(1,(x-a)/(b-a))); return t*t*(3-2*t)

def painted(name,color,rough=.78,vertex=False):
    mat=bpy.data.materials.new('Painted_'+name)
    mat.diffuse_color=(*rgb(color),1)
    mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=mat.diffuse_color
    bs.inputs['Roughness'].default_value=rough
    if vertex:
        vc=mat.node_tree.nodes.new('ShaderNodeVertexColor');vc.layer_name='Paint'
        mat.node_tree.links.new(vc.outputs['Color'],bs.inputs['Base Color'])
    return mat

def mesh_obj(name,verts,faces,mat,sub=0):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
    if mat: me.materials.append(mat)
    for p in me.polygons: p.use_smooth=True
    if sub:
        mod=ob.modifiers.new('Sculpt smoothing','SUBSURF');mod.levels=sub; mod.render_levels=sub
        apply(ob,mod)
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
    return ob

def apply(ob,mod):
    bpy.context.view_layer.objects.active=ob
    bpy.ops.object.modifier_apply(modifier=mod.name)

def ellipsoid(name,loc,scale,mat=None,segments=24,rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=loc)
    ob=bpy.context.object; ob.name=name;ob.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if mat: ob.data.materials.append(mat)
    for p in ob.data.polygons:p.use_smooth=True
    return ob

def tapered(name,points,radii,mat=None,segments=12,sub=1):
    # Parallel-transport rings provide a round, non-pinched cross-section along an organic spine.
    verts=[];faces=[]; last=None
    for i, p in enumerate(points):
        p=Vector(p); t=(Vector(points[min(i+1,len(points)-1)])-Vector(points[max(0,i-1)])).normalized()
        u=(Vector((1,0,0))-t*t.x)
        if u.length<.1: u=Vector((0,0,1))-t*t.z
        u.normalize(); v=t.cross(u)
        if last is not None and u.dot(last)<0: u=-u;v=-v
        last=u
        r=radii[i];rx,ry=(r,r) if isinstance(r,(int,float)) else r
        for j in range(segments):
            a=2*pi*j/segments;verts.append(tuple(p+u*(cos(a)*rx)+v*(sin(a)*ry)))
    for i in range(len(points)-1):
        k=i*segments
        for j in range(segments):
            a=k+j;b=k+(j+1)%segments
            faces.append((a,b,b+segments,a+segments))
    faces.append(tuple(reversed(range(segments))));faces.append(tuple(range(len(verts)-segments,len(verts))))
    return mesh_obj(name,verts,faces,mat,sub)

def unite(name,objects,mat,voxel=.016,ratio=.52):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.join()
    ob=bpy.context.object;ob.name=name
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    ob.data.remesh_voxel_size=voxel
    ob.data.remesh_voxel_adaptivity=0
    bpy.ops.object.voxel_remesh()
    mod=ob.modifiers.new('Broad sculpt smoothing','SMOOTH');mod.factor=.9;mod.iterations=5;apply(ob,mod)
    mod=ob.modifiers.new('Game topology','DECIMATE');mod.ratio=ratio;apply(ob,mod)
    ob.data.materials.clear();ob.data.materials.append(mat)
    for p in ob.data.polygons:p.use_smooth=True
    return ob

def paint_surface(obj,color_fn):
    attr=obj.data.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='POINT')
    obj.data.color_attributes.active_color=attr
    for v in obj.data.vertices: attr.data[v.index].color=(*color_fn(obj.matrix_world@v.co),1)

def rig(name,defs):
    arm=bpy.data.armatures.new(name+'_skeleton');ob=bpy.data.objects.new(name+'_rig',arm);bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob;bpy.ops.object.mode_set(mode='EDIT')
    for label,head,tail,parent in defs:
        b=arm.edit_bones.new(label);b.head=head;b.tail=tail;b.roll=0
        if parent: b.parent=arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT');return ob

def skin(ob,arm,weight_fn):
    bpy.context.view_layer.update()
    inv=ob.matrix_world.copy()
    groups={}
    for v in ob.data.vertices:
        weights=weight_fn(inv@v.co)
        total=sum(weights.values())
        for n,w in weights.items():
            if w<.0001:continue
            if n not in groups:groups[n]=ob.vertex_groups.new(name=n)
            groups[n].add([v.index],w/total,'REPLACE')
    ob.parent=arm
    mod=ob.modifiers.new('Deformation','ARMATURE');mod.object=arm;mod.use_vertex_groups=True

def rigid(ob,arm,bone):
    skin(ob,arm,lambda _: {bone:1})

def ear(name,sign,base,tip,is_dog,outer,inner,arm,bone):
    x,y,z=base; tx,ty,tz=tip
    # Convex cartilage, inner pink dish, rolled perimeter, pointed tip; not a flat triangle.
    width=.126 if is_dog else .182
    center=Vector((x+sign*width*.30,y+.045,z+(tz-z)*.52))
    outline=[(x-sign*width*.40,y-.020,z+.012),(x+sign*width*.54,y-.042,z+.038),(tx+sign*.046,ty-.042,tz-.045),(tx,ty,tz),(tx-sign*.050,ty+.014,tz-.035),(x-sign*width*.60,y+.042,z+.074)]
    # front/back shells with matching rim
    verts=[tuple(center+Vector((0,.025,0)))]+outline+[tuple(center+Vector((0,-.025,0)))]
    f=[(0,i+1,(i+1)%6+1) for i in range(6)] + [(7,(i+1)%6+1,i+1) for i in range(6)]
    obj=mesh_obj(name,verts,f,outer,2);rigid(obj,arm,bone)
    # recessed inner ear creates a fine warm rim around its silhouette.
    ins=[tuple(center+Vector((0,.030,.008)))]+[tuple(center+(Vector(p)-center)*.62+Vector((0,.031,.009))) for p in outline]
    inner_obj=mesh_obj(name+'_inside',ins,[(0,i+1,(i+1)%6+1) for i in range(6)],inner,1);rigid(inner_obj,arm,bone)

def decorate_face(kind,arm,head_bone,side):
    pig=kind=='pig'
    eye=painted(kind+'_iris','3e2316',.29); black=painted(kind+'_pupil','140e0c',.20); cream=painted(kind+'_glint','fff3dc',.24)
    # Side-facing eyes, small iris and catchlight; brow pigmentation blends into the skin.
    for s in (-1,1):
        x=s*(.176 if pig else .113); y=.57 if pig else .634; z=.665 if pig else .746
        o=ellipsoid('Eye_L' if s>0 else 'Eye_R',(x,y,z),(.016,.028,.027),eye,20,12);rigid(o,arm,head_bone)
        o=ellipsoid('Pupil',(x+s*.013,y+.012,z+.002),(.007,.015,.018),black,16,10);rigid(o,arm,head_bone)
        o=ellipsoid('Catchlight',(x+s*.018,y+.021,z+.012),(.004,.006,.006),cream,12,8);rigid(o,arm,head_bone)
    if pig:
        nose=painted('blush_snout','d88d83',.65);nostril=painted('nostril_inside','773c3e',.91)
        o=ellipsoid('Soft snout disc',(0,.805,.515),(.128,.055,.090),nose,28,18);rigid(o,arm,head_bone)
        for s in [-1,1]:
            o=ellipsoid('Nostril',(s*.047,.854,.522),(.026,.009,.020),nostril,18,12);rigid(o,arm,head_bone)
        lips=painted('pig_mouth','a56460',.85)
        for s in [-1,1]:
            o=tapered('Mouth crease',[(s*.015,.813,.445),(s*.080,.769,.424),(s*.111,.714,.435),(s*.121,.681,.455)],[.003,.006,.005,.001],lips,9,1);rigid(o,arm,head_bone)
    else:
        nose=painted('dog_nose','332924',.35)
        o=ellipsoid('Nose',(0,.790,.638),(.064,.043,.042),nose,24,16);rigid(o,arm,head_bone)
        o=ellipsoid('Nose sheen',(-.014,.821,.657),(.023,.008,.006),painted('nose_highlight','66534a',.60),16,10);rigid(o,arm,head_bone)
        for s in [-1,1]:
            o=tapered('Smile crease',[(s*.007,.783,.595),(s*.056,.759,.587),(s*.080,.704,.591),(s*.089,.656,.612)],[.003,.006,.005,.001],nose,9,1);rigid(o,arm,head_bone)

def angle(v): return atan2(v[1],v[0])
def ik(a,b,c,target):
    # Planar two-link solution. Bend follows the anatomical resting direction.
    h=Vector((a[1],a[2])); k=Vector((b[1],b[2])); f=Vector((c[1],c[2]))
    p=Vector(target);d=p-h;L1=(k-h).length;L2=(f-k).length
    dist=max(abs(L1-L2)+1e-4,min(L1+L2-1e-4,d.length))
    ref=(k-h); whole=(f-h);bend=1 if whole.x*ref.y-whole.y*ref.x>0 else -1
    t=angle(d)+bend*acos(max(-1,min(1,(L1*L1+dist*dist-L2*L2)/(2*L1*dist))))
    joint=h+Vector((cos(t)*L1,sin(t)*L1)); lower=angle(h+d.normalized()*dist-joint)
    upper_rot=t-angle(k-h); lower_rot=lower-angle(f-k)-upper_rot
    return upper_rot,lower_rot

def author_clips(arm,kind,legs):
    # Animation actions on the saved Blender rig; world-space stride is matched in the runtime mixer.
    scene=bpy.context.scene;scene.render.fps=24
    stride=.52 if kind=='pig' else .74
    head=arm.pose.bones['head'];tail=arm.pose.bones['tail']
    for action_name,seconds in [('Idle',2),('Walk',1),('Eat',1.5),('Rest',2),('Pet',1.5)]:
        arm.animation_data_create();act=bpy.data.actions.new(action_name);arm.animation_data.action=act
        end=round(seconds*24)
        for frame in range(0,end+1,2):
            t=frame/end;a=t*2*pi
            for pb in arm.pose.bones: pb.rotation_mode='XYZ';pb.rotation_euler=(0,0,0);pb.location=(0,0,0)
            for key, (h,k,f,foot) in legs.items():
                offset={'FL':0,'FR':.5,'HL':.65,'HR':.15}[key]
                phase=(t+offset)%1
                base_y=f[1];base_z=f[2]
                if action_name=='Walk':
                    stance=.62
                    if phase<stance:
                        q=phase/stance;dy=stride*stance*(.5-q);dz=0
                    else:
                        q=(phase-stance)/(1-stance);dy=stride*stance*(-.5+smooth(0,1,q));dz=(.075 if kind=='pig' else .10)*sin(pi*q)
                elif action_name=='Rest':
                    dy=.11 if key.startswith('F') else -.09;dz=(.105 if kind=='pig' else .14)
                else:dy=0;dz=0
                up,lo=ik(h,k,f,(base_y+dy,base_z+dz))
                arm.pose.bones['upper_'+key].rotation_euler.x=up
                arm.pose.bones['lower_'+key].rotation_euler.x=lo
                arm.pose.bones['foot_'+key].rotation_euler.x=-up-lo
            body=arm.pose.bones['body']
            # body location is world Z because body bone is along Blender +Y, local Z aligns +Z.
            body.location.z=(-.105 if kind=='pig' else -.14) if action_name=='Rest' else 0
            head.rotation_euler.x={'Idle':.027*sin(a),'Walk':.05*sin(2*a),'Eat':(-.15+.035*sin(2*a) if kind=='pig' else -.53+.045*sin(2*a)),'Rest':-.16,'Pet':.14+.07*sin(a)}[action_name]
            head.rotation_euler.y=.025*sin(a) if action_name in ('Idle','Pet') else 0
            tail.rotation_euler.y=.15*sin(a) if kind=='pig' else .42*sin(2*a if action_name=='Pet' else a)
            for s,label in [(-1,'ear_L'),(1,'ear_R')]:
                arm.pose.bones[label].rotation_euler.y=s*.06*sin(a+1.2*s)
            for pb in arm.pose.bones:
                pb.keyframe_insert('rotation_euler',frame=frame,group=pb.name)
                if pb.name=='body':pb.keyframe_insert('location',frame=frame,group=pb.name)
        act.use_fake_user=True;arm.animation_data.action=None
        track=arm.animation_data.nla_tracks.new();track.name=action_name;track.strips.new(action_name,1,act);track.mute=True
    # Rest pose for model source and export; exporter explicitly exports all NLA actions.
    for pb in arm.pose.bones:pb.rotation_euler=(0,0,0);pb.location=(0,0,0)
    scene.frame_set(0)

def animal(kind):
    clear_scene();pig=kind=='pig'
    mat=painted(kind+'_coat','ffffff',.87,True)
    parts=[]
    if pig:
        parts+=[ellipsoid('Barrel',(0,-.12,.53),(.335,.59,.33)),ellipsoid('Shoulder',(0,.28,.52),(.31,.35,.31)),ellipsoid('Rump',(0,-.43,.52),(.31,.32,.28)),ellipsoid('Cheek',(0,.50,.585),(.213,.29,.207)),ellipsoid('Muzzle bridge',(0,.673,.523),(.122,.18,.127))]
        dims=(.215,.30,-.40,.47,.23,.065)
        er_base=(.145,.44,.744);er_tip=(.31,.53,.991)
    else:
        parts+=[ellipsoid('Ribcage',(0,-.02,.54),(.184,.43,.24)),ellipsoid('Forechest',(0,.27,.55),(.192,.22,.26)),ellipsoid('Haunch',(0,-.37,.54),(.187,.275,.22)),ellipsoid('Neck',(0,.39,.60),(.143,.23,.206)),ellipsoid('Skull',(0,.53,.69),(.159,.204,.155)),ellipsoid('Jowls',(0,.62,.625),(.135,.155,.11)),ellipsoid('Muzzle',(0,.712,.628),(.095,.12,.075))]
        dims=(.137,.27,-.37,.51,.275,.060)
        er_base=(.085,.46,.808);er_tip=(.146,.53,1.040)
    x,y_front,y_hind,top,kz,fz=dims
    legs={}
    defs=[('body',(0,0,.52),(0,.28,.52),None),('head',(0,.35,.57),(0,.66,.60),'body'),('tail',(0,-.61,.63),(0,-.76,.71),'body')]
    for side,label in [(-1,'L'),(1,'R')]:
        for front,limb,y in [(True,'F',y_front),(False,'H',y_hind)]:
            key=limb+label;xx=side*x
            h=(xx,y,top);k=(xx,y+(-.065 if front else .062),kz);f=(xx,y+(.013 if front else -.035),fz);foot=(xx,f[1]+.07,.027)
            legs[key]=(h,k,f,foot)
            defs.extend([('upper_'+key,h,k,'body'),('lower_'+key,k,f,'upper_'+key),('foot_'+key,f,foot,'lower_'+key)])
            start=(xx,y,top+.105)
            if pig: rs=[(.115,.135),(.106,.114),(.066,.070),(.051,.048),(.048,.040)]
            else: rs=[(.101,.123),(.086,.108),(.046,.050),(.034,.037),(.045,.051)]
            parts.append(tapered('Limb_'+key,[start,h,k,((k[0]+f[0])/2,(k[1]+f[1])/2,(k[2]+f[2])/2),f],rs,None,16,2))
    for sign,label in [(-1,'ear_L'),(1,'ear_R')]:
        defs.append((label,(sign*er_base[0],*er_base[1:]),(sign*er_tip[0],*er_tip[1:]),'head'))
    arm=rig(kind,defs)
    body=unite('Sculpted continuous '+kind+' body',parts,mat,.014 if pig else .011,.28)
    def body_weights(v):
        x,y,z=v
        head_w=max(smooth(.30,.53,y) * smooth(.36,.50,z), smooth(.50,.65,y))
        if z<top+.08 and abs(x)>dims[0]*.56:
            nearest=min(legs,key=lambda key:((x-legs[key][0][0])/.13)**2+((y-legs[key][0][1])/.19)**2)
            h,k,f,_=legs[nearest]
            if abs(y-h[1])<(.24 if pig else .21):
                leg_w=1-smooth(top-.06,top+.10,z)
                low=1-smooth(kz-.08,kz+.075,z);ft=1-smooth(fz+.012,fz+.055,z)
                return {'body':(1-leg_w)*(1-head_w),'head':(1-leg_w)*head_w,'upper_'+nearest:leg_w*(1-low),'lower_'+nearest:leg_w*low*(1-ft),'foot_'+nearest:leg_w*low*ft}
        return {'body':1-head_w,'head':head_w}
    skin(body,arm,body_weights)
    def coat(v):
        x,y,z=v
        if pig:
            c=mix(rgb('e2a497'),rgb('f5c9a8'),1-smooth(.19,.53,z))
            c=mix(c,rgb('bc7b70'),smooth(.66,.91,z)*.58)
            c=mix(c,rgb('eda095'),smooth(.45,.73,y)*.52)
            c=mix(c,rgb('a66760'),1-smooth(.05,.18,z))
            # Rosier shoulder patches and warm contour tones; no hard spots.
            c=mix(c,rgb('d78478'),.22*math.exp(-((y-.28)/.25)**2)*smooth(.1,.31,abs(x)))
        else:
            c=mix(rgb('d39a4e'),rgb('885329'),smooth(.58,.85,z)*.62)
            c=mix(c,rgb('f7dfaf'),(1-smooth(.29,.52,z))*.9)
            c=mix(c,rgb('f4dcaf'),smooth(.49,.69,y)*(1-smooth(.60,.71,z))*.92)
            c=mix(c,rgb('c07a38'),smooth(.52,.69,z)*smooth(.10,.16,abs(x))*.34)
            c=mix(c,rgb('67432c'),smooth(.68,.79,y)*smooth(.60,.69,z)*.65)
        n=noise_vector(Vector((x*15,y*9+z*3,z*20)))[0]
        brush=sin(x*100+y*32+sin(z*23)*3)*.025+n*.085
        return tuple(max(0,min(1,c0*(1+brush))) for c0 in c)
    paint_surface(body,coat)
    hoof=painted(kind+'_feet','76504a' if pig else 'eee0bd',.86)
    for key,(_,_,f,_) in legs.items():
        xf,yf,zf=f
        if pig:
            for sign in [-1,1]:
                o=ellipsoid('Cloven hoof',(xf+sign*.025,yf+.021,.037),(.026,.060,.036),hoof,20,12);rigid(o,arm,'foot_'+key)
        else:
            o=ellipsoid('Padded paw',(xf,yf+.025,.046),(.051,.078,.044),hoof,24,14);rigid(o,arm,'foot_'+key)
            nail=painted('subtle_claw','78694b',.9)
            for shift in [-.027,0,.027]:
                o=ellipsoid('Claw',(xf+shift,yf+.085,.025),(.009,.012,.014),nail,10,8);rigid(o,arm,'foot_'+key)
    outer=painted(kind+'_ear','d98a7f' if pig else 'bd813e',.86);inner=painted(kind+'_ear_inside','b76562' if pig else 'aa7259',.84)
    for sign,label in [(-1,'ear_L'),(1,'ear_R')]:
        ear(label,sign,(sign*er_base[0],*er_base[1:]),(sign*er_tip[0],*er_tip[1:]),not pig,outer,inner,arm,label)
    tail_mat=painted(kind+'_tail','d89987' if pig else 'c58a43',.85)
    if pig:
        pts=[(0,-.58,.63),(0,-.68,.67)]+[(.055+sin(t)*.075,-.72-cos(t)*.022,.705+cos(t)*.062) for t in [i*.45 for i in range(15)]]
        o=tapered('Spiral tail',pts,[.028,.027]+[.024-.016*i/14 for i in range(15)],tail_mat,12,1)
    else:
        pts=[(0,-.55,.58),(0,-.69,.69),(0,-.75,.84),(0,-.67,.97),(0,-.53,1.00),(0,-.42,.93),(0,-.43,.85)]
        o=tapered('Curled golden tail',pts,[.070,.080,.090,.080,.063,.040,.012],tail_mat,18,2)
    rigid(o,arm,'tail')
    decorate_face(kind,arm,'head',0)
    author_clips(arm,kind,legs)
    return export_asset('animal_'+kind,'animal')

def lathe(name,profile,mat,segments=48):
    verts=[(r*cos(i*2*pi/segments),r*sin(i*2*pi/segments),z) for r,z in profile for i in range(segments)]
    faces=[]
    for j in range(len(profile)-1):
        for i in range(segments): 
            a=j*segments+i;b=j*segments+(i+1)%segments;faces.append((a,b,b+segments,a+segments))
    faces.append(tuple(reversed(range(segments))));faces.append(tuple(range(len(verts)-segments,len(verts))))
    return mesh_obj(name,verts,faces,mat,1)

def grip(scoop):
    skin_mat=painted('hand_skin','e7b78e',.82)
    shirt=painted('indigo_cotton','546d72',.94)
    cuff=painted('sewn_cuff','31494c',.95)
    nail=painted('nails','e9c6a1',.83)
    # Positive Y goes toward tool. Bent wrist and knuckles are integrated into one smooth shape.
    if scoop:
        parts=[ellipsoid('Palm',(.016,-.035,-.047),(.047,.071,.034)),ellipsoid('Wrist',(.033,-.11,-.066),(.041,.060,.034))]
        for i in range(4):
            x=-.036+i*.025
            parts.append(tapered('CurledFinger',[(x,.011,-.042),(x,.039,-.012),(x,.031,.016),(x,.008,.019)],[.016,.014,.012,.011],None,12,1))
        parts.append(tapered('Thumb',[(.055,-.039,-.026),(.061,-.006,.011),(.035,.013,.032),(.009,.005,.033)],[.020,.019,.015,.012],None,14,1))
    else:
        parts=[ellipsoid('Palm',(0,.018,0),(.049,.083,.025)),ellipsoid('Wrist',(.015,-.075,-.01),(.038,.059,.028))]
        for i,L in enumerate([.065,.081,.077,.061]):
            x=-.039+i*.026
            parts.append(tapered('Finger',[(x,.073,0),(x,.073+L*.6,.006),(x,.073+L,.014)],[.014,.011,.008],None,12,1))
        parts.append(tapered('Thumb',[(.042,.010,.002),(.074,.039,.018),(.088,.065,.024)],[.020,.017,.010],None,14,1))
    unite('Smooth sculpted hand',parts,skin_mat,.004,.45)
    tapered('Cotton sleeve',[(.03,-.29,-.09),(.027,-.18,-.071),(.025,-.112,-.063)],[(.068,.058),(.052,.046),(.046,.042)],shirt,20,2)
    tapered('Hem seam',[(.025,-.145,-.063),(.025,-.123,-.063),(.025,-.110,-.061)],[(.053,.047),(.052,.047),(.047,.042)],cuff,22,1)

def tools(scoop):
    clear_scene();grip(scoop)
    if not scoop:return export_asset('tool_hand','tool')
    wood=painted('honey_wood','ffffff',.92,True);rim=painted('warm_rim','a97136',.92)
    handle=tapered('Carved handle',[(0,-.10,.006),(0,.015,.011),(0,.11,.014),(0,.19,.025)],[.021,.019,.021,.038],wood,20,2)
    bowl=lathe('Hollow carved grain scoop',[(.013,-.035),(.067,-.028),(.105,.003),(.124,.045),(.122,.069),(.114,.071),(.108,.045),(.088,.018),(.045,.005),(.014,.004)],wood,48)
    bowl.location.y=.225;bowl.scale=(.98,1.23,1)
    bpy.context.view_layer.update()
    def varnish(v):
        x,y,z=v;g=.5+.5*sin(x*77+sin(y*18)*1.9)
        return mix(rgb('b97536'),rgb('e1ad64'),.32+.48*g)
    for o in [handle,bowl]:paint_surface(o,varnish)
    pile_mat=painted('corn_millet_mix','d4ac52',.95)
    grain_colors=[painted('gold_kernel','efd491',.95),painted('chestnut_kernel','be8b42',.97),painted('millet_kernel','e5b85e',.95)]
    pile=ellipsoid('GrainFill',(0,.225,.038),(.102,.12,.027),pile_mat,24,16)
    bpy.ops.object.select_all(action='DESELECT');pile.select_set(True);bpy.context.view_layer.objects.active=pile
    kernels=[]
    for i in range(110):
        a=rng.random()*2*pi;r=sqrt(rng.random())*.095
        o=ellipsoid('Kernel',(r*cos(a),.225+1.12*r*sin(a),.041+.027*sqrt(max(0,1-(r/.103)**2))),(.009,.006,.0045),grain_colors[i%3],8,5);kernels.append(o)
    for o in kernels:o.select_set(True)
    pile.select_set(True);bpy.context.view_layer.objects.active=pile;bpy.ops.object.join()
    return export_asset('tool_feed_scoop','tool')

def courtyard_pottery():
    clear_scene()
    terracotta=painted('clay','ffffff',.91,True)
    leaf=painted('leaf_ochre_green','ffffff',.96,True)
    bloom=painted('geranium_bloom','c36e50',.9)
    petal=painted('geranium_petal','ecae75',.85)
    dirt=painted('soil','68482b',.98)
    for ix,(x,size) in enumerate([(-.63,.93),(.03,1.31),(.76,.83)]):
        pot=lathe('Thrown clay pot',[(.06,.014),(.19,.02),(.235,.13),(.236,.28),(.225,.36),(.230,.392),(.210,.401),(.193,.37),(.199,.29),(.17,.14),(.045,.06)],terracotta,32)
        pot.location.x=x;pot.scale=(size,size,size)
        bpy.context.view_layer.update()
        paint_surface(pot,lambda v:mix(rgb('a85d3f'),rgb('d59561'),.45+.18*sin(v.z*64)+.11*sin(v.x*35+v.z*14)))
        ellipsoid('Garden loam',(x,0,.30*size),(.181*size,.181*size,.035*size),dirt,24,12)
        for j in range(12):
            a=2*pi*j/12+rng.uniform(-.2,.2);L=rng.uniform(.38,.58)*size
            base=(x,0,.30*size);tip=(x+cos(a)*L*.68,sin(a)*L*.68,.30*size+L)
            stem=tapered('Growing stem',[base,(x+cos(a)*L*.19,sin(a)*L*.19,.30*size+L*.58),tip],[.011*size,.008*size,.002*size],leaf,6,1)
            paint_surface(stem,lambda _:rgb('598347'))
            # Seam of leaves along the central vein.
            for k in range(1,4):
                t=k/4; o=Vector(base).lerp(Vector(tip),t); ang=a+(-1 if k%2 else 1)*.94
                q=o+Vector((cos(ang)*L*.42,sin(ang)*L*.42,L*.12))
                mid=o.lerp(q,.53);w=Vector((-sin(ang)*L*.12,cos(ang)*L*.12,0))
                li=mesh_obj('Painted leaf',[o,mid+w,q,mid-w,mid+Vector((0,0,L*.025))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],leaf)
                paint_surface(li,lambda v:mix(rgb('54853f'),rgb('aaca70'),smooth(o.z,q.z+.01,v.z)*.8))
            if j%3==0:
                for a2 in range(4):
                    an=a2*pi/2
                    ellipsoid('Geranium petal',(tip[0]+cos(an)*.042*size,tip[1]+sin(an)*.042*size,tip[2]),(.043*size,.035*size,.027*size),petal,10,6)
                ellipsoid('Flower heart',(tip[0],tip[1],tip[2]+.012),(.045*size,.045*size,.035*size),bloom,10,6)
    batch_static()
    return export_asset('courtyard_pottery','prop')


def batch_static():
    groups={}
    for o in list(bpy.context.scene.objects):
        if o.type=="MESH" and len(o.data.materials)==1:
            groups.setdefault(o.data.materials[0].name,[]).append(o)
    for mat,objs in groups.items():
        if len(objs)<2:continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:o.select_set(True)
        bpy.context.view_layer.objects.active=objs[0]
        bpy.ops.object.join()
        bpy.context.object.name="Batch_"+mat

def village_tree():
    clear_scene()
    bark=painted('tree_bark','ffffff',.96,True)
    leaves=painted('tree_leaf','ffffff',.95,True)
    seed=random.Random(1135)
    trunk_pts=[(0,0,0),(-.10,.02,.66),(-.02,.04,1.38),(.14,.025,2.15),(.04,0,2.8),(-.04,.05,3.45)]
    trunk=tapered('Twisted broadleaf trunk',trunk_pts,[.28,.21,.17,.14,.105,.035],bark,18,2)
    branches=[trunk]
    anchors=[]
    for i in range(9):
        a=i*2*pi/9+.38;h=1.65+(i%3)*.26
        radial=Vector((cos(a),sin(a),0))
        tangent=Vector((-sin(a),cos(a),0))
        b0=Vector((.06,0,h));b1=b0+radial*.48+Vector((0,0,.5));b2=b0+radial*1.08+tangent*.12+Vector((0,0,.92));end=b0+radial*(1.52+seed.uniform(-.18,.24))+Vector((0,0,1.25+seed.uniform(-.05,.4)))
        branches.append(tapered('Bent branch',[b0,b1,b2,end],[.11,.078,.050,.018],bark,11,1))
        anchors.append(end)
        for j in [-1,1]:
            tip=b2+radial*.42+tangent*j*.53+Vector((0,0,.45+seed.random()*.3))
            branches.append(tapered('Secondary branch',[b2,b2.lerp(tip,.55),tip],[.047,.030,.009],bark,9,1))
            anchors.append(tip)
    anchors += [Vector((-.18,.14,3.84)),Vector((.49,-.25,3.65)),Vector((-.55,.29,3.6))]
    for i in range(5):
        ang=i*2*pi/5+.2
        branches.append(tapered('Flared root',[(cos(ang)*.17,sin(ang)*.17,.24),(cos(ang)*.39,sin(ang)*.39,.06),(cos(ang)*.58,sin(ang)*.58,.008)],[.1,.07,.018],bark,9,1))
    for o in branches:
        paint_surface(o,lambda v:mix(rgb('6c4935'),rgb('a58b61'),.45+.30*sin(v.x*23+v.y*18+sin(v.z*7)*1.2)))
    verts=[];faces=[];palette=[]
    # Individually shaped overlapping leaves, in irregular clusters on the actual branches.
    for i,center in enumerate(anchors):
        for j in range(103):
            u=seed.uniform(-1,1);theta=seed.random()*2*pi;r=seed.random()**.45
            q=center+Vector((cos(theta)*sqrt(1-u*u)*r*.75,sin(theta)*sqrt(1-u*u)*r*.72,u*r*.52))
            direction=Vector((seed.uniform(-1,1),seed.uniform(-1,1),seed.uniform(-.55,.45))).normalized()
            cross=direction.cross(Vector((0,0,1))).normalized()
            if cross.length<.001:cross=Vector((1,0,0))
            cross=(cross+Vector((0,0,seed.uniform(-.65,.65)))).normalized()
            length=seed.uniform(.17,.29);width=length*seed.uniform(.32,.52)
            start=q-direction*length*.50;tip=q+direction*length*.56
            verts.extend([start,q+cross*width,tip,q-cross*width,q+Vector((0,0,length*.08))])
            k=len(verts)-5
            faces.extend([(k,k+1,k+4),(k+1,k+2,k+4),(k+2,k+3,k+4),(k+3,k,k+4)])
            c=mix(rgb('476b39'),rgb('a5bf65'),seed.random()*.74+smooth(2.7,4.3,q.z)*.25)
            palette.extend([mix(c,rgb('436137'),.2),c,mix(c,rgb('e2d99a'),.20),c,mix(c,rgb('83ab49'),.18)])
    mesh=mesh_obj('Layered painted leaves',verts,faces,leaves)
    attr=mesh.data.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='POINT')
    mesh.data.color_attributes.active_color=attr
    for i,c in enumerate(palette):attr.data[i].color=(*c,1)
    leaves.use_backface_culling=False
    batch_static()
    return export_asset('tree_pastoral','prop')

def pig_shelter():
    clear_scene()
    wood=painted('shed_oak','ffffff',.92,True); roof=painted('shed_roof','ffffff',.83,True); straw=painted('straw','d2a76a',.97)
    dark=painted('wood_end','80563d',.94)
    beams=[]
    for x in [-2.08,2.08]:
        for y,z in [(-1.30,2.20),(1.30,2.55)]:
            beams.append(tapered('Squared worn support',[(x,y,.02),(x+.018,y,z*.46),(x,y,z)],[(.11,.105),(.106,.106),(.105,.10)],wood,8,1))
            beams.append(add_beveled_box('Post footing',(.27,.27,.11),(x,y,.055),mat=dark,bevel_width=.02,uv_scale=1))
    for y,z in [(-1.30,2.17),(1.30,2.51)]:
        beams.append(add_beveled_box('Roof girder',(4.50,.18,.20),(0,y,z),mat=wood,bevel_width=.025,uv_scale=1))
        for x in [-2.05,2.05]:
            beams.append(tapered('Diagonal brace',[(x,y,z-.64),(x*.92,y,z-.32),(x*.75,y,z-.05)],[.075,.07,.06],wood,8,1))
    # Curved overlapping standing seam metal roof, aged dark teal, no giant flat blue slab.
    for i in range(15):
        x=(i-7)*.31
        o=add_beveled_box('Folded roof panel',(.316,3.30,.055),(x,0,2.44),rot=(.128,0,0),mat=roof,bevel_width=.012,uv_scale=.9)
        bpy.context.view_layer.update();paint_surface(o,lambda v:mix(rgb('446b70'),rgb('79928b'),.32+.22*sin(v.x*13+v.y*2)))
        o=add_beveled_box('Raised seam',(.036,3.32,.065),(x-.15,0,2.47),rot=(.128,0,0),mat=roof,bevel_width=.008)
        bpy.context.view_layer.update();paint_surface(o,lambda v:rgb('829b92'))
    for j in range(7):
        z=.18+j*.28
        o=add_beveled_box('Shelter back plank',(4.28,.055,.27),(0,1.36,z),mat=wood,bevel_width=.02)
        beams.append(o)
    for o in beams:
        if o.data.materials[0] != wood:continue
        bpy.context.view_layer.update();paint_surface(o,lambda v:mix(rgb('81583a'),rgb('c29b69'),.43+.19*sin(v.x*29+v.y*33+sin(v.z*6))))
    # Low loose straw bundles under shelter, built as textured tapered stems, joined to keep draw calls bounded.
    stem_verts=[];stem_faces=[]
    for j in range(560):
        x=rng.uniform(-1.95,1.95);y=rng.uniform(.05,1.18);a=rng.random()*2*pi;L=rng.uniform(.10,.28);z=.02+rng.random()*.035
        q=len(stem_verts);w=.012
        stem_verts.extend([(x,y,z),(x+cos(a)*L,y+sin(a)*L,z+.01),(x+cos(a)*L-sin(a)*w,y+sin(a)*L+cos(a)*w,z+.017),(x-sin(a)*w,y+cos(a)*w,z)])
        stem_faces.append((q,q+1,q+2,q+3))
    mesh_obj('Straw bed',stem_verts,stem_faces,straw)
    batch_static()
    return export_asset('pig_shelter','prop')

def porch_decor():
    clear_scene()
    red=painted('lantern_silk','c65b39',.88); seam=painted('lantern_seam','8d3926',.85);gold=painted('lantern_gold','e3b261',.85)
    for x in [-1.40,1.40]:
        lantern=ellipsoid('Red festival lantern',(x,0,2.57),(.17,.17,.205),red,28,18)
        for i in range(12):
            a=i*2*pi/12
            pts=[(x+cos(a)*.09,sin(a)*.09,2.75),(x+cos(a)*.159,sin(a)*.159,2.65),(x+cos(a)*.176,sin(a)*.176,2.56),(x+cos(a)*.151,sin(a)*.151,2.47),(x+cos(a)*.085,sin(a)*.085,2.39)]
            tapered('Silk ribs',pts,[.004]*5,seam,6,1)
        for z in [2.77,2.38]:add_cyl('Lantern cap',.091,.036,(x,0,z),segs=24,mat=gold)
        tapered('Hanging loop',[(x,0,2.79),(x,0,2.91),(x,0,3.04)],[.006,.006,.006],gold,8,1)
        for i in range(7):
            a=i*2*pi/7
            tapered('Tassel',[(x+cos(a)*.023,sin(a)*.023,2.36),(x+cos(a)*.026,sin(a)*.026,2.28),(x+cos(a)*.035,sin(a)*.035,2.21)],[.004,.003,.0015],gold,6,1)
    font=bpy.data.fonts.load(r'C:\Windows\Fonts\simhei.ttf')
    for x,content in [(-1.16,'春到农家喜盈门'),(1.16,'风调雨顺年年好')]:
        for i,char in enumerate(content):
            curve=bpy.data.curves.new('Couplet character','FONT');curve.body=char;curve.font=font;curve.align_x='CENTER';curve.align_y='CENTER';curve.size=.148;curve.resolution_u=2
            ob=bpy.data.objects.new(char,curve);bpy.context.collection.objects.link(ob)
            ob.location=(x,.302,2.31-i*.197);ob.rotation_euler=(pi/2,0,0)
            curve.materials.append(gold);bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.convert(target='MESH');ob.select_set(False)
    curve=bpy.data.curves.new('Horizontal plaque','FONT');curve.body='四季平安';curve.font=font;curve.align_x='CENTER';curve.align_y='CENTER';curve.size=.158;curve.resolution_u=2
    ob=bpy.data.objects.new('四季平安',curve);bpy.context.collection.objects.link(ob);ob.location=(0,.302,2.84);ob.rotation_euler=(pi/2,0,0);curve.materials.append(gold)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob;bpy.ops.object.convert(target='MESH')
    batch_static()
    return export_asset('porch_decor','prop')

def grain_bin():
    clear_scene()
    wood=painted('cedar_bin','ffffff',.92,True)
    metal=painted('worn_brass','78634b',.55)
    dark=painted('bin_inside','6d5032',.96)
    grain=painted('corn_millet','ffffff',.95,True)
    planks=[]
    # An open chest with independent boards, rounded rims, visible interior and hinged back lid.
    for z in [.10,.29,.48,.67,.86]:
        for y in [-.43,.43]:
            planks.append(add_beveled_box('Cedar board',(1.27,.07,.18),(0,y,z),mat=wood,bevel_width=.010))
        for x in [-.60,.60]:
            planks.append(add_beveled_box('Side slat',(.075,.81,.18),(x,0,z),mat=wood,bevel_width=.010))
    planks.append(add_beveled_box('Chest floor',(1.17,.81,.08),(0,0,.10),mat=dark,bevel_width=.01))
    for x in [-.60,.60]:
        for y in [-.43,.43]:
            planks.append(add_beveled_box('Cedar corner post',(.103,.101,1.0),(x,y,.49),mat=wood,bevel_width=.012))
    for x in [-.65,.65]:
        planks.append(add_beveled_box('Rim',(.115,.97,.070),(x,0,.96),mat=wood,bevel_width=.021))
    for y in [-.45,.45]:
        planks.append(add_beveled_box('Rim',(1.38,.115,.070),(0,y,.96),mat=wood,bevel_width=.021))
    for j in range(7):
        x=(j-3)*.192
        planks.append(add_beveled_box('Hinged lid slat',(.189,.96,.049),(x,.612,1.385),rot=(1.18,0,0),mat=wood,bevel_width=.012))
    for x in [-.44,.44]:
        add_beveled_box('Old hinge',(.14,.14,.04),(x,.455,.988),mat=metal,bevel_width=.016)
        add_beveled_box('Front latch',(.055,.035,.12),(x,-.49,.83),mat=metal,bevel_width=.008)
    for o in planks:
        if o.data.materials[0]!=wood:continue
        bpy.context.view_layer.update();paint_surface(o,lambda v:mix(rgb('795536'),rgb('ca9d66'),.50+.22*sin(v.x*38+sin(v.z*11))+ .12*sin(v.z*25+v.y*19)))
    mound=ellipsoid('Mixed feed mound',(0,0,.735),(.555,.365,.15),grain,32,20)
    bpy.context.view_layer.update();paint_surface(mound,lambda v:mix(rgb('daa94e'),rgb('efd27b'),.48+.28*noise_vector(v*42)[0]))
    # Low-poly individual grain kernels on the exposed surface. Their changes in color read at arm's length.
    verts=[];faces=[];colors=[]
    for i in range(800):
        a=rng.random()*2*pi;r=sqrt(rng.random())*.94
        x=r*cos(a)*.54;y=r*sin(a)*.35
        z=.735+.15*sqrt(max(0,1-r*r))+.003
        l=rng.uniform(.012,.029);w=l*.53;theta=rng.random()*2*pi
        dx,dy=cos(theta)*l,sin(theta)*l;u,v=-sin(theta)*w,cos(theta)*w
        k=len(verts)
        verts.extend([(x-dx,y-dy,z),(x+u,y+v,z+.004),(x+dx,y+dy,z),(x-u,y-v,z+.004),(x,y,z+.009)])
        faces.extend([(k,k+1,k+4),(k+1,k+2,k+4),(k+2,k+3,k+4),(k+3,k,k+4)])
        c=mix(rgb('b9883c'),rgb('ffe1a6'),rng.random());colors.extend([c]*5)
    obj=mesh_obj('Hand painted grains',verts,faces,grain)
    attr=obj.data.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='POINT');obj.data.color_attributes.active_color=attr
    for i,c in enumerate(colors):attr.data[i].color=(*c,1)
    batch_static()
    return export_asset('feed_bin','prop')

def feeding_trough():
    clear_scene()
    wood=painted('trough_oak','ffffff',.94,True);iron=painted('rusted_iron','5d5141',.57);inner=painted('worn_wood','92683e',.96)
    boards=[]
    # Dimensions match the existing interaction and physical footprint.
    boards.append(add_beveled_box('Trough floor',(1.42,.50,.095),(0,0,.137),mat=wood,bevel_width=.027))
    for y in [-.244,.244]:
        rot=.17 if y>0 else -.17
        boards.append(add_beveled_box('Hewn side board',(1.50,.082,.215),(0,y,.235),rot=(rot,0,0),mat=wood,bevel_width=.022))
        boards.append(add_beveled_box('Rounded rim',(1.54,.095,.045),(0,y*1.08,.347),mat=wood,bevel_width=.024))
    for x in [-.70,.70]:
        boards.append(add_beveled_box('End panel',(.10,.56,.235),(x,0,.236),mat=wood,bevel_width=.036))
    for x in [-.50,.50]:
        boards.append(add_beveled_box('Foot block',(.18,.64,.145),(x,0,.07),mat=wood,bevel_width=.026))
        for y in [-.292,.292]:
            add_beveled_box('Metal strap',(.048,.025,.195),(x,y,.243),mat=iron,bevel_width=.008)
            for z in [.175,.305]:ellipsoid('Old nail',(x,y*1.06,z),(.018,.008,.018),iron,10,8)
    for o in boards:
        bpy.context.view_layer.update()
        paint_surface(o,lambda v:mix(rgb('876342'),rgb('d1aa75'),.45+.31*sin(v.x*8+sin(v.z*33)*2)))
    batch_static()
    return export_asset('pig_trough','prop')

def main():
    manifest_path=ROOT/'public/models/assets-manifest.json';m=json.loads(manifest_path.read_text('utf-8'))
    replacements=[animal('pig'),animal('dog'),tools(False),tools(True),courtyard_pottery(),village_tree(),pig_shelter(),porch_decor(),grain_bin(),feeding_trough()]
    for item in replacements:
        m['assets']=[e for e in m['assets'] if e['id']!=item['id']]+[item]
    m['totalTriangles']=sum(e['triangleCount'] for e in m['assets'])
    manifest_path.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Phase one assets:',[(e['id'],e['triangleCount']) for e in replacements])
if __name__=='__main__':main()

