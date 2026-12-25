"""Realistic sample assets made in Blender from licensed CC0 rigged meshes,
source UVs/normal maps and the existing game's editable prop models.
All transforms, pose edits, texture repaints and GLB exports are local.
"""
from __future__ import annotations
import bpy, math, json, os
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion
ROOT=Path(__file__).resolve().parent.parent
REF=ROOT/'blender/reference'
SOURCES=ROOT/'blender/sources'
MODELS=ROOT/'public/models'
TEX=ROOT/'blender/textures'
bpy.context.preferences.filepaths.save_version=0

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0

def genuine_meshes():
    return [o for o in bpy.context.scene.objects if o.type=='MESH' and len(o.data.materials)>0 and not o.hide_render]

def bounds(meshes):
    bpy.context.view_layer.update()
    coords=[ob.matrix_world@v.co for ob in meshes for v in ob.data.vertices]
    return Vector([min(p[i] for p in coords) for i in range(3)]),Vector([max(p[i] for p in coords) for i in range(3)])

def place(meshes, height=None, length=None, rotate=False, center=True):
    """Normalize origin to ground and orient +Y in Blender, i.e. -Z in glTF."""
    lo,hi=bounds(meshes);size=hi-lo
    scale=height/size.z if height else length/max(size.x,size.y)
    rot=Matrix.Rotation(math.pi if rotate else 0,4,'Z')
    transform=rot@Matrix.Scale(scale,4)
    mid=Vector(((hi.x+lo.x)/2,(hi.y+lo.y)/2,lo.z)) if center else Vector((0,0,lo.z))
    placement=bpy.data.objects.new('Grounded game asset',None);bpy.context.collection.objects.link(placement)
    for ob in list(bpy.context.scene.objects):
        if ob!=placement and not ob.parent and ob.type in {'EMPTY','ARMATURE','MESH'} and not (ob.type=='MESH' and not len(ob.data.materials)):
            ob.parent=placement
    placement.matrix_world=Matrix.Translation(-(transform@mid))@transform
    bpy.context.view_layer.update()
    l,h=bounds(meshes)
    print("Normalized",tuple(round(f,3) for f in (h-l)),"scale",round(scale,3))
    return placement

def natural_material(m,animal=False):
    m.name='Natural_'+m.name.removeprefix('Natural_')
    m.use_nodes=True
    for node in m.node_tree.nodes:
        if node.type=='BSDF_PRINCIPLED':
            if animal:
                for link in list(node.inputs['Metallic'].links): m.node_tree.links.remove(link)
                node.inputs['Metallic'].default_value=0
                node.inputs['Specular IOR Level'].default_value=.29
                node.inputs['Coat Weight'].default_value=0
            if not node.inputs['Roughness'].is_linked: node.inputs['Roughness'].default_value=.82
        elif node.type=='NORMAL_MAP':node.inputs['Strength'].default_value=.80 if animal else .85

def remove_nla(arm):
    d=arm.animation_data
    d.action=None
    for track in list(d.nla_tracks):d.nla_tracks.remove(track)

def use_action(arm,action):
    arm.animation_data.action=action
    if len(action.slots):
        arm.animation_data.action_slot=action.slots[0]

def set_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode='QUATERNION'
        pb.location=(0,0,0)
        pb.rotation_quaternion=Quaternion()
        pb.scale=(1,1,1)

def pose_samples(arm,source, count=24):
    scene=bpy.context.scene
    use_action(arm,source)
    start,end=source.frame_range
    result=[]
    for i in range(count+1):
        frame=start+(end-start)*i/count
        scene.frame_set(int(frame),subframe=frame-int(frame))
        result.append({pb.name:(pb.location.copy(),pb.rotation_quaternion.copy(),pb.scale.copy()) for pb in arm.pose.bones})
    arm.animation_data.action=None
    return result

def pose_clip(arm,name,source,seconds, strength, animal, resting=False):
    """Baked rig-specific pose variation, not a re-labelled duplicate.
    Feeding amplitude is reduced to suit the raised trough instead of rooting below it.
    Standing rest uses reduced movement and a relaxed neck; crouching/lying is deferred.
    """
    samples=pose_samples(arm,source)
    action=bpy.data.actions.new(name);use_action(arm,action)
    scene=bpy.context.scene;end=round(seconds*scene.render.fps)
    for i,poses in enumerate(samples):
        frame=1+end*i/24
        t=i/24
        for pb in arm.pose.bones:
            pb.rotation_mode='QUATERNION'
            lo,q,sc=poses[pb.name]
            amt=strength
            lower=pb.name.lower()
            if name=='Eat' and not any(k in lower for k in ('head','neck','jaw','ear','tail')):
                amt=min(amt,.16)
            pb.location=lo*amt
            pb.rotation_quaternion=Quaternion().slerp(q,amt)
            pb.scale=Vector((1,1,1)).lerp(sc,amt)
            if resting and lower in ('head','neck','neck1'):
                # Relaxed lowered neck with subtle breathing in the original rig's local frame.
                axis=pb.bone.matrix_local.to_3x3().inverted()@Vector((1,0,0))
                pb.rotation_quaternion=pb.rotation_quaternion@Quaternion(axis,.08+.014*math.sin(t*2*math.pi))
            if name=='Pet' and 'tail' in lower:
                axis=pb.bone.matrix_local.to_3x3().inverted()@Vector((0,0,1))
                pb.rotation_quaternion=pb.rotation_quaternion@Quaternion(axis,.15*math.sin(t*math.pi*4))
            pb.keyframe_insert('location',frame=frame,group=pb.name)
            pb.keyframe_insert('rotation_quaternion',frame=frame,group=pb.name)
            pb.keyframe_insert('scale',frame=frame,group=pb.name)
    action.use_fake_user=True
    arm.animation_data.action=None
    set_pose(arm)
    return action

def track(arm,name,action):
    action.name=name;action.use_fake_user=True
    t=arm.animation_data.nla_tracks.new();t.name=name
    s=t.strips.new(name,1,action)
    if len(action.slots):s.action_slot=action.slots[0]
    t.mute=True

def export_asset(id,category):
    bpy.context.scene.frame_set(1)
    meshes=genuine_meshes()
    tri=0
    for m in meshes:
        m.data.calc_loop_triangles();tri+=len(m.data.loop_triangles)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCES/(id+'.blend')))
    bpy.ops.export_scene.gltf(filepath=str(MODELS/(id+'.glb')),export_format='GLB',export_materials='EXPORT',
        export_texcoords=True,export_normals=True,export_animations=True,export_animation_mode='NLA_TRACKS',
        export_yup=True,export_image_format='AUTO')
    return dict(id=id,category=category,pivotConvention='handle_origin' if category=='tool' else 'bottom_center',blendPath='blender/sources/'+id+'.blend',glbPath='models/'+id+'.glb',triangleCount=tri)

def animal(kind):
    reset()
    bpy.ops.import_scene.gltf(filepath=str(REF/('pig-source-decoded.glb' if kind=='pig' else 'dog-animated.glb')))
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    # glTF importer creates a hidden bone-widget icosphere; never export that as animal geometry.
    for o in list(bpy.context.scene.objects):
        if o.type=='MESH' and not len(o.data.materials): bpy.data.objects.remove(o,do_unlink=True)
    meshes=genuine_meshes()
    for m in bpy.data.materials:natural_material(m,True)
    for o in meshes:
        for p in o.data.polygons:p.use_smooth=True
    actions={a.name:a for a in bpy.data.actions}
    remove_nla(arm);set_pose(arm);arm.data.pose_position='REST'
    if kind=='pig':
        # Realistic adult small-scale farm pig, comparable to the existing pen size.
        place(meshes,length=1.65,rotate=True)
        arm.data.pose_position='POSE'
        idle=actions['idle'];walk=actions['walk']
        eat=pose_clip(arm,'Eat',actions['root'],2.3,.36,kind)
        rest=pose_clip(arm,'Rest',idle,3.6,.45,kind,True)
        pet=pose_clip(arm,'Pet',idle,2,.76,kind)
    else:
        # Golden spitz-type base adapted to the game's Dahhuang, not a claimed breed scan.
        place(meshes,height=.80,rotate=True)
        arm.data.pose_position='POSE'
        idle=actions['Idle'];walk=actions['Walk'];eat=actions['Eat']
        rest=pose_clip(arm,'Rest',idle,3.8,.35,kind,True)
        pet=pose_clip(arm,'Pet',actions['LookAround'],2.2,.72,kind)
    remove_nla(arm)
    for name,action in [('Idle',idle),('Walk',walk),('Eat',eat),('Rest',rest),('Pet',pet)]:
        track(arm,name,action)
    arm.animation_data.action=None;set_pose(arm)
    return export_asset('animal_'+kind,'animal')

def plant(name,source,height):
    reset();bpy.ops.import_scene.gltf(filepath=str(REF/source))
    meshes=genuine_meshes()
    for m in bpy.data.materials:natural_material(m)
    place(meshes,height=height)
    return export_asset(name,'prop')

def img(name,noncolor=False):
    path=TEX/name
    image=bpy.data.images.load(str(path),check_existing=True)
    image.colorspace_settings.name='Non-Color' if noncolor else 'sRGB'
    return image

def planar_uv(ob,scale=1.1):
    """World-oriented UVs for weathered planks, old roof sheet, textiles."""
    me=ob.data
    uv=me.uv_layers.active or me.uv_layers.new(name='Real surface UV')
    dims=ob.dimensions
    for poly in me.polygons:
        n=poly.normal
        axis=max(range(3),key=lambda i:abs(n[i]))
        axes=sorted([i for i in range(3) if i!=axis],key=lambda i:dims[i])
        a,b=axes
        for l in poly.loop_indices:
            p=me.vertices[me.loops[l].vertex_index].co
            uv.data[l].uv=(p[a]*scale,p[b]*scale)

def surface(m,albedo,normal,rough,glove=False):
    m.name='Natural_'+m.name.removeprefix('Painted_').removeprefix('Natural_')
    m.use_nodes=True
    nt=m.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    for link in list(bs.inputs['Base Color'].links):nt.links.remove(link)
    tx=nt.nodes.new('ShaderNodeTexImage');tx.image=img(albedo);nt.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
    n=nt.nodes.new('ShaderNodeTexImage');n.image=img(normal,True)
    norm=nt.nodes.new('ShaderNodeNormalMap');norm.inputs['Strength'].default_value=.6 if glove else .78
    nt.links.new(n.outputs['Color'],norm.inputs['Color']);nt.links.new(norm.outputs['Normal'],bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=0
    bs.inputs['Specular IOR Level'].default_value=.26

def prop(id,category):
    reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/(id+'.blend')))
    bpy.context.preferences.filepaths.save_version=0
    for m in list(bpy.data.materials):
        nm=m.name.lower()
        if 'wood' in nm or 'oak' in nm or 'cedar' in nm or 'trough' in nm or 'honey' in nm or 'wood_end' in nm or 'rim' in nm:
            surface(m,'wood_planks.jpg','real_wood_normal.png',.83)
            for o in genuine_meshes():
                if m in o.data.materials[:]:planar_uv(o,2.0 if category=='tool' else 1.1)
        elif 'shed_roof' in nm:
            surface(m,'blue_color_steel.jpg','real_steel_normal.png',.72)
            for o in genuine_meshes():
                if m in o.data.materials[:]:planar_uv(o,.8)
        elif 'shirt' in nm or 'cotton' in nm or 'cuff' in nm or 'hand_skin' in nm:
            # Real working gloves instead of bare smooth toy-like skin, with a woven sleeve.
            glove='hand_skin' in nm
            surface(m,'real_glove.jpg' if glove else 'real_sleeve.jpg','real_cloth_normal.png',.91,True)
            for o in genuine_meshes():
                if m in o.data.materials[:]:planar_uv(o,13)
        elif nm.startswith('painted_'):
            natural_material(m)
    return export_asset(id,category)

def main():
    p=MODELS/'assets-manifest.json'
    manifest=json.loads(p.read_text('utf-8'))
    replacements=[animal('pig'),animal('dog'),
        plant('tree_pastoral','tree-decoded.glb',4.6),
        plant('bamboo_rural','bamboo-decoded.glb',5.8),
        plant('meadow_patch','grass-decoded.glb',.47)]
    for id,category in [('feed_bin','prop'),('pig_trough','prop'),('pig_shelter','prop'),('tool_hand','tool'),('tool_feed_scoop','tool')]:
        replacements.append(prop(id,category))
    for entry in replacements:
        manifest['assets']=[e for e in manifest['assets'] if e['id']!=entry['id']]+[entry]
    manifest['totalTriangles']=sum(e['triangleCount'] for e in manifest['assets'])
    p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n','utf-8')
    print('Realistic assets',[(e['id'],e['triangleCount']) for e in replacements],manifest['totalTriangles'])
if __name__=='__main__':main()

