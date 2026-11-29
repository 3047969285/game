"""Authored furniture and lighting pass for the offline-day room."""
import json
import os
from pathlib import Path
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textbook_scene_contract import ROOT, read_unit, world_cm
from first_room_surfaces import apply_room_wear, room_boxwood
from first_room_tea import tea_service
from first_room_architecture import apply_room_architecture
from first_room_look import apply_curtain_linen, apply_family_hair, apply_wicker_geometry
from first_room_furnishings import assemble_sofa, assign_print, cushion_fabric, finish_armchairs
from first_room_reading import pose_book
from first_room_audio import import_room_audio

SCENE = 'u01a_s1'
EXTRA_SHOTS = (
    ('entry', (2.28, 1.46, 1.64), (-1.16, .12, 1.15), 68),
    ('window', (1.18, -.75, 1.64), (-2.98, .48, 1.47), 59),
    ('shelf', (.79, 1.14, 1.57), (2.21, 2.72, 1.18), 45),
    ('tea', (1.38, -.63, 1.14), (2.14, -.75, .61), 38),
    ('sofa', (-2.25, -.85, 1.58), (-.63, 2.5, 1.03), 49),
    ('table_side', (-1.87, .16, 1.35), (.33, .58, .87), 55),
)

PILLOWS = (
    ('pillow01', -1.43, 2.46, .43, 17, -9),
    ('pillow02', -.54, 2.35, .35, -19, 14),
)

SHELF_BOARD_METRES = (.11, .39, .67, .96, 1.28, 1.66)
# Rows are measured on the imported cabinet. Book runs start at the left edge
# of each group, and real mesh widths determine the following book's position.
SHELF_BOOK_RUNS = (
    (0, -.49, (2, 4, 5, 7, 8, 9)),
    (1, .14, (11, 12, 14, 15)),
    (2, -.37, (3, 6, 10)),
    (3, .10, (13, 16, 17, 19, 20)),
    (4, -.48, (1, 2, 6, 11)),
    (5, -.06, (7, 8, 14, 15, 18)),
)
SHELF_STACKS = (
    (1, -.20, (7, 12)),
    (2, .28, (4, 5, 17)),
    (3, -.31, (8, 15)),
    (4, .18, (19, 3)),
)
ENCYCLOPEDIA_MESH = '/Game/PolyHaven/Models/book_encyclopedia_set_01/book_encyclopedia_set_01_2k/StaticMeshes/book_encyclopedia_set_01_book'
COOKBOOK_MESH = '/Game/Memory/Props/Hero/SM_recipe_book'

def review_shots(scene):
    original = [{**shot, 'pos': [0, -.83, 1.41], 'look': [0, .06, .48], 'fov': 47}
                if shot['name'] == 'chess' else shot for shot in scene['shots']]
    return [*original, *({'name': name, 'pos': list(pos), 'look': list(look), 'fov': fov}
                               for name, pos, look, fov in EXTRA_SHOTS)]


def apply_first_room_finish(u, eas, scene):
    if scene['id'] != SCENE:
        return {}
    actors = [a for a in eas.get_all_level_actors() if a.actor_has_tag('set:' + SCENE)]
    retained = []
    for actor in actors:
        if actor.actor_has_tag('first_room_finish') or any(
            str(tag).startswith(('dressing:shelf_inside_', 'dressing:shelf_top_book_'))
            for tag in actor.tags
        ):
            eas.destroy_actor(actor)
        else:
            retained.append(actor)
    actors = retained
    by_label = {a.get_actor_label(): a for a in actors}
    existing = {label: by_label['ROOM_' + SCENE + '_' + label] for label in
                ('side_table_e_0','side_table_w_0','tea_set_0',
                 'seat_jason_0','seat_jack_0','tv_cabinet_0','vase_0')}

    finish_tags = [u.Name(tag) for tag in ('textbook_generated', 'set:' + SCENE, 'layer:always',
                                           'clutter', 'first_room_finish', 'source:polyhaven_cc0')]

    def kit(name, count):
        result = sorted((a for a in actors if a.actor_has_tag('kit:' + name)
                         and any(str(t).startswith('prop:') for t in a.tags)), key=lambda a:a.get_actor_label())
        if len(result) != count:
            raise RuntimeError(f'客厅道具 {name} 预期 {count} 件，实际 {len(result)} 件')
        return result

    def top(actor):
        centre, extent = actor.get_actor_bounds(False)
        return centre.z + extent.z

    def touched_asset(path):
        mesh = u.load_asset(path)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError(f'客厅陈设缺少有效网格：{path}')
        return mesh

    def place(actor, xy, base, rotation):
        # Teleport because all props are already resting on a measured surface.
        actor.set_actor_rotation(rotation, False)
        origin, ext = actor.get_actor_bounds(False)
        old = actor.get_actor_location()
        actor.set_actor_location(u.Vector(old.x + xy[0] - origin.x, old.y + xy[1] - origin.y,
                                         old.z + base - (origin.z - ext.z)), False, True)

    def flat(mesh, yaw):
        extent = mesh.get_bounds().box_extent
        axis = min('xyz', key=lambda axis:getattr(extent, axis))
        return u.Rotator(pitch=90 if axis=='x' else 0, yaw=yaw, roll=90 if axis=='y' else 0)

    def trim_prop(name, mesh, size):
        actor = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector())
        actor.set_actor_label(f'FINISH_{SCENE}_{name}')
        actor.set_editor_property('tags', finish_tags)
        component = actor.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        dimensions = mesh.get_bounds().box_extent
        scale = size / (2 * max(dimensions.x, dimensions.y, dimensions.z))
        actor.set_actor_scale3d(u.Vector(scale, scale, scale))
        return actor

    console_x = -.95
    console = existing['tv_cabinet_0']
    desk = touched_asset('/Game/Memory/Props/Hero/SM_home_desk')
    console.static_mesh_component.set_static_mesh(desk)
    desk_bounds = desk.get_bounds().box_extent
    scale = 130 / (2 * max(desk_bounds.x, desk_bounds.y, desk_bounds.z))
    console.set_actor_scale3d(u.Vector(scale, scale, scale))
    place(console, world_cm(scene, [console_x, -2.38, 0])[:2], world_cm(scene, [0, 0, 0])[2], u.Rotator())
    place(existing['vase_0'], world_cm(scene, [console_x - .36, -2.38, 0])[:2], top(console) + .12, u.Rotator(yaw=15))

    architecture = apply_room_architecture(u, eas, actors, scene)
    hair = apply_family_hair(u, actors)
    linen = apply_curtain_linen(u, by_label['ROOM_' + SCENE + '_curtains_0'])
    for fog_actor in actors:
        if fog_actor.actor_has_tag('environment:fog'):
            fog_actor.get_component_by_class(u.LocalFogVolumeComponent).set_editor_property('radial_fog_extinction', .001)

    # Chess pieces and teapot previously shared the same part of the tiny table.
    table, = kit('coffee_table', 1)
    chess, = kit('chess_set', 1)
    rug, = kit('rug', 1)
    rug.set_editor_property('tags', [t for t in rug.tags if str(t) != 'step_surface:carpet']
                            + [u.Name('step_surface:carpet')])
    floor, = (actor for actor in actors if actor.actor_has_tag('arch:floor'))
    floor.set_editor_property('tags', [t for t in floor.tags if str(t) != 'step_surface:wood']
                              + [u.Name('step_surface:wood')])
    import_room_audio(u)
    for actor, name, slot_labels in (
        (rug, 'rug', ('wool', 'fringe')),
        (chess, 'chess_set', ('boxwood', 'ebony')),
    ):
        component = actor.static_mesh_component
        for slot_label in slot_labels:
            slot = component.get_material_index('M_' + slot_label)
            if name == 'chess_set' and slot_label == 'boxwood':
                material = room_boxwood(u)
            else:
                material = u.load_asset(f'/Game/Memory/Props/Hero/Materials/MI_{name}_{slot_label}')
            if slot < 0 or not isinstance(material, u.MaterialInterface):
                raise RuntimeError(f'客厅道具材质槽无效：{name}/{slot_label}')
            component.set_material(slot, material)
    rug_centre, _ = rug.get_actor_bounds(False)
    place(rug, (rug_centre.x, rug_centre.y), world_cm(scene, [0, 0, 0])[2] + .04,
          rug.get_actor_rotation())
    place(table, world_cm(scene, [0, .04, 0])[:2], top(rug) - .10, u.Rotator(yaw=90))
    place(chess, world_cm(scene, [0, .04, 0])[:2], top(table)+.15, u.Rotator(yaw=-5))
    tea_table = existing['side_table_e_0']
    teapot = existing['tea_set_0']
    place(teapot, world_cm(scene, [2.06,-.69,0])[:2], top(tea_table)+.12, u.Rotator(yaw=-22))
    lid_mesh = touched_asset('/Game/PolyHaven/Models/tea_set_01/tea_set_01_2k/StaticMeshes/tea_set_01_teapot_01_lid')
    lid = eas.spawn_actor_from_class(u.StaticMeshActor, teapot.get_actor_location(), teapot.get_actor_rotation())
    lid.set_actor_label('FINISH_' + SCENE + '_teapot_lid')
    lid.set_editor_property('tags', finish_tags)
    lid.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    lid.static_mesh_component.set_static_mesh(lid_mesh)
    lid.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    lid.set_actor_scale3d(teapot.get_actor_scale3d())
    keep = u.AttachmentRule.KEEP_WORLD
    if not lid.attach_to_actor(teapot, u.Name('None'), keep, keep, keep, False):
        raise RuntimeError('茶壶盖未能随茶壶装配')
    tea_folder = '/Game/PolyHaven/Models/tea_set_01/tea_set_01_2k/StaticMeshes/tea_set_01_'
    saucer = trim_prop('tea_saucer', touched_asset(tea_folder + 'saucer_circular_04'), 14.5)
    cup_mesh, spoon_mesh = tea_service(u)
    cup = trim_prop('tea_cup', cup_mesh, 11.)
    spoon = trim_prop('teaspoon', spoon_mesh, 13.9)
    for item in (cup, spoon):
        item.set_editor_property('tags', [
            tag for tag in finish_tags if str(tag) != 'source:polyhaven_cc0'
        ] + [u.Name('source:authored')])
    tea_xy = world_cm(scene, [2.28, -.84, 0])[:2]
    place(saucer, tea_xy, top(tea_table) + .06, u.Rotator())
    # The cup rests in the saucer's well, just below its raised rim.
    place(cup, tea_xy, top(saucer) - .45, u.Rotator(yaw=32))
    place(spoon, world_cm(scene, [1.98, -.85, 0])[:2], top(tea_table) + .03, u.Rotator(yaw=72))
    desk_center, desk_extent = tea_table.get_actor_bounds(False)
    spoon_center, spoon_extent = spoon.get_actor_bounds(False)
    if (abs(spoon_center.x - desk_center.x) + spoon_extent.x > desk_extent.x - 1.
            or abs(spoon_center.y - desk_center.y) + spoon_extent.y > desk_extent.y - 1.):
        raise RuntimeError('茶匙超出桌沿安全距离')
    book_supports = ((existing['side_table_w_0'], -2.15, -.68), (console, console_x + .45, -2.38))
    for index, (book, (support, x, y)) in enumerate(zip(kit('book', 2), book_supports)):
        mesh = touched_asset(COOKBOOK_MESH if index else f'{ENCYCLOPEDIA_MESH}08')
        book.static_mesh_component.set_static_mesh(mesh)
        dims = mesh.get_bounds().box_extent
        scale = 22. / (2 * max(dims.x,dims.y,dims.z))
        book.set_actor_scale3d(u.Vector(scale,scale,scale))
        place(book, world_cm(scene, [x,y,0])[:2], top(support)+.28, flat(mesh, (24,-18)[index]))
        if support == console:
            console_center, console_extent = console.get_actor_bounds(False)
            book_center, book_extent = book.get_actor_bounds(False)
            if (abs(book_center.x - console_center.x) + book_extent.x > console_extent.x - 1.
                    or abs(book_center.y - console_center.y) + book_extent.y > console_extent.y - 1.):
                raise RuntimeError('客厅食谱超出边柜桌沿安全距离')

    for side, x in (('left', -2.22), ('right', .9)):
        prefix = 'ROOM_' + SCENE + '_' + side
        support = by_label[prefix + '_reading_table_0']
        for index, yaw in enumerate((-6, 8, -2)):
            book = by_label[f'{prefix}_book_{index}_0']
            mesh = book.static_mesh_component.get_editor_property('static_mesh')
            xy = world_cm(scene, [x - .16 + .013 * index, 2.00 + .01 * index, 0])[:2]
            place(book, xy, top(support) + .05, flat(mesh, yaw))
            support = book

    basket, = kit('phone_basket', 1)
    wicker = apply_wicker_geometry(u, basket)
    low = basket.get_actor_bounds(False)
    base = low[0].z - low[1].z + 3.4
    for phone, x, y, yaw, rise in zip(kit('phone',2), (2.55,2.65), (-1.62,-1.57), (-17,22), (0,1.3)):
        mesh = phone.static_mesh_component.get_editor_property('static_mesh')
        place(phone, world_cm(scene,[x,y,0])[:2], base+rise, flat(mesh,yaw))

    # Give the two chess players different turns toward the board and each other.
    for role, x, yaw in (('jason', -.67, -144), ('jack', .67, 144)):
        person = next(a for a in actors if a.actor_has_tag('actor:'+role))
        rotation = u.Rotator(yaw=yaw)
        seat = existing[f'seat_{role}_0']
        centre, extent = seat.get_actor_bounds(False)
        xy = world_cm(scene, [x, .98, 0])[:2]
        old = person.get_actor_location()
        person.set_actor_location(u.Vector(*xy, old.z), False, True)
        person.set_actor_rotation(rotation, False)
        place(seat, xy, centre.z - extent.z, rotation)

    # Imported glass occludes the scanned artwork on Metal. Use the room's
    # proven clear material for the glass slot, preserving the frame and print.
    clear_glass = u.load_asset('/Game/Memory/Materials/M_TextbookWindowGlass_ClearV2')
    if not isinstance(clear_glass, u.MaterialInterface):
        raise RuntimeError('客厅挂画缺少透明玻璃材质')
    frames = (('picture_sofa_0', 180, -1.00), ('family_frame_0', 0, console_x + .16),
              ('family_frame_small_0', 180, -.27), ('picture_east_0', 90, None))
    for index, (name, yaw, x) in enumerate(frames):
        frame = by_label['ROOM_' + SCENE + '_' + name]
        frame.set_actor_rotation(u.Rotator(yaw=yaw), False)
        if x is not None:
            current = frame.get_actor_location()
            world_x = world_cm(scene, [x, 0, 0])[0]
            frame.set_actor_location(u.Vector(world_x, current.y, current.z), False, True)
        if name == 'family_frame_0':
            face_y = world_cm(scene, [0, scene['room']['y'][0], 0])[1]
            _, extent = frame.get_actor_bounds(False)
            place(frame, (world_x, face_y + extent.y + .35),
                  world_cm(scene, [0, 0, 1.28])[2], u.Rotator(yaw=yaw))
        component=frame.static_mesh_component
        slots=component.get_material_slot_names()
        glass=[index for index, slot in enumerate(slots) if str(slot).endswith('_glass')]
        if len(glass) != 1:
            raise RuntimeError(f'挂画玻璃槽不唯一：{name} {list(slots)}')
        component.set_material(glass[0], clear_glass)
        if index < 2:
            assign_print(u, component, index)

    calendar, = kit('calendar', 1)
    calendar_y = scene['room']['y'][1] - .055
    place(calendar, world_cm(scene, [-1.96, calendar_y, 0])[:2],
          world_cm(scene, [0, 0, 1.53])[2], calendar.get_actor_rotation())

    shelf, = kit('bookshelf', 1)
    shelf_transform = shelf.get_actor_transform()

    def shelf_point(x, y, row):
        return u.MathLibrary.transform_location(
            shelf_transform, u.Vector(100*x, 100*y, 100*SHELF_BOARD_METRES[row]))

    for row, x, volumes in SHELF_BOOK_RUNS:
        for index, volume in enumerate(volumes):
            mesh = touched_asset(f'{ENCYCLOPEDIA_MESH}{volume:02d}')
            book = trim_prop(f'shelf_{row}_upright_{index}', mesh, 18. + (volume % 6) * 1.1)
            rotation = u.Rotator(yaw=180. + (volume % 5 - 2) * 1.6)
            book.set_actor_rotation(rotation, False)
            _, ext = book.get_actor_bounds(False)
            local_width = 2 * ext.x / (100 * abs(shelf.get_actor_scale3d().x))
            point = shelf_point(x + local_width / 2, -.11 + (volume % 4) * .013, row)
            place(book, (point.x, point.y), point.z + .1, rotation)
            x += local_width + .004

    for row, x, volumes in SHELF_STACKS:
        point = shelf_point(x, -.125, row)
        support = point.z
        for index, volume in enumerate(volumes):
            mesh = touched_asset(f'{ENCYCLOPEDIA_MESH}{volume:02d}')
            book = trim_prop(f'shelf_{row}_stack_{index}', mesh, 24. - 1.6 * index)
            place(book, (point.x + index * .8, point.y + index * .8), support + .05,
                  flat(mesh, (9, -6, 4)[index]))
            support = top(book)
        if row == 3:
            mesh = touched_asset(COOKBOOK_MESH)
            cookbook = trim_prop('shelf_cookbook', mesh, 21.5)
            cookbook.set_editor_property('tags', [
                tag for tag in finish_tags if str(tag) != 'source:polyhaven_cc0'
            ] + [u.Name('source:authored')])
            place(cookbook, (point.x, point.y + 1.4), support + .05, flat(mesh, 5))

    for row, x, name, size in ((0, .27, 'cardboard_box_01', 28.), (5, -.39, 'jug_01', 17.)):
        mesh = touched_asset(f'/Game/PolyHaven/Models/{name}/{name}_2k/StaticMeshes/{name}_2k')
        item = trim_prop('shelf_' + name, mesh, size)
        point = shelf_point(x, -.125, row)
        place(item, (point.x, point.y), point.z + .1, u.Rotator(yaw=14.))

    # Everyday paper and an angled cookbook interrupt the matching encyclopedia runs.
    notepads = '/Game/PolyHaven/Models/office_notepads/office_notepads_2k/StaticMeshes/'
    console_items = (
        ('notes', notepads + 'office_notepads_note_stack', .21, -2.35, 12.6, -13.),
        ('opened_mail', notepads + 'office_notepads_a4_b', -.04, -2.32, 21., 7.),
    )
    for label, path, x, y, width, yaw in console_items:
        mesh = touched_asset(path)
        item = trim_prop('console_' + label, mesh, width)
        place(item, world_cm(scene, [console_x + x, y, 0])[:2], top(console) + .08, flat(mesh, yaw))
    for row, x, asset, width, yaw in (
        (1, -.45, 'office_notepads_yellow_pad', 18., -11.),
        (4, .32, 'office_notepads_a4_stack', 23., 7.),
    ):
        paper = trim_prop(f'shelf_{asset}', touched_asset(notepads + asset), width)
        point = shelf_point(x, -.115, row)
        place(paper, (point.x, point.y), point.z + .06, u.Rotator(yaw=yaw))
    cookbook = trim_prop('shelf_cookbook_angled', touched_asset(COOKBOOK_MESH), 19.)
    cookbook.set_editor_property('tags', [
        tag for tag in finish_tags if str(tag) != 'source:polyhaven_cc0'
    ] + [u.Name('source:authored')])
    position = shelf_point(.38, -.12, 5)
    rotation = flat(cookbook.static_mesh_component.get_editor_property('static_mesh'), 14.)
    place(cookbook, (position.x, position.y), position.z + .06, rotation)

    finish_armchairs(u, kit('armchair', 2))
    sofa_seat = assemble_sofa(u, eas, by_label['ROOM_' + SCENE + '_sofa_0'], SCENE)
    for index, (asset, x, y, size, yaw, roll) in enumerate(PILLOWS):
        path = '/Game/PolyHaven/Models/throw_pillows_01/throw_pillows_01_2k/StaticMeshes/throw_pillows_01_'
        pillow = trim_prop(asset, touched_asset(path + asset), size*100)
        pillow.static_mesh_component.set_material(0, cushion_fabric(u, index))
        place(pillow, world_cm(scene, [x,y,0])[:2], top(sofa_seat) - 1.0,
              u.Rotator(pitch=9., yaw=yaw, roll=roll))
    books = 2 + sum(len(volumes) for _, _, volumes in (*SHELF_BOOK_RUNS, *SHELF_STACKS))
    from textbook_character_staging import refresh_scene_characters
    refresh_scene_characters(u, actors, SCENE)
    reader, = (actor for actor in actors if actor.actor_has_tag('actor:paul'))
    reading = pose_book(u, eas, reader, SCENE)
    wear_count = apply_room_wear(u, eas, scene, tea_table, existing['side_table_w_0'])
    return {'scene': SCENE, 'wear_marks': wear_count, 'varied_shelf_books': books, 'shelf_storage_objects': 2, 'paper_groups': 2, 'tea_service': 2,
            'wall_calendar_x_m': -1.96, 'pillows': len(PILLOWS),
            'sofa_seat_top_cm': round(top(sofa_seat), 3), 'mounted_photographs': 2, 'console_paper_items': len(console_items), 'reading_book': reading,
            'family_hair': hair, 'curtain_material': linen, 'wicker_mesh': wicker, **architecture}


def editor_main(u):
    scene=read_unit(1)['articles'][0]['scenes'][0]
    les=u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not les.load_level('/Game/Memory/Scenes/U01/L_U01_A',u.LevelEditorUnsavedChangesPolicy.DISCARD):
        raise RuntimeError('无法打开第一单元客厅')
    eas=u.get_editor_subsystem(u.EditorActorSubsystem)
    report=apply_first_room_finish(u,eas,scene)
    if not les.save_current_level():
        raise RuntimeError('无法保存客厅关卡')
    print('WQ_FIRST_ROOM_FINISH '+json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__':
    try:
        import unreal
        editor_main(unreal)
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)
    os._exit(0)
