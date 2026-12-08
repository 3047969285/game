"""Refresh Unit 1 details and character poses without recreating its cast."""
import json
import math
import os
from pathlib import Path
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textbook_character_staging import refresh_scene_characters
from textbook_scene_contract import ROOT, level_path, props_for, read_unit, world_cm
from textbook_set_surfaces import apply_surfaces, load_surfaces

PLANT_PARTS = {
    'potted_plant_01': ('pot', 'stem', 'leaves', 'pebbles'),
    'potted_plant_02': ('pot', 'leaves', 'dirt'),
    'potted_plant_04': ('pot', 'plant', 'dirt'),
}

# Each tuple gives a CC0 asset id, world-local x/y/z in metres, intended size, and yaw.
OFFICE = (
    ("potted_plant_04", -4.2, 2.1, 0, .85, 12),
    ("cardboard_box_01", 3.65, 2.0, 0, .40, -9),
    ("metal_trash_can", 3.05, 1.45, 0, .52, 5),
)
STREET = (
    ("street_lamp_01", -4.8, 3.45, 0, 3.5, 0),
    ("street_lamp_01", 4.9, 3.65, 0, 3.5, 180),
    ("planter_box_01", -3.0, 2.85, 0, .75, 8),
    ("planter_box_01", 5.3, 2.6, 0, .82, -7),
    ("metal_trash_can", 3.9, 2.9, 0, .8, -6),
)
DRESSING = {
    "u01a_s2": (("potted_plant_02", 2.49,.45,0,1.1,0), ("throw_pillows_01",1.08,-.59,.52,.34,15)),
    "u01a_s3": OFFICE,
    "u01a_s4": (("potted_plant_04",-4.95,2.55,0,1.3,0), ("tree_small_02",4.5,1.9,0,3.4,12),
                  ("tree_small_02",9.3,1.9,0,3.7,-14), ("shrub_01",8.1,2.45,0,.55,0)),
    "u01a_s5": (
        ("potted_plant_04", -3.62, -1.88, .02, .91, 12),
        ("potted_plant_02", 3.06, -1.91, .02, .75, -18),
        ("cardboard_box_01", 3.28, 2.53, .02, .36, -9),
        ("metal_trash_can", 3.08, 1.01, .02, .51, 5),
        ("book_encyclopedia_set_01", -1.19, .23, .75, .18, 11),
        ("cardboard_box_01", -.18, 2.03, .75, .16, -13),
        ("book_encyclopedia_set_01", 1.31, 2.04, .75, .17, -7),
    ),
    "u01a_s6": (
        ("potted_plant_04", -2.45, 2.40, .01, 1.04, 15),
        ("potted_plant_02", 2.60, 2.35, .01, 1.10, -15),
        ("ceramic_vase_01", -.97, 2.86, .965, .30, 12),
        ("book_encyclopedia_set_01", .77, 2.86, .965, .24, -11),
        ("standing_picture_frame_01", .02, 2.87, .965, .30, 90),
    ),
    "u01a_s7": (("cardboard_box_01",7.4,1.59,0,.37,9), ("potted_plant_02",-4.25,1.55,0,.8,-5)),
    "u01a_s8": (("potted_plant_02",2.52,1.55,0,.95,0), ("throw_pillows_01",1.45,-.33,.55,.32,25)),
    "u01b_s1": (("street_lamp_01",-4.1,5.4,0,3.6,0), ("street_lamp_01",4.2,7.4,0,3.7,180),
                  ("modular_street_seating",-3.2,4.2,0,1.4,90), ("planter_box_01",3.8,4.6,0,.88,18)),
    "u01b_s2": (("potted_plant_02",-2.68,2.85,0,.88,0), ("metal_trash_can",2.69,2.65,0,.55,0)),
    "u01b_s3": (("tree_small_02",-3.9,8.1,0,3.5,15), ("tree_small_02",3.3,9.0,0,3.8,-10),
                  ("shrub_01",1.65,7.2,0,.75,0), ("potted_plant_01",1.9,.85,0,.6,0)),
    "u01b_s4": (("potted_plant_02",3.23,1.82,0,1.02,0), ("ceramic_vase_01",-2.0,1.52,.91,.24,0)),
    "u01b_s5": OFFICE,
    "u01b_s6": (("potted_plant_02",-3.4,1.58,0,1.12,0), ("potted_plant_01",3.63,1.65,0,.64,0)),
    "u01b_s7": (("street_lamp_01",-7.3,2.8,0,3.8,0), ("street_lamp_01",7.0,2.5,0,3.8,180),
                  ("planter_box_01",.0,2.7,0,.78,9), ("metal_trash_can",3.9,2.46,0,.78,12)),
    "u01b_s8": (("standing_picture_frame_01",-.29,.16,.80,.23,-14),
                  ("book_encyclopedia_set_01",.37,.14,.80,.24,21),
                  ("potted_plant_04",-2.8,2.5,0,1.15,8)),
    "u01c_s1": (("plastic_crate_01",.95,.83,0,.29,12), ("cardboard_box_01",-1.02,1.25,0,.32,-8),
                  ("metal_trash_can",1.5,1.1,0,.52,0),
                  ("plastic_crate_01",1.06,1.19,0,.27,-16), ("jug_01",-.6,1.15,1.16,.19,22)),
    "u01c_s2": (("plastic_crate_01",-1.6,1.48,0,.28,5), ("cardboard_box_01",1.75,1.14,0,.47,-6),
                  ("plastic_crate_01",-1.53,1.47,.27,.26,-8), ("metal_trash_can",2.25,1.18,0,.52,0)),
    "u01c_s3": STREET + (("fire_hydrant",-5.9,2.99,0,.82,0),
                          ("modular_street_seating",5.25,3.34,0,1.58,0)),
    "u01c_s4": (("potted_plant_04",-1.33,1.47,0,1.3,5), ("potted_plant_01",1.7,1.55,0,.61,13),
                  ("metal_trash_can",1.72,.94,0,.48,0), ("ceramic_vase_01",-.25,.66,.74,.10,12)),
    "u01c_s5": (("potted_plant_04",-2.39,2.32,0,1.10,18), ("potted_plant_02",2.46,2.45,0,1.12,0),
                  ("modular_street_seating",-2.8,4.25,0,1.35,90)),
    "u01c_s6": (("potted_plant_04",-1.65,.69,0,.95,0), ("cardboard_box_01",1.2,1.01,0,.26,-7),
                  ("office_notepads",.33,.33,.75,.24,11), ("stationery_supplies",.37,.73,.75,.18,-14)),
}


def detail_scale(asset, width, height, size_m):
    if any(not math.isfinite(value) or value <= 0 for value in (width, height, size_m)):
        raise ValueError(f'陈设网格尺寸无效：{asset}')
    # Thin decor is sized by its longest dimension. Upright items preserve
    # their designed height unless their scan variant has a broad footprint.
    import_span = max(width, height) if asset == 'throw_pillows_01' else max(height, width / 1.65)
    return size_m * 100 / import_span


def place_details(u, eas, scene, meshes):
    for index, (asset, x, y, z, height, yaw) in enumerate(DRESSING.get(scene['id'], ())):
        parts = meshes[asset]
        boxes = [mesh.get_bounding_box() for mesh in parts]
        low = [min(getattr(box.min, axis) for box in boxes) for axis in ('x', 'y', 'z')]
        high = [max(getattr(box.max, axis) for box in boxes) for axis in ('x', 'y', 'z')]
        width = max(high[0] - low[0], high[1] - low[1])
        dz = high[2] - low[2]
        scale = detail_scale(asset, width, dz, height)
        loc = world_cm(scene, [x, y, z])
        cx = (low[0] + high[0]) * .5 * scale
        cy = (low[1] + high[1]) * .5 * scale
        radians = math.radians(yaw)
        cos_yaw, sin_yaw = math.cos(radians), math.sin(radians)
        loc[0] -= cx * cos_yaw - cy * sin_yaw
        loc[1] -= cx * sin_yaw + cy * cos_yaw
        loc[2] -= low[2] * scale
        for piece, mesh in enumerate(parts):
            actor = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*loc), u.Rotator(yaw=yaw))
            actor.set_actor_label(f'DETAIL_{scene["id"]}_{index:02d}_{asset}_{piece}')
            actor.set_editor_property('tags', [u.Name(t) for t in (
                'textbook_generated', 'unit01_detail', 'clutter', 'layer:always',
                'source:polyhaven_cc0', 'set:' + scene['id']
            )])
            actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            actor.static_mesh_component.set_static_mesh(mesh)
            actor.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            actor.set_actor_scale3d(u.Vector(scale, scale, scale))


def place_cockpit_chairs(u, eas, scene):
    if scene['id'] != 'u01a_s5':
        return 0
    mesh = u.load_asset('/Game/Memory/Props/SM_office_chair')
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError('缺少项目自制办公椅网格')
    seated = [person for person in scene['people'] if person['pose'].startswith('sit_')]
    for person in seated:
        x, y, _ = person['pos']
        actor = eas.spawn_actor_from_class(
            u.StaticMeshActor, u.Vector(*world_cm(scene, (x, y, .012))),
            # The imported chair faces opposite the MetaHuman actor's forward axis.
            u.Rotator(yaw=person.get('yaw', 0) + 180.0))
        actor.set_actor_label('CHAIR_' + scene['id'] + '_' + person['role'])
        actor.set_editor_property('tags', [u.Name(tag) for tag in (
            'textbook_generated', 'unit01_detail', 'set:' + scene['id'], 'layer:always', 'source:project')])
        component = actor.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    return len(seated)


def ground_cockpit_headphones(u, scene, actors):
    if scene['id'] != 'u01a_s5':
        return 0
    selected = [actor for actor in actors if actor.actor_has_tag('set:' + scene['id'])]
    count = 0
    for index, prop in enumerate(props_for(scene)):
        if prop['kit'] != 'headphones':
            continue
        matches = [actor for actor in selected if actor.actor_has_tag(f'prop:{index}')]
        if len(matches) != 1:
            raise RuntimeError(f"找不到第五幕第 {index} 号耳机道具")
        actor = matches[0]
        center, extent = actor.get_actor_bounds(False)
        offset = actor.get_actor_location() - (center - u.Vector(0, 0, extent.z))
        x, y, _ = prop['pos']
        actor.modify()
        actor.set_actor_location(u.Vector(*world_cm(scene, [x + .28, y + .47, .76])) + offset, False, False)
        count += 1
    return count


def dress_cafe_table(u, scene, actors):
    if scene['id'] != 'u01a_s6':
        return 0
    selected = [actor for actor in actors if actor.actor_has_tag('set:' + scene['id'])]
    tables = [actor for actor in selected if actor.actor_has_tag('kit:cafe_table')]
    if len(tables) != 1:
        raise RuntimeError('第六幕需要一张已摆放的咖啡桌')
    center, extent = tables[0].get_actor_bounds(False)
    tabletop = float(center.z + extent.z)
    seats = sorted(scene['people'], key=lambda person: person['pos'][0])
    tea_meshes = '/Game/PolyHaven/Models/tea_set_01/tea_set_01_2k/StaticMeshes/tea_set_01'
    meshes = {key: u.load_asset(path) for key, path in (
        ('chair', '/Game/Memory/Props/SM_chair'),
        ('coffee_cup', tea_meshes + '_cup_small_01'),
    )}
    if any(not isinstance(mesh, u.StaticMesh) for mesh in meshes.values()):
        raise RuntimeError('缺少咖啡区的茶杯或木椅网格')
    count = 0
    chair_index = 0
    for index, prop in enumerate(props_for(scene)):
        kind = prop['kit']
        if kind not in meshes:
            continue
        matches = [actor for actor in selected if actor.actor_has_tag(f'prop:{index}')]
        if len(matches) != 1:
            raise RuntimeError(f'咖啡区缺少第 {index} 号道具')
        actor = matches[0]
        actor.modify()
        component = actor.static_mesh_component
        component.modify()
        component.set_static_mesh(meshes[kind])
        component.set_editor_property('override_materials', [])
        if kind == 'chair':
            seat = seats[chair_index]
            chair_index += 1
            actor.set_actor_rotation(u.Rotator(yaw=seat['yaw']), False)
            actor.set_actor_scale3d(u.Vector(1, 1, .94))
            x, y, z = world_cm(scene, seat['pos'])
            floor_z = z + 1.1
        else:
            actor.set_actor_scale3d(u.Vector(1, 1, 1))
            x, y, _ = world_cm(scene, prop['pos'])
            y -= 10
            floor_z = tabletop + .15
        bottom = float(meshes[kind].get_bounding_box().min.z) * actor.get_actor_scale3d().z
        actor.set_actor_location(u.Vector(x, y, floor_z - bottom), False, False)
        count += 1
    return count


def load_detail_meshes(u, mapping):
    ids = {row[0] for rows in DRESSING.values() for row in rows}
    meshes = {}
    for asset in sorted(ids):
        if asset in PLANT_PARTS:
            directory = mapping[asset].rsplit('/', 1)[0]
            paths = [f'{directory}/{asset}_{part}' for part in PLANT_PARTS[asset]]
        else:
            paths = [mapping[asset]]
        meshes[asset] = [u.load_asset(path) for path in paths]
    missing = sorted(asset for asset, parts in meshes.items()
                     if any(not isinstance(mesh, u.StaticMesh) for mesh in parts))
    if missing:
        raise RuntimeError('排布清单引用了缺失的静态网格：' + ', '.join(missing))
    return meshes


def main(u):
    data = read_unit(1)
    mapping = json.loads((ROOT/'Content/Data/memory/kit_assets.json').read_text())['clutter_imported']
    meshes = load_detail_meshes(u, mapping)
    surfaces = load_surfaces(u)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    les = u.get_editor_subsystem(u.LevelEditorSubsystem)
    for article in data['articles']:
        if not les.load_level(level_path(data, article),u.LevelEditorUnsavedChangesPolicy.DISCARD):
            raise RuntimeError(f'关卡打开失败：{article["section"]}')
        actors = list(eas.get_all_level_actors())
        for actor in actors:
            if actor.actor_has_tag('unit01_detail'):
                eas.destroy_actor(actor)
        actors = list(eas.get_all_level_actors())
        for scene in article['scenes']:
            result = refresh_scene_characters(u, actors, scene['id'])
            place_details(u, eas, scene, meshes)
            ground_cockpit_headphones(u, scene, actors)
            place_cockpit_chairs(u, eas, scene)
            dress_cafe_table(u, scene, actors)
            surface_count = apply_surfaces(u, eas, scene, actors, surfaces)
            print('WQ_U01_DETAIL ' + json.dumps({'scene':scene['id'], 'details':len(DRESSING.get(scene['id'], ())),
                                                  'head_anchors':result,'surfaces':surface_count},ensure_ascii=False), flush=True)
        if not les.save_current_level():
            raise RuntimeError(f'关卡保存失败：{article["section"]}')
    print('WQ_U01_DETAIL_DONE',flush=True)


if __name__ == '__main__':
    try:
        import unreal
        main(unreal)
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)
    os._exit(0)
