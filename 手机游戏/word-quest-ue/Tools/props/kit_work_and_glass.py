"""Unit 04 props for the work, leisure, and glassblowing chapters."""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_common import box, cyl, finish, mat, reset, sphere, torus


def wood():
    return mat("oiled_oak", "#735541", .61)


def steel():
    return mat("painted_steel", "#48585D", .43, .55)


def paper():
    return mat("paper", "#DED8C5", .86)


def ink():
    return mat("ink", "#364148", .74)


def face(name, size, z, material):
    return box(name, size, (0, 0, z), material)


def text_label(text, x, y, z, size, material):
    bpy.ops.object.text_add(location=(x, y, z), rotation=(math.pi / 2, 0, 0))
    label = bpy.context.object
    label.data.body = text
    label.data.size = size
    label.data.extrude = .0006
    label.data.materials.append(material)
    bpy.ops.object.convert(target="MESH")
    return bpy.context.object


def frame_table(width, depth, height, material):
    return [
        face("work_top", (width, depth, .062), height-.031, material),
        *[box("leg", (.083,.083,height-.062), (x,y,(height-.062)/2), material)
          for x in (-width*.42,width*.42) for y in (-depth*.37,depth*.37)],
        *[box("apron", (width*.85,.058,.14), (0,y,height-.117), material)
          for y in (-depth*.39,depth*.39)],
    ]


def assembly_line():
    frame = steel()
    rubber = mat("belt", "#252A2D", .71)
    alloy = mat("idler", "#89959B", .39, .77)
    parts = frame_table(5,1,.81,frame)
    parts.append(face("belt", (4.86,.73,.071), .85, rubber))
    for y in (-.44,.44):
        parts.append(box("roller_guard", (4.94,.074,.104), (0,y,.838), frame))
    for x in (-2.42,2.42):
        parts.append(cyl("end_roller",.056,.77,(x,0,.815),alloy,rot=(90,0,0)))
    for x in (-1.6,-.45,1.18):
        parts.extend([box("parts_tray",(.39,.32,.031),(x,0,.908),alloy),
                      cyl("machined_part",.085,.047,(x,0,.949),frame)])
    return parts


def notice_board():
    cork = mat("cork", "#A37B52", .94)
    parts = [face("frame",(1.2,.052,.9),.45,wood()),
             box("cork", (1.128,.008,.828),(0,-.029,.45),cork)]
    for x,z in ((-.32,.56),(-.06,.48),(.31,.59),(.21,.25)):
        parts.append(box("post",(.202,.0018,.225),(x,-.034,z),paper(),bevel=0))
        for row in range(5):
            parts.append(box("print",(.151,.001,.004),(x,-.0355,z+.066-row*.027),ink(),bevel=0))
    return parts


def time_clock():
    case = mat("stamped_housing", "#606C66", .49, .26)
    dial = mat("clock_ivory", "#E1D7BB", .63)
    parts = [face("housing",(.25,.11,.35),.175,case),
             cyl("dial",.083,.009,(0,-.061,.236),dial,rot=(90,0,0)),
             box("card_slot",(.128,.008,.018),(0,-.059,.073),ink()),
             box("minute_hand",(.006,.003,.059),(0,-.068,.256),ink(),rot=(0,22,0)),
             box("hour_hand",(.043,.003,.007),(.017,-.068,.237),ink(),rot=(0,29,0))]
    for i in range(12):
        a=i*math.tau/12
        parts.append(box("tick",(.008,.003,.004),(.068*math.cos(a),-.069,.236+.068*math.sin(a)),ink(),bevel=0))
    return parts


def garden_tools():
    handle=wood()
    metal=steel()
    return [box("seed_tray",(.48,.25,.027),(0,0,.014),handle),
            cyl("trowel_handle",.019,.13,(-.15,0,.047),handle,rot=(0,90,0)),
            sphere("trowel_blade",1,(-.015,0,.048),metal,segments=16,scale=(.088,.041,.014)),
            cyl("fork_handle",.017,.13,(.065,.065,.042),handle,rot=(0,90,0)),
            *[box("fork_tine",(.093,.007,.007),(.176,y,.039),metal) for y in (.053,.064,.075)]]


def potted_plant():
    clay=mat("terracotta", "#8B5745", .82)
    earth=mat("soil", "#46362A", .95)
    leaf=mat("leaves", "#4A693F", .72)
    parts=[cyl("terracotta_pot",.196,.28,(0,0,.14),clay),
           torus("rim",.194,.017,(0,0,.273),clay),
           cyl("soil",.185,.02,(0,0,.26),earth)]
    for i in range(11):
        a=i*2.4
        z=.50+.035*(i%6)
        x,y=.14*math.cos(a),.14*math.sin(a)
        parts.append(sphere("leaf",1,(x,y,z),leaf,segments=12,scale=(.115,.071,.034)))
        parts.append(cyl("stem",.005,z-.27,(x*.6,y*.6,(z+.27)*.5),leaf,verts=8))
    return parts


def turnstile():
    frame=steel()
    tube=mat("brushed_stainless", "#879394", .35, .82)
    return [face("pedestal",(.21,.50,.99),.495,frame),
            cyl("hub",.089,.091,(-.145,0,.9),tube,rot=(0,90,0)),
            cyl("cross_arm",.022,.69,(.164,0,.9),tube,rot=(0,90,0)),
            *[cyl("return_arm",.022,.31,(-.12,y,.78),tube,rot=(38 if y>0 else -38,0,0))
              for y in (-.13,.13)]]


def tapestry():
    cloth=mat("woven_indigo", "#465367", .93)
    gold=mat("woven_ochre", "#AB8C60", .91)
    return [face("hanging_cloth",(1.94,.035,2.41),1.23,cloth),
            cyl("hanging_rail",.027,2.08,(0,0,2.46),wood(),rot=(0,90,0)),
            *[box("woven_border",(.073,.008,2.26),(x,-.022,1.23),gold) for x in (-.86,.86)],
            *[box("woven_pattern",(.27,.012,.27),(x,-.023,z),gold,rot=(0,45,0))
              for x in (-.47,0,.47) for z in (.53,1.14,1.75,2.22)]]


def throne():
    timber=wood()
    velvet=mat("oxblood_velvet", "#75403E", .86)
    parts=frame_table(.79,.78,.53,timber)
    parts.extend([box("seat_pad",(.69,.63,.10),(0,-.03,.58),velvet,bevel=.03),
                  box("carved_back",(.81,.13,1.24),(0,.34,1.126),timber),
                  box("back_pad",(.62,.078,1.02),(0,.258,1.132),velvet,bevel=.035)])
    for x in (-.39,.39):
        parts.extend([box("armrest",(.12,.68,.079),(x,-.04,.86),timber),
                      cyl("finial",.055,.145,(x,.34,1.73),timber)])
    return parts


def service_robot():
    shell=mat("robot_enclosure", "#95A19F", .43, .26)
    trim=steel()
    signal=mat("status_light", "#438D89", .3, emission="#71B9B2", emission_strength=.35)
    return [cyl("mobile_base",.23,.16,(0,0,.08),trim),
            face("enclosure",(.39,.34,.63),.50,shell),
            face("head",(.34,.25,.26),1.,shell),
            box("sensor_window",(.24,.01,.086),(0,-.132,1.04),trim),
            box("status_strip",(.14,.004,.012),(0,-.139,1.01),signal),
            *[cyl("wheel",.072,.042,(x,0,.08),trim,rot=(0,90,0)) for x in (-.21,.21)]]


def easel():
    oak=wood()
    return [*[box("easel_leg",(.052,.056,1.45),(x,y,.72),oak,rot=rot)
              for x,y,rot in ((-.25,0,(0,-7,0)),(.25,0,(0,7,0)),(0,.17,(-14,0,0)))],
            box("canvas",(.55,.021,.66),(0,-.04,1.10),paper()),
            box("canvas_rest",(.59,.106,.038),(0,-.04,.75),oak)]


def piano():
    ebony=mat("black_lacquer", "#2F2929", .29)
    ivory=mat("keys_ivory", "#E5DBC4", .42)
    parts=[face("upright_case",(1.49,.44,1.06),.53,ebony),
           box("keybed",(1.43,.23,.082),(0,-.268,.727),ebony),
           box("key_cover",(1.41,.048,.183),(0,-.173,.828),ebony)]
    for i in range(44):
        x=(i-21.5)*.029
        parts.append(box("white_key",(.026,.155,.024),(x,-.285,.782),ivory,bevel=.001))
        if i%7 in (0,1,3,4,5):
            parts.append(box("black_key",(.016,.093,.028),(x+.013,-.252,.807),ebony,bevel=.001))
    return parts


def job_booth():
    frame=steel()
    fabric=mat("matte_sign_field", "#496568", .68)
    return [*frame_table(1.98,.77,.99,wood()),
            *[box("upright",(.062,.066,2.16),(x,.34,1.08),frame) for x in (-.94,.94)],
            box("header",(1.91,.092,.35),(0,.32,2.02),fabric),
            text_label("CAREER FAIR",-.66,.269,1.96,.15,paper())]


def glass_furnace():
    brick=mat("fireclay", "#8A6551", .85)
    iron=steel()
    inner=mat("furnace_glow", "#9C400F", .71, emission="#FF7E34", emission_strength=1.1)
    return [face("refractory_body",(1.59,1.10,1.34),.67,brick),
            face("firebrick_crown",(1.65,1.18,.14),1.415,brick),
            box("firebox_surround",(.78,.067,.62),(0,-.56,.84),iron),
            box("firebox_mouth",(.64,.012,.48),(0,-.602,.84),inner),
            box("door_sill",(.85,.18,.065),(0,-.62,.557),iron)]


def glass_bench():
    frame=steel()
    return [*frame_table(1.4,.8,.9,frame),
            *[box("pipe_rest",(.062,.23,.091),(x,.19,.938),frame) for x in (-.47,.47)],
            cyl("blowpipe",.014,1.18,(0,.195,.998),frame,rot=(0,90,0)),
            box("shaping_pad",(.235,.273,.036),(.36,-.14,.921),wood())]


def glass_vase():
    glass=mat("translucent_aqua", "#61969B", .12, .05, alpha=.46)
    profile=((.056,0),(.067,.027),(.099,.085),(.101,.141),(.088,.211),(.052,.267),
             (.062,.328),(.064,.35),(.057,.35),(.054,.329),(.045,.265),(.078,.209),
             (.091,.142),(.089,.088),(.060,.031),(.048,.014))
    n=40
    points=[(r*math.cos(i*math.tau/n),r*math.sin(i*math.tau/n),z) for r,z in profile for i in range(n)]
    faces=[(row*n+i,row*n+(i+1)%n,(row+1)*n+(i+1)%n,(row+1)*n+i)
           for row in range(len(profile)-1) for i in range(n)]
    faces.extend([tuple(reversed(range(n))),tuple(range(len(points)-n,len(points)))])
    mesh=bpy.data.meshes.new("Spun glass vessel")
    mesh.from_pydata(points,[],faces)
    mesh.update()
    obj=bpy.data.objects.new("Spun glass vessel",mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(glass)
    for face_item in mesh.polygons:
        face_item.use_smooth=len(face_item.vertices)==4
    return [obj]


def display_case():
    timber=wood()
    glass=mat("cabinet_glass", "#B7C9C8", .16, .04, alpha=.18)
    parts=[face("plinth",(2.02,.64,.18),.09,timber),face("cap",(2.02,.64,.065),1.47,timber),
           *[face("shelf",(1.93,.55,.036),z,timber) for z in (.47,.94,1.44)]]
    for x in (-.968,.968):
        for y in (-.286,.286):
            parts.append(box("upright",(.058,.058,1.32),(x,y,.814),timber))
    parts.append(box("front_glass",(1.88,.012,1.24),(0,-.284,.808),glass))
    return parts


def exhibition_table():
    return frame_table(2.4,1,.8,wood()) + [face("display_felt",(2.25,.88,.009),.804,mat("display_felt","#586760",.91))]


def award_plaque():
    brass=mat("brass_plate","#B49965",.39,.68)
    return [face("plaque",(.4,.038,.3),.15,wood()),
            box("plate",(.331,.01,.222),(0,-.024,.147),brass),
            text_label("GLASS ARTS",-.137,-.031,.142,.047,ink())]


KITS=(assembly_line, notice_board, time_clock, garden_tools, potted_plant, turnstile,
      tapestry, throne, service_robot, easel, piano, job_booth, glass_furnace,
      glass_bench, glass_vase, display_case, exhibition_table, award_plaque)

if __name__ == "__main__":
    for build in KITS:
        reset()
        finish(build.__name__, build(), preview=False)
