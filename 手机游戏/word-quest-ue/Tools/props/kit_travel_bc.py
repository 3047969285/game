"""Original meshes for the hostel and mountain travel sets."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_common import box, cyl, finish, mat, reset, rounded_slab, sphere
from kit_travel import ink, metal, paper, polygon, sign, text_label, walnut


def wall_poster():
    return sign(1.4, 1, 'TRAVEL LIGHT', ('Hostel reception', 'Check out before 10:00'))


def statue_figure():
    bronze = mat('aged_bronze', '#6E6753', .61, .62)
    return [cyl('stone_base', .14, .065, (0, 0, .033), walnut()),
            sphere('draped_torso', 1, (0, 0, .228), bronze, scale=(.096, .064, .174)),
            cyl('neck', .027, .064, (0, 0, .373), bronze),
            sphere('head', 1, (0, 0, .422), bronze, scale=(.049, .047, .068))]


def speech_bubble():
    return [rounded_slab('enamel_panel', (.50, .29, .021), (0, 0, 0), paper(), .09, rot=(90, 0, 0)),
            polygon('speech_tail', [(-.14, -.011, -.09), (-.13, -.011, -.218), (-.045, -.011, -.125)], paper()),
            *[sphere('punctuation', .017, (x, -.014, 0), ink(), segments=12) for x in (-.08, 0, .08)]]


def reception_desk():
    wood = walnut()
    return [box('laminate_body', (2.08, .64, .93), (0, 0, .495), wood),
            box('countertop', (2.2, .70, .055), (0, 0, 1.02), metal()),
            box('kick_plate', (2.03, .04, .08), (0, -.33, .046), ink()),
            *[box('front_batten', (.038, .035, .84), (i * .128, -.331, .51), wood)
              for i in range(-7, 8)]]


def futon():
    linen = mat('unbleached_linen', '#B1A58C', .93)
    throw = mat('woven_bedcover', '#64726E', .94)
    return [rounded_slab('rolled_mattress', (1.90, .90, .112), (0, 0, .056), linen, .08),
            rounded_slab('cover', (1.28, .87, .025), (.28, 0, .117), throw, .042),
            rounded_slab('pillow', (.36, .64, .08), (-.70, 0, .13), linen, .11)]


def wall_clock():
    parts = [cyl('bezel', .20, .045, (0, 0, .20), walnut(), rot=(90, 0, 0)),
             cyl('dial', .181, .008, (0, -.024, .20), paper(), rot=(90, 0, 0)),
             box('minute_hand', (.008, .004, .138), (0, -.031, .253), ink(), rot=(0, -10, 0)),
             box('hour_hand', (.095, .004, .013), (.042, -.032, .18), ink(), rot=(0, 28, 0))]
    for z, x, mark in ((.33, -.022, '12'), (.19, .13, '3'), (.05, -.01, '6'), (.19, -.15, '9')):
        parts.append(text_label(mark, x, -.032, z, .035, ink()))
    return parts


def stationery(width, depth, color, sheets=1):
    cover = mat('printed_stock_' + color[1:], color, .88)
    parts = [box('folded_cover', (width, depth, .003), (0, 0, .0015), cover)]
    for index in range(sheets):
        z = .004 + index * .004
        parts.append(box('stacked_leaf', (width * .97, depth * .98, .003), (0, 0, z), paper()))
    for i in range(4):
        parts.append(box('printed_rule', (width * (.75 if i < 3 else .41), .0018, .0005),
                         (-width * .08, depth * (.24 - .12 * i), .003 + sheets * .004), ink(), bevel=0))
    return parts


def bill_slip():
    return stationery(.20, .14, '#ECE1CC')


def passport_stack():
    parts = []
    for i, color in enumerate(('#462E37', '#384756', '#4B3930')):
        leaf = stationery(.12, .09, color, 2)
        for obj in leaf:
            obj.location.x += i * .006
            obj.location.z += i * .014
        parts.extend(leaf)
    return parts


def passbook():
    return stationery(.12, .17, '#928F6D', 4)


def postcard():
    parts = stationery(.15, .10, '#8CA7A8')
    parts.append(box('printed_landscape', (.063, .078, .001), (-.033, 0, .01), walnut(), bevel=0))
    return parts


def hay_bale():
    colors = ('#AB883F', '#C2A057', '#8C723D')
    tones = [mat('straw_' + str(i), color, .96) for i, color in enumerate(colors)]
    parts = [rounded_slab('compressed_hay', (.90, .50, .40), (0, 0, .20), tones[0], .082)]
    for i in range(28):
        parts.append(box('straw_stem', (.68 - .02 * (i % 5), .006, .006),
                         (0, -.22 + i * .016, .40), tones[i % 3], bevel=0, rot=(0, 0, i % 7 - 3)))
    for x in (-.24, .24):
        parts.extend([box('baling_twine', (.008, .50, .008), (x, 0, .406), ink()),
                      box('baling_twine', (.008, .011, .36), (x, -.25, .21), ink())])
    return parts


def vehicle_deck(length, width, height, body):
    parts = [box('chassis', (length * .88, width * .74, .16), (0, 0, height - .17), metal())]
    for i in range(9):
        parts.append(box('deck_plank', (length, width / 9 - .004, .070),
                         (0, (i - 4) * width / 9, height), body))
    for x in (-length * .27, length * .27):
        parts.append(cyl('axle', .041, width, (x, 0, .31), metal(), rot=(90, 0, 0)))
        for y in (-width / 2, width / 2):
            parts.append(cyl('tire', .32, .15, (x, y, .32), ink(), rot=(90, 0, 0)))
    return parts


def hay_wagon():
    return vehicle_deck(3, 1.6, .72, walnut()) + [
        box('tow_bar', (.65, .16, .09), (1.68, 0, .45), metal())]


def truck_bed():
    paint = mat('truck_paint', '#596E75', .53, .22)
    return vehicle_deck(4.5, 2.2, .73, metal()) + [
        box('side_board', (4.5, .075, .26), (0, y, .87), paint) for y in (-1.08, 1.08)]


def road_sign():
    return sign(.60, .60, 'ONWARD', ('Next town', 'Keep left'))


def trail_sign():
    return sign(.60, .50, 'GORGE', ('Upper trail', 'Village path'))


def backpack():
    fabric = mat('ripstop_nylon', '#3D5951', .88)
    return [rounded_slab('padded_shell', (.35, .23, .49), (0, 0, .245), fabric, .069),
            rounded_slab('front_pocket', (.27, .08, .26), (0, -.12, .19), fabric, .045),
            box('zipper_tape', (.25, .008, .01), (0, -.163, .279), ink()),
            *[box('padded_shoulder_strap', (.04, .035, .37), (x, .125, .255), ink())
              for x in (-.10, .10)]]


def ridges(heights, colors):
    parts = []
    for row, peaks in enumerate(heights):
        depth = -1.75 + row * 1.62
        rock = mat('ridge_' + str(row), colors[row], .91)
        light = mat('ridge_face_' + str(row), colors[row + 1], .89)
        for i in range(len(peaks) - 1):
            x = -12 + 24 * i / (len(peaks) - 1)
            next_x = -12 + 24 * (i + 1) / (len(peaks) - 1)
            p = (x, depth, peaks[i])
            q = (next_x, depth + (.56 if i % 2 else 0), peaks[i + 1])
            bottom = ((x + next_x) / 2, depth - .22, 0)
            parts.extend([polygon('weathered_ridge_face', [(x, depth, 0), bottom, p], rock),
                          polygon('weathered_ridge_face', [bottom, (next_x, depth, 0), q, p], light)])
    return parts


def gorge_valley():
    return ridges(((6, 7, 4.4, 1.4, 2.8, 7, 8), (8, 9.2, 6, 3.5, 5, 10, 8)),
                  ('#575B51', '#686A5F', '#81887C'))


def snow_peak():
    return ridges(((1.2, 3, 2.7, 2.4, 3.2, 2, 2), (2.2, 4.9, 8, 5.7, 7.25, 3.7, 2)),
                  ('#7C8D97', '#A3B2B9', '#DDE2DC'))


def trail_path():
    dirt = mat('packed_gravel', '#897762', .96)
    stone = mat('embedded_stone', '#A49984', .94)
    parts = [box('trail_surface', (12, 3, .024), (0, 0, .012), dirt)]
    for i in range(40):
        parts.append(sphere('gravel', .045 + .012 * (i % 3),
                            (-5.7 + .29 * i, ((i * 11) % 21 - 10) * .13, .021),
                            stone, segments=8, scale=(1.2, .72, .28)))
    return parts


def village_house():
    walls = mat('plaster', '#AD9B82', .90)
    roof = mat('clay_tiles', '#725348', .82)
    return [box('house_shell', (3, 2, 1.94), (0, 0, .97), walls),
            box('lintel', (.64, .04, 1.27), (0, -1.023, .64), walnut()),
            *[box('roof_slope', (3.2, 1.26, .08), (0, y, 2.18), roof, rot=(angle, 0, 0))
              for y, angle in ((-.54, 24), (.54, -24))],
            *[box('window_shutter', (.51, .04, .59), (x, -1.023, 1.16), walnut())
              for x in (-1.03, 1.03)]]


def base_camp_tent():
    canvas = mat('double_wall_canvas', '#AC783F', .78)
    liner = mat('door_panel', '#594B3A', .86)
    parts = [box('groundsheet', (2.4, 2, .022), (0, 0, .01), liner)]
    for x in (-1, 1):
        parts.append(polygon('flysheet', [(x * 1.20, -1, .03), (x * 1.20, 1, .03),
                                         (0, 1, 1.4), (0, -1, 1.4)][::x], canvas))
    parts.extend([polygon('tent_front', [(-1.20, -1, 0), (1.20, -1, 0), (0, -1, 1.4)], liner),
                  polygon('tent_back', [(1.20, 1, 0), (-1.20, 1, 0), (0, 1, 1.4)], canvas),
                  box('zipper', (.018, .018, 1.05), (0, -1.01, .55), metal())])
    return parts


def equator_line():
    stripe = mat('trail_marking', '#C17B36', .91)
    return [box('survey_line', (12, .05, .01), (0, 0, .005), stripe, bevel=0)]


def luggage_trolley():
    parts = [box('baggage_platform', (.58, .50, .055), (0, 0, .17), metal()),
             box('handle', (.55, .033, .039), (0, .22, 1), ink())]
    for x in (-.25, .25):
        parts.append(cyl('trolley_upright', .018, .83, (x, .22, .58), metal()))
        for y in (-.19, .19):
            parts.append(cyl('swivel_wheel', .074, .045, (x, y, .074), ink(), rot=(0, 90, 0)))
    return parts


SECTION_B = (statue_figure, wall_poster, speech_bubble, reception_desk, futon,
             bill_slip, wall_clock, hay_bale, hay_wagon, truck_bed, backpack, road_sign)
SECTION_C = (backpack, passport_stack, passbook, gorge_valley, trail_path, trail_sign,
             village_house, luggage_trolley, postcard, base_camp_tent, equator_line, snow_peak)


if __name__ == '__main__':
    for build in dict.fromkeys(SECTION_B + SECTION_C):
        reset()
        finish(build.__name__, build(), preview=False)
