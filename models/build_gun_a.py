"""甲式自製獵槍（Jiru，上下雙管中折式）外觀模型，寫實版。

用法
  1. 先產生貼圖：python3 make_textures.py <照片資料夾> tex
  2. Blender 介面：Scripting 分頁開啟本檔 → Run Script（會清空目前場景）。
     命令列：blender -b -P build_gun_a.py -- <輸出資料夾>
     或 Python bpy 模組：python3 build_gun_a.py <輸出資料夾>

範圍界線（見 notes/handoff-3d-gun.md 第五節）
  只做外觀：輪廓、槍托、槍管、護弓、保險鈕位置。不做任何內部機構；彈膛只是兩個孔。

尺寸來源
  機匣、側板、護弓、扳機、中折軸圓盤：依 DSC03972（開槍側面，接近正側面）描輪廓，
    以機匣高 6.2 cm 換算（S_PH 公尺／照片像素）。
  槍管長、扳機到槍托底、槍托落差、前托長：同類 20 鉛徑上下雙管常見值。
  皆為推估，非實測，僅示意。

座標：公尺。+X 朝槍口，+Z 朝上，原點在彈膛後端面（槍管後緣）上。
"""
import math
import os
import sys

import bpy  # 必須在 bmesh 之前（bpy 模組版）
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else os.getcwd()
TEX = os.path.join(HERE, "tex")

# ---------------------------------------------------------------- 尺寸（推估）
S_PH = 0.000141            # DSC03972 縮圖（2212 寬）每像素 = 公尺
PH_X0, PH_Z0 = 1390, 1215  # 照片中彈膛後端面 x、機匣底緣 y
BARREL_LEN = 0.71          # 槍管長（自彈膛後端面），28 吋
BORE_R = 0.0078            # 20 鉛徑內徑半徑
UPPER_Z, LOWER_Z = 0.034, 0.012
BARREL_R0, BARREL_R1 = 0.0112, 0.0098
RECV_FRONT = 0.0849        # 機匣前緣
MONO_LEN = RECV_FRONT      # 彈膛座長度（到機匣前緣）
WALL_TOP = 0.030           # 機匣側壁上緣
WALL_IN = 0.0158           # 側壁內側半寬
HINGE = (0.0618, 0.0, 0.0086)  # 中折軸（照片中放射紋圓盤）
OPEN_DEG = 40
SHELL_TILT = 30
SHELL_LEN = 0.0723         # 霰彈裝到底時彈頭端位置（底緣離彈膛口 0.6 mm）
KNUCKLE_R = 0.0250         # 機匣前下緣轉軸頭半徑
SEG = 32

# 照片雕花貼圖範圍（縮圖座標），須與 make_textures.py 一致
ENG_U0, ENG_U1, ENG_V0, ENG_V1 = 860, 2000, 760, 1230


def knuckle(r, a0, a1, n=8):
    """以中折軸為圓心的圓弧點（度數 a0→a1）。"""
    return [(HINGE[0] + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             HINGE[2] + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def ph(u, v):
    """DSC03972 縮圖座標 → 模型 (x, z)。"""
    return ((u - PH_X0) * S_PH, (PH_Z0 - v) * S_PH - 0.014)


# ---------------------------------------------------------------- 材質
def lin(c):
    return tuple(v ** 2.2 for v in c)


def material(name, color=None, metal=0.0, rough=0.5, image=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEX, image))
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*lin(color), 1)
    return m


def mats():
    return {
        "engrave": material("engrave", metal=0.75, rough=0.38, image="engrave.jpg"),
        "silver": material("silver", (0.66, 0.66, 0.64), 0.85, 0.32),
        "blued": material("blued", (0.10, 0.11, 0.13), 0.8, 0.28),
        "wood": material("wood", rough=0.42, image="wood.jpg"),
        "checker": material("checker", rough=0.75, image="checker.jpg"),
        "gold": material("gold", (0.80, 0.62, 0.30), 0.9, 0.3),
        "rubber": material("rubber", (0.04, 0.04, 0.045), 0.0, 0.8),
        "shell": material("shell", (0.93, 0.76, 0.12), 0.0, 0.45),
        "brass": material("brass", (0.82, 0.62, 0.30), 0.9, 0.3),
        "choke_u": material("choke_u", (0.80, 0.42, 0.20), 0.8, 0.35),
        "choke_l": material("choke_l", (0.20, 0.55, 0.62), 0.8, 0.35),
        "bead": material("bead", (0.95, 0.93, 0.85), 0.2, 0.3),
    }


# ---------------------------------------------------------------- UV 投影
def uv_engrave(co, n):
    u = PH_X0 + co.x / S_PH
    v = PH_Z0 - (co.z + 0.014) / S_PH
    return ((u - ENG_U0) / (ENG_U1 - ENG_U0), 1 - (v - ENG_V0) / (ENG_V1 - ENG_V0))


def uv_box(sx, sz, x0=0.0, z0=0.0):
    """依面法線選投影平面（側面 XZ、上下 XY、前後 YZ）。"""
    def f(co, n):
        ax = max(range(3), key=lambda i: abs(n[i]))
        if ax == 1:
            return ((co.x - x0) / sx, (co.z - z0) / sz)
        if ax == 2:
            return ((co.x - x0) / sx, (co.y + 0.5 * sz) / sz)
        return ((co.y + 0.5 * sz) / sx, (co.z - z0) / sz)
    return f


def finalize(ob, slots, rule, smooth_deg=None):
    """rule(face_center, normal) → (材質名, uv 函式或 None)。"""
    me = ob.data
    me.materials.clear()
    for s in slots:
        me.materials.append(bpy.data.materials[s])
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        name, fn = rule(f.calc_center_median(), f.normal)
        f.material_index = slots.index(name)
        if fn:
            for lp in f.loops:
                lp[uvl].uv = fn(lp.vert.co, f.normal)
    bm.to_mesh(me)
    bm.free()
    if smooth_deg is not None:
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(smooth_deg))


# ---------------------------------------------------------------- 幾何工具
def new_obj(name, bm, label="", clickable=False, parent=None):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["label_zh"] = label
    ob["clickable"] = clickable
    if parent:
        set_parent(ob, parent)
    return ob


def simple(name, bm, mat, label="", clickable=False, parent=None, smooth=35,
           uv=None):
    ob = new_obj(name, bm, label, clickable, parent)
    finalize(ob, [mat], lambda c, n: (mat, uv), smooth)
    return ob


def set_parent(ob, parent):
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()


def loft(sections, n=SEG, power=2.0, cap=True):
    """沿 X 軸串接橫斷面 (x, z上, z下, 半寬)。power>2 斷面較方。"""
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


def densify(sections, step):
    """在相鄰斷面之間線性插值，讓網紋邊界切得細。"""
    out = [sections[0]]
    for a, b in zip(sections, sections[1:]):
        n = max(1, int(abs(b[0] - a[0]) / step))
        for k in range(1, n + 1):
            t = k / n
            out.append(tuple(a[i] + (b[i] - a[i]) * t for i in range(4)))
    return out


def section_at(sections, x):
    s = sorted(sections)
    for a, b in zip(s, s[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(4))
    return s[0] if x < s[0][0] else s[-1]


def surface_decal(sections, power, sgn, x_back, front_fn, t0, t1,
                  rows=24, cols=28, lift=0.00035):
    """貼在 loft 曲面側面的薄片（網紋）。t 為斷面高度參數（-1 底、+1 頂），
    每一列從 x_back 延伸到 front_fn(t)，邊緣因此平滑。"""
    bm = bmesh.new()
    grid = []
    for i in range(rows + 1):
        t = t0 + (t1 - t0) * i / rows
        xf = front_fn(t)
        row = []
        for j in range(cols + 1):
            x = x_back + (xf - x_back) * j / cols
            _, zt, zb, hw = section_at(sections, x)
            zc, h = (zt + zb) / 2, (zt - zb) / 2
            y = (hw + lift) * (1 - abs(t) ** power) ** (1 / power)
            row.append(bm.verts.new((x, sgn * y, zc + t * h)))
        grid.append(row)
    for i in range(rows):
        for j in range(cols):
            q = (grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j])
            bm.faces.new(q if sgn < 0 else tuple(reversed(q)))
    return bm


def sweep(path, hw, ht, bm=None):
    """在 XZ 平面沿折線掃出扁帶（護弓、扳機），斷面為導角矩形。"""
    bm = bm or bmesh.new()
    pts = [Vector((x, 0, z)) for x, z in path]
    prof = []
    for dy, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        prof += [(dy * hw * 0.75, dz * ht), (dy * hw, dz * ht * 0.4)] if dy * dz > 0 \
            else [(dy * hw, dz * ht * 0.4), (dy * hw * 0.75, dz * ht)]
    rings = []
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        t = (b - a).normalized()
        nrm = Vector((-t.z, 0, t.x))
        rings.append([bm.verts.new(p + nrm * dz + Vector((0, dy, 0)))
                      for dy, dz in prof])
    k = len(prof)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(k):
            j = (i + 1) % k
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    return bm


def smooth_path(pts, sub=4):
    """Catmull-Rom 細分折線，讓護弓、扳機成為平滑曲線。"""
    P = [Vector((x, z)) for x, z in pts]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2 = P[max(i - 1, 0)], P[i], P[i + 1]
        p3 = P[min(i + 2, len(P) - 1)]
        for k in range(sub):
            t = k / sub
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                       + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
            out.append((q.x, q.y))
    out.append(tuple(P[-1]))
    return out


def tube(x0, x1, r_out0, r_out1, r_in, z, n=SEG, bm=None):
    bm = bm or bmesh.new()

    def ring(x, r):
        return [bm.verts.new((x, r * math.cos(2 * math.pi * i / n),
                              z + r * math.sin(2 * math.pi * i / n)))
                for i in range(n)]
    o0, o1, i0, i1 = ring(x0, r_out0), ring(x1, r_out1), ring(x0, r_in), ring(x1, r_in)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((o0[i], o0[j], o1[j], o1[i]))
        bm.faces.new((i0[j], i0[i], i1[i], i1[j]))
        bm.faces.new((o0[j], o0[i], i0[i], i0[j]))
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))
    return bm


def cyl(x0, x1, r, z=0.0, n=SEG):
    return loft([(x0, z + r, z - r, r), (x1, z + r, z - r, r)], n=n)


def box(x0, x1, y0, y1, z0, z1, bm=None):
    bm = bm or bmesh.new()
    g = bmesh.ops.create_cube(bm, size=1.0)
    vs = g["verts"]
    bmesh.ops.transform(bm, verts=vs, matrix=Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))
    bmesh.ops.translate(bm, verts=vs, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return bm


def plate(outline, y0, y1):
    """XZ 平面輪廓沿 Y 擠出（y0→y1）。"""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y0, z)) for x, z in outline]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    moved = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=(0, y1 - y0, 0))
    return bm


def apply_mod(ob, kind, **kw):
    mod = ob.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(mod, k, v)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)


def boolean_diff(target, cutters):
    for c in cutters:
        apply_mod(target, "BOOLEAN", operation="DIFFERENCE", object=c, solver="EXACT")
        bpy.data.objects.remove(c)


# ---------------------------------------------------------------- 建模
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mats()

    root = bpy.data.objects.new("Gun_A", None)
    scene.collection.objects.link(root)
    root["label_zh"] = "甲式自製獵槍（上下雙管中折式）"

    hinge = bpy.data.objects.new("Hinge", None)
    hinge.location = HINGE
    scene.collection.objects.link(hinge)
    set_parent(hinge, root)
    hinge["label_zh"] = "中折軸"

    side_eng = lambda c, n: ("engrave", uv_engrave) if abs(n.y) > 0.6 \
        else ("silver", None)

    # ---- 機匣：依照片描輪廓，擠出後導角，再挖出夾住彈膛座的槽
    outline = [ph(1257, 892), ph(1290, 800), ph(1303, 775), ph(1373, 775),
               ph(1390, 790), (0.0, WALL_TOP), ph(1793, 903),
               ph(1957, 956), ph(1985, 1000), ph(1992, 1043)] + knuckle(KNUCKLE_R, -25, -64.7) + [
               ph(1216, 1215), ph(1216, 1154), ph(1230, 1000)]
    receiver = new_obj("receiver", plate(outline, -0.020, 0.020), "機匣", True, root)
    apply_mod(receiver, "BEVEL", width=0.0016, segments=3, limit_method="ANGLE",
              angle_limit=math.radians(40))
    cavity = new_obj("cut", box(0.0, RECV_FRONT + 0.02, -WALL_IN, WALL_IN, -0.006, 0.08))
    # 兩側壁之間前下方開口：槍管與前托鐵打開時從這裡轉下去
    front_gap = new_obj("cut", box(0.040, RECV_FRONT + 0.02, -WALL_IN, WALL_IN, -0.03, 0.0))
    boolean_diff(receiver, [cavity, front_gap])
    finalize(receiver, ["engrave", "silver"], side_eng, 30)

    # 中折軸兩側圓盤（照片中的放射紋）
    for side, y0, y1 in (("L", 0.0198, 0.0212), ("R", -0.0212, -0.0198)):
        bm = bmesh.new()
        g = bmesh.ops.create_cone(bm, segments=24, radius1=0.0049, radius2=0.0044,
                                  depth=abs(y1 - y0), cap_ends=True)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                         matrix=Matrix.Rotation(math.radians(90 if y0 > 0 else -90), 3, "X"))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(HINGE[0], (y0 + y1) / 2, HINGE[2]))
        ob = new_obj(f"hinge_pin_{side}", bm, "中折軸", True, receiver)
        finalize(ob, ["engrave", "silver"], side_eng, 40)

    # ---- 側板：雕花區沿槍托兩側往後延伸
    sp = [ph(1240, 1150), ph(1216, 1154), ph(1035, 1143), ph(953, 1113),
          ph(905, 1075), ph(889, 1049), ph(895, 1022), ph(918, 1003),
          ph(1000, 950), ph(1117, 927), ph(1240, 905)]
    for side, y0, y1 in (("L", 0.0186, 0.0201), ("R", -0.0201, -0.0186)):
        ob = new_obj(f"sideplate_{side}", plate(sp, y0, y1), "側板", False, receiver)
        apply_mod(ob, "BEVEL", width=0.0005, segments=2, limit_method="ANGLE",
                  angle_limit=math.radians(40))
        finalize(ob, ["engrave", "silver"], side_eng, 30)

    # ---- 上尾板：機匣後上方沿槍頸往後
    simple("top_tang", loft([
        (-0.016, 0.0335, 0.026, 0.0090),
        (-0.060, 0.0322, 0.026, 0.0085),
        (-0.115, 0.0240, 0.019, 0.0060),
    ], n=16, power=4.0), "silver", "上尾板", False, root)

    # ---- 槍托：槍頸 → 手把（向下彎）→ 手把後內凹 → 槍托底
    stock_sections = [
        (-0.0200, 0.031, -0.0165, 0.0186),
        (-0.0500, 0.0305, -0.0185, 0.0186),
        (-0.0800, 0.0285, -0.0200, 0.0186),
        (-0.1000, 0.0255, -0.0270, 0.0188),
        (-0.1250, 0.0215, -0.0460, 0.0192),
        (-0.1500, 0.0175, -0.0600, 0.0196),
        (-0.1680, 0.0155, -0.0640, 0.0198),
        (-0.1850, 0.0140, -0.0590, 0.0198),
        (-0.2300, 0.0110, -0.0760, 0.0206),
        (-0.3000, 0.0060, -0.1000, 0.0215),
        (-0.3700, 0.0005, -0.1220, 0.0220),
        (-0.4260, -0.0045, -0.1400, 0.0222),
    ]
    stock = new_obj("stock", loft(densify(stock_sections, 0.005), power=2.4),
                    "槍托", True, root)
    wood_uv = uv_box(0.45, 0.16, -0.446, -0.145)
    finalize(stock, ["wood"], lambda c, n: ("wood", wood_uv), 50)

    # 手把兩側網紋（DSC03900）：前緣兩個尖角、中間 V 形缺口
    def grip_front(t):
        return -0.088 - 0.030 * max(0.0, 1 - abs(t - 0.05) / 0.35)
    for side, sgn in (("L", 1), ("R", -1)):
        bm = surface_decal(stock_sections, 2.4, sgn, -0.178, grip_front,
                           -0.70, 0.72)
        simple(f"checkering_{side}", bm, "checker", "網紋", False, stock,
               smooth=60, uv=uv_box(0.035, 0.046))
    simple("butt_pad", loft([
        (-0.4260, -0.0040, -0.1405, 0.0224),
        (-0.4400, -0.0035, -0.1415, 0.0226),
        (-0.4460, -0.0050, -0.1395, 0.0220),
    ], power=2.6), "rubber", "槍托底墊", False, root, smooth=50)

    # ---- 開槍扳把（閉鎖時斜向右後方）與保險鈕
    bm = loft([(-0.008, 0.0500, 0.0455, 0.0045),
               (-0.028, 0.0425, 0.0380, 0.0060),
               (-0.050, 0.0370, 0.0320, 0.0090),
               (-0.058, 0.0360, 0.0315, 0.0075)], n=12, power=3.0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(-0.008, 0, 0.048),
                     matrix=Matrix.Rotation(math.radians(-14), 3, "Z"))
    simple("top_lever", bm, "silver", "開槍扳把", True, root)

    bm = loft([(-0.104, 0.0300, 0.0225, 0.0045), (-0.098, 0.0310, 0.0230, 0.0050),
               (-0.090, 0.0300, 0.0235, 0.0045)], n=12, power=4.0)
    simple("safety", bm, "silver", "保險", True, root)

    # ---- 扳機與護弓（依照片描）
    simple("trigger", sweep(smooth_path(
        [(-0.0772, -0.0170), (-0.0762, -0.0300), (-0.0748, -0.0405),
         (-0.0768, -0.0478)]), 0.0028, 0.0018), "gold", "扳機", True, root)
    guard = [(-0.0450, -0.0170), (-0.0360, -0.0240), (-0.0303, -0.0326),
             (-0.0320, -0.0430), (-0.0400, -0.0505), (-0.0550, -0.0528),
             (-0.0700, -0.0505), (-0.0829, -0.0457), (-0.0930, -0.0350),
             (-0.0980, -0.0265), (-0.1150, -0.0360), (-0.1350, -0.0510),
             (-0.1500, -0.0595)]
    simple("trigger_guard", sweep(smooth_path(guard), 0.0050, 0.0015),
           "silver", "護弓", True, root)

    # ---- 槍管組（全部掛在 Hinge 下）
    # 彈膛座：後下角依中折軸畫圓弧，打開時才不會卡到機匣
    r = HINGE[0] - 0.0005
    arc = []
    for k in range(7):
        phi = math.radians(12) * k / 6
        arc.append((HINGE[0] - r * math.cos(phi), HINGE[2] - r * math.sin(phi)))
    mono_out = [(0.0005, 0.0475), (MONO_LEN, 0.0475), (MONO_LEN, -0.0045)] + \
        [p for p in reversed(arc) if p[1] >= -0.0045] + [(0.0005, HINGE[2])]
    mono = new_obj("monoblock", plate(mono_out, -0.0145, 0.0145), "彈膛", True)
    # 和圓角斷面取交集：上緣順著槍管呈圓弧，後下緣保留繞中折軸的圓弧
    env = new_obj("env", loft([(-0.01, 0.0475, -0.0045, 0.0145),
                               (MONO_LEN + 0.01, 0.0475, -0.0045, 0.0145)], power=3.2))
    apply_mod(mono, "BOOLEAN", operation="INTERSECT", object=env, solver="EXACT")
    bpy.data.objects.remove(env)
    cutters = [new_obj("cut", cyl(-0.01, MONO_LEN + 0.01, BORE_R, z=z))
               for z in (UPPER_Z, LOWER_Z)]
    boolean_diff(mono, cutters)
    finalize(mono, ["blued"], lambda c, n: ("blued", None), 30)
    set_parent(mono, hinge)

    for name, z, lab in (("barrel_upper", UPPER_Z, "上槍管"),
                         ("barrel_lower", LOWER_Z, "下槍管")):
        simple(name, tube(MONO_LEN, BARREL_LEN, BARREL_R0, BARREL_R1, BORE_R, z),
               "blued", lab, True, hinge)

    # 通風瞄準肋：肋條＋支柱
    rib_top = UPPER_Z + BARREL_R0 + 0.0035
    bm = box(0.0, BARREL_LEN - 0.004, -0.0037, 0.0037, rib_top - 0.0014, rib_top)
    x = MONO_LEN + 0.03
    while x < BARREL_LEN - 0.02:
        rz = UPPER_Z + BARREL_R0 - (BARREL_R0 - BARREL_R1) * (x / BARREL_LEN) - 0.001
        box(x, x + 0.010, -0.0022, 0.0022, rz, rib_top - 0.0012, bm)
        x += 0.055
    simple("top_rib", bm, "blued", "瞄準肋", False, hinge, smooth=None)

    # 側肋：上下管之間，留通風孔
    bm = bmesh.new()
    x = MONO_LEN + 0.005
    while x < BARREL_LEN - 0.02:
        for sgn in (1, -1):
            box(x, x + 0.030, sgn * 0.0040, sgn * 0.0068, LOWER_Z + 0.004,
                UPPER_Z - 0.004, bm)
        x += 0.045
    simple("side_rib", bm, "blued", "側肋", False, hinge, smooth=None)

    for name, z, mat in (("choke_upper", UPPER_Z, "choke_u"),
                         ("choke_lower", LOWER_Z, "choke_l")):
        simple(name, tube(BARREL_LEN, BARREL_LEN + 0.010, BARREL_R1 + 0.0006,
                          BARREL_R1 + 0.0006, BORE_R, z), mat, "槍口", False, hinge)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=0.0020)
    bmesh.ops.translate(bm, verts=bm.verts,
                        vec=(BARREL_LEN - 0.008, 0, rib_top + 0.0015))
    simple("bead", bm, "bead", "準星", False, hinge)

    # 前托：從機匣前緣起，包住下槍管，前端收圓
    # 前托鐵：後緣是以中折軸為圓心的圓弧，貼著機匣轉軸頭轉動
    iron_out = knuckle(KNUCKLE_R + 0.0012, -64, -22) + [
        (RECV_FRONT + 0.016, -0.0010), (RECV_FRONT + 0.016, -0.0175),
        (HINGE[0] + (KNUCKLE_R + 0.0012) * math.cos(math.radians(-64)), -0.0175)]
    iron = new_obj("forend_iron", plate(iron_out, -0.0150, 0.0150), "前托鐵", False, hinge)
    apply_mod(iron, "BEVEL", width=0.0010, segments=2, limit_method="ANGLE",
              angle_limit=math.radians(40))
    finalize(iron, ["silver"], lambda c, n: ("silver", None), 35)

    forend_sections = [
        (RECV_FRONT + 0.013, 0.016, -0.012, 0.0195),
        (RECV_FRONT + 0.022, 0.019, -0.021, 0.0232),
        (RECV_FRONT + 0.120, 0.019, -0.024, 0.0240),
        (RECV_FRONT + 0.230, 0.019, -0.022, 0.0230),
        (RECV_FRONT + 0.262, 0.018, -0.016, 0.0210),
        (RECV_FRONT + 0.272, 0.016, -0.008, 0.0175),
    ]
    forend = new_obj("forend", loft(densify(forend_sections, 0.006), power=2.4),
                     "前托", True, hinge)
    f_uv = uv_box(0.30, 0.10, RECV_FRONT, -0.04)
    finalize(forend, ["wood"], lambda c, n: ("wood", f_uv), 50)
    for side, sgn in (("L", 1), ("R", -1)):
        bm = surface_decal(forend_sections, 2.4, sgn, RECV_FRONT + 0.050,
                           lambda t: RECV_FRONT + 0.215 - 0.012 * abs(t) ** 3,
                           -0.55, 0.45)
        simple(f"forend_checkering_{side}", bm, "checker", "網紋", False, forend,
               smooth=60, uv=uv_box(0.035, 0.046))

    # ---- 兩顆 20 鉛徑霰彈（裝填動畫用，平時縮到 0 隱藏）
    shells = []
    for name, z in (("shell_upper", UPPER_Z), ("shell_lower", LOWER_Z)):
        pivot = bpy.data.objects.new(name, None)
        pivot.location = (SHELL_LEN, 0, z)
        scene.collection.objects.link(pivot)
        set_parent(pivot, hinge)
        pivot["label_zh"] = "霰彈"
        parts = (("_hull", 0.0198, SHELL_LEN, BORE_R - 0.0004, "shell"),
                 ("_head", 0.0023, 0.0198, BORE_R - 0.0002, "brass"),
                 ("_rim", 0.0008, 0.0023, BORE_R + 0.0012, "brass"))
        for suf, x0, x1, rr, mat in parts:
            ob = simple(name + suf, cyl(x0 - SHELL_LEN, x1 - SHELL_LEN, rr),
                        mat, "霰彈")
            ob.parent = pivot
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
    return sum(len(p.vertices) - 2 for ob in bpy.data.objects if ob.type == "MESH"
               for p in ob.data.polygons)


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    root, hinge, shells = build()
    animate(hinge, shells)
    set_constant_scale_keys()
    to_nla()
    print("triangles:", tri_count())
    for img in bpy.data.images:
        img.pack()  # 貼圖打包進 .blend，單獨開檔也看得到
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "gun_a.blend"))
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(out_dir, "gun_a.glb"),
        export_format="GLB", export_extras=True, export_animations=True,
        export_animation_mode="NLA_TRACKS", export_apply=True,
        export_image_format="JPEG", export_jpeg_quality=85)


if __name__ == "__main__":
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    out = args[0] if args else os.path.join(HERE, "out")
    main(out)
