"""Fit the Offline Day floor lamp's beams to the authored shade."""
from textbook_scene_contract import world_cm


def stage_floor_lamp(u, eas, scene, lamp):
    diffuser = lamp.static_mesh_component.get_material_index('M_diffuser')
    if diffuser < 0:
        raise RuntimeError('落地灯缺少灯罩内衬材质槽')
    bounds, half = lamp.get_actor_bounds(False)
    floor = world_cm(scene, (0, 0, 0))[2]
    if not 130. < bounds.z + half.z - floor < 205.:
        raise RuntimeError('落地灯高度超出客厅设计尺寸')
    tags = [str(tag) for tag in lamp.tags]
    lamp.set_editor_property('tags', list(map(u.Name, sorted(set(tags + ['interactive:lamp'])))))
    for name, pitch, offset, intensity, cone in (
        ('up', 90., 4., 70., 48.),
        ('down', -90., 30., 105., 53.),
    ):
        position = u.Vector(bounds.x, bounds.y, bounds.z + half.z - offset)
        actor = eas.spawn_actor_from_class(u.SpotLight, position, u.Rotator(pitch=pitch))
        actor.set_actor_label(f'FINISH_{scene["id"]}_floor_lamp_{name}')
        actor.set_editor_property('tags', list(map(u.Name, (
            'textbook_generated', 'set:' + scene['id'], 'layer:always',
            'first_room_finish', 'room:lamp_beam',
        ))))
        light = actor.light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property('intensity_units', u.LightUnits.LUMENS)
        light.set_intensity(intensity)
        light.set_light_color(u.LinearColor(1., .78, .54, 1.))
        light.set_editor_property('allow_mega_lights', False)
        light.set_editor_property('attenuation_radius', 175.)
        light.set_editor_property('outer_cone_angle', cone)
        light.set_editor_property('inner_cone_angle', cone * .57)
        light.set_editor_property('source_radius', 3.)
        light.set_cast_shadows(True)
        keep = u.AttachmentRule.KEEP_WORLD
        if not actor.attach_to_actor(lamp, u.Name('None'), keep, keep, keep, False):
            raise RuntimeError('无法将光源装配到落地灯')
    return 2
