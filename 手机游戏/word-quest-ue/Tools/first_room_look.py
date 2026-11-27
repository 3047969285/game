"""Room-local visual finish for the Offline Day cast and linen curtains."""
from first_room_surfaces import ASSET_DIR

# Linear RGB ranges vary with strand seed so the highlights retain depth.
# Each groom remains bound to its own assembled face.
HAIR = {
    'paul': ('Hair_S_Clean', (.055, .036, .025), (.125, .089, .056)),
    'jason': ('Hair_S_Messy', (.025, .015, .009), (.066, .042, .025)),
    'jack': ('Hair_S_Casual', (.115, .063, .026), (.235, .135, .058)),
}
CURTAIN = '/Game/Memory/Props/Hero/Textures/T_curtains_linen_'


def _hair_material(u):
    name = 'M_OfflineDayStrandHair'
    path = f'{ASSET_DIR}/{name}'
    assets = u.EditorAssetLibrary
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ASSET_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('used_with_hair_strands', True)
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_HAIR)
    mel = u.MaterialEditingLibrary
    root = mel.create_material_expression(mat, u.MaterialExpressionVectorParameter, -520, -220)
    root.set_editor_property('parameter_name', 'PigmentDark')
    root.set_editor_property('default_value', u.LinearColor(.05, .03, .02, 1.))
    accent = mel.create_material_expression(mat, u.MaterialExpressionVectorParameter, -520, -60)
    accent.set_editor_property('parameter_name', 'PigmentLight')
    accent.set_editor_property('default_value', u.LinearColor(.12, .08, .05, 1.))
    attributes = mel.create_material_expression(mat, u.MaterialExpressionHairAttributes, -540, 120)
    mix = mel.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, -170)
    rough = mel.create_material_expression(mat, u.MaterialExpressionConstant, -250, 90)
    rough.set_editor_property('r', .60)
    spec = mel.create_material_expression(mat, u.MaterialExpressionConstant, -250, 190)
    spec.set_editor_property('r', .23)
    wires = (
        mel.connect_material_expressions(root, '', mix, 'A'),
        mel.connect_material_expressions(accent, '', mix, 'B'),
        mel.connect_material_expressions(attributes, 'Seed', mix, 'Alpha'),
        mel.connect_material_property(mix, '', u.MaterialProperty.MP_BASE_COLOR),
        mel.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS),
        mel.connect_material_property(spec, '', u.MaterialProperty.MP_SPECULAR),
    )
    if not all(wires):
        raise RuntimeError('客厅发丝材质图连接失败')
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat):
        raise RuntimeError('客厅发丝材质保存失败')
    return mat


def _hair_finish(u, role, parent, dark, light):
    name = 'MI_OfflineDayHair_' + role
    path = f'{ASSET_DIR}/{name}'
    assets = u.EditorAssetLibrary
    instance = assets.load_asset(path) if assets.does_asset_exist(path) else None
    mel = u.MaterialEditingLibrary
    palette = {'PigmentDark': u.LinearColor(*dark, 1.), 'PigmentLight': u.LinearColor(*light, 1.)}
    if instance and instance.get_editor_property('parent') == parent:
        current = {key: mel.get_material_instance_vector_parameter_value(instance, key) for key in palette}
        if all(abs(getattr(current[key], c) - getattr(value, c)) < 1e-5
               for key, value in palette.items() for c in 'rgb'):
            return instance
    else:
        if instance is None:
            instance = u.AssetToolsHelpers.get_asset_tools().create_asset(
                name, ASSET_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(instance, parent)
        mel.clear_all_material_instance_parameters(instance)
    for key, color in palette.items():
        if not mel.set_material_instance_vector_parameter_value(instance, key, color):
            raise RuntimeError(f'客厅发丝色素参数无法设置：{role}/{key}')
    mel.update_material_instance(instance)
    if not assets.save_loaded_asset(instance):
        raise RuntimeError(f'客厅发丝材质实例保存失败：{role}')
    return instance


def apply_family_hair(u, room_actors):
    result = {}
    parent = _hair_material(u)
    for role, (style, dark, light) in HAIR.items():
        actor, = (actor for actor in room_actors if actor.actor_has_tag('actor:' + role))
        face, = (component for component in actor.get_components_by_class(u.SkeletalMeshComponent)
                 if component.get_name() == 'Face')
        hair, = (component for component in actor.get_components_by_class(u.GroomComponent)
                 if component.get_name() == 'Hair')
        folder = f'/Game/MetaHumans/{role}/Grooms'
        asset = u.load_asset(f'{folder}/{style}')
        binding = u.load_asset(f'{folder}/{style}_Binding')
        if not isinstance(asset, u.GroomAsset) or not isinstance(binding, u.GroomBindingAsset):
            raise RuntimeError(f'客厅演员缺少发型或绑定：{role}/{style}')
        if binding.get_editor_property('target_skeletal_mesh') != face.get_skeletal_mesh_asset():
            raise RuntimeError(f'客厅演员发型绑定与脸部网格不匹配：{role}')
        if (hair.get_editor_property('groom_asset') != asset
                or hair.get_editor_property('binding_asset') != binding):
            hair.set_binding_asset(None)
            hair.set_groom_asset(asset)
            hair.set_binding_asset(binding)
        hair.set_editor_property('use_cards', False)
        material = _hair_finish(u, role, parent, dark, light)
        slots = asset.get_editor_property('hair_groups_materials')
        if not slots:
            raise RuntimeError(f'客厅演员发型没有可绑定的材质槽：{role}')
        for index in range(len(slots)):
            hair.set_material(index, material)
        result[role] = {'groom': asset.get_name(), 'binding': binding.get_name(),
                        'material': material.get_name(), 'slots': len(slots)}
    return result


def _linen(u):
    name = 'M_OfflineDayCurtainLinen'
    path = f'{ASSET_DIR}/{name}'
    assets = u.EditorAssetLibrary
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ASSET_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('used_with_nanite', True)
    mel = u.MaterialEditingLibrary

    def node(kind, x, y, **props):
        expression = mel.create_material_expression(mat, kind, x, y)
        for key, value in props.items():
            expression.set_editor_property(key, value)
        return expression

    diffuse = u.load_asset(CURTAIN + 'BaseColor')
    weave = u.load_asset(CURTAIN + 'Normal')
    if not all(isinstance(texture, u.Texture2D) for texture in (diffuse, weave)):
        raise RuntimeError('客厅亚麻窗帘缺少烘焙贴图')
    color = node(u.MaterialExpressionTextureSample, -660, -400, texture=diffuse)
    normal = node(u.MaterialExpressionTextureSample, -660, -160, texture=weave,
                  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    normal_flat = node(u.MaterialExpressionConstant3Vector, -640, 80,
                       constant=u.LinearColor(0., 0., 1., 1.))
    normal_blend = node(u.MaterialExpressionLinearInterpolate, -320, 0, const_alpha=.34)
    rough = node(u.MaterialExpressionConstant, -310, 190, r=.92)
    specular = node(u.MaterialExpressionConstant, -310, 285, r=.13)
    fuzz = node(u.MaterialExpressionConstant3Vector, -310, 380,
                constant=u.LinearColor(.06, .055, .047, 1.))
    wires = (
        mel.connect_material_expressions(normal_flat, '', normal_blend, 'A'),
        mel.connect_material_expressions(normal, 'RGB', normal_blend, 'B'),
        mel.connect_material_property(color, 'RGB', u.MaterialProperty.MP_BASE_COLOR),
        mel.connect_material_property(normal_blend, '', u.MaterialProperty.MP_NORMAL),
        mel.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS),
        mel.connect_material_property(specular, '', u.MaterialProperty.MP_SPECULAR),
        mel.connect_material_property(fuzz, '', u.MaterialProperty.MP_SUBSURFACE_COLOR),
    )
    if not all(wires):
        raise RuntimeError('客厅亚麻窗帘材质图连接失败')
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_CLOTH)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat):
        raise RuntimeError('客厅亚麻窗帘材质保存失败')
    return mat


def apply_curtain_linen(u, actor):
    component = actor.static_mesh_component
    slot = component.get_material_index('M_linen')
    if slot < 0:
        raise RuntimeError('客厅窗帘缺少亚麻面料材质槽')
    linen = _linen(u)
    component.set_material(slot, linen)
    return linen.get_name()


def apply_wicker_geometry(u, actor):
    """Keep every fibre of the scanned entry basket as the player approaches."""
    component = actor.static_mesh_component
    source = '/Game/PolyHaven/Models/wicker_basket_01/wicker_basket_01_2k/StaticMeshes/wicker_basket_01_2k'
    path = '/Game/Memory/Props/OfflineDay/SM_OfflineDayWicker'
    library = u.EditorAssetLibrary
    if library.does_asset_exist(path):
        mesh = library.load_asset(path)
    else:
        mesh = library.duplicate_asset(source, path)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError('无法保留客厅藤篮的完整扫描网格')
        editor = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        settings = editor.get_nanite_settings(mesh)
        settings.set_editor_property('enabled', False)
        editor.set_nanite_settings(mesh, settings, True)
        if not library.save_loaded_asset(mesh):
            raise RuntimeError('客厅藤篮扫描网格保存失败')
    component.set_static_mesh(mesh)
    component.set_forced_lod_model(1)
    return mesh.get_name()
