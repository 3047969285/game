"""Workshop furniture and hand tools for Unit 04 Text B."""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_common import box, cyl, finish, mat, reset, rounded_slab, sphere, torus


def shoes(origin, color):
    x, y, z = origin
    leather = mat(f"leather_{color[1:]}", color, .48)
    sole = mat("rubber_sole", "#34302B", .83)
    lining = mat("opening", "#261D17", .86)
    parts = []
    for offset in (-.042, .042):
        cx = x + offset
        parts.extend([
            rounded_slab("sole", (.073, .25, .019), (cx, y, z+.01), sole, radius=.023),
            sphere("vamp", 1, (cx, y-.045, z+.034), leather, segments=16, scale=(.038,.082,.029)),
            sphere("heel_upper", 1, (cx,y+.066,z+.046), leather, segments=16, scale=(.036,.055,.043)),
            sphere("opening", 1, (cx,y+.061,z+.081), lining, segments=16, scale=(.024,.036,.006)),
        ])
    return parts


def shoe_pair():
    return shoes((0,0,0), "#76503A")


def shoe_rack():
    wood = mat("stained_wood", "#76604A", .68)
    parts = [box("side", (.042,.34,1.19), (x,0,.595), wood) for x in (-.77,.77)]
    for row, z in enumerate((.15,.46,.77,1.16)):
        parts.append(box("shelf", (1.51,.332,.038),(0,0,z),wood))
        if row<3:
            for col,x in enumerate((-.52,-.17,.17,.52)):
                color = ["#72503D","#524B44","#91664E"][(row+col)%3]
                parts.extend(shoes((x,0,z+.019),color))
    return parts


def bench(width, depth, height, panels):
    wood = mat("worktop_oak", "#846448", .65)
    dark = mat("dark_stained_oak", "#594636", .73)
    metal = mat("iron_hardware", "#504A41", .46, .73)
    parts = [rounded_slab("work_top",(width,depth,.06),(0,0,height-.03),wood,radius=.018)]
    for x in (-width*.42,width*.42):
        for y in (-depth*.37,depth*.37):
            parts.append(box("leg",(.09,.09,height-.06),(x,y,(height-.06)/2),dark))
    if panels:
        parts.append(box("front_panel",(width*.86,.032,height*.61),(0,-depth*.40,height*.40),dark))
        for x in (-width*.24,width*.24):
            parts.append(box("inset",(width*.395,.014,height*.53),(x,-depth*.43,height*.4),wood))
    for x in (-width*.22,width*.22):
        parts.extend([box("drawer",(width*.39,.34,.14),(x,-.025,height-.15),wood),
                      box("drawer_pull",(.09,.028,.019),(x,-.205,height-.15),metal)])
    return parts


def repair_bench():
    return bench(1.4,.7,.85,False)


def repair_counter():
    return bench(2.4,.6,1,True)


def cobbler_tools():
    steel = mat("tool_steel", "#737878", .40, .82)
    wood = mat("tool_handles", "#7C5439", .56)
    canvas = mat("cloth_mat", "#6A6151", .94)
    return [box("cloth_mat",(.59,.37,.009),(0,0,.0045),canvas),
            cyl("hammer_handle",.014,.24,(-.12,0,.026),wood,rot=(0,90,0)),
            cyl("hammer_head",.036,.094,(-.219,0,.048),steel,rot=(90,0,0)),
            cyl("awl_handle",.017,.10,(.12,.076,.027),wood,rot=(0,90,0)),
            cyl("awl_shaft",.004,.094,(.216,.076,.026),steel,rot=(0,90,0)),
            cyl("thread_spool",.039,.044,(.175,-.09,.032),wood)]


def paint_can():
    metal = mat("tinplate", "#8E8B83", .51, .72)
    label = mat("paper_label", "#7B8F88", .75)
    return [cyl("paint_can",.132,.267,(0,0,.135),metal),
            cyl("label_wrap",.133,.155,(0,0,.139),label,verts=48),
            cyl("rim",.141,.018,(0,0,.267),metal),
            torus("wire_handle",.137,.005,(0,0,.144),metal)]


def closed_sign():
    oak = mat("sign_stock", "#76543C", .72)
    paint = mat("sign_lettering", "#E1D5B7", .7)
    bpy.ops.object.text_add(location=(-.155,-.018,.102), rotation=(1.5707963268,0,0))
    obj = bpy.context.object
    obj.data.body = "CLOSED"
    obj.data.size = .073
    obj.data.extrude = .001
    obj.data.materials.append(paint)
    bpy.ops.object.convert(target="MESH")
    return [obj, rounded_slab("sign",(.4,.029,.27),(0,0,.135),oak,radius=.011)]


KITS = (shoe_pair, shoe_rack, repair_bench, repair_counter, cobbler_tools, paint_can, closed_sign)
if __name__ == "__main__":
    for build in KITS:
        reset()
        finish(build.__name__, build(), preview=False)
