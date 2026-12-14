"""預覽渲染：python3 render_preview.py out/gun_a.blend out/"""
import math
import sys

import bpy
from mathutils import Vector

blend, out = sys.argv[1], sys.argv[2]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 24
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1400, 700
sc.view_settings.view_transform = "Standard"

world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.84, 0.80, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
sc.world = world

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(40), math.radians(10), math.radians(30))
sc.collection.objects.link(sun)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 50
sc.collection.objects.link(cam)
sc.camera = cam


def look(pos, target):
    cam.location = pos
    d = Vector(target) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def shot(name, frame, pos, target, lens=50):
    sc.frame_set(frame)
    cam.data.lens = lens
    look(pos, target)
    sc.render.filepath = f"{out}/{name}.png"
    bpy.ops.render.render(write_still=True)


# 1 組合狀態，3/4 側面
shot("preview_assembled", 1, (0.25, -1.55, 0.45), (0.11, 0, -0.03))
# 2 中折＋霰彈裝填中
shot("preview_open_loading", 50, (-0.45, -0.50, 0.26), (0.0, 0, 0.0), lens=55)
for f in (30, 40, 48, 56):
    shot(f"seq_{f:02d}", f, (0.10, -0.62, 0.06), (0.01, 0, 0.01), lens=60)
# 3 正側面（對照比例）
shot("preview_side", 1, (0.11, -1.9, 0.0), (0.11, 0, -0.03))

# 4 分解圖：各零件依類別往外推（只影響這張圖，不存檔）
sc.frame_set(1)
offsets = {
    "stock": (-0.10, 0, -0.06), "butt_pad": (-0.17, 0, -0.06),
    "trigger_guard": (0, 0, -0.10), "trigger": (0, 0, -0.06),
    "safety": (0, 0, 0.10), "top_lever": (0, 0, 0.07), "top_tang": (0, 0, 0.04),
    "sideplate_L": (0, 0.08, 0), "sideplate_R": (0, -0.08, 0),
    "forend": (0, 0, -0.10), "Hinge": (0.14, 0, 0),
    "top_rib": (0, 0, 0.05), "monoblock": (-0.03, 0, 0),
}
for name, off in offsets.items():
    ob = bpy.data.objects[name]
    ob.location = ob.location + Vector(off)
shot("preview_exploded", 1, (0.30, -1.75, 0.55), (0.12, 0, -0.03))
