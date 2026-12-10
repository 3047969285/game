"""Original floor-pivot props for the Unit 06 housing article."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kit_common import box, cyl, finish, mat, reset, rounded_slab, sphere, torus



def ping_pong_ball():
    shell = mat("seamless_polymer", "#F1EEE4", .44)
    return [sphere("ball", .02, (0, 0, .02), shell)]


def ice_bucket():
    steel = mat("brushed_steel", "#828B90", .32, .85)
    rim = mat("rim", "#B7BEC1", .22, .85)
    ice = mat("frosted_ice", "#BFD5DE", .25)
    return [
        cyl("base", .104, .017, (0, 0, .009), steel),
        *[torus("rolled_shell", .099 + step * .0015, .007, (0, 0, .017 + step * .012), steel)
          for step in range(19)],
        torus("rolled_rim", .128, .009, (0, 0, .242), rim),
        *[box("ice_cube", (.053, .047, .038), (x, y, z), ice, bevel=.009, rot=(12, angle, 10))
          for x, y, z, angle in [(-.06, 0, .22, 3), (.03, .05, .215, 16),
                                (.05, -.046, .232, -10), (-.025, -.05, .227, 23)]],
    ]


def microwave():
    steel = mat("appliance_steel", "#A0A4A5", .34, .64)
    black = mat("polymer", "#1B2124", .44)
    glass = mat("door_glass", "#262C30", .18, .24)
    display = mat("display", "#153331", .29, emission="#70B6A1", emission_strength=.14)
    handle = mat("handle", "#858D90", .26, .78)
    return [
        box("body", (.49, .385, .29), (0, 0, .16), steel, bevel=.012),
        box("door_frame", (.35, .025, .245), (-.059, .201, .161), black),
        box("window", (.314, .004, .188), (-.059, .215, .169), glass),
        box("handle", (.022, .048, .174), (.104, .235, .167), handle),
        box("display", (.073, .004, .03), (.177, .2, .238), display),
        cyl("control_dial", .026, .018, (.176, .211, .143), handle, rot=(90, 0, 0)),
        *[box("vent", (.002, .132, .005), (.247, -.055, .138 + i * .014), black, bevel=0)
          for i in range(7)],
        *[box("rubber_foot", (.052, .039, .025), (x, y, .013), black)
          for x in (-.181, .181) for y in (-.127, .127)],
    ]


def apartment_key():
    brass = mat("cut_brass", "#B09A62", .38, .88)
    head = torus("key_bow", .009, .0031, (-.014, 0, .0032), brass)
    return [head, box("blade", (.029, .008, .004), (.007, 0, .0031), brass, bevel=.0006),
            *[box("cut_notch", (.003, depth, .0038), (x, .004 + depth / 2, .0031), brass, bevel=.0002)
              for x, depth in ((.002, .003), (.008, .0047), (.015, .0025), (.02, .004))]]


def church_donation_box():
    wood = mat("stained_oak", "#70563F", .56)
    edge = mat("edge_oak", "#514030", .54)
    brass = mat("aged_brass", "#897345", .43, .63)
    slot = mat("slot", "#17120D", .85)
    return [
        box("plinth", (.59,.47,.06), (0,0,.03), edge),
        box("cabinet", (.50,.39,.82), (0,0,.44), wood),
        box("lid", (.57,.43,.039), (0,0,.869), wood),
        box("letter_slot", (.191,.023,.003), (0,-.02,.89), slot, bevel=0),
        box("front_inset", (.417,.009,.573), (0,.199,.446), edge),
        box("front_panel", (.38,.011,.534), (0,.205,.446), wood),
        box("lock_plate", (.049,.009,.063), (.122,.214,.625), brass),
        cyl("lock_cylinder", .013,.006, (.122,.22,.627), slot, rot=(90,0,0)),
    ]


def waiting_list_board():
    wood = mat("wood", "#705C47", .55)
    cork = mat("cork", "#A8835C", .91)
    paper = mat("printed_forms", "#D8CFB9", .87)
    ink = mat("rules", "#6E7473", .87)
    pin = mat("push_pin", "#714A34", .56)
    parts = [box("frame", (1.16,.035,.83), (0,0,1.126), wood),
             box("cork_panel", (1.105,.012,.777), (0,.021,1.126), cork)]
    for x in (-.52,.52):
        parts.extend((box("leg", (.049,.049,1.58), (x,-.021,.79), wood),
                      box("foot", (.084,.235,.032), (x,-.015,.016), wood)))
    for x,z in ((-.32,1.195),(0,1.188),(.30,1.145)):
        parts.append(box("form", (.204,.0018,.279), (x,.028,z), paper, bevel=0))
        parts.append(sphere("pin", .005, (x,.032,z+.125), pin, segments=12))
        parts.extend(box("form_rule", (.154,.001,.0016), (x,.0295,z+.078-row*.021), ink, bevel=0)
                     for row in range(8))
    return parts


def food_pack():
    kraft = mat("uncoated_paper", "#B49A6E", .79)
    label = mat("label_paper", "#D3C7A8", .81)
    print_green = mat("print", "#546B54", .75)
    return [rounded_slab("wrapped_food", (.187,.112,.211), (0,0,.108), kraft, radius=.016),
            box("folded_top", (.18,.101,.024), (0,0,.222), kraft),
            box("label", (.127,.001,.093), (-.01,.057,.133), label, bevel=.0005),
            *[box("label_rule", (.091,.001,.003), (-.02,.058,.152-.013*i), print_green, bevel=0)
              for i in range(4)]]


def motel_bed():
    wood = mat("walnut_veneer", "#584034", .49)
    ticking = mat("mattress_ticking", "#D7C7B1", .89)
    cover = mat("sage_quilt", "#677467", .91)
    seam = mat("quilt_binding", "#4C584D", .92)
    cotton = mat("pillow_cotton", "#CAC3AC", .94)
    parts = [box("divan", (1.98,1.39,.28), (0,0,.181), wood, bevel=.022),
             rounded_slab("mattress", (2.0,1.4,.175), (0,0,.398), ticking, radius=.047),
             rounded_slab("quilt", (1.52,1.418,.048), (-.232,0,.491), cover, radius=.02),
             box("quilt_hanging_end", (.048,1.412,.19), (-.979,0,.395), cover),
             box("headboard", (.075,1.4,.59), (.972,0,.295), wood)]
    for y in (-.355,.355):
        parts.append(sphere("pillow", 1, (.698,y,.497), cotton, scale=(.223,.307,.089)))
    for y in (-.48,-.24,0,.24,.48):
        parts.append(box("quilt_channel", (1.471,.0034,.002), (-.2305,y,.515), seam, bevel=.0007))
    return parts


def cash_envelope():
    kraft = mat("envelope", "#C1AA83", .85)
    seam = mat("fold", "#A9926B", .87)
    return [box("folded_envelope", (.16,.083,.004), (0,0,.002), kraft, bevel=.0012),
            box("crease_left", (.084,.0009,.0005), (-.0355,.0095,.004), seam, bevel=0, rot=(0,0,-32)),
            box("crease_right", (.084,.0009,.0005), (.0355,.0095,.004), seam, bevel=0, rot=(0,0,32))]


KITS = (ping_pong_ball, ice_bucket, microwave, apartment_key, church_donation_box,
        waiting_list_board, food_pack, motel_bed, cash_envelope)


if __name__ == "__main__":
    for build in KITS:
        reset()
        finish(build.__name__, build(), preview=False)
