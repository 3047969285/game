"""Material helpers for the past/present scene transition."""


def set_solid_reveal_mask(u, material):
    """Keep both transition endpoints exact on Metal and other renderers."""
    mel = u.MaterialEditingLibrary
    existing = mel.get_material_property_input_node(material, u.MaterialProperty.MP_OPACITY_MASK)
    if existing is not None and existing.get_editor_property("desc") == "WQBoundedReveal":
        return False
    reveal = None
    if existing is not None:
        reveal = next((node for node in mel.get_inputs_for_material_expression(material, existing)
                       if isinstance(node, u.MaterialExpressionScalarParameter)), None)
    if reveal is None:
        reveal = mel.create_material_expression(material, u.MaterialExpressionScalarParameter, -1000, 400)
        reveal.set_editor_property("parameter_name", "MemoryReveal")
        reveal.set_editor_property("default_value", 1.)
    noise = mel.create_material_expression(material, u.MaterialExpressionNoise, -1000, 600)
    noise.set_editor_property("scale", .05)
    noise.set_editor_property("output_min", 0.)
    noise.set_editor_property("output_max", 1.)
    clamp = mel.create_material_expression(material, u.MaterialExpressionClamp, -750, 600)
    clamp.set_editor_property("min_default", .02)
    clamp.set_editor_property("max_default", .98)
    subtract = mel.create_material_expression(material, u.MaterialExpressionSubtract, -500, 400)
    # Metadata is also a stable marker for the editor upgrade command.
    subtract.set_editor_property("desc", "WQBoundedReveal")
    assert mel.connect_material_expressions(noise, "", clamp, "Input")
    assert mel.connect_material_expressions(reveal, "", subtract, "A")
    assert mel.connect_material_expressions(clamp, "", subtract, "B")
    assert mel.connect_material_property(subtract, "", u.MaterialProperty.MP_OPACITY_MASK)
    material.set_editor_property("opacity_mask_clip_value", .001)
    return True


def textured_reveal(u, assets, source):
    """Preserve a baked hero prop's real textures throughout its reveal."""
    if not isinstance(source, u.MaterialInstance):
        return None
    parent = source.get_editor_property("parent")
    if parent is None or parent.get_name() != "M_HeroPBR":
        return None
    editor = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    folder = "/Game/Memory/Materials"
    path = folder + "/M_TextbookRevealBakedPBR"
    mat = u.load_asset(path) if editor.does_asset_exist(path) else None
    roles = {
        "BaseColor": u.MaterialSamplerType.SAMPLERTYPE_COLOR,
        "Normal": u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
        "ARM": u.MaterialSamplerType.SAMPLERTYPE_MASKS,
    }
    textures = {role: mel.get_material_instance_texture_parameter_value(source, role) for role in roles}
    if any(texture is None for texture in textures.values()):
        raise RuntimeError(f"回忆转场缺少烘焙纹理：{source.get_path_name()}")
    if mat is None:
        mat = assets.create_asset("M_TextbookRevealBakedPBR", folder, u.Material, u.MaterialFactoryNew())
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        nodes = {}
        for index, (role, sampler) in enumerate(roles.items()):
            node = mel.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1000, index*220-400)
            node.set_editor_property("parameter_name", role)
            node.set_editor_property("texture", textures[role])
            node.set_editor_property("sampler_type", sampler)
            nodes[role] = node
        for role, channel, prop in (("BaseColor","RGB","BASE_COLOR"), ("Normal","RGB","NORMAL"),
                                    ("ARM","R","AMBIENT_OCCLUSION"), ("ARM","G","ROUGHNESS"), ("ARM","B","METALLIC")):
            assert mel.connect_material_property(nodes[role], channel, getattr(u.MaterialProperty, "MP_"+prop))
        set_solid_reveal_mask(u, mat)
        mel.recompile_material(mat)
        if not editor.save_loaded_asset(mat):
            raise RuntimeError("回忆转场烘焙母材质保存失败")
    name = "MI_RevealPBR_" + source.get_name()
    path = folder + "/" + name
    if editor.does_asset_exist(path):
        return u.load_asset(path)
    mi = assets.create_asset(name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, mat)
    for role, texture in textures.items():
        mel.set_material_instance_texture_parameter_value(mi, role, texture)
    if not editor.save_loaded_asset(mi):
        raise RuntimeError(f"回忆转场材质实例保存失败：{path}")
    return mi
