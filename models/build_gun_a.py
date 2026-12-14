"""甲式自製獵槍（Jiru，上下雙管中折式）低多邊形外觀模型。

用法
  Blender 介面：Scripting 分頁開啟本檔 → Run Script（會清空目前場景）。
  命令列：blender -b -P build_gun_a.py -- <輸出資料夾>
  或 Python bpy 模組：python3 build_gun_a.py <輸出資料夾>

範圍界線（見 notes/handoff-3d-gun.md 第五節）
  只做外觀：輪廓、槍托、槍管、護弓、保險鈕位置。不做任何內部機構。
  比例依採訪照片外型＋同類 20 鉛徑上下雙管獵槍常見比例推估，非實測，僅示意。

座標：公尺。+X 朝槍口，+Z 朝上，原點在彈膛後端面（槍管後緣）。
"""
import math
import os
import sys

import bpy  # 必須在 bmesh 之前（bpy 模組版）
import bmesh
from mathutils import Matrix, Vector

# ---------------------------------------------------------------- 尺寸（推估）
BARREL_LEN = 0.71          # 槍管長（含彈膛座），28 吋
BORE_R = 0.0078            # 20 鉛徑內徑半徑（約 15.6 mm）
UPPER_Z, LOWER_Z = 0.034, 0.012   # 上下槍管軸線高度
BARREL_R0, BARREL_R1 = 0.0112, 0.0098  # 槍管外徑半徑：後端、槍口
MONO_LEN = 0.065           # 彈膛座長度
OPEN_DEG = 40              # 中折角度
RECV_REAR = -0.058         # 機匣後緣（立面背後）
RECV_FRONT = 0.040         # 機匣側壁前端
WALL_IN = 0.0158           # 側壁內側半寬（彈膛座夾在中間）
HINGE = (0.034, 0.0, 0.004)  # 中折軸位置
SHELL_TILT = 30            # 斜插角度（度）
SHELL_LEN = 0.0717         # 霰彈裝到底時，彈頭端的位置
SEG = 16                   # 圓周分段（低多邊形）

# ---------------------------------------------------------------- 配色
COLORS = {
    "wood":   (0.36, 0.17, 0.08),
    "steel":  (0.06, 0.07, 0.08),
    "silver": (0.62, 0.62, 0.60),
    "gold":   (0.70, 0.52, 0.20),
    "rubber": (0.03, 0.03, 0.03),
    "shell":  (0.90, 0.72, 0.10),
    "brass":  (0.78, 0.58, 0.25),
    "choke_u": (0.80, 0.42, 0.20),
    "choke_l": (0.20, 0.55, 0.60),
    "bead":   (0.95, 0.93, 0.85),
}


def srgb_to_lin(c):
    return c ** 2.2


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    r, g, b = (srgb_to_lin(v) for v in COLORS[name])
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1)
    metal = name in ("steel", "silver", "gold", "brass")
    bsdf.inputs["Metallic"].default_value = 0.8 if metal else 0.0
    bsdf.inputs["Roughness"].default_value = 0.35 if metal else 0.6
    m.diffuse_color = (r, g, b, 1)
    return m


# ---------------------------------------------------------------- 幾何工具
def new_obj(name, bm, mat, label, clickable=False, parent=None):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False           # 平面著色，低多邊形外觀
    me.materials.append(material(mat))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["label_zh"] = label             # glTF extras → three.js userData
    ob["clickable"] = clickable
    if parent:
        set_parent(ob, parent)
    return ob


def set_parent(ob, parent):
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()


def loft(sections, n=SEG, power=2.0, cap=True):
    """沿 X 軸串接橫斷面。sections: (x, z上, z下, 半寬)。power>2 斷面較方。"""
    bm = bmesh.new()
    rings = []
    for x, zt, zb, hw in sections:
        zc, rz = (zt + zb) / 2, (zt - zb) / 2
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            y = hw * math.copysign(abs(c) ** (2 / power), c)
            z = zc + rz * math.copysign(abs(s) ** (2 / power), s)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if cap:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
    return bm


def sweep(path, hw, ht):
    """在 XZ 平面沿折線掃出扁帶（護弓、扳機）。hw：Y 方向半寬，ht：厚度一半。"""
    bm = bmesh.new()
    pts = [Vector((x, 0, z)) for x, z in path]
    rings = []
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        t = (b - a).normalized()
        nrm = Vector((-t.z, 0, t.x))
        ring = [bm.verts.new(p + nrm * dz + Vector((0, dy, 0)))
                for dy, dz in ((-hw, -ht), (hw, -ht), (hw, ht), (-hw, ht))]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(4):
            j = (k + 1) % 4
            bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    return bm


def tube(x0, x1, r_out0, r_out1, r_in, z, n=SEG):
    """沿 X 軸的空心管（槍管）。"""
    bm = bmesh.new()

    def ring(x, r):
        return [bm.verts.new((x, r * math.cos(2 * math.pi * i / n),
                              z + r * math.sin(2 * math.pi * i / n)))
                for i in range(n)]
    o0, o1 = ring(x0, r_out0), ring(x1, r_out1)
    i0, i1 = ring(x0, r_in), ring(x1, r_in)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((o0[i], o0[j], o1[j], o1[i]))
        bm.faces.new((i0[j], i0[i], i1[i], i1[j]))
        bm.faces.new((o0[j], o0[i], i0[i], i0[j]))
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))
    return bm


def cyl(x0, x1, r, y=0.0, z=0.0, n=SEG):
    return loft([(x0, z + r, z - r, r), (x1, z + r, z - r, r)], n=n)


def box(x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Diagonal(
        (x1 - x0, y1 - y0, z1 - z0, 1)))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(
        (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return bm


def plate(outline, y, thick):
    """XZ 平面輪廓擠出成薄板（側板）。"""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y - thick / 2, z)) for x, z in outline]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    moved = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=(0, thick, 0))
    return bm


def boolean_diff(target, cutters):
    for c in cutters:
        mod = target.modifiers.new("cut", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = c
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(c)


# ---------------------------------------------------------------- 建模
def shift(bm, dx=0.0, dz=0.0):
    bmesh.ops.translate(bm, verts=bm.verts, vec=(dx, 0, dz))
    return bm


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    root = bpy.data.objects.new("Gun_A", None)
    scene.collection.objects.link(root)
    root["label_zh"] = "甲式自製獵槍（上下雙管中折式）"

    # 中折軸在機匣側壁前下方（照片中放射紋圓盤的位置），槍管組繞此轉動
    hinge = bpy.data.objects.new("Hinge", None)
    hinge.location = HINGE
    scene.collection.objects.link(hinge)
    set_parent(hinge, root)
    hinge["label_zh"] = "中折軸"

    R = RECV_REAR  # 機匣後緣；後方零件都以此為基準

    # 機匣：後段是擋住彈膛的立面，前段兩片側壁夾住彈膛座
    receiver = new_obj("receiver", loft([
        (RECV_FRONT, 0.040, -0.004, 0.0200),
        (RECV_FRONT - 0.012, 0.044, -0.014, 0.0200),
        (0.000, 0.048, -0.014, 0.0200),
        (R + 0.008, 0.048, -0.014, 0.0200),
        (R, 0.046, -0.014, 0.0200),
    ], power=5.0), "silver", "機匣", True, root)
    cavity = new_obj("cut", box(0.0, RECV_FRONT + 0.01, -WALL_IN, WALL_IN,
                                -0.006, 0.06), "silver", "")
    boolean_diff(receiver, [cavity])

    # 中折軸兩側的圓盤
    for side, y in (("L", 0.0203), ("R", -0.0203)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, segments=12, radius1=0.0075, radius2=0.0075,
                              depth=0.002, cap_ends=True)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                         matrix=Matrix.Rotation(math.radians(90), 3, "X"))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(HINGE[0], y, HINGE[2]))
        new_obj(f"hinge_pin_{side}", bm, "silver", "中折軸", True, receiver)

    # 機匣立面上緣兩側的圓弧護肩
    for side, y in (("L", 0.0165), ("R", -0.0165)):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=0.011)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(0.7, 0.45, 1.0))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(-0.007, y, 0.034))
        new_obj(f"fence_{side}", bm, "silver", "機匣護肩", False, receiver)

    # 上尾板：機匣上緣沿槍頸往後
    new_obj("top_tang", loft([
        (R + 0.002, 0.0475, 0.040, 0.0090),
        (R - 0.040, 0.0400, 0.033, 0.0085),
        (R - 0.078, 0.0320, 0.027, 0.0060),
    ], n=8, power=4.0), "silver", "上尾板", False, root)

    # 槍托：槍頸細、手把向下彎、手把後方內凹，再到槍托底
    new_obj("stock", loft([
        (R,         0.045, -0.014, 0.0195),
        (R - 0.030, 0.039, -0.016, 0.0190),
        (R - 0.070, 0.030, -0.014, 0.0185),
        (R - 0.110, 0.025, -0.036, 0.0185),
        (R - 0.140, 0.022, -0.058, 0.0190),
        (R - 0.160, 0.020, -0.064, 0.0190),
        (R - 0.180, 0.019, -0.059, 0.0195),
        (R - 0.230, 0.015, -0.079, 0.0205),
        (R - 0.300, 0.010, -0.104, 0.0215),
        (R - 0.375, 0.004, -0.134, 0.0220),
    ], power=2.6), "wood", "槍托", True, root)
    new_obj("butt_pad", loft([
        (R - 0.375, 0.005, -0.135, 0.0222),
        (R - 0.395, 0.006, -0.137, 0.0225),
    ], power=2.6), "rubber", "槍托底墊", False, root)

    # 側板：銀色雕花區沿槍托兩側延伸
    outline = [(R + 0.005, -0.012), (R + 0.005, 0.036), (R - 0.050, 0.030),
               (R - 0.095, 0.018), (R - 0.112, 0.008), (R - 0.108, -0.002),
               (R - 0.090, -0.008), (R - 0.050, -0.013)]
    for side, sgn in (("L", 1), ("R", -1)):
        new_obj(f"sideplate_{side}", plate(outline, sgn * 0.0201, 0.0012),
                "silver", "側板", False, receiver)

    # 開槍扳把：機匣後上方，向右後方斜出
    bm = loft([(R + 0.006, 0.052, 0.047, 0.006),
               (R - 0.018, 0.049, 0.044, 0.007),
               (R - 0.036, 0.045, 0.040, 0.0085)], n=8, power=3.0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(R + 0.006, 0, 0.05),
                     matrix=Matrix.Rotation(math.radians(-18), 3, "Z"))
    new_obj("top_lever", bm, "silver", "開槍扳把", True, root)

    # 保險鈕：上尾板上的滑動鈕（照片標 S）
    new_obj("safety", box(R - 0.062, R - 0.046, -0.0045, 0.0045, 0.0335, 0.0395),
            "silver", "保險", True, root)

    # 扳機與護弓
    new_obj("trigger", shift(sweep(
        [(-0.016, -0.012), (-0.015, -0.028), (-0.019, -0.042),
         (-0.028, -0.052)], 0.0030, 0.0022), R), "gold", "扳機", True, root)
    new_obj("trigger_guard", shift(sweep(
        [(0.006, -0.013), (0.004, -0.037), (-0.004, -0.057),
         (-0.020, -0.068), (-0.040, -0.069), (-0.058, -0.060),
         (-0.066, -0.040), (-0.068, -0.018), (-0.090, -0.027),
         (-0.112, -0.040), (-0.134, -0.057)], 0.0055, 0.0016), R), "silver", "護弓", True, root)

    # ---- 槍管組（全部掛在 Hinge 下，中折時一起轉）
    mono = new_obj("monoblock", box(0.0008, MONO_LEN, -0.0145, 0.0145,
                                    0.0005, 0.0475), "steel", "彈膛", True)
    cutters = [new_obj("cut", cyl(-0.01, MONO_LEN + 0.01, BORE_R, z=z), "steel", "")
               for z in (UPPER_Z, LOWER_Z)]
    boolean_diff(mono, cutters)
    set_parent(mono, hinge)

    for name, z, lab in (("barrel_upper", UPPER_Z, "上槍管"),
                         ("barrel_lower", LOWER_Z, "下槍管")):
        new_obj(name, tube(MONO_LEN, BARREL_LEN, BARREL_R0, BARREL_R1, BORE_R, z),
                "steel", lab, True, hinge)

    new_obj("top_rib", box(MONO_LEN - 0.005, BARREL_LEN - 0.004, -0.0035, 0.0035,
                           UPPER_Z + BARREL_R1, UPPER_Z + BARREL_R0 + 0.0035),
            "steel", "瞄準肋", False, hinge)
    new_obj("side_rib", box(MONO_LEN, BARREL_LEN - 0.01, -0.0075, 0.0075,
                            LOWER_Z, UPPER_Z), "steel", "側肋", False, hinge)
    for name, z, mat in (("choke_upper", UPPER_Z, "choke_u"),
                         ("choke_lower", LOWER_Z, "choke_l")):
        new_obj(name, tube(BARREL_LEN, BARREL_LEN + 0.010, BARREL_R1 + 0.0006,
                           BARREL_R1 + 0.0006, BORE_R, z), mat, "槍口",
                False, hinge)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=4, radius=0.0022)
    bmesh.ops.translate(bm, verts=bm.verts,
                        vec=(BARREL_LEN - 0.008, 0, UPPER_Z + BARREL_R0 + 0.0045))
    new_obj("bead", bm, "bead", "準星", False, hinge)

    new_obj("forend", loft([
        (RECV_FRONT + 0.008, 0.018, -0.006, 0.0200),
        (RECV_FRONT + 0.034, 0.020, -0.026, 0.0240),
        (RECV_FRONT + 0.250, 0.020, -0.024, 0.0230),
        (RECV_FRONT + 0.290, 0.018, -0.012, 0.0190),
    ], power=2.4), "wood", "前托", True, hinge)

    # ---- 兩顆 20 鉛徑霰彈（裝填動畫用，平時縮到 0 隱藏）
    # 每顆霰彈掛在一個支點空物件下，支點在彈頭端，方便做「斜插再放平」的動作
    shells = []
    for name, z in (("shell_upper", UPPER_Z), ("shell_lower", LOWER_Z)):
        pivot = bpy.data.objects.new(name, None)
        pivot.location = (SHELL_LEN, 0, z)
        scene.collection.objects.link(pivot)
        set_parent(pivot, hinge)
        pivot["label_zh"] = "霰彈"
        parts = (("_hull", 0.0192, SHELL_LEN, BORE_R - 0.0004, "shell"),
                 ("_head", 0.0017, 0.0192, BORE_R - 0.0002, "brass"),
                 ("_rim", 0.0002, 0.0017, BORE_R + 0.0012, "brass"))
        for suf, x0, x1, r, mat in parts:
            ob = new_obj(name + suf, cyl(x0 - SHELL_LEN, x1 - SHELL_LEN, r),
                         mat, "霰彈", False)
            ob.parent = pivot           # 幾何已是相對支點座標
        shells.append(pivot)
    return root, hinge, shells


# ---------------------------------------------------------------- 動畫
def animate(hinge, shells):
    """1–20 中折打開；24–58 兩顆霰彈依序裝入；62–82 闔上。"""
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, 88
    open_rad = math.radians(OPEN_DEG)

    for f, a in ((1, 0.0), (20, open_rad), (62, open_rad), (82, 0.0)):
        hinge.rotation_euler = (0, a, 0)
        hinge.keyframe_insert("rotation_euler", frame=f)

    # 霰彈：彈頭端先斜插進彈膛口，再一邊推入一邊放平
    tilt = math.radians(SHELL_TILT)
    for k, (pv, z) in enumerate(zip(shells, (UPPER_Z, LOWER_Z))):
        t0 = 24 + 14 * k
        keys = ((1, (-0.010, z + 0.030), tilt, 0.0),
                (t0 - 1, (-0.010, z + 0.030), tilt, 0.0),
                (t0, (-0.010, z + 0.030), tilt, 1.0),
                (t0 + 8, (0.008, z), tilt, 1.0),
                (t0 + 20, (SHELL_LEN, z), 0.0, 1.0))
        for f, (x, zz), rot, s in keys:
            pv.location = (x, 0, zz)
            pv.rotation_euler = (0, rot, 0)
            pv.scale = (s, s, s)
            for p in ("location", "rotation_euler", "scale"):
                pv.keyframe_insert(p, frame=f)
    sc.frame_set(1)


def set_constant_scale_keys():
    """Blender 4.4+ 的分層動作沒有 action.fcurves，改走 channelbag。"""
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if not ad or not ad.action:
            continue
        act = ad.action
        curves = []
        if hasattr(act, "layers") and act.layers:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        curves += list(bag.fcurves)
        elif hasattr(act, "fcurves"):
            curves = list(act.fcurves)
        for fc in curves:
            if fc.data_path == "scale":
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


def to_nla(name="OpenLoadClose"):
    """把各物件的動作推到同名 NLA 軌，glTF 會合併成一段動畫。"""
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if not ad or not ad.action:
            continue
        act = ad.action
        act.name = f"{name}_{ob.name}"
        tr = ad.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, 1, act)
        ad.action = None


def tri_count():
    n = 0
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            n += sum(len(p.vertices) - 2 for p in ob.data.polygons)
    return n


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    root, hinge, shells = build()
    animate(hinge, shells)
    set_constant_scale_keys()
    to_nla()
    print("triangles:", tri_count())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "gun_a.blend"))
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(out_dir, "gun_a.glb"),
        export_format="GLB", export_extras=True, export_animations=True,
        export_animation_mode="NLA_TRACKS", export_apply=True)


if __name__ == "__main__":
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    out = args[0] if args else os.path.join(
        os.path.dirname(bpy.data.filepath) or os.getcwd(), "gun_a_out")
    main(out)
