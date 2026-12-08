"""Unit 1 practical architecture, with dimensions in local metres."""
import math

from textbook_scene_contract import world_cm

# x, y, bottom, width, depth, height, architectural finish
SURFACES = {
    'u01a_s2': (
        (0, -2.77, 0, 6.0, .16, 2.75, 'plaster_warm'),
        (2.99, .12, 0, .16, 5.6, 2.75, 'plaster_warm'),
        (0, -2.68, 0, 5.9, .026, .09, 'wood_floor'),
    ),
    'u01a_s3': (
        (3.95, .56, 0, .16, 5.0, 2.85, 'plaster'),
        (-3.92, .51, 0, .16, 5.9, 2.85, 'plaster'),
        (0, -2.56, 0, 7.9, .16, 2.85, 'plaster'),
        (0, -2.46, 0, 7.75, .028, .10, 'wood_floor'),
    ),
    'u01a_s4': (
        (-2.4, 3.47, 0, 6.9, .17, 2.95, 'plaster_warm'),
        (-5.7, 1.37, 0, .17, 4.1, 2.95, 'plaster_warm'),
    ),
    'u01a_s5': (
        (3.58, .49, 0, .16, 5.82, 2.8, 'plaster'),
        (0, -2.44, 0, 8.3, .16, 2.8, 'plaster_warm'),
        (-4.10, 2.31, 0, .16, 1.99, 2.8, 'plaster'),
        (-4.10, -1.98, 0, .16, .93, 2.8, 'plaster'),
        (-.24, .47, -.049, 7.87, 5.74, .06, 'wood_floor'),
        (.06, 3.22, 0, 7.1, .026, .10, 'wood_floor'),
        (-.09, -2.34, .01, 7.98, .025, .10, 'wood_floor'),
        (3.48, .48, .01, .025, 5.65, .10, 'wood_floor'),
        (-.36, -2.31, .98, 6.75, .033, .42, 'plaster'),
        (3.47, .58, .98, .033, 4.92, .42, 'plaster_warm'),
    ),
    'u01a_s6': (
        (0, 3.21, 0, 7.8, .17, 2.9, 'brick_red'),
        (-3.94, -.82, 0, .17, 8.0, 2.9, 'brick_red'),
        (3.94, -.82, 0, .17, 8.0, 2.9, 'plaster_warm'),
        (0, -4.88, 0, 7.8, .17, 2.9, 'plaster_warm'),
        (0, -4.78, .01, 7.78, .027, .095, 'wood_floor'),
        (0, -.82, -.049, 7.85, 7.97, .06, 'wood_floor'),
        (0, 3.10, .01, 7.7, .025, .10, 'wood_floor'),
        (0, 2.94, 0, 2.65, .36, .92, 'wood_floor'),
        (0, 2.93, .92, 2.72, .41, .045, 'marble'),
    ),
    'u01a_s7': (
        (-2.1, 2.40, 0, 3.35, .15, 2.68, 'plaster_warm'),
        (-6.15, 1.57, .92, 3.45, .025, .55, 'marble'),
        (-2.1, 2.31, 0, 3.32, .024, .10, 'wood_floor'),
    ),
    'u01a_s8': (
        (2.98, .11, 0, .16, 5.75, 2.75, 'plaster_warm'),
        (0, 2.83, 0, 5.8, .025, .10, 'wood_floor'),
    ),
    'u01b_s4': (
        (-2.36, 2.67, .91, 2.78, .028, .62, 'marble'),
        (0, 2.664, 0, 7.45, .026, .09, 'wood_floor'),
    ),
    'u01b_s5': (
        (-4.9, .46, 0, .16, 4.2, 2.75, 'plaster'),
        (0, 2.43, 0, 9.74, .028, .1, 'wood_floor'),
    ),
    'u01b_s6': (
        (0, 2.32, 0, 8.24, .026, .09, 'wood_floor'),
        (0, .0, -.075, 8.4, 5.2, .060, 'wood_floor'),
    ),
    'u01b_s7': (
        (-3.9, 3.26, 0, 7.8, .25, 3.55, 'brick_red'),
        (3.9, 3.28, 0, 7.8, .25, 3.55, 'brick_grey'),
        (0, 2.50, -.035, 15.6, 2.15, .12, 'pavement'),
        (0, 1.39, -.035, 15.6, .11, .17, 'concrete'),
    ),
    'u01c_s2': (
        (-4.04, 1.44, 0, .16, 4.7, 2.85, 'plaster'),
        (0, .0, -.057, 8.0, 6.0, .052, 'marble'),
        (0, 2.90, 0, 7.9, .024, .09, 'concrete'),
    ),
    'u01c_s3': (
        (0, 3.40, -.043, 14.6, 1.6, .13, 'pavement'),
        (0, 2.55, -.039, 14.6, .11, .17, 'concrete'),
        (0, 5.42, 0, 14.4, .20, 1.75, 'brick_grey'),
    ),
    'u01c_s4': (
        (0, 2.62, 0, 5.8, .16, 2.73, 'brick_red'),
        (0, 0, -.067, 5.8, 4.9, .061, 'wood_floor'),
    ),
    'u01c_s6': (
        (-2.26, -.14, 0, .16, 3.3, 2.69, 'plaster_warm'),
        (0, 1.29, 0, 4.5, .03, .1, 'wood_floor'),
    ),
}


def load_surfaces(u):
    mesh = u.load_asset('/Game/Memory/Props/Hero/SM_arch_box')
    materials = {row[-1]: u.load_asset('/Game/Memory/Materials/Arch/MI_Arch_' + row[-1])
                 for rows in SURFACES.values() for row in rows}
    if mesh is None or any(material is None for material in materials.values()):
        raise RuntimeError('布景网格或扫描材质缺失')
    return mesh, materials


def apply_surfaces(u, eas, scene, actors, assets):
    sid = scene['id']
    mesh, materials = assets
    bounds = mesh.get_bounding_box()
    spans = [getattr(bounds.max, axis) - getattr(bounds.min, axis) for axis in 'xyz']
    if any(not math.isfinite(span) or span <= 0 for span in spans):
        raise ValueError('建筑网格包围盒无效')
    for index, (x, y, z, width, depth, height, finish) in enumerate(SURFACES.get(sid, ())):
        scale = [size * 100 / span for size, span in zip((width, depth, height), spans)]
        location = world_cm(scene, [x, y, z])
        center = [(bounds.min.x + bounds.max.x) / 2,
                  (bounds.min.y + bounds.max.y) / 2, bounds.min.z]
        position = [value - anchor * factor for value, anchor, factor in zip(location, center, scale)]
        actor = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*position))
        actor.set_actor_label(f'SURFACE_{sid}_{index:02d}_{finish}')
        actor.set_editor_property('tags', [u.Name(t) for t in (
            'textbook_generated', 'unit01_detail', 'surface_dressing', 'layer:always',
            'source:polyhaven_cc0', 'set:' + sid
        )])
        comp = actor.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(mesh)
        comp.set_material(0, materials[finish])
        if sid in ('u01a_s5', 'u01a_s6') and height >= 2.0:
            comp.set_collision_profile_name('BlockAll')
        else:
            comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        actor.set_actor_scale3d(u.Vector(*scale))
    if sid in SURFACES and scene['light'].get('type') == 'interior':
        key = next((actor for actor in actors if actor.get_actor_label() == 'KEY_' + sid), None)
        if isinstance(key, u.RectLight):
            key.light_component.set_editor_property('source_width', 145.0)
            key.light_component.set_editor_property('source_height', 95.0)
    if sid == 'u01a_s4':
        grass = u.load_asset('/Game/Memory/Materials/Arch/MI_Arch_grass')
        if not grass:
            raise RuntimeError('校园草地扫描材质缺失')
        for actor in actors:
            if actor.actor_has_tag('set:' + sid) and actor.actor_has_tag('kit:lawn'):
                for slot in range(actor.static_mesh_component.get_num_materials()):
                    actor.static_mesh_component.set_material(slot, grass)
    return len(SURFACES.get(sid, ()))
