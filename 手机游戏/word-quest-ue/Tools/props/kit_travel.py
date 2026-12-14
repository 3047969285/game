"""Original Blender meshes for Unit 03 Text A."""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_common import box, cyl, finish, mat, reset, rounded_slab, sphere, torus
from kit_work_and_glass import text_label


def paper():
    return mat("warm_paper", "#ECE3CE", .93)


def ink():
    return mat("midnight_ink", "#233644", .65)


def metal():
    return mat("brushed_aluminum", "#ADB5B4", .36, .58)


def walnut():
    return mat("stained_walnut", "#614333", .57)


def polygon(name, points, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [list(range(len(points)))])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    return obj


def flyer():
    design = mat("blue_print", "#2D6073", .85)
    parts = [box("leaflet_stock", (.21, .30, .002), (0, 0, .001), paper(), bevel=0),
             box("destination_art", (.182, .112, .0006), (0, .064, .0023), design, bevel=0)]
    for row, width in enumerate((.164, .155, .172, .114)):
        parts.append(box("itinerary_rule", (width, .003, .0005),
                         (-.086 + width / 2, -.022 - row * .013, .0023), ink(), bevel=0))
    return parts


def suitcase():
    shell = mat("molded_shell", "#39515C", .53)
    rubber = mat("wheel_and_zipper", "#262C31", .81)
    parts = [
        rounded_slab("shell_lower", (.58, .385, .113), (0, 0, .088), shell, .038),
        rounded_slab("shell_upper", (.58, .385, .103), (0, 0, .205), shell, .038),
        rounded_slab("zipper_gasket", (.569, .374, .026), (0, 0, .142), rubber, .03),
        box("carry_grip", (.144, .023, .025), (0, -.209, .141), rubber),
    ]
    for x in (-.252, .252):
        parts.append(cyl("roller", .037, .028, (x, .172, .037), rubber, rot=(0, 90, 0)))
    for y in (-.115, -.059, 0, .059, .115):
        parts.append(box("shell_rib", (.44, .015, .009), (0, y, .258), shell))
    return parts


def sign(width, height, heading, rows, dark=False):
    face = ink() if dark else paper()
    letters = mat("amber_display", "#FFC671", .48) if dark else ink()
    parts = [box("sign_housing", (width, .054, height), (0, 0, height / 2), metal()),
             box("printed_face", (width * .96, .012, height * .94),
                 (0, -.029, height / 2), face)]
    parts.append(text_label(heading, -.425 * width, -.038, .73 * height, .135 * height, letters))
    for row, line in enumerate(rows):
        z = height * (.54 - .144 * row)
        parts.append(text_label(line, -.425 * width, -.038, z, .099 * height, letters))
    return parts


def departure_board():
    return sign(2, 1, "DEPARTURES", ("08:35   PARIS      A12", "09:10   ROME       B04",
                                     "09:55   MADRID     A08"), dark=True)


def yes_no_chart():
    return sign(1.6, 1, "YES / NO", ("A nod can mean yes.", "Gestures vary by place.",
                                     "Ask if you are unsure."))


def multilingual_sign():
    return sign(2.4, 1.2, "INFORMATION", ("Departures / Departs", "Arrivals / Arrivees",
                                           "Baggage / Bagages"))


def museum_plaque():
    return sign(.5, .8, "THE ALPS", ("Mountain routes", "and valleys"))


# Simplified continent outlines in equirectangular longitude and latitude.
CONTINENTS = (
    ((-168, 66), (-130, 72), (-77, 58), (-52, 49), (-72, 27), (-91, 17), (-118, 29), (-127, 51)),
    ((-81, 9), (-58, 12), (-34, -7), (-48, -29), (-67, -55), (-77, -32)),
    ((-17, 35), (13, 38), (33, 28), (51, 10), (34, -24), (18, -35), (1, -12)),
    ((-10, 42), (14, 65), (57, 71), (99, 76), (153, 63), (174, 53), (135, 30),
     (112, 4), (96, 19), (76, 8), (62, 23), (38, 37), (20, 42)),
    ((112, -23), (128, -14), (151, -18), (154, -34), (136, -43), (115, -34)),
)


def world_map():
    ocean = mat("chart_ocean", "#769EA5", .81)
    land = mat("chart_land", "#C9C09C", .86)
    parts = [box("map_frame", (2, .031, 1.4), (0, 0, .7), walnut()),
             box("map_field", (1.92, .007, 1.23), (0, -.018, .734), ocean)]
    for outline in CONTINENTS:
        points = [(lon * .0051, -.023, .75 + lat * .0075) for lon, lat in outline]
        parts.append(polygon("printed_land", points, land))
    parts.append(text_label("WORLD ROUTES", -.90, -.025, .075, .052, paper()))
    return parts


def globe():
    ocean = mat("globe_ocean", "#39697D", .42)
    land = mat("globe_land", "#ADAB7E", .68)
    parts = [cyl("pedestal", .18, .055, (0, 0, .0275), walnut()),
             cyl("stand", .035, .43, (0, 0, .26), metal()),
             torus("meridian_ring", .221, .009, (0, 0, .67), metal(), rot=(90, 0, -20)),
             sphere("globe", .21, (0, 0, .67), ocean, segments=72)]
    for outline in CONTINENTS:
        for lon, lat in outline:
            phi, theta = math.radians(lat), math.radians(lon)
            position = (.209 * math.cos(phi) * math.cos(theta),
                        .209 * math.cos(phi) * math.sin(theta), .67 + .209 * math.sin(phi))
            # Inset dots mark representative route points on the globe.
            parts.append(sphere("route_point", .009, position, land, segments=12))
    return parts


def terminal_hall():
    wall = mat("terminal_precast", "#879298", .74)
    glass = mat("terminal_glazing", "#627F8B", .29, .25)
    parts = [box("window_span", (13.2, .13, 4.22), (0, 1.6, 2.61), glass),
             box("base_plinth", (14, .65, .54), (0, 1.47, .27), wall),
             box("roof_soffit", (14, 5.6, .26), (0, 0, 4.87), metal())]
    for x in (-6.7, -4.5, -2.25, 0, 2.25, 4.5, 6.7):
        parts.append(box("mullion", (.083, .17, 4.22), (x, 1.50, 2.60), metal()))
    for x in (-6.38, 6.38):
        parts.append(box("structural_column", (.38, .46, 4.8), (x, -2.51, 2.4), wall))
    for z in (1.25, 2.54, 3.86):
        parts.append(box("horizontal_transom", (13.5, .20, .067), (0, 1.48, z), metal()))
    return parts


def bistro_facade():
    plaster = mat("limestone", "#B1A28F", .89)
    paint = mat("green_joinery", "#365854", .65)
    glass = mat("window_reflection", "#445D62", .32, .22)
    parts = [box("facade", (12, .23, 4), (0, .02, 2), plaster),
             box("shop_fascia", (10.9, .14, .50), (0, -.126, 3.22), paint),
             text_label("BISTRO  RIVE  GAUCHE", -2.05, -.207, 3.11, .27, paper())]
    for x in (-4.25, -1.45, 1.45, 4.25):
        parts.extend([box("window_frame", (2.12, .07, 2.10), (x, -.133, 1.61), paint),
                      box("window_panel", (1.94, .026, 1.90), (x, -.178, 1.61), glass),
                      box("window_bar", (.055, .026, 1.90), (x, -.195, 1.61), paint),
                      box("stone_sill", (2.24, .15, .084), (x, -.19, .54), plaster)])
    return parts


def dessert_plate():
    porcelain = mat("glazed_porcelain", "#F3EDE0", .27)
    cake = mat("baked_pastry", "#A26A41", .79)
    berry = mat("berry_glaze", "#9D344D", .38)
    return [cyl("plate_well", .102, .012, (0, 0, .008), porcelain, verts=64),
            torus("rolled_rim", .103, .007, (0, 0, .013), porcelain),
            cyl("shortcrust", .055, .023, (0, 0, .026), cake, verts=48),
            cyl("fruit_filling", .051, .013, (0, 0, .044), berry, verts=48),
            *[sphere("berry", .012, (x, y, .056), berry, segments=16)
              for x, y in ((-.021, .003), (.007, -.017), (.018, .015))]]


def luggage_carousel():
    belt = mat("belt_rubber", "#303737", .73)
    parts = [rounded_slab("carousel_plinth", (3.9, 1.16, .34), (0, 0, .17), metal(), .145),
             rounded_slab("roller_bed", (4, 1.2, .30), (0, 0, .49), metal(), .15),
             rounded_slab("belt", (3.94, 1.14, .12), (0, 0, .70), belt, .15),
             rounded_slab("luggage_stop", (2.94, .50, .14), (0, 0, .817), metal(), .10)]
    for step in range(-14, 15):
        parts.append(box("slat_seam", (.008, .99, .004), (step * .115, 0, .761),
                         ink(), bevel=0))
    return parts


def mountain_mural():
    sky = mat("mural_sky", "#88A5AC", .92)
    parts = [box("mural_panel", (14, .21, 6), (0, 0, 3), sky)]
    for depth, tone, peaks in (
        (-.110, "#6F858F", (2.1, 3.4, 5.5, 3.5, 4.3, 2.2, 4.9, 3.0, 2.2)),
        (-.116, "#4C6067", (1.4, 2.0, 3.2, 2.6, 3.15, 1.86, 3.5, 2.1, 1.3)),
        (-.122, "#34494B", (.8, 1.52, 1.78, 1.4, .67, .86, 2.02, 1.72, 1.1)),
    ):
        points = [(-6.99, depth, 0), (6.99, depth, 0)]
        points.extend((i * 1.7475 - 6.99, depth, peaks[i]) for i in range(8, -1, -1))
        parts.append(polygon("painted_ridge", points, mat("ridge_" + tone[1:], tone, .9)))
    return parts


def keepsake_box():
    brass = mat("antique_brass", "#9A805B", .36, .67)
    return [box("timber_box", (.30, .20, .125), (0, 0, .0625), walnut()),
            box("fitted_lid", (.304, .204, .046), (0, 0, .15), walnut()),
            box("latch_plate", (.039, .010, .047), (0, -.106, .127), brass),
            *[box("lid_inlay", (.245, .004, .002), (0, y, .174), brass)
              for y in (-.074, .074)]]


KITS = (flyer, suitcase, departure_board, globe, terminal_hall, bistro_facade,
        dessert_plate, yes_no_chart, multilingual_sign, world_map, luggage_carousel,
        mountain_mural, museum_plaque, keepsake_box)

if __name__ == "__main__":
    for build in KITS:
        reset()
        finish(build.__name__, build(), preview=False)
