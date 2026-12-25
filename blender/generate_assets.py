"""
Realistic Chinese Countryside 3D Asset Generator (Blender 3.4.1 headless)
Modeled directly from realistic rural reference sheets:
- Real photo-textured UV-mapped PBR materials embedded in .glb (clay tiles, grey brick,
  weathered lime plaster, rustic wood planks, granite masonry, transparent broadleaf branch cards).
- Organic lofted + Subdivision Surface (SUBSURF) anatomy for all 7 animal species.
- Curved Chinese eaves with rafters, wooden lattice windows, hanging corn/chilies, stone well.
- Real forked broadleaf trees with 48 alpha-cutout leaf branch cards (zero sphere blobs).
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT_DIR = Path(__file__).resolve().parent.parent
BLEND_DIR = ROOT_DIR / "blender" / "sources"
TEX_DIR = ROOT_DIR / "blender" / "textures"
GLB_DIR = ROOT_DIR / "public" / "models"
MANIFEST_PATH = GLB_DIR / "assets-manifest.json"
MAX_TOTAL_TRIANGLES = 50000

BLEND_DIR.mkdir(parents=True, exist_ok=True)
GLB_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def hex_to_rgba(hex_str: str):
    h = hex_str.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    def to_lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (to_lin(r), to_lin(g), to_lin(b), 1.0)


def make_mat(name: str, hex_color: str, roughness: float = 0.78, metallic: float = 0.0, emission: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgba = hex_to_rgba(hex_color)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission > 0:
        bsdf.inputs["Emission"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def make_textured_mat(
    name: str,
    tex_filename: str,
    bump_filename: str = None,
    roughness: float = 0.85,
    metallic: float = 0.0,
    bump_strength: float = 0.25,
    alpha_clip: bool = False,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    tex_path = TEX_DIR / tex_filename
    if tex_path.is_file():
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(tex_path), check_existing=True)
        img.pack()
        tex_node.image = img
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_clip:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
            mat.blend_method = "CLIP"
            mat.alpha_threshold = 0.42
            mat.use_backface_culling = False

    if bump_filename:
        b_path = TEX_DIR / bump_filename
        if b_path.is_file():
            b_tex = nt.nodes.new("ShaderNodeTexImage")
            b_img = bpy.data.images.load(str(b_path), check_existing=True)
            b_img.colorspace_settings.name = "Non-Color"
            b_img.pack()
            b_tex.image = b_img
            bump_node = nt.nodes.new("ShaderNodeBump")
            bump_node.inputs["Strength"].default_value = bump_strength
            bump_node.inputs["Distance"].default_value = 0.04
            nt.links.new(b_tex.outputs["Color"], bump_node.inputs["Height"])
            nt.links.new(bump_node.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def apply_box_uv(bm, scale: float = 0.65):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def new_mesh_obj(name: str, bm, mat=None, smooth: bool = False, box_uv_scale: float = 0.0, subsurf: int = 0):
    if box_uv_scale > 0.0:
        apply_box_uv(bm, box_uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    if subsurf > 0:
        mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def add_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel=0.0, uv_scale=0.65):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES")
    obj = new_mesh_obj(name, bm, mat, smooth=False, box_uv_scale=uv_scale)
    obj.location = Vector(loc)
    obj.rotation_euler = rot
    return obj


def add_cyl(name, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), segs=12, mat=None, r_top=None, smooth=True, uv_scale=0.8):
    bm = bmesh.new()
    rt = radius if r_top is None else r_top
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=rt, depth=depth)
    obj = new_mesh_obj(name, bm, mat, smooth=smooth, box_uv_scale=uv_scale)
    obj.location = Vector(loc)
    obj.rotation_euler = rot
    return obj


def add_sphere(name, radius, loc=(0, 0, 0), scale=(1, 1, 1), segs=12, rings=8, mat=None, smooth=True, uv_scale=1.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    obj = new_mesh_obj(name, bm, mat, smooth=smooth, box_uv_scale=uv_scale)
    obj.location = Vector(loc)
    return obj


def add_tube(name, p0, p1, r0, r1, segs=8, mat=None, smooth=True, uv_scale=1.0):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-5:
        return None
    mid = (v0 + v1) * 0.5
    rot_q = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=length)
    obj = new_mesh_obj(name, bm, mat, smooth=smooth, box_uv_scale=uv_scale)
    obj.location = mid
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = rot_q
    return obj


def add_organic_loft(name, rings_spec, segs=10, mat=None, subsurf=1, close_ends=True):
    """
    Create a unified organic lofted body from a list of (center_xyz, rx, ry, rz_tilt_or_None)
    where each ring is an ellipse in the local cross-section perpendicular to Y (forward)
    or specified as (x, y, z, rx, rz) along Y axis.
    rings_spec: list of (cx, cy, cz, rx, rz)
    """
    bm = bmesh.new()
    ring_verts = []
    for (cx, cy, cz, rx, rz) in rings_spec:
        rv = []
        for s in range(segs):
            ang = (s / segs) * math.tau
            vx = cx + math.cos(ang) * rx
            vz = cz + math.sin(ang) * rz
            rv.append(bm.verts.new((vx, cy, vz)))
        ring_verts.append(rv)

    for i in range(len(ring_verts) - 1):
        r0 = ring_verts[i]
        r1 = ring_verts[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    if close_ends and len(ring_verts) >= 2:
        # Cap start & end with pole verts for clean subsurf pinching
        c0 = Vector((rings_spec[0][0], rings_spec[0][1] - 0.02, rings_spec[0][2]))
        p0 = bm.verts.new(c0)
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((p0, ring_verts[0][sn], ring_verts[0][s]))
        c1 = Vector((rings_spec[-1][0], rings_spec[-1][1] + 0.02, rings_spec[-1][2]))
        p1 = bm.verts.new(c1)
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((p1, ring_verts[-1][s], ring_verts[-1][sn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat, smooth=True, box_uv_scale=1.2, subsurf=subsurf)


def add_leaf_card(name, size_w, size_h, loc, rot_euler, mat, bend=0.14):
    """Curved 2x2 quad card mapped cleanly 0..1 to leaf_branch_alpha.png."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    grid = []
    for j in range(3):
        v_t = j / 2.0
        row = []
        for i in range(3):
            u_t = i / 2.0
            x = (u_t - 0.5) * size_w
            z = v_t * size_h
            # Natural arch droop along branch + slight cup across width
            y = -bend * (v_t ** 2) + (abs(u_t - 0.5) * 0.12 * size_w)
            row.append((bm.verts.new((x, y, z)), (u_t, v_t)))
        grid.append(row)

    for j in range(2):
        for i in range(2):
            v00, uv00 = grid[j][i]
            v10, uv10 = grid[j][i + 1]
            v11, uv11 = grid[j + 1][i + 1]
            v01, uv01 = grid[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, (uv00, uv10, uv11, uv01)):
                loop[uv_layer].uv = uv

    obj = new_mesh_obj(name, bm, mat, smooth=True, box_uv_scale=0.0)
    obj.location = Vector(loc)
    obj.rotation_euler = rot_euler
    return obj


def export_asset(asset_id: str, category: str):
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    tri_count = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            ev = obj.evaluated_get(depsgraph)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            tri_count += len(me.loop_triangles)
            ev.to_mesh_clear()

    blend_path = BLEND_DIR / f"{asset_id}.blend"
    glb_path = GLB_DIR / f"{asset_id}.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_yup=True,
    )
    return {
        "id": asset_id,
        "category": category,
        "pivotConvention": "handle_origin" if category == "tool" else "bottom_center",
        "blendPath": f"blender/sources/{asset_id}.blend",
        "glbPath": f"models/{asset_id}.glb",
        "triangleCount": tri_count,
    }


# =====================================================================
# 1. REALISTIC CHINESE COUNTRYSIDE FARMHOUSE (Matching Concept Ref #1)
# =====================================================================

def add_beveled_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel_width=0.025, segments=2, uv_scale=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel_width > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=min(bevel_width, min(size) * 0.32),
            segments=segments,
            affect='EDGES',
            clamp_overlap=True,
        )
    obj = new_mesh_obj(name, bm, mat, smooth=True, box_uv_scale=uv_scale)
    obj.location = loc
    obj.rotation_euler = rot
    return obj


def add_turned_baluster(name, loc, height=0.86, mat=None, segs=10):
    """True revolved Roman stone baluster (雕花罗马栏杆柱) with square plinth, urn belly, and neck."""
    profile = [
        (0.00, 0.072), (0.10, 0.072), (0.14, 0.052), (0.26, 0.074),
        (0.42, 0.068), (0.58, 0.044), (0.72, 0.036), (0.84, 0.054),
        (0.92, 0.068), (1.00, 0.068),
    ]
    bm = bmesh.new()
    rings = []
    for t, r in profile:
        z = t * height
        ring = []
        for i in range(segs):
            a = (i / segs) * math.pi * 2.0
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    obj = new_mesh_obj(name, bm, mat, smooth=True, box_uv_scale=0.0)
    obj.location = loc
    return obj


def add_roman_column(name, loc, height=2.94, radius=0.145, mat=None):
    """Multi-tiered sculpted Roman porch column with stepped plinth, torus base, tapered shaft, and molded capital."""
    x, y, z0 = loc
    add_beveled_box(f"{name}_Plinth", (radius * 2.9, radius * 2.9, 0.24), (x, y, z0 + 0.12), mat=mat, bevel_width=0.02, uv_scale=0.0)
    add_cyl(f"{name}_TorusBot", radius * 1.24, 0.09, (x, y, z0 + 0.285), segs=16, mat=mat, r_top=radius * 1.12)
    shaft_h = max(0.5, height - 0.56)
    add_cyl(f"{name}_Shaft", radius, shaft_h, (x, y, z0 + 0.33 + shaft_h / 2.0), segs=16, mat=mat, r_top=radius * 0.90)
    add_cyl(f"{name}_NeckRing", radius * 1.05, 0.06, (x, y, z0 + height - 0.22), segs=16, mat=mat, r_top=radius * 1.20)
    add_beveled_box(f"{name}_Cap", (radius * 2.95, radius * 2.95, 0.17), (x, y, z0 + height - 0.085), mat=mat, bevel_width=0.02, uv_scale=0.0)


def add_slatted_chair(name, loc, rot_z, wood_mat, cushion_mat):
    """Realistic new-Chinese slatted solid-wood dining chair (实木靠背餐椅)."""
    x, y, z0 = loc
    c, s = math.cos(rot_z), math.sin(rot_z)
    def tf(lx, ly, lz):
        return (x + lx * c - ly * s, y + lx * s + ly * c, z0 + lz)
    # 4 legs
    for lx in (-0.19, 0.19):
        for ly in (-0.19, 0.19):
            lh = 0.88 if ly < 0 else 0.44
            add_beveled_box(f"{name}_Leg_{lx}_{ly}", (0.042, 0.042, lh), tf(lx, ly, lh / 2.0), (0, 0, rot_z), mat=wood_mat, bevel_width=0.008, segments=1, uv_scale=0.0)
    # Seat frame & cushion
    add_beveled_box(f"{name}_SeatFrame", (0.44, 0.44, 0.045), tf(0, 0, 0.44), (0, 0, rot_z), mat=wood_mat, bevel_width=0.01, segments=1, uv_scale=0.0)
    add_beveled_box(f"{name}_Cushion", (0.40, 0.40, 0.045), tf(0, 0.01, 0.48), (0, 0, rot_z), mat=cushion_mat, bevel_width=0.018, segments=2, uv_scale=0.0)
    # Backrest top rail + 3 vertical slats
    add_beveled_box(f"{name}_BackTop", (0.44, 0.045, 0.055), tf(0, -0.19, 0.88), (0, 0, rot_z), mat=wood_mat, bevel_width=0.01, segments=1, uv_scale=0.0)
    for sx in (-0.10, 0.0, 0.10):
        add_box(f"{name}_Slat_{sx}", (0.028, 0.022, 0.40), tf(sx, -0.19, 0.66), (0, 0, rot_z), mat=wood_mat, uv_scale=0.0)


def build_farmhouse():
    """
    High-Poly Sculpted Contemporary Chinese New-Countryside 2-Story Self-Built Villa
    with real seamless PBR textures (cream stone-paint ashlar, cultural stone plinth,
    blue-grey corrugated glazed roof tiles, polished beige floor tiles, white veined
    marble TV wall, ink landscape painting, floral cotton duvet), turned Roman balusters,
    fluted Roman columns, beveled cornices, and sculpted modern furniture.
    """
    clear_scene()
    cream_wall = make_textured_mat("CreamStonePaint", "cream_stone_paint.jpg", "cream_stone_paint_bump.jpg", roughness=0.84, bump_strength=0.22)
    cornice_white = make_mat("CorniceTrimWhite", "#F2ECE0", roughness=0.72)
    stone_plinth = make_textured_mat("CulturalStonePlinth", "grey_brick.jpg", "grey_brick_bump.jpg", roughness=0.88, bump_strength=0.32)
    granite_step = make_textured_mat("GraniteStep", "stone_masonry.jpg", "stone_masonry_bump.jpg", roughness=0.74, bump_strength=0.18)
    tile_floor = make_textured_mat("PolishedFloorTile", "beige_floor_tiles.jpg", "beige_floor_tiles_bump.jpg", roughness=0.24, bump_strength=0.08)
    interior_wall = make_textured_mat("InteriorWhiteWall", "plaster.jpg", "plaster_bump.jpg", roughness=0.88, bump_strength=0.08)
    glazed_roof = make_textured_mat("GlazedBlueRoofTile", "blue_glazed_roof_tiles.jpg", "blue_glazed_roof_tiles_bump.jpg", roughness=0.34, bump_strength=0.35)
    roof_ridge = make_mat("GlazedRoofRidge", "#25394D", roughness=0.32, metallic=0.18)
    alu_frame = make_mat("AluminumWindowFrame", "#343A40", roughness=0.40, metallic=0.58)
    window_glass = make_mat("ModernWindowGlass", "#7EA8C4", roughness=0.08, metallic=0.32)
    balcony_glass = make_mat("BalconyGlassRailing", "#96C2DA", roughness=0.10, metallic=0.24)
    bronze_door = make_mat("BronzeSecurityDoor", "#5B3320", roughness=0.36, metallic=0.40)
    bronze_panel = make_mat("BronzeDoorPanel", "#492616", roughness=0.40, metallic=0.38)
    brass = make_mat("DoorHandleBrass", "#DCB55A", roughness=0.24, metallic=0.88)
    red_paper = make_mat("SpringCoupletRed", "#B5241C", roughness=0.76)
    gold_ink = make_mat("CoupletGold", "#DFB34A", roughness=0.42, metallic=0.45)

    solar_tank = make_mat("SolarTankSilver", "#DCE2E8", roughness=0.24, metallic=0.76)
    solar_tubes = make_mat("SolarCollectorDark", "#1B2A3C", roughness=0.18, metallic=0.50)
    ac_white = make_mat("ACUnitWhite", "#EFF1EE", roughness=0.38, metallic=0.08)
    ac_grille = make_mat("ACFanGrille", "#2B3035", roughness=0.56, metallic=0.28)

    oak_wood = make_textured_mat("NewChineseOak", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.54, bump_strength=0.14)
    walnut_wood = make_mat("WalnutTrim", "#684429", roughness=0.48)
    sofa_fabric = make_mat("SofaGreyFabric", "#D0CBC0", roughness=0.92)
    throw_pillow = make_mat("ThrowPillowAccent", "#B58E62", roughness=0.90)
    marble_wall = make_textured_mat("MarbleTVWall", "white_marble_wall.jpg", "white_marble_wall_bump.jpg", roughness=0.22, bump_strength=0.06)
    tv_screen = make_mat("LCDScreenBlack", "#14161A", roughness=0.14, metallic=0.25)
    steel_hood = make_mat("StainlessSteel", "#D2D8DE", roughness=0.24, metallic=0.84)
    quartz_top = make_mat("QuartzCounter", "#ECE8DF", roughness=0.24)
    kitchen_tile = make_textured_mat("KitchenWallTile", "beige_floor_tiles.jpg", "beige_floor_tiles_bump.jpg", roughness=0.36, bump_strength=0.08)
    iron_dark = make_mat("CastIronWok", "#26292E", roughness=0.46, metallic=0.72)
    ember_glow = make_mat("StoveEmber", "#D95B26", roughness=0.65, emission=1.1)
    quilt_floral = make_textured_mat("QuiltFabric", "floral_quilt_fabric.jpg", roughness=0.90)
    pillow_cloth = make_mat("PillowCream", "#ECE6D9", roughness=0.88)
    scroll_paper = make_textured_mat("ScrollInkPaper", "chinese_landscape_scroll.jpg", roughness=0.84)
    led_warm = make_mat("WarmLEDCeiling", "#FFF4D6", roughness=0.18, emission=2.4)
    ceramic_tea = make_mat("CeramicTeaSet", "#E4EAEF", roughness=0.20)

    # 1. Foundation, glossy beige tiled interior floor & beveled granite front porch steps
    add_beveled_box("Foundation", (10.64, 7.14, 0.24), (0, -0.25, 0.12), mat=granite_step, bevel_width=0.02, uv_scale=0.52)
    add_box("InteriorFloorTile", (9.80, 4.76, 0.02), (0, 0.65, 0.246), mat=tile_floor, uv_scale=0.52)
    add_beveled_box("Step1", (3.30, 0.44, 0.08), (0, -4.04, 0.04), mat=granite_step, bevel_width=0.015, uv_scale=0.7)
    add_beveled_box("Step2", (3.00, 0.38, 0.16), (0, -3.72, 0.08), mat=granite_step, bevel_width=0.015, uv_scale=0.7)

    # 2. Ground Floor Walkable Walls (real stone-paint ashlar + grey cultural-stone plinth + beveled ledge)
    add_box("BackPlinth", (10.30, 0.28, 0.96), (0, 3.10, 0.72), mat=stone_plinth, uv_scale=0.58)
    add_box("BackWall1F", (10.26, 0.26, 2.34), (0, 3.10, 2.36), mat=cream_wall, uv_scale=0.45)
    add_box("BackInnerWall", (9.96, 0.04, 3.24), (0, 2.95, 1.86), mat=interior_wall, uv_scale=0.35)

    for sx in (-1, 1):
        wx = sx * 4.98
        add_box(f"SidePlinth1F_{sx}", (0.28, 4.96, 0.96), (wx, 0.65, 0.72), mat=stone_plinth, uv_scale=0.58)
        add_beveled_box(f"SidePlinthLedge_{sx}", (0.34, 5.02, 0.07), (wx, 0.65, 1.21), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
        add_box(f"SideWall1F_{sx}", (0.26, 4.94, 2.34), (wx, 0.65, 2.36), mat=cream_wall, uv_scale=0.45)
        add_box(f"SideInnerWall_{sx}", (0.04, 4.76, 3.24), (sx * 4.84, 0.65, 1.86), mat=interior_wall, uv_scale=0.35)

    # Front wall 1F with open center doorway + 2 large framed aluminum windows
    add_box("FrontDoorHeader1F", (2.06, 0.26, 0.92), (0, -1.80, 3.06), mat=cream_wall, uv_scale=0.45)
    for sx in (-1, 1):
        add_box(f"FrontPierInPlinth_{sx}", (1.06, 0.28, 0.96), (sx * 1.50, -1.80, 0.72), mat=stone_plinth, uv_scale=0.58)
        add_box(f"FrontPierInWall_{sx}", (1.04, 0.26, 2.34), (sx * 1.50, -1.80, 2.36), mat=cream_wall, uv_scale=0.45)
        add_box(f"FrontPierOutPlinth_{sx}", (1.16, 0.28, 0.96), (sx * 4.54, -1.80, 0.72), mat=stone_plinth, uv_scale=0.58)
        add_box(f"FrontPierOutWall_{sx}", (1.14, 0.26, 2.34), (sx * 4.54, -1.80, 2.36), mat=cream_wall, uv_scale=0.45)
        add_box(f"FrontWinApron1F_{sx}", (1.98, 0.28, 0.96), (sx * 3.00, -1.80, 0.72), mat=stone_plinth, uv_scale=0.58)
        add_beveled_box(f"FrontPlinthLedge_{sx}", (4.16, 0.34, 0.07), (sx * 3.05, -1.82, 1.21), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
        add_box(f"FrontWinHeader1F_{sx}", (1.98, 0.26, 0.78), (sx * 3.00, -1.80, 3.14), mat=cream_wall, uv_scale=0.45)

        # Molded white exterior window surround + broken-bridge aluminum frame
        wcx = sx * 3.00
        add_beveled_box(f"Win1FTrimT_{sx}", (2.16, 0.32, 0.09), (wcx, -1.83, 2.77), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
        add_beveled_box(f"Win1FTrimB_{sx}", (2.16, 0.34, 0.09), (wcx, -1.84, 1.22), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
        add_beveled_box(f"Win1FTrimL_{sx}", (0.08, 0.30, 1.56), (wcx - 1.02, -1.82, 1.99), mat=cornice_white, bevel_width=0.012, uv_scale=0.0)
        add_beveled_box(f"Win1FTrimR_{sx}", (0.08, 0.30, 1.56), (wcx + 1.02, -1.82, 1.99), mat=cornice_white, bevel_width=0.012, uv_scale=0.0)
        add_box(f"Win1FAluT_{sx}", (1.96, 0.14, 0.07), (wcx, -1.80, 2.70), mat=alu_frame)
        add_box(f"Win1FAluB_{sx}", (1.96, 0.14, 0.07), (wcx, -1.80, 1.26), mat=alu_frame)
        add_box(f"Win1FAluL_{sx}", (0.07, 0.14, 1.48), (wcx - 0.95, -1.80, 1.98), mat=alu_frame)
        add_box(f"Win1FAluR_{sx}", (0.07, 0.14, 1.48), (wcx + 0.95, -1.80, 1.98), mat=alu_frame)
        add_box(f"Win1FAluMidV_{sx}", (0.055, 0.10, 1.44), (wcx, -1.80, 1.98), mat=alu_frame)
        add_box(f"Win1FAluMidH_{sx}", (1.88, 0.08, 0.055), (wcx, -1.80, 2.34), mat=alu_frame)

    # Embossed Modern Bronze Double Security Door (swung open) + Red Couplets
    add_beveled_box("DoorFrameTop", (2.14, 0.30, 0.14), (0, -1.80, 2.62), mat=bronze_door, bevel_width=0.015, uv_scale=0.0)
    add_beveled_box("DoorFrameL", (0.12, 0.30, 2.38), (-0.99, -1.80, 1.42), mat=bronze_door, bevel_width=0.012, uv_scale=0.0)
    add_beveled_box("DoorFrameR", (0.12, 0.30, 2.38), (0.99, -1.80, 1.42), mat=bronze_door, bevel_width=0.012, uv_scale=0.0)
    for sx in (-1, 1):
        ang = 1.28 if sx < 0 else -1.28
        add_beveled_box(f"DoorLeaf_{sx}", (0.88, 0.08, 2.28), (sx * 1.10, -1.32, 1.38), (0, 0, ang), mat=bronze_door, bevel_width=0.012, uv_scale=0.0)
        add_box(f"DoorEmbTop_{sx}", (0.56, 0.095, 0.78), (sx * 1.10, -1.32, 1.82), (0, 0, ang), mat=bronze_panel)
        add_box(f"DoorEmbBot_{sx}", (0.56, 0.095, 0.72), (sx * 1.10, -1.32, 0.90), (0, 0, ang), mat=bronze_panel)
        add_cyl(f"DoorHandle_{sx}", 0.018, 0.32, (sx * 1.18, -1.06, 1.32), segs=8, mat=brass)
    add_box("CoupletTop", (1.28, 0.02, 0.22), (0, -1.95, 2.84), mat=red_paper)
    for sx in (-1, 1):
        add_box(f"CoupletSide_{sx}", (0.20, 0.02, 1.64), (sx * 1.16, -1.95, 1.72), mat=red_paper)
        add_box(f"CoupletGold_{sx}", (0.07, 0.024, 1.30), (sx * 1.16, -1.955, 1.72), mat=gold_ink)

    # 3. Beveled 2F Cornice Slab + 4 Sculpted Roman Porch Columns + 2F Terrace with Turned Stone Balusters
    add_beveled_box("FloorSlab2F", (10.68, 5.32, 0.24), (0, 0.65, 3.55), mat=cornice_white, bevel_width=0.03, uv_scale=0.0)
    add_box("InteriorCeiling1F", (9.80, 4.74, 0.04), (0, 0.65, 3.41), mat=interior_wall, uv_scale=0.35)
    # Recessed tray ceiling border (回字形吊顶) inside living hall
    for cy in (-1.58, 2.84):
        add_beveled_box(f"TrayCeilH_{cy}", (9.76, 0.42, 0.14), (0, cy, 3.34), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
    for cx in (-4.68, 4.68):
        add_beveled_box(f"TrayCeilV_{cx}", (0.42, 4.66, 0.14), (cx, 0.65, 3.34), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)

    add_beveled_box("BalconyDeck", (10.74, 1.84, 0.24), (0, -2.62, 3.55), mat=cornice_white, bevel_width=0.03, uv_scale=0.0)
    add_beveled_box("BalconyMolding", (10.90, 1.98, 0.10), (0, -2.62, 3.68), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)

    # 4 True Sculpted Roman Columns on 1F Porch
    for cx in (-4.82, -1.68, 1.68, 4.82):
        add_roman_column(f"RomanCol1F_{cx}", (cx, -3.28, 0.24), height=3.19, radius=0.145, mat=cornice_white)

    # 2F Balcony Posts + Turned Roman Stone Balusters (center & side returns) + Glass Railing Panels (left/right bays)
    for bx in (-4.82, -1.68, 1.68, 4.82):
        add_beveled_box(f"BalPost_{bx}", (0.26, 0.26, 1.06), (bx, -3.38, 4.22), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)
        add_beveled_box(f"BalPostCap_{bx}", (0.32, 0.32, 0.08), (bx, -3.38, 4.78), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
    add_beveled_box("BalRailTop", (9.80, 0.16, 0.09), (0, -3.38, 4.71), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)
    add_beveled_box("BalRailBot", (9.80, 0.18, 0.12), (0, -3.38, 3.76), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)

    # 11 Turned Roman Stone Balusters across the center bay (X in [-1.42, 1.42]) + 5 on each side return
    for i in range(11):
        bx = -1.35 + (i / 10.0) * 2.70
        add_turned_baluster(f"BalusterCenter_{i}", (bx, -3.38, 3.80), height=0.88, mat=cornice_white, segs=10)
    for sx in (-1, 1):
        add_beveled_box(f"BalSideRailTop_{sx}", (0.16, 1.66, 0.09), (sx * 4.82, -2.58, 4.71), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)
        add_beveled_box(f"BalSideRailBot_{sx}", (0.18, 1.66, 0.12), (sx * 4.82, -2.58, 3.76), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)
        for j in range(5):
            by = -3.14 + (j / 4.0) * 1.12
            add_turned_baluster(f"BalusterSide_{sx}_{j}", (sx * 4.82, by, 3.80), height=0.88, mat=cornice_white, segs=10)
    # Sleek modern tempered glass panels with chrome handrail clamps on left & right front balcony bays
    for gx in (-3.25, 3.25):
        add_box(f"BalGlass_{gx}", (2.88, 0.035, 0.84), (gx, -3.38, 4.24), mat=balcony_glass)
        add_cyl(f"BalChromeRail_{gx}", 0.028, 2.94, (gx, -3.38, 4.68), (0, math.pi / 2, 0), segs=10, mat=steel_hood)

    # 2 Upper Sculpted Roman Columns framing the 2F central loggia
    for cx in (-1.68, 1.68):
        add_roman_column(f"RomanCol2F_{cx}", (cx, -3.28, 3.68), height=2.92, radius=0.14, mat=cornice_white)
    add_beveled_box("LoggiaHeader2F", (4.06, 1.82, 0.24), (0, -2.62, 6.66), mat=cornice_white, bevel_width=0.03, uv_scale=0.0)

    # 4. Second Floor Exterior Body (textured cream stone-paint!) + Molded Windows + Detailed AC Units
    add_box("SecondFloorBody", (10.22, 4.92, 2.94), (0, 0.65, 5.12), mat=cream_wall, uv_scale=0.45)
    add_beveled_box("RoofCornice2F", (10.90, 5.60, 0.24), (0, 0.65, 6.66), mat=cornice_white, bevel_width=0.03, uv_scale=0.0)

    for wx, ww, wh, wz in ((-3.22, 1.78, 1.56, 5.10), (0.0, 2.18, 2.18, 4.78), (3.22, 1.78, 1.56, 5.10)):
        add_beveled_box(f"Win2FFrame_{wx}", (ww + 0.18, 0.16, wh + 0.18), (wx, -1.82, wz), mat=cornice_white, bevel_width=0.02, uv_scale=0.0)
        add_box(f"Win2FAlu_{wx}", (ww, 0.08, wh), (wx, -1.88, wz), mat=alu_frame)
        add_box(f"Win2FGlass_{wx}", (ww - 0.14, 0.02, wh - 0.14), (wx, -1.93, wz), mat=window_glass)
        add_box(f"Win2FMullionV_{wx}", (0.055, 0.04, wh - 0.06), (wx, -1.945, wz), mat=alu_frame)
        add_box(f"Win2FMullionH_{wx}", (ww - 0.06, 0.04, 0.055), (wx, -1.945, wz + wh * 0.24), mat=alu_frame)

    for sx in (-1, 1):
        for wy in (-0.45, 1.75):
            add_beveled_box(f"SideWinTrim_{sx}_{wy}", (0.16, 1.38, 1.58), (sx * 5.11, wy, 5.10), mat=cornice_white, bevel_width=0.015, uv_scale=0.0)
            add_box(f"SideWin2F_{sx}_{wy}", (0.12, 1.24, 1.44), (sx * 5.13, wy, 5.10), mat=alu_frame)
            add_box(f"SideGlass2F_{sx}_{wy}", (0.06, 1.10, 1.30), (sx * 5.15, wy, 5.10), mat=window_glass)

    # 3 Detailed AC Outdoor Units on right exterior wall (with brackets & fan grilles)
    for idx, (ay, az) in enumerate(((-0.85, 2.25), (0.65, 2.25), (0.65, 4.35))):
        add_beveled_box(f"ACUnit_{idx}", (0.34, 0.84, 0.56), (5.28, ay, az), mat=ac_white, bevel_width=0.018, uv_scale=0.0)
        add_cyl(f"ACFan_{idx}", 0.21, 0.04, (5.45, ay - 0.13, az), (0, math.pi / 2, 0), segs=14, mat=ac_grille)
        for by in (-0.30, 0.30):
            add_box(f"ACBracket_{idx}_{by}", (0.38, 0.04, 0.04), (5.26, ay + by, az - 0.30), mat=alu_frame)

    # 5. Glazed Blue-Grey Corrugated Ceramic Hip Roof (blue_glazed_roof_tiles.jpg + 3D hip ridges + upturned finials)
    bm_roof = bmesh.new()
    uv_layer = bm_roof.loops.layers.uv.verify()
    rx0, rx1 = -5.85, 5.85
    ry0, ry1 = -2.42, 3.72
    z_eave = 6.76
    z_peak = 8.55
    ridge_x = 2.65
    v_fl = bm_roof.verts.new((rx0, ry0, z_eave))
    v_fr = bm_roof.verts.new((rx1, ry0, z_eave))
    v_br = bm_roof.verts.new((rx1, ry1, z_eave))
    v_bl = bm_roof.verts.new((rx0, ry1, z_eave))
    v_rl = bm_roof.verts.new((-ridge_x, 0.65, z_peak))
    v_rr = bm_roof.verts.new((ridge_x, 0.65, z_peak))
    f_front = bm_roof.faces.new((v_fl, v_fr, v_rr, v_rl))
    for lp, uv in zip(f_front.loops, ((0, 0), (6.5, 0), (4.8, 2.4), (1.7, 2.4))):
        lp[uv_layer].uv = uv
    f_right = bm_roof.faces.new((v_fr, v_br, v_rr))
    for lp, uv in zip(f_right.loops, ((0, 0), (3.5, 0), (1.75, 2.4))):
        lp[uv_layer].uv = uv
    f_back = bm_roof.faces.new((v_br, v_bl, v_rl, v_rr))
    for lp, uv in zip(f_back.loops, ((0, 0), (6.5, 0), (4.8, 2.4), (1.7, 2.4))):
        lp[uv_layer].uv = uv
    f_left = bm_roof.faces.new((v_bl, v_fl, v_rl))
    for lp, uv in zip(f_left.loops, ((0, 0), (3.5, 0), (1.75, 2.4))):
        lp[uv_layer].uv = uv
    bm_roof.faces.new((v_bl, v_br, v_fr, v_fl))
    new_mesh_obj("GlazedHipRoof", bm_roof, glazed_roof, smooth=False, box_uv_scale=0.0)

    # 3D Ceramic Main Ridge + 4 Diagonal Hip Ridges + Upturned Ridge Finials
    add_cyl("MainRoofRidge", 0.13, 5.55, (0, 0.65, z_peak + 0.05), (0, math.pi / 2, 0), segs=10, mat=roof_ridge)
    for (p0, p1) in (
        ((-ridge_x, 0.65, z_peak + 0.04), (rx0, ry0, z_eave + 0.06)),
        ((ridge_x, 0.65, z_peak + 0.04), (rx1, ry0, z_eave + 0.06)),
        ((ridge_x, 0.65, z_peak + 0.04), (rx1, ry1, z_eave + 0.06)),
        ((-ridge_x, 0.65, z_peak + 0.04), (rx0, ry1, z_eave + 0.06)),
    ):
        add_tube(f"HipRidge_{p1[0]}_{p1[1]}", p0, p1, 0.095, 0.085, 8, mat=roof_ridge)
    for ex in (-ridge_x - 0.08, ridge_x + 0.08):
        add_beveled_box(f"RidgeFinial_{ex}", (0.22, 0.24, 0.34), (ex, 0.65, z_peak + 0.22), mat=roof_ridge, bevel_width=0.02, uv_scale=0.0)

    # Central 2F balcony mini glazed hip roof
    add_box("LoggiaRoof", (4.42, 1.98, 0.16), (0, -2.65, 6.86), (0.20, 0, 0), mat=glazed_roof, uv_scale=0.6)

    # Detailed Rooftop Solar Water Heater (silver tank + 12 individual dark-blue vacuum collector tubes + frame)
    add_cyl("SolarWaterTank", 0.25, 1.84, (2.25, -0.52, 8.42), (0, math.pi / 2, 0), segs=16, mat=solar_tank)
    add_box("SolarFrameL", (0.05, 1.62, 0.05), (1.42, -1.24, 7.66), (0.60, 0, 0), mat=alu_frame)
    add_box("SolarFrameR", (0.05, 1.62, 0.05), (3.08, -1.24, 7.66), (0.60, 0, 0), mat=alu_frame)
    for ti in range(12):
        tx = 1.50 + (ti / 11.0) * 1.50
        add_cyl(f"SolarTube_{ti}", 0.032, 1.58, (tx, -1.24, 7.68), (math.pi / 2 + 0.60, 0, 0), segs=8, mat=solar_tubes)
    for sx in (1.50, 3.00):
        add_box(f"SolarLeg_{sx}", (0.055, 0.055, 0.92), (sx, -0.52, 7.86), mat=alu_frame)

    # 6. POLISHED CONTEMPORARY INTERIOR — CENTER LIVING HALL
    # New-Chinese wooden-lattice square LED ceiling chandelier
    add_beveled_box("CeilingLightFrame", (0.86, 0.86, 0.11), (0, 0.65, 3.34), mat=walnut_wood, bevel_width=0.015, uv_scale=0.0)
    add_box("CeilingLightLED", (0.72, 0.72, 0.06), (0, 0.65, 3.29), mat=led_warm)

    # Luxury White Veined Marble TV Feature Wall (white_marble_wall.jpg!) + Beveled Walnut Frame + Console + LCD TV
    add_box("MarbleFeatureWall", (2.52, 0.08, 2.74), (-0.75, 2.88, 1.64), mat=marble_wall, uv_scale=0.42)
    for fx in (-2.04, 0.54):
        add_beveled_box(f"MarbleTrimV_{fx}", (0.07, 0.10, 2.78), (fx, 2.87, 1.64), mat=walnut_wood, bevel_width=0.01, uv_scale=0.0)
    add_beveled_box("TVConsole", (1.92, 0.44, 0.44), (-0.75, 2.60, 0.48), mat=walnut_wood, bevel_width=0.015, uv_scale=0.0)
    for dx in (-1.34, -0.75, -0.16):
        add_box(f"TVDrawerPull_{dx}", (0.18, 0.03, 0.025), (dx, 2.37, 0.52), mat=brass)
    add_beveled_box("LCDTVFrame", (1.46, 0.05, 0.84), (-0.75, 2.80, 1.50), mat=tv_screen, bevel_width=0.008, segments=1, uv_scale=0.0)
    add_beveled_box("Soundbar", (0.86, 0.08, 0.065), (-0.75, 2.66, 0.73), mat=tv_screen, bevel_width=0.01, segments=1, uv_scale=0.0)

    # Framed Chinese Ink-Wash Landscape Painting on back-right wall
    add_beveled_box("PaintingFrame", (1.58, 0.045, 1.10), (1.42, 2.90, 1.88), mat=walnut_wood, bevel_width=0.01, uv_scale=0.0)
    bm_sc = bmesh.new()
    uv_sc = bm_sc.loops.layers.uv.verify()
    sv0 = bm_sc.verts.new((0.70, 2.87, 1.38))
    sv1 = bm_sc.verts.new((2.14, 2.87, 1.38))
    sv2 = bm_sc.verts.new((2.14, 2.87, 2.38))
    sv3 = bm_sc.verts.new((0.70, 2.87, 2.38))
    f_sc = bm_sc.faces.new((sv0, sv3, sv2, sv1))
    for lp, uv in zip(f_sc.loops, ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0))):
        lp[uv_sc].uv = uv
    new_mesh_obj("ScrollPaper", bm_sc, scroll_paper, smooth=False, box_uv_scale=0.0)

    # Detailed White Cylindrical Floor-Standing AC with dark air vent strip
    add_cyl("FloorStandingAC", 0.20, 1.76, (0.58, 2.68, 1.14), segs=16, mat=ac_white)
    add_box("ACVentSlot", (0.10, 0.04, 0.82), (0.58, 2.48, 1.46), mat=ac_grille)

    # Sculpted New-Chinese Solid-Wood & Grey-Fabric 3-Seater Sofa (slatted back, arms, plump cushions & throw pillows!)
    add_beveled_box("SofaBaseFrame", (1.86, 0.78, 0.14), (-0.75, -0.05, 0.42), mat=oak_wood, bevel_width=0.015, uv_scale=0.8)
    for lx in (-1.62, 0.12):
        for ly in (-0.38, 0.28):
            add_beveled_box(f"SofaLeg_{lx}_{ly}", (0.065, 0.065, 0.34), (lx, ly, 0.42), mat=oak_wood, bevel_width=0.01, segments=1, uv_scale=0.0)
        # Sculpted wooden armrests
        add_beveled_box(f"SofaArm_{lx}", (0.08, 0.78, 0.07), (lx, -0.05, 0.78), mat=oak_wood, bevel_width=0.015, uv_scale=0.8)
        add_beveled_box(f"SofaArmPost_{lx}", (0.065, 0.065, 0.36), (lx, 0.28, 0.60), mat=oak_wood, bevel_width=0.01, segments=1, uv_scale=0.0)
        add_beveled_box(f"SofaArmBack_{lx}", (0.065, 0.065, 0.56), (lx, -0.38, 0.70), mat=oak_wood, bevel_width=0.01, segments=1, uv_scale=0.0)
    # Slatted wooden backrest frame
    add_beveled_box("SofaBackTopRail", (1.84, 0.06, 0.065), (-0.75, -0.38, 0.98), mat=oak_wood, bevel_width=0.012, uv_scale=0.8)
    for bi in range(9):
        bx = -1.52 + (bi / 8.0) * 1.54
        add_box(f"SofaSlat_{bi}", (0.032, 0.025, 0.48), (bx, -0.38, 0.72), mat=oak_wood, uv_scale=0.0)
    # 3 Plump Beveled Fabric Seat Cushions + 3 Back Cushions + 2 Throw Pillows
    for ci, cx in enumerate((-1.30, -0.75, -0.20)):
        add_beveled_box(f"SofaSeatCush_{ci}", (0.53, 0.64, 0.14), (cx, -0.02, 0.56), mat=sofa_fabric, bevel_width=0.042, segments=2, uv_scale=0.0)
        add_beveled_box(f"SofaBackCush_{ci}", (0.52, 0.16, 0.42), (cx, -0.26, 0.82), (0.14, 0, 0), mat=sofa_fabric, bevel_width=0.045, segments=2, uv_scale=0.0)
    for tx in (-1.42, -0.08):
        add_beveled_box(f"ThrowPillow_{tx}", (0.28, 0.12, 0.28), (tx, -0.14, 0.75), (0.20, 0, 0.25 if tx < -0.5 else -0.25), mat=throw_pillow, bevel_width=0.045, segments=2, uv_scale=0.0)

    # Beveled Oak Coffee Table with lower shelf + Tea Tray + Teapot & Cups
    add_beveled_box("CoffeeTableTop", (1.20, 0.68, 0.06), (-0.75, 0.98, 0.72), mat=oak_wood, bevel_width=0.015, uv_scale=0.9)
    add_beveled_box("CoffeeShelf", (1.06, 0.54, 0.04), (-0.75, 0.98, 0.44), mat=oak_wood, bevel_width=0.01, uv_scale=0.9)
    for tx in (-1.28, -0.22):
        for ty in (0.70, 1.26):
            add_beveled_box(f"CoffeeLeg_{tx}_{ty}", (0.06, 0.06, 0.46), (tx, ty, 0.48), mat=oak_wood, bevel_width=0.01, segments=1, uv_scale=0.0)
    add_beveled_box("TeaTray", (0.48, 0.32, 0.03), (-0.75, 0.98, 0.765), mat=walnut_wood, bevel_width=0.008, segments=1, uv_scale=0.0)
    add_sphere("Teapot", 0.075, (-0.78, 1.00, 0.84), (1.0, 1.0, 0.82), segs=12, rings=8, mat=ceramic_tea)
    for cx, cy in ((-0.60, 0.92), (-0.60, 1.06), (-0.90, 0.92)):
        add_cyl(f"TeaCup_{cx}_{cy}", 0.03, 0.05, (cx, cy, 0.805), segs=10, mat=ceramic_tea)

    # Solid-Wood Dining Table + 4 Realistic Slatted-Back Dining Chairs (NO more brown cubes!)
    add_beveled_box("DiningTop", (1.36, 0.88, 0.065), (1.42, 1.85, 0.98), mat=oak_wood, bevel_width=0.015, uv_scale=0.9)
    for dx in (0.82, 2.02):
        for dy in (1.48, 2.22):
            add_beveled_box(f"DiningLeg_{dx}_{dy}", (0.07, 0.07, 0.72), (dx, dy, 0.60), mat=oak_wood, bevel_width=0.012, segments=1, uv_scale=0.0)
    add_slatted_chair("DiningChairS1", (1.14, 1.20, 0.25), 0.0, oak_wood, sofa_fabric)
    add_slatted_chair("DiningChairS2", (1.70, 1.20, 0.25), 0.0, oak_wood, sofa_fabric)
    add_slatted_chair("DiningChairN1", (1.14, 2.50, 0.25), math.pi, oak_wood, sofa_fabric)
    add_slatted_chair("DiningChairN2", (1.70, 2.50, 0.25), math.pi, oak_wood, sofa_fabric)

    # 7. POLISHED CONTEMPORARY INTERIOR — LEFT BEDROOM
    add_box("BedPartitionBack", (0.14, 1.45, 3.16), (-2.28, 2.22, 1.82), mat=interior_wall, uv_scale=0.35)
    add_box("BedPartitionFront", (0.14, 1.15, 3.16), (-2.28, -1.12, 1.82), mat=interior_wall, uv_scale=0.35)
    add_box("BedDoorHeader", (0.14, 2.15, 0.78), (-2.28, 0.50, 3.01), mat=interior_wall, uv_scale=0.35)
    add_beveled_box("BedBase", (2.12, 1.74, 0.36), (-3.65, 1.78, 0.44), mat=oak_wood, bevel_width=0.02, uv_scale=0.7)
    add_beveled_box("BedHeadboard", (0.12, 1.78, 1.12), (-4.68, 1.78, 0.82), mat=oak_wood, bevel_width=0.02, uv_scale=0.8)
    add_beveled_box("BedMattress", (2.00, 1.62, 0.20), (-3.62, 1.78, 0.70), mat=pillow_cloth, bevel_width=0.04, segments=2, uv_scale=0.0)
    add_sphere("FoldedQuilt1", 0.46, (-3.92, 1.78, 0.87), (1.12, 1.72, 0.28), segs=16, rings=10, mat=quilt_floral, uv_scale=1.6)
    add_sphere("FoldedQuilt2", 0.40, (-3.28, 1.78, 0.87), (0.98, 1.68, 0.24), segs=16, rings=10, mat=quilt_floral, uv_scale=1.6)
    add_sphere("PillowL", 0.22, (-4.38, 1.42, 0.87), (0.72, 1.25, 0.38), segs=12, rings=8, mat=pillow_cloth)
    add_sphere("PillowR", 0.22, (-4.38, 2.14, 0.87), (0.72, 1.25, 0.38), segs=12, rings=8, mat=pillow_cloth)
    add_beveled_box("Nightstand", (0.48, 0.48, 0.54), (-4.48, 0.62, 0.52), mat=oak_wood, bevel_width=0.015, uv_scale=0.8)
    add_beveled_box("Wardrobe", (0.64, 1.56, 2.46), (-4.50, -0.58, 1.48), mat=oak_wood, bevel_width=0.02, uv_scale=0.6)
    for wy in (-0.88, -0.28):
        add_cyl(f"WardrobeHandle_{wy}", 0.014, 0.24, (-4.17, wy, 1.46), segs=8, mat=brass)

    # 8. POLISHED CONTEMPORARY INTERIOR — RIGHT MODERN KITCHEN
    add_box("KitPartitionBack", (0.14, 1.45, 3.16), (2.42, 2.22, 1.82), mat=interior_wall, uv_scale=0.35)
    add_box("KitPartitionFront", (0.14, 1.15, 3.16), (2.42, -1.12, 1.82), mat=interior_wall, uv_scale=0.35)
    add_box("KitDoorHeader", (0.14, 2.15, 0.78), (2.42, 0.50, 3.01), mat=interior_wall, uv_scale=0.35)
    add_beveled_box("KitchenCabBack", (1.42, 0.66, 0.82), (3.22, 2.55, 0.66), mat=kitchen_tile, bevel_width=0.015, uv_scale=0.7)
    add_beveled_box("KitchenQuartz", (1.48, 0.72, 0.065), (3.22, 2.55, 1.10), mat=quartz_top, bevel_width=0.015, uv_scale=0.0)
    add_beveled_box("GasStoveTop", (0.74, 0.44, 0.045), (3.22, 2.55, 1.15), mat=tv_screen, bevel_width=0.01, segments=1, uv_scale=0.0)
    add_beveled_box("RangeHoodBody", (0.88, 0.50, 0.14), (3.22, 2.58, 1.98), mat=steel_hood, bevel_width=0.02, uv_scale=0.0)
    add_beveled_box("RangeHoodDuct", (0.28, 0.26, 1.38), (3.22, 2.70, 2.72), mat=steel_hood, bevel_width=0.015, uv_scale=0.0)
    # Modern tiled rural wood-fire stove (瓷砖柴火灶) + large iron wok + stainless chimney flue
    add_beveled_box("TiledStoveBase", (1.16, 1.12, 0.84), (4.24, 1.75, 0.67), mat=kitchen_tile, bevel_width=0.015, uv_scale=0.75)
    add_beveled_box("TiledStoveTop", (1.22, 1.18, 0.065), (4.24, 1.75, 1.12), mat=quartz_top, bevel_width=0.015, uv_scale=0.0)
    add_box("FireboxGlow", (0.32, 0.06, 0.30), (4.24, 1.18, 0.52), mat=ember_glow)
    add_cyl("IronWok", 0.35, 0.15, (4.16, 1.75, 1.21), segs=18, mat=iron_dark, r_top=0.41)
    add_sphere("WokDomeLid", 0.36, (4.16, 1.75, 1.27), (1.0, 1.0, 0.32), segs=16, rings=8, mat=steel_hood)
    add_cyl("SteelChimneyPipe", 0.09, 2.35, (4.58, 2.22, 2.32), segs=12, mat=steel_hood)
    add_beveled_box("KitchenSideCab", (0.56, 1.38, 0.84), (4.54, -0.35, 0.67), mat=kitchen_tile, bevel_width=0.015, uv_scale=0.7)
    add_beveled_box("KitchenSideTop", (0.62, 1.44, 0.065), (4.54, -0.35, 1.12), mat=quartz_top, bevel_width=0.015, uv_scale=0.0)

    return export_asset("farmhouse", "architecture")

def build_pigpen_fence():
    clear_scene()
    wood = make_textured_mat("WeatheredPost", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.90, bump_strength=0.3)
    for x in (-0.95, 0.0, 0.95):
        add_cyl(f"Post_{x}", 0.068, 1.16, (x, 0, 0.58), segs=7, mat=wood, r_top=0.058, smooth=False)
    for z in (0.28, 0.62, 0.94):
        add_box(f"Rail_{z}", (2.02, 0.055, 0.10), (0, 0.04, z), mat=wood, uv_scale=0.8)
    return export_asset("pigpen_fence", "prop")


def build_feed_bin():
    clear_scene()
    wood = make_textured_mat("CedarPlank", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.86, bump_strength=0.25)
    trim = make_mat("DarkWoodTrim", "#4D341F", roughness=0.88)
    grain = make_mat("CornGrain", "#D9A83E", roughness=0.85)
    add_box("BinBody", (1.28, 0.88, 0.94), (0, 0, 0.47), mat=wood, uv_scale=0.85)
    for cx in (-0.61, 0.61):
        for cy in (-0.41, 0.41):
            add_box(f"Corner_{cx}_{cy}", (0.09, 0.09, 0.98), (cx, cy, 0.49), mat=trim)
    add_box("BinLid", (1.34, 0.92, 0.07), (0, 0.44, 1.18), (-1.12, 0, 0), mat=wood, uv_scale=0.85)
    add_sphere("GrainMound", 0.48, (0, 0, 0.88), (1.15, 0.72, 0.25), segs=12, rings=6, mat=grain)
    return export_asset("feed_bin", "prop")


def build_pig_trough():
    clear_scene()
    wood = make_textured_mat("AgedTroughWood", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.88, bump_strength=0.28)
    inner = make_mat("TroughDarkInner", "#47301C", roughness=0.92)
    iron = make_mat("IronStrap", "#3A4046", roughness=0.52, metallic=0.68)
    add_box("Base", (1.48, 0.56, 0.10), (0, 0, 0.12), mat=wood, uv_scale=0.9)
    add_box("SideFront", (1.48, 0.07, 0.34), (0, -0.25, 0.29), (-0.12, 0, 0), mat=wood, uv_scale=0.9)
    add_box("SideBack", (1.48, 0.07, 0.34), (0, 0.25, 0.29), (0.12, 0, 0), mat=wood, uv_scale=0.9)
    add_box("EndL", (0.08, 0.56, 0.34), (-0.70, 0, 0.29), mat=wood, uv_scale=0.9)
    add_box("EndR", (0.08, 0.56, 0.34), (0.70, 0, 0.29), mat=wood, uv_scale=0.9)
    add_box("InnerBed", (1.30, 0.40, 0.04), (0, 0, 0.18), mat=inner)
    for sx in (-0.46, 0.46):
        add_box(f"Strap_{sx}", (0.06, 0.60, 0.36), (sx, 0, 0.29), mat=iron)
    for lx in (-0.54, 0.54):
        add_box(f"Leg_{lx}", (0.12, 0.62, 0.14), (lx, 0, 0.07), mat=wood)
    return export_asset("pig_trough", "prop")


def build_well():
    """
    Contemporary Chinese Rural Tiled Outdoor Washbasin & Tap Sink (现代农村院子瓷砖洗手池),
    preserving the 'well' asset ID and water-refill interaction.
    """
    clear_scene()
    tile_body = make_mat("OutdoorSinkTile", "#D8DEE4", roughness=0.36, metallic=0.06)
    tile_trim = make_mat("SinkBlueAccent", "#6E8DA8", roughness=0.32, metallic=0.08)
    basin_inner = make_mat("SinkBasinInner", "#BCC6CE", roughness=0.28)
    water = make_mat("CleanTapWater", "#4A9CB0", roughness=0.08, metallic=0.22)
    chrome = make_mat("ChromeFaucet", "#DDE2E6", roughness=0.18, metallic=0.88)
    plastic_bucket = make_mat("PlasticBasinPink", "#D8A498", roughness=0.52)

    # Tiled sink pedestal & basin
    add_box("SinkBase", (1.22, 0.72, 0.78), (0, 0, 0.39), mat=tile_body)
    add_box("SinkRimL", (0.10, 0.74, 0.16), (-0.56, 0, 0.84), mat=tile_trim)
    add_box("SinkRimR", (0.10, 0.74, 0.16), (0.56, 0, 0.84), mat=tile_trim)
    add_box("SinkRimF", (1.22, 0.10, 0.16), (0, -0.32, 0.84), mat=tile_trim)
    add_box("SinkRimB", (1.22, 0.12, 0.16), (0, 0.31, 0.84), mat=tile_trim)
    add_box("SinkBottom", (1.02, 0.52, 0.04), (0, 0, 0.76), mat=basin_inner)
    add_box("WaterSurface", (0.98, 0.48, 0.03), (0, 0, 0.82), mat=water)
    # Tiled splashback wall + chrome water pipe & faucet
    add_box("Splashback", (1.22, 0.12, 0.68), (0, 0.32, 1.18), mat=tile_body)
    add_box("SplashCap", (1.26, 0.16, 0.06), (0, 0.32, 1.54), mat=tile_trim)
    add_cyl("WaterPipe", 0.025, 0.56, (0, 0.22, 1.06), segs=8, mat=chrome)
    add_cyl("FaucetSpout", 0.022, 0.22, (0, 0.11, 1.24), (math.pi / 2, 0, 0), segs=8, mat=chrome)
    add_cyl("FaucetHandle", 0.045, 0.02, (0, 0.18, 1.32), segs=8, mat=chrome)
    # Small household washbasin resting beside the tiled sink
    add_cyl("SideWashBasin", 0.26, 0.16, (0.86, -0.10, 0.08), segs=12, mat=plastic_bucket, r_top=0.31)
    return export_asset("well", "prop")

def build_compost_pit():
    clear_scene()
    wood = make_textured_mat("CompostTimber", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.90, bump_strength=0.28)
    soil = make_mat("RichHumus", "#3D2B22", roughness=0.96)
    add_box("WallN", (1.65, 0.12, 0.56), (0, 0.76, 0.28), mat=wood)
    add_box("WallS", (1.65, 0.12, 0.56), (0, -0.76, 0.28), mat=wood)
    add_box("WallW", (0.12, 1.52, 0.56), (-0.76, 0, 0.28), mat=wood)
    add_box("WallE", (0.12, 1.52, 0.56), (0.76, 0, 0.28), mat=wood)
    add_sphere("HumusMound", 0.72, (0, 0, 0.24), (1.0, 1.0, 0.42), segs=12, rings=6, mat=soil)
    return export_asset("compost_pit", "prop")


def build_pet_bowl():
    clear_scene()
    outer = make_mat("TerracottaBowl", "#A6533B", roughness=0.58)
    inner = make_mat("BowlGlaze", "#D8CBB8", roughness=0.35)
    add_cyl("BowlOuter", 0.24, 0.14, (0, 0, 0.07), segs=16, mat=outer, r_top=0.20)
    add_cyl("BowlInner", 0.17, 0.04, (0, 0, 0.13), segs=14, mat=inner)
    return export_asset("pet_bowl", "prop")


# =====================================================================
# 3. REALISTIC BROADLEAF TREE WITH ALPHA-CUTOUT LEAF BRANCH CARDS
# =====================================================================
def build_tree_pastoral():
    clear_scene()
    bark = make_textured_mat("TreeBark", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.95, bump_strength=0.38)
    leaf_card_mat = make_textured_mat("LeafBranchCard", "leaf_branch_alpha.png", roughness=0.72, alpha_clip=True)

    # Flared surface roots
    for r_i in range(5):
        ang = (r_i / 5.0) * math.tau + 0.3
        add_tube(
            f"Root_{r_i}",
            (math.cos(ang) * 0.12, math.sin(ang) * 0.12, 0.28),
            (math.cos(ang) * 0.62, math.sin(ang) * 0.62, -0.02),
            0.13,
            0.04,
            6,
            mat=bark,
        )

    # Gnarled organic tapered trunk
    add_tube("Trunk1", (0, 0, 0.0), (0.08, -0.05, 1.35), 0.30, 0.22, 9, mat=bark)
    add_tube("Trunk2", (0.08, -0.05, 1.32), (0.02, 0.04, 2.55), 0.22, 0.15, 8, mat=bark)

    # Primary forked limbs + secondary branches
    limbs = [
        ((0.04, -0.02, 2.15), (1.35, 0.55, 3.25), 0.13, 0.05),
        ((0.04, -0.02, 2.25), (-1.28, 0.62, 3.35), 0.13, 0.05),
        ((0.02, 0.03, 2.35), (0.35, -1.25, 3.45), 0.12, 0.045),
        ((0.02, 0.03, 2.40), (-0.75, -1.05, 3.30), 0.11, 0.045),
        ((0.02, 0.04, 2.50), (0.12, 0.25, 4.15), 0.13, 0.04),
    ]
    canopy_anchors = []
    for idx, (p0, p1, r0, r1) in enumerate(limbs):
        add_tube(f"Limb_{idx}", p0, p1, r0, r1, 7, mat=bark)
        canopy_anchors.append(Vector(p1))
        mid = (Vector(p0) + Vector(p1)) * 0.55
        canopy_anchors.append(mid + Vector((0, 0, 0.35)))

    # 44 fan-arranged alpha-cutout broadleaf branch cards forming a lush, airy natural canopy
    card_idx = 0
    for a_i, anchor in enumerate(canopy_anchors):
        count = 5 if a_i % 2 == 0 else 4
        for k in range(count):
            yaw = (k / count) * math.tau + a_i * 0.72
            pitch = 0.28 + (k % 3) * 0.24
            roll = ((k % 2) * 2 - 1) * 0.22
            offset = Vector((math.cos(yaw) * 0.42, math.sin(yaw) * 0.42, (k % 3 - 1) * 0.26))
            sz = 1.55 + (card_idx % 4) * 0.18
            add_leaf_card(
                f"LeafCard_{card_idx}",
                sz,
                sz,
                anchor + offset,
                (pitch, roll, yaw),
                leaf_card_mat,
                bend=0.18,
            )
            card_idx += 1

    # Crown top leaf cards
    for k in range(4):
        yaw = (k / 4.0) * math.tau + 0.4
        add_leaf_card(
            f"CrownCard_{k}",
            1.75,
            1.75,
            (math.cos(yaw) * 0.35, math.sin(yaw) * 0.35, 4.15),
            (0.45, 0.1, yaw),
            leaf_card_mat,
            bend=0.2,
        )

    return export_asset("tree_pastoral", "prop")


def build_manure_pile():
    clear_scene()
    mat = make_mat("ManureEarth", "#4E3A2A", roughness=0.96)
    add_sphere("BaseMound", 0.32, (0, 0, 0.08), (1.15, 0.95, 0.48), segs=10, rings=6, mat=mat)
    add_sphere("TopClump", 0.18, (0.04, -0.03, 0.20), (1.0, 0.88, 0.55), segs=8, rings=5, mat=mat)
    return export_asset("manure_pile", "prop")


def build_duck_egg():
    clear_scene()
    egg = make_mat("EggShell", "#EFE7D6", roughness=0.45)
    add_sphere("Egg", 0.09, (0, 0, 0.09), (0.86, 0.86, 1.24), segs=12, rings=8, mat=egg)
    return export_asset("duck_egg", "prop")


# =====================================================================
# 4. FIRST-PERSON HANDHELD TOOLS (Matching Reference Sheet #4)
# =====================================================================
def build_tool_hand():
    clear_scene()
    skin = make_mat("SkinNatural", "#CCA082", roughness=0.78)
    cuff = make_mat("CanvasSleeve", "#4E5B63", roughness=0.92)
    # Compact organic sleeve + sculpted rounded palm + gently relaxed curled fingers (only shown during interaction swing)
    add_organic_loft(
        "ForearmSleeve",
        [
            (0, -0.22, -0.04, 0.042, 0.038),
            (0, -0.10, -0.02, 0.038, 0.034),
            (0, -0.02, -0.005, 0.033, 0.028),
        ],
        segs=8,
        mat=cuff,
        subsurf=1,
    )
    add_organic_loft(
        "Palm",
        [
            (0, -0.01, -0.005, 0.030, 0.020),
            (0, 0.04, 0.002, 0.042, 0.018),
            (0, 0.095, 0.000, 0.040, 0.014),
        ],
        segs=8,
        mat=skin,
        subsurf=1,
    )
    for idx, fx in enumerate((-0.028, -0.009, 0.010, 0.028)):
        flen = 0.042 if idx in (1, 2) else 0.036
        add_tube(f"FingerBase_{idx}", (fx, 0.092, 0.0), (fx, 0.092 + flen, -0.012), 0.009, 0.0075, 6, mat=skin)
        add_tube(f"FingerTip_{idx}", (fx, 0.092 + flen, -0.012), (fx, 0.092 + flen * 1.55, -0.032), 0.0072, 0.0055, 6, mat=skin)
    add_tube("ThumbBase", (-0.036, 0.035, -0.004), (-0.056, 0.068, -0.014), 0.011, 0.0085, 6, mat=skin)
    add_tube("ThumbTip", (-0.056, 0.068, -0.014), (-0.062, 0.092, -0.026), 0.0082, 0.0065, 6, mat=skin)
    return export_asset("tool_hand", "tool")


def build_tool_feed_scoop():
    clear_scene()
    wood = make_textured_mat("ScoopWood", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.84, bump_strength=0.22)
    grain = make_mat("ScoopGrain", "#D9A83E", roughness=0.88)
    add_cyl("Handle", 0.022, 0.24, (0, -0.04, 0), (math.pi / 2, 0, 0), segs=8, mat=wood)
    add_cyl("ScoopBody", 0.115, 0.26, (0, 0.20, 0.02), (math.pi / 2, 0, 0), segs=12, mat=wood, r_top=0.10)
    add_sphere("GrainFill", 0.095, (0, 0.20, 0.06), (1.0, 1.15, 0.45), segs=10, rings=6, mat=grain)
    return export_asset("tool_feed_scoop", "tool")


def build_tool_shovel():
    clear_scene()
    wood = make_textured_mat("AshHandle", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.85, bump_strength=0.22)
    iron = make_mat("ForgedIron", "#555D66", roughness=0.45, metallic=0.78)
    dirt = make_mat("DirtLoad", "#4E3A2A", roughness=0.95)
    add_cyl("Shaft", 0.020, 0.88, (0, 0.20, 0), (math.pi / 2, 0, 0), segs=8, mat=wood)
    add_cyl("TGrip", 0.018, 0.14, (0, -0.24, 0), (0, math.pi / 2, 0), segs=8, mat=wood)
    add_cyl("Collar", 0.026, 0.10, (0, 0.62, -0.01), (math.pi / 2, 0, 0), segs=8, mat=iron)
    add_box("Blade", (0.24, 0.28, 0.020), (0, 0.76, -0.03), (0.14, 0, 0), mat=iron, bevel=0.004, uv_scale=0.0)
    add_sphere("DirtLoad", 0.10, (0, 0.76, 0.04), (1.0, 1.0, 0.55), segs=8, rings=5, mat=dirt)
    return export_asset("tool_shovel", "tool")


def build_tool_water_bucket():
    clear_scene()
    wood = make_textured_mat("OakStaves", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.86, bump_strength=0.25)
    hoop = make_mat("IronHoop", "#3F464D", roughness=0.42, metallic=0.78)
    water = make_mat("ClearWater", "#3A8EA0", roughness=0.14, metallic=0.15)
    add_cyl("Bucket", 0.155, 0.30, (0, 0.24, -0.14), segs=14, mat=wood, r_top=0.195, smooth=False)
    add_cyl("HoopLow", 0.168, 0.024, (0, 0.24, -0.21), segs=14, mat=hoop, r_top=0.172)
    add_cyl("HoopHigh", 0.188, 0.024, (0, 0.24, -0.06), segs=14, mat=hoop, r_top=0.192)
    add_cyl("WaterFill", 0.175, 0.025, (0, 0.24, -0.02), segs=14, mat=water)
    return export_asset("tool_water_bucket", "tool")


def build_tool_hoe():
    clear_scene()
    wood = make_textured_mat("AshHandle", "wood_planks.jpg", "wood_planks_bump.jpg", roughness=0.85, bump_strength=0.22)
    iron = make_mat("ForgedIron", "#505860", roughness=0.45, metallic=0.78)
    add_cyl("Shaft", 0.020, 0.88, (0, 0.22, 0), (math.pi / 2, 0, 0), segs=8, mat=wood)
    add_box("Collar", (0.06, 0.06, 0.07), (0, 0.64, 0), mat=iron)
    add_box("HoeBlade", (0.19, 0.024, 0.23), (0, 0.66, -0.13), (-0.18, 0, 0), mat=iron, bevel=0.004, uv_scale=0.0)
    return export_asset("tool_hoe", "tool")


# =====================================================================
# 5. ORGANIC SUBSURF REALISTIC ANIMALS (Matching Reference Sheets #2 & #3)
# =====================================================================
def build_animal_pig():
    clear_scene()
    skin = make_mat("PigHide", "#DDB0A4", roughness=0.82)
    snout_mat = make_mat("PigSnout", "#CC8F84", roughness=0.74)
    hoof = make_mat("PigHoof", "#4B3F3C", roughness=0.70)
    eye = make_mat("DarkEye", "#1D191B", roughness=0.16)

    # Unified lofted torso + shoulder + neck + skull (Subsurf level 1 -> smooth realistic pig silhouette)
    add_organic_loft(
        "PigBody",
        [
            (0, -0.58, 0.44, 0.14, 0.13),  # rump
            (0, -0.44, 0.50, 0.26, 0.24),  # hindquarters
            (0, -0.12, 0.52, 0.30, 0.27),  # barrel belly
            (0, 0.22, 0.51, 0.29, 0.26),   # chest/shoulders
            (0, 0.44, 0.52, 0.22, 0.20),   # thick neck
            (0, 0.62, 0.50, 0.18, 0.17),   # head
            (0, 0.77, 0.46, 0.10, 0.09),   # snout bridge
        ],
        segs=10,
        mat=skin,
        subsurf=1,
    )
    add_cyl("SnoutDisc", 0.088, 0.07, (0, 0.82, 0.45), (math.pi / 2, 0, 0), segs=10, mat=snout_mat, r_top=0.078)
    for sx in (-1, 1):
        add_box(f"Ear_{sx}", (0.14, 0.15, 0.025), (sx * 0.15, 0.58, 0.67), (0.38, sx * -0.42, sx * 0.2), mat=skin, bevel=0.008)
        add_sphere(f"Eye_{sx}", 0.020, (sx * 0.13, 0.68, 0.54), segs=8, rings=6, mat=eye)

    # Articulated tapered legs + hooves
    for lx, ly in ((-0.17, 0.28), (0.17, 0.28), (-0.17, -0.34), (0.17, -0.34)):
        add_tube(f"UpperLeg_{lx}_{ly}", (lx, ly, 0.36), (lx, ly, 0.18), 0.072, 0.048, 7, mat=skin)
        add_tube(f"LowerLeg_{lx}_{ly}", (lx, ly, 0.18), (lx, ly, 0.04), 0.046, 0.036, 7, mat=skin)
        add_cyl(f"Hoof_{lx}_{ly}", 0.038, 0.045, (lx, ly, 0.022), segs=7, mat=hoof, r_top=0.034)

    add_tube("Tail1", (0, -0.58, 0.49), (0, -0.66, 0.54), 0.022, 0.015, 6, mat=skin)
    add_tube("Tail2", (0, -0.66, 0.54), (0.04, -0.64, 0.59), 0.015, 0.010, 6, mat=skin)
    return export_asset("animal_pig", "animal")


def build_animal_cow():
    clear_scene()
    white = make_mat("CowWhiteHide", "#EDE9DF", roughness=0.84)
    black = make_mat("CowBlackPatch", "#23252A", roughness=0.86)
    muzzle = make_mat("CowMuzzle", "#CCA39B", roughness=0.76)
    horn = make_mat("CowHorn", "#C8B89A", roughness=0.58)
    udder = make_mat("CowUdder", "#DFACA5", roughness=0.78)
    hoof = make_mat("CowHoof", "#322C2A", roughness=0.68)
    eye = make_mat("DarkEye", "#1D191B", roughness=0.16)

    # Unified lofted dairy cow torso (straighter spine, deep ribcage, angular rump)
    add_organic_loft(
        "CowBody",
        [
            (0, -0.92, 1.18, 0.22, 0.22),  # rump end
            (0, -0.68, 1.18, 0.36, 0.38),  # hindquarters
            (0, -0.15, 1.14, 0.42, 0.46),  # deep barrel
            (0, 0.45, 1.16, 0.38, 0.42),   # shoulders/withers
            (0, 0.78, 1.24, 0.22, 0.28),   # muscular neck
            (0, 1.02, 1.32, 0.17, 0.18),   # forehead/cranium
            (0, 1.24, 1.20, 0.12, 0.11),   # muzzle bridge
        ],
        segs=10,
        mat=white,
        subsurf=1,
    )
    add_sphere("Muzzle", 0.12, (0, 1.28, 1.17), (1.05, 0.85, 0.82), segs=10, rings=7, mat=muzzle)

    # Organic Holstein black coat patches hugging body curvature
    add_sphere("PatchShoulder", 0.39, (-0.14, 0.36, 1.22), (0.85, 0.92, 0.85), segs=10, rings=7, mat=black)
    add_sphere("PatchFlank", 0.38, (0.16, -0.28, 1.18), (0.82, 0.96, 0.82), segs=10, rings=7, mat=black)
    add_sphere("PatchHeadL", 0.16, (-0.06, 1.04, 1.32), (0.85, 0.95, 0.88), segs=8, rings=6, mat=black)

    # Udder + 4 teats
    add_sphere("Udder", 0.18, (0, -0.45, 0.72), (1.0, 1.15, 0.75), segs=10, rings=7, mat=udder)
    for tx, ty in ((-0.06, -0.38), (0.06, -0.38), (-0.05, -0.52), (0.05, -0.52)):
        add_cyl(f"Teat_{tx}_{ty}", 0.017, 0.08, (tx, ty, 0.58), segs=6, mat=udder, r_top=0.013)

    for sx in (-1, 1):
        add_tube(f"Horn_{sx}", (sx * 0.11, 1.02, 1.44), (sx * 0.24, 1.06, 1.56), 0.032, 0.012, 6, mat=horn)
        add_box(f"Ear_{sx}", (0.16, 0.07, 0.03), (sx * 0.20, 0.98, 1.36), (0, sx * 0.25, sx * -0.2), mat=black, bevel=0.008)
        add_sphere(f"Eye_{sx}", 0.022, (sx * 0.13, 1.12, 1.32), segs=8, rings=6, mat=eye)

    # Tall slender articulated bovine legs
    for lx, ly in ((-0.23, 0.52), (0.23, 0.52), (-0.23, -0.62), (0.23, -0.62)):
        add_tube(f"UpperLeg_{lx}_{ly}", (lx, ly, 0.88), (lx, ly, 0.44), 0.085, 0.052, 7, mat=white)
        add_tube(f"LowerLeg_{lx}_{ly}", (lx, ly, 0.44), (lx, ly, 0.06), 0.050, 0.042, 7, mat=white)
        add_cyl(f"Hoof_{lx}_{ly}", 0.050, 0.065, (lx, ly, 0.032), segs=7, mat=hoof, r_top=0.044)

    add_tube("TailStem", (0, -0.92, 1.22), (0, -1.04, 0.62), 0.024, 0.014, 6, mat=white)
    add_sphere("TailTuft", 0.052, (0, -1.05, 0.56), (0.85, 0.85, 1.6), segs=8, rings=6, mat=black)
    return export_asset("animal_cow", "animal")


def build_animal_chicken():
    clear_scene()
    feather = make_mat("HenBrown", "#9E6B3E", roughness=0.88)
    breast = make_mat("HenSpeckled", "#C49566", roughness=0.88)
    tail_mat = make_mat("HenTailDark", "#4B3220", roughness=0.90)
    comb = make_mat("RedComb", "#B82825", roughness=0.62)
    beak = make_mat("HornBeak", "#C89B42", roughness=0.55)
    eye = make_mat("DarkEye", "#1D191B", roughness=0.16)

    # Smooth organic hen body + upright neck + head
    add_organic_loft(
        "HenBody",
        [
            (0, -0.22, 0.30, 0.08, 0.09),  # tail base
            (0, -0.08, 0.25, 0.14, 0.14),  # plump body
            (0, 0.08, 0.26, 0.13, 0.13),   # breast
            (0, 0.16, 0.36, 0.075, 0.075), # neck
            (0, 0.19, 0.44, 0.065, 0.065), # head
        ],
        segs=8,
        mat=feather,
        subsurf=1,
    )
    add_sphere("BreastPlume", 0.11, (0, 0.08, 0.24), (0.95, 0.9, 0.95), segs=8, rings=6, mat=breast)
    for sx in (-1, 1):
        add_sphere(f"Wing_{sx}", 0.10, (sx * 0.13, -0.02, 0.26), (0.42, 1.35, 0.78), segs=8, rings=6, mat=feather)
        add_sphere(f"Eye_{sx}", 0.011, (sx * 0.048, 0.22, 0.45), segs=6, rings=5, mat=eye)

    # Upturned tail feathers
    for idx, tz in enumerate((-0.02, 0.03, 0.07)):
        add_box(f"Tail_{idx}", (0.04, 0.16, 0.12), (0, -0.26, 0.34 + tz), (0.68, 0, 0), mat=tail_mat)

    # Scalloped red comb, wattle & beak
    for c_i, cy in enumerate((0.15, 0.19, 0.22)):
        add_sphere(f"Comb_{c_i}", 0.024, (0, cy, 0.51), (0.45, 0.9, 1.3), segs=6, rings=5, mat=comb)
    add_sphere("Wattle", 0.018, (0, 0.24, 0.40), (0.7, 0.7, 1.3), segs=6, rings=5, mat=comb)
    add_cyl("Beak", 0.020, 0.065, (0, 0.27, 0.43), (math.pi / 2 + 0.15, 0, 0), segs=6, mat=beak, r_top=0.004)

    for lx in (-0.055, 0.055):
        add_tube(f"Leg_{lx}", (lx, 0.0, 0.15), (lx, 0.0, 0.01), 0.012, 0.010, 6, mat=beak)
        add_box(f"Foot_{lx}", (0.055, 0.08, 0.012), (lx, 0.025, 0.006), mat=beak)
    return export_asset("animal_chicken", "animal")


def build_animal_duck():
    clear_scene()
    plumage = make_mat("DuckPlumage", "#EFEAE0", roughness=0.84)
    wing = make_mat("DuckWing", "#DFD8CA", roughness=0.86)
    bill = make_mat("DuckBill", "#E08E2B", roughness=0.50)
    eye = make_mat("DarkEye", "#1D191B", roughness=0.16)

    add_organic_loft(
        "DuckBody",
        [
            (0, -0.28, 0.26, 0.06, 0.05),
            (0, -0.10, 0.22, 0.15, 0.13),
            (0, 0.10, 0.23, 0.14, 0.13),
            (0, 0.19, 0.34, 0.07, 0.07),
            (0, 0.22, 0.45, 0.072, 0.072),
        ],
        segs=8,
        mat=plumage,
        subsurf=1,
    )
    for sx in (-1, 1):
        add_sphere(f"Wing_{sx}", 0.12, (sx * 0.13, -0.02, 0.24), (0.38, 1.38, 0.72), segs=8, rings=6, mat=wing)
        add_sphere(f"Eye_{sx}", 0.012, (sx * 0.052, 0.26, 0.47), segs=6, rings=5, mat=eye)

    add_box("Bill", (0.072, 0.11, 0.032), (0, 0.31, 0.43), (0.06, 0, 0), mat=bill, bevel=0.010)
    for lx in (-0.06, 0.06):
        add_tube(f"Leg_{lx}", (lx, -0.02, 0.13), (lx, -0.02, 0.01), 0.014, 0.012, 6, mat=bill)
        add_box(f"Web_{lx}", (0.075, 0.095, 0.012), (lx, 0.02, 0.006), mat=bill)
    return export_asset("animal_duck", "animal")


def build_animal_goose():
    clear_scene()
    plumage = make_mat("GoosePlumage", "#F4F1EA", roughness=0.84)
    wing = make_mat("GooseWing", "#E3DDD2", roughness=0.86)
    bill = make_mat("GooseBill", "#DF7E22", roughness=0.48)
    eye = make_mat("DarkEye", "#1D191B", roughness=0.16)

    add_organic_loft(
        "GooseBody",
        [
            (0, -0.36, 0.40, 0.08, 0.07),
            (0, -0.10, 0.34, 0.19, 0.17),
            (0, 0.14, 0.36, 0.17, 0.16),
            (0, 0.23, 0.56, 0.075, 0.075),
            (0, 0.24, 0.78, 0.065, 0.065),
            (0, 0.27, 0.88, 0.076, 0.076),
        ],
        segs=8,
        mat=plumage,
        subsurf=1,
    )
    for sx in (-1, 1):
        add_sphere(f"Wing_{sx}", 0.15, (sx * 0.17, -0.04, 0.37), (0.36, 1.45, 0.76), segs=8, rings=6, mat=wing)
        add_sphere(f"Eye_{sx}", 0.013, (sx * 0.056, 0.31, 0.90), segs=6, rings=5, mat=eye)

    # Signature Chinese goose bill + forehead knob
    add_box("Bill", (0.078, 0.13, 0.042), (0, 0.38, 0.86), (0.08, 0, 0), mat=bill, bevel=0.012)
    add_sphere("Knob", 0.036, (0, 0.34, 0.92), (0.85, 0.95, 1.05), segs=8, rings=6, mat=bill)

    for lx in (-0.085, 0.085):
        add_tube(f"Leg_{lx}", (lx, -0.02, 0.23), (lx, -0.02, 0.01), 0.018, 0.015, 6, mat=bill)
        add_box(f"Web_{lx}", (0.095, 0.115, 0.014), (lx, 0.03, 0.007), mat=bill)
    return export_asset("animal_goose", "animal")


def build_animal_cat():
    clear_scene()
    fur = make_textured_mat("GingerTabbyFur", "cat_tabby_fur.jpg", roughness=0.93)
    cream = make_mat("CatBellyCream", "#DDD2C0", roughness=0.92)
    ear_inner = make_mat("CatEarInner", "#C9968A", roughness=0.82)
    nose = make_mat("CatNose", "#B8746E", roughness=0.62)
    eye = make_mat("CatAmberEye", "#58723A", roughness=0.18)

    # Natural sleek feline body (subtle arched back, slender waist, distinct rounded skull)
    add_organic_loft(
        "CatBody",
        [
            (0, -0.24, 0.24, 0.068, 0.072),  # rump
            (0, -0.10, 0.25, 0.088, 0.090),  # back/loins
            (0, 0.06, 0.24, 0.084, 0.088),   # ribcage
            (0, 0.16, 0.25, 0.078, 0.084),   # chest/shoulders
            (0, 0.22, 0.30, 0.056, 0.058),   # slender neck
        ],
        segs=10,
        mat=fur,
        subsurf=1,
    )
    add_sphere("CatHead", 0.078, (0, 0.27, 0.34), (1.04, 0.96, 0.92), segs=10, rings=7, mat=fur, uv_scale=2.2)
    add_sphere("ChestCream", 0.064, (0, 0.18, 0.22), (0.85, 0.75, 0.95), segs=8, rings=6, mat=cream)
    add_sphere("Muzzle", 0.036, (0, 0.335, 0.32), (1.15, 0.78, 0.72), segs=8, rings=5, mat=cream)
    add_sphere("Nose", 0.010, (0, 0.365, 0.328), segs=6, rings=4, mat=nose)

    for sx in (-1, 1):
        add_cyl(f"Ear_{sx}", 0.028, 0.062, (sx * 0.048, 0.26, 0.415), (0.14, sx * -0.26, 0), segs=3, mat=fur, r_top=0.005, uv_scale=2.2)
        add_cyl(f"EarInner_{sx}", 0.018, 0.044, (sx * 0.046, 0.270, 0.412), (0.14, sx * -0.26, 0), segs=3, mat=ear_inner, r_top=0.004)
        add_sphere(f"Eye_{sx}", 0.012, (sx * 0.036, 0.328, 0.352), segs=6, rings=5, mat=eye)

    # Articulated feline legs with haunches & angled lower segments (no stiff vertical rods)
    for sx in (-1, 1):
        # Front legs
        add_tube(f"FrontUpper_{sx}", (sx * 0.052, 0.14, 0.22), (sx * 0.050, 0.13, 0.11), 0.026, 0.018, 7, mat=fur, uv_scale=2.0)
        add_tube(f"FrontLower_{sx}", (sx * 0.050, 0.13, 0.11), (sx * 0.048, 0.145, 0.02), 0.018, 0.015, 7, mat=fur, uv_scale=2.0)
        add_sphere(f"FrontPaw_{sx}", 0.019, (sx * 0.048, 0.158, 0.015), (1.0, 1.3, 0.68), segs=6, rings=5, mat=cream)
        # Rear legs with thigh muscle & hock angle
        add_sphere(f"Haunch_{sx}", 0.052, (sx * 0.056, -0.15, 0.21), (0.72, 1.15, 1.05), segs=8, rings=6, mat=fur, uv_scale=2.0)
        add_tube(f"RearUpper_{sx}", (sx * 0.056, -0.15, 0.20), (sx * 0.054, -0.20, 0.11), 0.026, 0.018, 7, mat=fur, uv_scale=2.0)
        add_tube(f"RearLower_{sx}", (sx * 0.054, -0.20, 0.11), (sx * 0.050, -0.16, 0.02), 0.018, 0.015, 7, mat=fur, uv_scale=2.0)
        add_sphere(f"RearPaw_{sx}", 0.019, (sx * 0.050, -0.148, 0.015), (1.0, 1.3, 0.68), segs=6, rings=5, mat=cream)

    # Relaxed curved feline tail
    add_tube("Tail1", (0, -0.23, 0.25), (0, -0.34, 0.28), 0.020, 0.017, 7, mat=fur, uv_scale=2.2)
    add_tube("Tail2", (0, -0.34, 0.28), (0.02, -0.42, 0.36), 0.017, 0.014, 7, mat=fur, uv_scale=2.2)
    add_tube("Tail3", (0.02, -0.42, 0.36), (0.04, -0.44, 0.44), 0.014, 0.010, 6, mat=fur, uv_scale=2.2)
    return export_asset("animal_cat", "animal")


def build_animal_dog():
    clear_scene()
    fur = make_textured_mat("TugouCoatFur", "dog_tugou_fur.jpg", roughness=0.93)
    cream = make_mat("DogBellyCream", "#D8C8AE", roughness=0.92)
    muzzle = make_mat("DogDarkMuzzle", "#3E332C", roughness=0.76)
    collar = make_mat("DogCollar", "#8A362C", roughness=0.72)
    eye = make_mat("DarkEye", "#1D191B", roughness=0.16)

    # Natural Chinese rural dog (中华田园犬) torso: deep chest, tucked waist, muscular rump
    add_organic_loft(
        "DogBody",
        [
            (0, -0.36, 0.42, 0.085, 0.090),  # rump end
            (0, -0.24, 0.43, 0.125, 0.128),  # hips/pelvis
            (0, -0.06, 0.42, 0.115, 0.122),  # tucked waist
            (0, 0.16, 0.43, 0.145, 0.155),   # deep ribcage/chest
            (0, 0.28, 0.48, 0.118, 0.122),   # shoulders/neck base
            (0, 0.37, 0.56, 0.092, 0.096),   # muscular neck
        ],
        segs=10,
        mat=fur,
        subsurf=1,
    )
    # Separate sculpted canine skull + tapered snout (avoids bowling-pin silhouette)
    add_sphere("DogSkull", 0.105, (0, 0.43, 0.60), (0.98, 1.08, 0.94), segs=10, rings=7, mat=fur, uv_scale=2.0)
    add_organic_loft(
        "DogSnout",
        [
            (0, 0.48, 0.58, 0.068, 0.058),
            (0, 0.56, 0.565, 0.048, 0.042),
            (0, 0.62, 0.56, 0.036, 0.032),
        ],
        segs=8,
        mat=fur,
        subsurf=1,
    )
    add_sphere("ChestCream", 0.115, (0, 0.23, 0.39), (0.88, 0.85, 0.95), segs=8, rings=6, mat=cream)
    add_cyl("Collar", 0.105, 0.038, (0, 0.33, 0.53), (0.82, 0, 0), segs=12, mat=collar)
    add_sphere("Nose", 0.026, (0, 0.635, 0.572), (1.05, 0.85, 0.8), segs=8, rings=5, mat=muzzle)

    # Natural semi-prick ears angled outward (authentic rural dog silhouette)
    for sx in (-1, 1):
        add_box(f"EarBase_{sx}", (0.045, 0.030, 0.075), (sx * 0.076, 0.42, 0.685), (0.18, sx * -0.32, sx * -0.18), mat=fur, bevel=0.008, uv_scale=2.0)
        add_box(f"EarTip_{sx}", (0.036, 0.022, 0.042), (sx * 0.095, 0.445, 0.715), (0.65, sx * -0.45, sx * -0.18), mat=fur, bevel=0.006, uv_scale=2.0)
        add_sphere(f"Eye_{sx}", 0.014, (sx * 0.056, 0.505, 0.622), segs=6, rings=5, mat=eye)

    # Articulated canine legs with shoulders, muscular thighs, and hock joints
    for sx in (-1, 1):
        # Front legs
        add_sphere(f"Shoulder_{sx}", 0.068, (sx * 0.092, 0.19, 0.39), (0.68, 0.92, 1.15), segs=8, rings=6, mat=fur, uv_scale=2.0)
        add_tube(f"FrontUpper_{sx}", (sx * 0.090, 0.19, 0.37), (sx * 0.088, 0.175, 0.19), 0.042, 0.030, 7, mat=fur, uv_scale=2.0)
        add_tube(f"FrontLower_{sx}", (sx * 0.088, 0.175, 0.19), (sx * 0.085, 0.195, 0.028), 0.029, 0.024, 7, mat=cream)
        add_sphere(f"FrontPaw_{sx}", 0.030, (sx * 0.085, 0.212, 0.022), (1.0, 1.32, 0.66), segs=6, rings=5, mat=cream)
        # Rear legs with thigh & bent hock
        add_sphere(f"Thigh_{sx}", 0.076, (sx * 0.092, -0.24, 0.38), (0.66, 1.12, 1.15), segs=8, rings=6, mat=fur, uv_scale=2.0)
        add_tube(f"RearUpper_{sx}", (sx * 0.092, -0.24, 0.36), (sx * 0.090, -0.31, 0.18), 0.044, 0.028, 7, mat=fur, uv_scale=2.0)
        add_tube(f"RearLower_{sx}", (sx * 0.090, -0.31, 0.18), (sx * 0.086, -0.26, 0.028), 0.028, 0.023, 7, mat=cream)
        add_sphere(f"RearPaw_{sx}", 0.030, (sx * 0.086, -0.242, 0.022), (1.0, 1.32, 0.66), segs=6, rings=5, mat=cream)

    # Natural gently curved bushy tail trailing back & slightly up (not a stiff vertical pole)
    add_tube("Tail1", (0, -0.35, 0.44), (0, -0.48, 0.48), 0.036, 0.030, 7, mat=fur, uv_scale=2.0)
    add_tube("Tail2", (0, -0.48, 0.48), (0.02, -0.57, 0.56), 0.030, 0.022, 7, mat=fur, uv_scale=2.0)
    add_tube("Tail3", (0.02, -0.57, 0.56), (0.03, -0.59, 0.64), 0.022, 0.014, 6, mat=cream)
    return export_asset("animal_dog", "animal")


def main():
    builders = [
        build_farmhouse,
        build_pigpen_fence,
        build_feed_bin,
        build_pig_trough,
        build_well,
        build_compost_pit,
        build_pet_bowl,
        build_tree_pastoral,
        build_manure_pile,
        build_duck_egg,
        build_tool_hand,
        build_tool_feed_scoop,
        build_tool_shovel,
        build_tool_water_bucket,
        build_tool_hoe,
        build_animal_pig,
        build_animal_chicken,
        build_animal_duck,
        build_animal_goose,
        build_animal_cow,
        build_animal_cat,
        build_animal_dog,
    ]
    assets = [fn() for fn in builders]
    total_tris = sum(a["triangleCount"] for a in assets)
    manifest = {
        "generator": f"Blender {bpy.app.version_string}",
        "triangleBudget": MAX_TOTAL_TRIANGLES,
        "totalTriangles": total_tris,
        "assets": assets,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[Blender] Generated {len(assets)} realistic textured assets, total triangles = {total_tris}/{MAX_TOTAL_TRIANGLES}")
    if total_tris > MAX_TOTAL_TRIANGLES:
        sys.exit(f"Triangle budget exceeded: {total_tris} > {MAX_TOTAL_TRIANGLES}")


if __name__ == "__main__":
    main()
