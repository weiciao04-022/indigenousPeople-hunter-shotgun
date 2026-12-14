"""逐格檢查：會動的零件是否穿進固定零件。python3 check_collision.py out/gun_a.blend"""
import sys

import bpy
from mathutils.bvhtree import BVHTree

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
sc = bpy.context.scene
MOVING = ["shell_upper_hull", "shell_upper_head", "shell_upper_rim",
          "shell_lower_hull", "shell_lower_head", "shell_lower_rim",
          "monoblock", "forend", "forend_iron", "barrel_upper", "barrel_lower", "top_rib"]
FIXED = [n for n in ["receiver", "stock", "top_tang", "top_lever", "safety",
                     "sideplate_L", "sideplate_R", "trigger_guard"]
         if n in bpy.data.objects]


def tree(name):
    ob = bpy.data.objects[name]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys), ob


hits = {}
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f)
    fixed = {n: tree(n)[0] for n in FIXED}
    for m in MOVING:
        t, ob = tree(m)
        top = ob
        while top.parent and top.parent.name.startswith("shell"):
            top = top.parent
        if top.name.startswith("shell") and top.matrix_world.to_scale().x < 0.5:
            continue
        for n, ft in fixed.items():
            if t.overlap(ft):
                hits.setdefault((m, n), []).append(f)
for (m, n), fr in sorted(hits.items()):
    print(f"{m} × {n}: frames {fr[0]}–{fr[-1]} ({len(fr)})")
print("done, pairs:", len(hits))
