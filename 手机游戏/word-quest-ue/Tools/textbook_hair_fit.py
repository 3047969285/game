"""Fit unbound textbook grooms to the evaluated face's head socket."""
import math

# Centre of the actual groom bounds relative to the anatomical head, in cm.
# A low ponytail trails the head. A short cut centres near the scalp.
GROOM_FITS = {
    'organizer': (180., -4.5, 14.0),
    'mei': (0., 0.0, 15.5),
    'an': (0., 1.0, 14.0),
    'rui': (0., 1.0, 16.5),
    'old2090': (0., 0.0, 15.5),
}
FIT_TAG = 'hairfit:scalp_v1'


def local_hair_offset(forward_distance, lateral_distance, crown_height, target_depth, max_crown):
    values = (forward_distance, lateral_distance, crown_height, target_depth, max_crown)
    if not all(math.isfinite(value) for value in values):
        raise ValueError('头发尺寸包含无效数值')
    return (target_depth - forward_distance, -lateral_distance,
            max(0., 11.0 - crown_height) - max(0., crown_height - max_crown))


def fit_snapshot_hair(u, groom, face, character):
    yaw, target_depth, max_crown = GROOM_FITS[character]
    mesh = face.skeletal_mesh_component
    comp = groom.groom_component
    for bone in ('head', 'FACIAL_L_Eye', 'FACIAL_R_Eye'):
        if mesh.get_bone_index(bone) < 0:
            raise RuntimeError(f'发型定位缺少骨骼：{character}/{bone}')
    if groom.actor_has_tag(FIT_TAG):
        if groom.get_attach_parent_actor() != face:
            raise RuntimeError(f'已校准头发的父级不正确：{groom.get_actor_label()}')
        return {'already_fitted': True}
    head = mesh.get_socket_location('head')
    eye_l = mesh.get_socket_location('FACIAL_L_Eye')
    eye_r = mesh.get_socket_location('FACIAL_R_Eye')
    eye = (eye_l + eye_r) * .5
    forward = eye - head
    length = math.hypot(forward.x, forward.y)
    if not 4. <= length <= 18.:
        raise RuntimeError(f'眼睛与头骨不在预期范围：{character}/{length:.2f}cm')
    forward = u.Vector(forward.x / length, forward.y / length, 0.)
    right = u.Vector(-forward.y, forward.x, 0.)
    centre, extent, _ = u.SystemLibrary.get_component_bounds(comp)
    if min(extent.x, extent.y, extent.z) <= 0.:
        raise RuntimeError(f'无效的发丝网格范围：{character}')
    direction = u.Vector(0., 0., 1.)
    # Use the measured groom centre so the transform is independent of the
    # old Alembic file's full-body origin (approximately 1.4 m below the hair).
    location = groom.get_actor_location()
    if yaw:
        rotation = u.MathLibrary.compose_rotators(groom.get_actor_rotation(), u.Rotator(yaw=yaw))
        location = head + u.MathLibrary.rotate_angle_axis(location - head, yaw, direction)
        centre = head + u.MathLibrary.rotate_angle_axis(centre - head, yaw, direction)
        groom.set_actor_rotation(rotation, False)
    delta = centre - head
    projected = delta.x * forward.x + delta.y * forward.y
    lateral = delta.x * right.x + delta.y * right.y
    crown = centre.z + extent.z - eye.z
    dx, dy, dz = local_hair_offset(projected, lateral, crown, target_depth, max_crown)
    adjustment = forward * dx + right * dy + u.Vector(0., 0., dz)
    groom.set_actor_location(location + adjustment, False, False)
    if not groom.attach_to_component(mesh, u.Name('head'), u.AttachmentRule.KEEP_WORLD,
                                     u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False):
        raise RuntimeError(f'无法绑定头发到脸部骨骼：{groom.get_actor_label()}')
    old_tags = [tag for tag in groom.tags if str(tag) not in ('needs_groom_binding',)]
    groom.set_editor_property('tags', [*old_tags, u.Name(FIT_TAG), u.Name('groom_anchor:face_head')])
    return {'before_depth_cm': round(projected, 3), 'target_depth_cm': target_depth,
            'crown_cm': round(crown + dz, 3), 'turned_degrees': yaw}


# Complete scalp styles carried by the assembled cast. Rebind to each
# snapshot's actual mesh, retaining its face and scripted pose.
SCALP_STYLES = {
    'organizer': ('maria', 'Hair_M_Layered'),
    'an': ('jack', 'Hair_S_Casual'),
    'rui': ('jason', 'Hair_S_Messy'),
}
SCALP_TAG = 'hairfit:skin_v2'


def bind_complete_style(u, groom, face, character):
    source_character, style = SCALP_STYLES[character]
    folder = f'/Game/MetaHumans/{source_character}/Grooms'
    source_hair = u.load_asset(f'{folder}/{style}')
    original_binding = u.load_asset(f'{folder}/{style}_Binding')
    if not source_hair or not original_binding:
        raise RuntimeError(f'发型源资产或绑定缺失：{character}/{style}')
    target = face.skeletal_mesh_component.get_skeletal_mesh_asset()
    source = original_binding.get_editor_property('target_skeletal_mesh')
    if not source or not target:
        raise RuntimeError(f'发型缺少源或目标头皮：{character}/{style}')
    path = f'/Game/Memory/Characters/ScalpBindings/{character}_{style}_{target.get_name()}'
    editor = u.EditorAssetLibrary
    if editor.does_asset_exist(path):
        binding = u.load_asset(path)
    else:
        binding = u.GroomLibrary.create_new_groom_binding_asset_with_path(path, source_hair, target, 100, source, 0)
        if binding is None or not editor.save_loaded_asset(binding, False):
            raise RuntimeError(f'发型绑定无法保存：{character}/{style}')
    if binding.get_editor_property('target_skeletal_mesh') != target:
        raise RuntimeError(f'发型绑定目标错误：{character}/{style}')
    mesh = face.skeletal_mesh_component
    comp = groom.groom_component
    if (not groom.actor_has_tag(SCALP_TAG) or comp.get_editor_property('groom_asset') != source_hair
            or comp.get_editor_property('binding_asset') != binding):
        rule = u.AttachmentRule.SNAP_TO_TARGET
        if not groom.attach_to_component(mesh, u.Name('None'), rule, rule, rule, False):
            raise RuntimeError(f'无法安装完整发型：{groom.get_actor_label()}')
        comp.set_binding_asset(None)
        comp.set_groom_asset(source_hair)
        comp.set_binding_asset(binding)
        previous = {FIT_TAG, SCALP_TAG, 'groom_anchor:face_head', 'needs_groom_binding'}
        tags = [tag for tag in groom.tags if str(tag) not in previous]
        groom.set_editor_property('tags', [*tags, u.Name(SCALP_TAG)])
    elif groom.get_attach_parent_actor() != face:
        raise RuntimeError(f'发型父级与演员不匹配：{groom.get_actor_label()}')
    # These grooms ship their strands in the project. Their optional card
    # textures reference a MetaHuman engine bundle that is absent on this Mac.
    use_cards = False
    if comp.get_editor_property('use_cards') != use_cards:
        comp.set_editor_property('use_cards', use_cards)
    return {'bound_style': style, 'binding': binding.get_path_name(), 'use_cards': use_cards}



def install_mei_style(u, groom, face):
    """Retain Mei's rendered authored strands and correct their scalp position."""
    path = '/Game/Blueprints/Characters/Imported/mei/mei_groom'
    asset = u.load_asset(path)
    if asset is None:
        raise RuntimeError('找不到 Mei 的原始发丝')
    comp = groom.groom_component
    if not groom.actor_has_tag(FIT_TAG) or comp.get_editor_property('groom_asset') != asset:
        clean = {SCALP_TAG, FIT_TAG, 'groom_anchor:face_head'}
        groom.set_editor_property('tags', [tag for tag in groom.tags if str(tag) not in clean])
        comp.set_binding_asset(None)
        comp.set_editor_property('use_cards', False)
        comp.set_groom_asset(asset)
        rule = u.AttachmentRule.SNAP_TO_TARGET
        if not groom.attach_to_component(face.skeletal_mesh_component, u.Name('None'), rule, rule, rule, False):
            raise RuntimeError('无法把 Mei 的发丝装到脸部网格')
    result = fit_snapshot_hair(u, groom, face, 'mei')
    return {**result, 'style': 'mei_groom', 'mode': 'rigid_head'}
