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
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1400, 700
sc.view_settings.view_transform = "AgX"

world = bpy.data.worlds.new("w")
world.use_nodes = True
nt = world.node_tree
bg = nt.nodes["Background"]
grad = nt.nodes.new("ShaderNodeTexGradient")
coord = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
ramp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(coord.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs["Z"], ramp.inputs[0])
ramp.color_ramp.elements[0].color = (0.18, 0.17, 0.16, 1)
ramp.color_ramp.elements[1].color = (0.80, 0.80, 0.78, 1)
ramp.color_ramp.elements[0].position = 0.45
ramp.color_ramp.elements[1].position = 0.62
nt.links.new(ramp.outputs["Color"], bg.inputs[0])
bg.inputs[1].default_value = 0.7
sc.world = world

def area(name, loc, rot, size, energy):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = energy
    o = bpy.data.objects.new(name, l); o.location = loc
    o.rotation_euler = [math.radians(v) for v in rot]
    sc.collection.objects.link(o)

area("key", (0.1, -0.8, 0.9), (40, 0, 0), 0.8, 22)
area("fill", (-0.6, -0.6, 0.2), (75, 0, -45), 0.6, 6)
area("rim", (0.2, 0.8, 0.6), (-50, 0, 0), 0.8, 12)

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
shot("preview_assembled", 1, (0.30, -1.45, 0.40), (0.14, 0, -0.03))
shot("preview_receiver", 1, (0.0, -0.42, 0.02), (0.0, 0, 0.005), lens=60)
# 2 中折＋霰彈裝填中
shot("preview_open_loading", 50, (-0.40, -0.45, 0.24), (0.02, 0, 0.0), lens=55)
for f in (30, 40, 48, 56):
    shot(f"seq_{f:02d}", f, (0.05, -0.55, 0.08), (0.02, 0, 0.02), lens=60)
# 3 正側面（對照比例）
shot("preview_side", 1, (0.14, -1.9, 0.0), (0.14, 0, -0.03))

# 4 分解圖：各零件依類別往外推（只影響這張圖，不存檔）
sc.frame_set(1)
offsets = {
    "stock": (-0.10, 0, -0.06), "butt_pad": (-0.17, 0, -0.06),
    "trigger_guard": (0, 0, -0.10), "trigger": (0, 0, -0.06),
    "safety": (0, 0, 0.10), "top_lever": (0, 0, 0.07), "top_tang": (0, 0, 0.04),
    "sideplate_L": (0, 0.08, 0), "sideplate_R": (0, -0.08, 0),
    "forend": (0, 0, -0.10), "Hinge": (0.16, 0, 0),
    "top_rib": (0, 0, 0.05), "monoblock": (-0.05, 0, 0),
}
for name, off in offsets.items():
    ob = bpy.data.objects[name]
    ob.location = ob.location + Vector(off)
shot("preview_exploded", 1, (0.30, -1.75, 0.55), (0.12, 0, -0.03))
