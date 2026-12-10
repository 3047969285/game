"""Blender meshes for the seven Unit 06 market-cycle settings."""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_common import box, cyl, finish, mat, reset, rounded_slab, sphere


def label(text, x, z, size, material, y=-.046):
    bpy.ops.object.text_add(location=(x, y, z), rotation=(1.5707963268, 0, 0))
    obj = bpy.context.object
    obj.data.body = text
    obj.data.size = size
    obj.data.extrude = .0006
    obj.data.materials.append(material)
    bpy.ops.object.convert(target='MESH')
    return bpy.context.object


def oil_barrel():
    blue = mat("lacquered_steel", "#304852", .52, .58)
    alloy = mat("rolled_steel", "#566170", .43, .72)
    ochre = mat("hazard_ochre", "#BFA05D", .75)
    return [
        cyl("body", .281, .865, (0, 0, .444), blue, verts=48),
        *[cyl("formed_ridge", .294, .033, (0, 0, h), alloy, verts=48) for h in (.018,.295,.601,.879)],
        cyl("bung", .04,.018,(.12,-.076,.903),alloy),
        box("batch_plate",(.22,.005,.117),(0,-.278,.543),ochre),
        label("CRUDE OIL", -.096, .53, .024, blue, y=-.283),
    ]


def graph_board(width, height, title, bands):
    case = mat("powdercoat", "#323B44", .48, .26)
    screen = mat("glass_backing", "#182630", .35)
    green = mat("increase", "#58B698", .55, emission="#6FE1B4", emission_strength=.15)
    red = mat("decrease", "#C76E5E", .54, emission="#E37E69", emission_strength=.1)
    text = mat("annotation", "#CDD8DA", .57)
    parts = [box("cabinet",(width,.075,height),(0,0,height/2),case),
             box("display",(width*.955,.009,height*.91),(0,-.04,height/2),screen),
             label(title,-width*.44,height*.79,height*.10,text)]
    for row in range(4):
        z=height*(.18+row*.14)
        parts.append(box("grid",(width*.86,.0009,height*.003),(0,-.046,z),case,bevel=0))
    for i, (point, col) in enumerate(zip(bands, [green, green, green, green, red, red, red, red])):
        x=width*(-.36+i*.104)
        parts.append(box("series_bar",(width*.05,.004,height*.46*point),(x,-.048,height*(.17+.23*point)),col,bevel=0))
    return parts


def price_board():
    return graph_board(4,2,"MARKET PRICES",(.32,.51,.68,.91,.73,.48,.28,.23))


def stock_index_board():
    return graph_board(3,1.6,"COMPOSITE INDEX",(.22,.36,.53,.71,.85,.92,.54,.29))


def price_thermometer():
    wood = mat("painted_board","#3E4B53",.54)
    text = mat("scale","#E1D7C0",.77)
    red = mat("pressure","#B74C3B",.56)
    return [box("housing",(.57,.054,2.35),(0,0,1.175),wood),
            label("PRICE",-.198,2.12,.106,text),
            box("range",(.079,.008,1.52),(-.066,-.031,1.076),text),
            box("level",(.052,.008,1.18),(-.066,-.036,.906),red),
            *[box("graduation",(.142,.006,.011),(.084,-.03,.4+.14*i),text) for i in range(11)]]


def trading_rail():
    steel = mat("brushed_brass","#8C7B51",.34,.7)
    oak = mat("handrail","#544234",.52)
    return [cyl("top_rail",.044,4,(0,0,.96),oak,rot=(0,90,0)),
            *[cyl("stanchion",.036,.94,(x,0,.47),steel) for x in (-1.86,-.62,.62,1.86)],
            *[cyl("foot",.065,.031,(x,0,.016),steel) for x in (-1.86,-.62,.62,1.86)]]


def eye_model():
    white = mat("enamel_surface","#DADCD2",.28)
    slate = mat("display_stand","#465364",.64,.15)
    iris = mat("iris","#587A7C",.33)
    pupil = mat("pupil","#111B22",.22)
    return [box("plinth",(.87,.405,.13),(0,0,.065),slate),
            cyl("spindle",.073,1.11,(0,0,.66),slate),
            sphere("sclera",.43,(0,0,1.365),white,scale=(1,.78,1)),
            sphere("iris",.188,(0,-.291,1.365),iris,scale=(1,.37,1)),
            sphere("pupil",.088,(0,-.352,1.365),pupil,scale=(1,.13,1))]


def tulips(xs, ys, base, height):
    leaf = mat("leaves","#587544",.77)
    petal = [mat("vermilion","#BA453F",.72),mat("tulip_gold","#D5A442",.76),mat("wine","#7B4056",.76)]
    parts=[]
    for row,y in enumerate(ys):
        for column,x in enumerate(xs):
            h=height*(.87+.07*((column+2*row)%4))
            parts.append(cyl("stem",.005,h,(x,y,base+h/2),leaf,verts=8))
            parts.append(sphere("leaf",.077,(x+.025,y,base+h*.44),leaf,segments=12,scale=(.53,.2,1.2)))
            bloom=petal[(row+column)%3]
            for dx,dy in ((-.019,0),(.019,0),(0,-.019),(0,.019)):
                parts.append(sphere("petal",.043,(x+dx,y+dy,base+h),bloom,segments=12,scale=(.54,.59,.84)))
    return parts


def tulip_bed():
    soil=mat("moist_soil","#4D3C2C",.97)
    return [box("raised_soil",(2.2,.8,.135),(0,0,.068),soil,bevel=.02),
            *tulips([-.9,-.65,-.39,-.13,.13,.39,.65,.9],[-.26,0,.26],.135,.235)]


def tulip_crate():
    pine=mat("unfinished_pine","#A08765",.72)
    earth=mat("packing_compost","#4B3D2F",.92)
    return [box("base",(.61,.41,.037),(0,0,.02),pine),
            *[box("long_slat",(.61,.022,.047),(0,y,h),pine) for y in (-.195,.195) for h in (.055,.121)],
            *[box("end_slat",(.022,.368,.122),(x,0,.095),pine) for x in (-.294,.294)],
            box("bed",(.53,.34,.024),(0,0,.081),earth),
            *tulips([-.20,0,.20],[-.106,.106],.093,.166)]


def auction_table():
    oak=mat("aged_oak","#7E5B42",.63)
    metal=mat("dark_fittings","#453F3D",.44,.55)
    return [rounded_slab("top",(2.60,1.0,.076),(0,0,.86),oak,radius=.03),
            *[box("trestle",(.115,.136,.79),(x,y,.399),oak) for x in (-1.1,1.1) for y in (-.38,.38)],
            *[box("apron",(2.27,.055,.19),(0,y,.74),oak) for y in (-.36,.36)],
            *[cyl("rivet",.011,.008,(x,-.391,.753),metal,rot=(90,0,0)) for x in (-1.0,1.0)]]


def house_facade():
    brick=mat("brick_face","#9C7761",.79)
    stone=mat("casing","#CEC4AC",.72)
    roof=mat("shingles","#473F3C",.84)
    door=mat("painted_door","#586354",.61)
    glass=mat("reflecting_glazing","#56656A",.24,.18)
    parts=[box("house_wall",(6,.34,3.2),(0,.15,1.6),brick),
           box("fascia",(6.19,.67,.18),(0,.02,3.25),stone),
           box("roof_edge",(6.13,.62,.58),(0,.21,3.59),roof),
           box("door",(1.04,.065,2.18),(0,-.035,1.09),door),
           box("lintel",(1.24,.16,.13),(0,-.082,2.24),stone),
           box("step",(1.42,.43,.137),(0,-.214,.069),stone)]
    for x in (-1.88,1.88):
        parts.extend([box("window_frame",(1.42,.07,1.42),(x,-.032,1.74),stone),
                      box("glass",(1.23,.015,1.22),(x,-.075,1.74),glass),
                      box("mullion",(.038,.022,1.22),(x,-.082,1.74),stone),
                      box("sill",(1.49,.19,.085),(x,-.097,1.05),stone)])
    return parts


def for_sale_sign():
    wood=mat("painted_support","#E2DCCB",.68)
    red=mat("sign_print","#A7473B",.65)
    return [box("post",(.071,.071,1.23),(-.37,0,.615),wood),
            box("crossbar",(.88,.061,.052),(-.028,0,1.06),wood),
            box("panel",(.73,.026,.283),(.012,-.011,.865),red),
            label("FOR SALE",-.302,.819,.121,wood,y=-.027)]


def billboard():
    steel=mat("steel_frame","#47545B",.48,.58)
    print_blue=mat("sign_board","#355471",.64)
    text=mat("artwork_print","#DDE3D7",.75)
    return [box("frame",(5,.19,2.60),(0,0,1.3),steel),
            box("panel",(4.87,.027,2.43),(0,-.107,1.3),print_blue),
            label("THE INTERNET AGE",-2.15,1.47,.35,text,y=-.123),
            label("CONNECTED MARKETS",-2.13,.89,.245,text,y=-.123)]


def toy_stall():
    pine=mat("wooden_shelving","#79634C",.63)
    canvas=mat("woven_canopy","#607A78",.88)
    seam=mat("canopy_seam","#D0C2A1",.88)
    wool=[mat("wool_russet","#A77A5E",.91),mat("wool_green","#829183",.91),mat("wool_cream","#C1B398",.92)]
    black=mat("sewn_eyes","#302A26",.9)
    parts=[box("canopy",(2.43,1.2,.10),(0,0,2.16),canvas),
           box("front_trim",(2.43,.025,.15),(0,-.6,2.09),seam),
           *[box("post",(.075,.075,2.13),(x,y,1.065),pine) for x in (-1.15,1.15) for y in (-.52,.52)]]
    for row,z in enumerate((.49,1.01,1.54)):
        parts.append(box("display_shelf",(2.30,.81,.052),(0,.06,z),pine))
        for col,x in enumerate((-.84,-.42,0,.42,.84)):
            cover=wool[(row+col)%3]
            parts.extend([sphere("soft_toy_body",.119,(x,-.12,z+.152),cover,segments=16,scale=(.82,.71,1)),
                          sphere("soft_toy_head",.091,(x,-.142,z+.305),cover,segments=16),
                          *[sphere("ear",.043,(x+dx,-.139,z+.379),cover,segments=12) for dx in (-.061,.061)],
                          *[sphere("eye",.008,(x+dx,-.225,z+.32),black,segments=8) for dx in (-.031,.031)]])
    return parts


KITS=(oil_barrel,price_board,eye_model,tulip_bed,auction_table,tulip_crate,house_facade,
      for_sale_sign,price_thermometer,trading_rail,billboard,stock_index_board,toy_stall)

if __name__=="__main__":
    for build in KITS:
        reset()
        finish(build.__name__,build(),preview=False)
