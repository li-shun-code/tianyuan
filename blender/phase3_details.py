"""Phase 3: hand-authored Blender tool grips, working farm tools and wayfinding props.
Meshes have real surfaces and editable sources; no inference or network dependency."""
from pathlib import Path
import sys, math, random, json
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from realistic_assets import ROOT,MODELS,SOURCES,TEX,reset,export_asset,surface,planar_uv,genuine_meshes
from realistic_phase2 import solid_material,decimate,cube
from pastoral_phase1 import tapered,ellipsoid,unite,lathe,mesh_obj,apply

rng=random.Random(813)

def game_export(id,category,target):
    # Apply proportional decimation to the expensive meshes rather than shrinking texture quality.
    meshes=genuine_meshes()
    for o in meshes:o.data.calc_loop_triangles()
    total=sum(len(o.data.loop_triangles) for o in meshes)
    if total>target:
        for o in meshes:
            count=len(o.data.loop_triangles)
            if count>60:
                decimate(o,max(44,int(count*target/total*.94)))
    return export_asset(id,category)

def color(name, rgb, rough=.82, metal=0):
    return solid_material('Natural_'+name,rgb,rough,metal)

def mapped(name,texture,normal,rough=.82):
    m=color(name,(.38,.29,.19),rough)
    surface(m,texture,normal,rough)
    return m

def textured(o,m,scale=10):
    o.data.materials.clear();o.data.materials.append(m)
    planar_uv(o,scale)
    return o

def tube(name,coords,r,mat,segments=10):
    return tapered(name,coords,[r]*len(coords),mat,segments,0)

def seam(name,coords,r,mat):
    return tube(name,coords,r,mat,7)

def hand(grip=True, kind='shaft'):
    """Anatomical proportions, staggered knuckles and curved finger joints; a fitted work glove and cloth sleeve."""
    cloth=mapped('Indigo twill sleeve','real_sleeve.jpg','real_cloth_normal.png',.94)
    leather=mapped('Worn canvas work glove','phase3_work_glove.jpg','phase3_glove_normal.png',.91)
    cuff=color('Ribbed charcoal cuff',(.032,.052,.062),.94)
    seam_mat=color('Glove stitching',(.23,.18,.12),.93)
    palm=color('Reinforced leather pad',(.25,.19,.13),.92)
    # Wrist to palm. Each finger is individually sculpted, with small air gaps beyond the knuckles.
    if grip:
        parts=[ellipsoid('Hand palm',(.006,-.027,-.043),(.047,.058,.029),None,20,14),
               ellipsoid('Wrist',(.022,-.078,-.048),(.035,.043,.027),None,20,14)]
        for i in range(4):
            x=-.030+i*.020;dy=[.009,.015,.009,-.002][i]
            parts.append(tapered('Bent finger '+str(i),[(x,-.003,-.043),(x,.023+dy,-.030),(x,.029+dy,-.004),(x,.014+dy,.013),(x,-.005+dy,.014)],
                                 [.012,.012,.0105,.009,.0065],None,10,1))
        parts.append(tapered('Thumb opposed',[(.043,-.045,-.034),(.055,-.018,-.012),(.043,.003,.008),(.020,.004,.016)],
                             [.016,.014,.012,.009],None,12,1))
    else:
        parts=[ellipsoid('Hand palm',(.0,.014,0),(.043,.052,.022),None,20,14),
               ellipsoid('Wrist',(.013,-.036,-.016),(.035,.043,.024),None,20,14)]
        for i,L in enumerate([.058,.078,.073,.056]):
            x=-.031+i*.020
            parts.append(tapered('Bent finger '+str(i),[(x,.045,0),(x,.045+L*.40,.002),(x,.045+L*.79,-.008),(x,.045+L,-.017)],
                                 [.0115,.0104,.0088,.0062],None,10,1))
        parts.append(tapered('Thumb relaxed',[(.031,-.005,-.002),(.052,.013,.003),(.059,.034,-.004),(.055,.047,-.011)],
                             [.016,.014,.010,.008],None,12,1))
    glove=unite('Continuous leather glove',parts,leather,.0029,.34)
    planar_uv(glove,6)
    # Fine stitched curved seams down the fingers and embossed back panel, not hard spherical knuckles.
    if grip:
        for i in range(4):
            x=-.030+i*.020;dy=[.009,.015,.009,-.002][i]
            seam('Raised stitched finger seam',[(x-.004,.004,-.068),(x-.004,.018+dy,-.057),(x-.004,.034+dy,-.024)],.0009,seam_mat)
    else:
        for i,L in enumerate([.058,.078,.073,.056]):
            x=-.031+i*.020
            seam('Raised stitched finger seam',[(x-.003,.047,.011),(x-.003,.045+L*.4,.011),(x-.003,.045+L*.79,.001)],.0009,seam_mat)
    z=-.04 if grip else -.018
    for o in [
        tapered('Woven fitted sleeve',[(.060,-.35,z-.052),(.038,-.23,z-.038),(.022,-.135,z-.010),(.016,-.085,z)],
                [(.057,.051),(.051,.048),(.044,.036),(.037,.030)],cloth,18,2),
        tapered('Tailored elastic cuff',[(.018,-.122,z-.006),(.017,-.100,z),(.016,-.081,z)],[(.044,.038),(.042,.035),(.037,.030)],cuff,22,1)
    ]:planar_uv(o,15)
    # Fabric folds around wrist are flattened ridges, not a featureless ball.
    for j in range(3):
        yy=-.13-j*.018
        ridge=seam('Wrinkled sleeve edge',[(.020+.038*math.cos(i*math.pi/12),yy+.005*math.sin(i*.8+j),z-.007+.033*math.sin(i*math.pi/12)) for i in range(13)],.0025,cloth)
        planar_uv(ridge,15)

def steel():
    return color('Worn forged iron',(.17,.19,.19),.57,.68),color('Polished cutting edge',(.38,.40,.40),.37,.78),color('Dull riveted socket',(.12,.13,.13),.64,.62)

def shaft(length=.75):
    wood=mapped('Seasoned ash handle','wood_planks.jpg','real_wood_normal.png',.79)
    o=tapered('Long turned wooden shaft',[(0,-.14,-.007),(0,.0,0),(0,length*.53,.012),(0,length,.025)],[.019,.018,.015,.018],wood,20,2)
    planar_uv(o,4)
    return wood

def shovel():
    reset();hand();wood=shaft(.66);iron,edge,socket=steel()
    tube('Forged ferrule',[(0,.56,.012),(0,.71,.02)],.022,socket,14)
    # Concave stamped steel blade: rounded shoulders, broad scooping face, sharpened taper at toe.
    verts=[];faces=[];rows=12;cols=12
    for i in range(rows+1):
        t=i/rows
        width=.112*(.35+.65*math.sin(math.pi*(.13+.81*t))**.65)
        for j in range(cols+1):
            u=(j/cols-.5)*2
            y=.65+t*.33-.045*t**3*abs(u)**2
            z=.019+.07*t+.026*u*u-.035*math.sin(math.pi*t)
            verts.append((u*width,y,z))
    for i in range(rows):
        for j in range(cols):
            k=i*(cols+1)+j;faces.append((k,k+1,k+cols+2,k+cols+1))
    blade=mesh_obj('Pressed curved spade blade',verts,faces,iron)
    blade.data.materials.append(edge)
    for p in blade.data.polygons:
        if p.index//cols>=rows-2:p.material_index=1
    mod=blade.modifiers.new('Forged plate thickness','SOLIDIFY');mod.thickness=.0035;apply(blade,mod)
    tube('Reinforced stamped rib',[(0,.64,.038),(0,.74,.047),(0,.82,.034)],.012,socket,12)
    for x in [-.069,.069]:
        tube('Rolled shoulder foot rest',[(x-.028,.69,.037),(x+.028,.69,.037)],.007,edge)
    dirt=color('Wet crumbly earth',(.073,.038,.016),.95)
    parts=[]
    for i in range(15):
        x=rng.uniform(-.074,.074);y=rng.uniform(.76,.89);s=rng.uniform(.017,.045)
        o=ellipsoid('Compacted dirt clod',(x,y,.088+rng.uniform(-.008,.012)),(s,s*.85,s*.42),dirt,9,6)
        for v in o.data.vertices:v.co*=rng.uniform(.86,1.14)
        parts.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0];bpy.ops.object.join();bpy.context.object.name='DirtLoad'
    return game_export('tool_shovel','tool',4300)

def hoe():
    reset();hand();shaft(.65);iron,edge,socket=steel()
    tube('Forged eye socket',[(0,.56,.021),(0,.70,.038)],.026,socket,14)
    # Traditional broad Chinese hoe with swept, shallowly cupped blade and bevel.
    v=[];f=[];rows=8;cols=12
    for i in range(rows+1):
        t=i/rows
        width=.093*(.42+.58*min(t*3,1))
        for j in range(cols+1):
            x=(j/cols*2-1)*width
            v.append((x,.686+.085*t+.021*(x/.093)**2,.037-.23*t+.014*(x/.093)**2))
    for i in range(rows):
        for j in range(cols):
            k=i*(cols+1)+j;f.append((k,k+1,k+cols+2,k+cols+1))
    o=mesh_obj('Swept forged hoe blade',v,f,iron);o.data.materials.append(edge)
    for p in o.data.polygons:
        if p.index//cols==rows-1:p.material_index=1
    mod=o.modifiers.new('Plate thickness','SOLIDIFY');mod.thickness=.004;apply(o,mod)
    tube('Forged bent central spine',[(0,.645,.046),(0,.708,.012),(0,.748,-.09)],.018,socket,12)
    return game_export('tool_hoe','tool',3900)

def bucket():
    reset();hand();wood=mapped('Wet oak staves','wood_planks.jpg','real_wood_normal.png',.76)
    iron,edge,socket=steel()
    # Suspended open wooden bucket. The exterior and inner wall are distinct, with a true hollow cavity.
    cx,cy=0,.29;bottom=-.315;rim=-.065
    profile=[(.108,bottom),(.128,bottom),(.13,bottom+.014),(.158,rim-.012),(.157,rim),(.145,rim),(.143,rim-.014),(.116,bottom+.025),(.010,bottom+.025)]
    o=lathe('Hollow stave bucket',profile,wood,36);o.location=(cx,cy,0);planar_uv(o,5)
    for i in range(16):
        a=i*math.tau/16
        tube('Fine stave seam',[(cx+.130*math.cos(a),cy+.130*math.sin(a),bottom+.008),(cx+.155*math.cos(a),cy+.155*math.sin(a),rim-.005)],.0014,socket,6)
    for z,r in [(bottom+.044,.138),(rim-.026,.157)]:
        hoop=lathe('Hammered metal hoop',[(r-.003,z-.012),(r+.002,z-.012),(r+.002,z+.012),(r-.003,z+.012)],iron,36);hoop.location=(cx,cy,0)
    # Iron bail, arch from opposite sides to grip at the handle origin.
    coords=[]
    for i in range(25):
        a=math.pi*i/24
        coords.append((.156*math.cos(a),cy-.21*math.sin(a),rim+.125*math.sin(a)))
    tube('Rounded iron bail',coords,.0063,edge,10)
    # A perpendicular wooden grip projects back to the hand.
    o=tube('Bail wooden grip',[(0,.135,.045),(0,.015,.010),(0,-.036,.004)],.012,wood,14);planar_uv(o,7)
    water=color('Still clear water',(.10,.21,.23),.13,.15)
    nt=water.node_tree;bs=nt.nodes.get('Principled BSDF')
    tx=nt.nodes.new('ShaderNodeTexImage');tx.image=bpy.data.images.load(str(ROOT/'public/textures/realistic/pond-normal.png'),check_existing=True);tx.image.colorspace_settings.name='Non-Color'
    norm=nt.nodes.new('ShaderNodeNormalMap');norm.inputs['Strength'].default_value=.26
    nt.links.new(tx.outputs['Color'],norm.inputs['Color']);nt.links.new(norm.outputs['Normal'],bs.inputs['Normal'])
    o=lathe('WaterFill',[(.003,rim-.039),(.129,rim-.039)],water,36);o.location=(cx,cy,0)
    uv=o.data.uv_layers.active or o.data.uv_layers.new()
    for l in o.data.loops:
        co=o.data.vertices[l.vertex_index].co;uv.data[l.index].uv=(co.x*4+.5,co.y*4+.5)
    return game_export('tool_water_bucket','tool',4700)

def scoop():
    reset();bpy.ops.wm.open_mainfile(filepath=str(SOURCES/'tool_feed_scoop.blend'));bpy.context.preferences.filepaths.save_version=0
    keep=('Carved handle','Hollow carved grain scoop','GrainFill')
    for o in list(genuine_meshes()):
        if not o.name.startswith(keep):bpy.data.objects.remove(o,do_unlink=True)
    # Retain authored hollow carved bowl and grains, decimate dense kernels to save budget for detailed hands.
    for o in genuine_meshes():
        if o.name.startswith('GrainFill'):decimate(o,6800)
    hand()
    return game_export('tool_feed_scoop','tool',9000)

def open_hand():
    reset();hand(False)
    return game_export('tool_hand','tool',3000)

def sign(id):
    reset()
    wood=mapped('Weathered rural signboard','wood_planks.jpg','real_wood_normal.png',.9)
    post=cube('Beveled timber post',(0,0,.348),(.075,.075,.696),wood,.006)
    board=cube('Cut plank signboard',(0,0,.79),(.58,.042,.235),wood,.007)
    for o in [post,board]:planar_uv(o,3)
    mat=color('Painted weathered lettering '+id,(.7,.6,.4),.91)
    bs=mat.node_tree.nodes.get('Principled BSDF')
    im=bpy.data.images.load(str(TEX/('wayfinding-'+id+'.png')),check_existing=True)
    node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=im;mat.node_tree.links.new(node.outputs['Color'],bs.inputs['Base Color'])
    # UV maps on both sides so the signs remain legible along either approach.
    for sy in [-1,1]:
        me=bpy.data.meshes.new('Printed sign face')
        y=sy*.022
        me.from_pydata([(-.27,y,.685),(.27,y,.685),(.27,y,.895),(-.27,y,.895)],[],[(0,1,2,3)] if sy==-1 else [(3,2,1,0)])
        me.update();ob=bpy.data.objects.new('Lettered face',me);bpy.context.collection.objects.link(ob);me.materials.append(mat)
        uv=me.uv_layers.new()
        for l in me.loops:
            p=me.vertices[l.vertex_index].co;uv.data[l.index].uv=((p.x+.27)/.54 if sy==-1 else (.27-p.x)/.54,(p.z-.685)/.21)
    iron=color('Old iron screw',(.15,.15,.13),.64,.4)
    for x in [-.255,.255]:
        o=ellipsoid('Countersunk fastener',(x,-.026,.80),(.010,.005,.010),iron,8,5)
    return export_asset('sign_'+id,'prop')

def logs():
    reset();bark=mapped('Split hardwood bark','wood_planks.jpg','real_wood_normal.png',.92)
    end=color('Split dry endgrain',(.32,.22,.12),.86)
    dark=color('Growth ring',(.18,.12,.06),.95)
    for row in range(3):
        for c in range(4-row):
            r=.087+rng.uniform(-.012,.012);x=(c-(3-row)/2)*.17;z=.082+row*.145
            length=.69+rng.uniform(-.11,.10);y=rng.uniform(-.03,.03)
            n=13;verts=[];faces=[]
            radial=[r*rng.uniform(.79,1.14) for _ in range(n)]
            for dy in [-length/2,length/2]:
                for i,rr in enumerate(radial):
                    a=i*math.tau/n;verts.append((x+rr*math.cos(a),y+dy+rng.uniform(-.008,.008),z+rr*math.sin(a)))
            for i in range(n):faces.append((i,(i+1)%n,(i+1)%n+n,i+n))
            faces += [tuple(reversed(range(n))),tuple(range(n,n*2))]
            o=mesh_obj('Rough sawn log',verts,faces,bark);o.data.materials.append(end)
            for p in o.data.polygons:
                if p.index>=n:p.material_index=1
            planar_uv(o,4)
            for j in range(1,4):
                coords=[(x+r*.22*j*math.cos(i*math.tau/20),y-length/2-.012,z+r*.22*j*math.sin(i*math.tau/20)) for i in range(21)]
                tube('Growth rings on cut end',coords,.0016,dark,5)
    return game_export('firewood_stack','prop',3300)

def main():
    p=MODELS/'assets-manifest.json';m=json.loads(p.read_text('utf-8'))
    entries=[open_hand(),scoop(),hoe(),shovel(),bucket(),logs()]
    for id in ['pig','cow','chicken','pond','garden','market']:entries.append(sign(id))
    for e in entries:m['assets']=[x for x in m['assets'] if x['id']!=e['id']]+[e]
    m['totalTriangles']=sum(e['triangleCount'] for e in m['assets'])
    p.write_text(json.dumps(m,indent=2)+'\n','utf-8')
    print('DETAILS',[(e['id'],e['triangleCount']) for e in entries],m['totalTriangles'])
if __name__=='__main__':main()

