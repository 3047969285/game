"""Build authored, scanned-fabric materials for the Offline-day family.

The MetaHuman DefaultGarment materials reference optional Core Data that is not
shipped with this UE 5.9 installation. These are explicit character wardrobe
materials made from the project's CC0 Poly Haven rough-linen textures; staging
fails if a character has no authored mapping or if the generated assets are
missing.

Run through Tools/run_ue_serial.sh with UE_LOCK_WHO=codex.
"""
import os

import unreal

DEST = "/Game/Memory/Materials/Characters"
SOURCE = "/Game/PolyHaven/Textures/rough_linen"
SOURCE_ART = ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary

# Character-specific wardrobe palette: (shirt tint, lower garment tint, UV tiling).
WARDROBE = {
    "paul": ((0.13, 0.20, 0.30), (0.12, 0.14, 0.17), 5.0),
    "maria": ((0.26, 0.38, 0.29), (0.17, 0.20, 0.21), 5.0),
    "jason": ((0.36, 0.16, 0.14), (0.12, 0.17, 0.24), 5.0),
    "jack": ((0.51, 0.36, 0.12), (0.16, 0.22, 0.27), 5.0),
}


def expr(material, cls, x, y, **props):
    node = MEL.create_material_expression(material, cls, x, y)
    for name, value in props.items():
        node.set_editor_property(name, value)
    return node


def connect(a, output, b, input_name):
    if not MEL.connect_material_expressions(a, output, b, input_name):
        raise RuntimeError(f"材质节点连接失败：{a.get_name()}:{output} -> {b.get_name()}:{input_name}")


def make_parent():
    path = DEST + "/M_CharacterCloth"
    if EAL.does_asset_exist(path):
        material = EAL.load_asset(path)
        MEL.delete_all_material_expressions(material)
    else:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_CharacterCloth", DEST, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError("无法创建角色布料母材质")

    uv = expr(material, unreal.MaterialExpressionTextureCoordinate, -1300, 0)
    scale = expr(material, unreal.MaterialExpressionScalarParameter, -1300, 160,
                 parameter_name="FabricTile", default_value=5.0)
    scaled_uv = expr(material, unreal.MaterialExpressionMultiply, -1080, 0)
    connect(uv, "", scaled_uv, "A")
    connect(scale, "", scaled_uv, "B")

    samples = {}
    for index, (name, texture_name, sampler) in enumerate((
        ("BaseColor", "rough_linen_diffuse_2k", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("Normal", "rough_linen_nor_gl_2k", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("ARM", "rough_linen_arm_2k", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS),
    )):
        texture = unreal.load_asset(f"{SOURCE}/{texture_name}")
        if not texture:
            raise FileNotFoundError(f"缺少布料贴图：{SOURCE}/{texture_name}")
        # These CC0 textures were imported with no mips; the diffuse image was
        # also incorrectly tagged as a normal map, which makes Metal reject the
        # material. Correct the texture asset's actual color-space/compression
        # contract before compiling any dependent material.
        texture.set_editor_property("compression_settings", {
            "BaseColor": unreal.TextureCompressionSettings.TC_DEFAULT,
            "Normal": unreal.TextureCompressionSettings.TC_NORMALMAP,
            "ARM": unreal.TextureCompressionSettings.TC_MASKS,
        }[name])
        texture.set_editor_property("srgb", name == "BaseColor")
        texture.set_editor_property("lod_group", {
            "BaseColor": unreal.TextureGroup.TEXTUREGROUP_WORLD,
            "Normal": unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP,
            "ARM": unreal.TextureGroup.TEXTUREGROUP_WORLD,
        }[name])
        texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        if not EAL.save_loaded_asset(texture):
            raise RuntimeError("布料贴图导入设置保存失败：" + texture.get_path_name())
        node = expr(material, unreal.MaterialExpressionTextureSampleParameter2D,
                    -800, -300 + index * 250, parameter_name=name, texture=texture,
                    sampler_type=sampler)
        connect(scaled_uv, "", node, "Coordinates")
        samples[name] = node

    tint = expr(material, unreal.MaterialExpressionVectorParameter, -520, -500,
                 parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    color = expr(material, unreal.MaterialExpressionMultiply, -300, -300)
    connect(samples["BaseColor"], "RGB", color, "A")
    connect(tint, "", color, "B")
    flat = expr(material, unreal.MaterialExpressionConstant3Vector, -550, 5,
                constant=unreal.LinearColor(0., 0., 1., 1.))
    normal = expr(material, unreal.MaterialExpressionLinearInterpolate, -300, 0, const_alpha=.52)
    connect(flat, "", normal, "A")
    connect(samples["Normal"], "RGB", normal, "B")
    rough = expr(material, unreal.MaterialExpressionLinearInterpolate, -270, 250,
                 const_a=.89, const_alpha=.22)
    connect(samples["ARM"], "G", rough, "B")
    spec = expr(material, unreal.MaterialExpressionConstant, -270, 385, r=.14)
    fuzz = expr(material, unreal.MaterialExpressionConstant3Vector, -280, 490,
                constant=unreal.LinearColor(.037, .032, .029, 1.))
    for source, output, target in (
        (color, "", unreal.MaterialProperty.MP_BASE_COLOR),
        (normal, "", unreal.MaterialProperty.MP_NORMAL),
        (rough, "", unreal.MaterialProperty.MP_ROUGHNESS),
        (spec, "", unreal.MaterialProperty.MP_SPECULAR),
        (fuzz, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR),
        (samples["ARM"], "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION),
    ):
        if not MEL.connect_material_property(source, output, target):
            raise RuntimeError(f"角色布料材质连接失败：{target}")
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLOTH)
    MEL.set_material_usage(material, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.recompile_material(material)
    if not EAL.save_asset(path):
        raise RuntimeError("角色布料母材质保存失败")
    return material


def import_fabric_textures():
    source_dir = os.path.join(SOURCE_ART, "SourceArt/PolyHaven/textures/rough_linen")
    names = ("rough_linen_diffuse_2k", "rough_linen_nor_gl_2k", "rough_linen_arm_2k")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for name in names:
        filename = os.path.join(source_dir, name + ".jpg")
        with open(filename, "rb") as source:
            if source.read(3) != bytes.fromhex("ffd8ff"):
                raise RuntimeError("CC0 布料源贴图不是有效 JPEG：" + filename)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", filename)
        task.set_editor_property("destination_path", SOURCE)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", True)
        task.set_editor_property("replace_existing", True)
        tools.import_asset_tasks([task])
        asset_path = f"{SOURCE}/{name}"
        texture = unreal.load_asset(asset_path)
        if not isinstance(texture, unreal.Texture2D):
            raise RuntimeError("CC0 布料贴图导入失败：" + asset_path)
        unreal.log_warning(f"CC0 布料源贴图已导入：{name}")


def srgb_to_linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def main():
    if not EAL.does_directory_exist(DEST):
        EAL.make_directory(DEST)
    import_fabric_textures()
    parent = make_parent()
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for cid, (shirt, lower, tile) in WARDROBE.items():
        for garment, rgb in (("shirt", shirt), ("lower", lower)):
            name = f"MI_CharacterCloth_{cid}_{garment}"
            path = f"{DEST}/{name}"
            instance = EAL.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(
                name, DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            if not instance:
                raise RuntimeError("无法创建角色布料实例：" + path)
            MEL.set_material_instance_parent(instance, parent)
            color = unreal.LinearColor(*(srgb_to_linear(float(c)) for c in rgb), 1.0)
            MEL.set_material_instance_vector_parameter_value(instance, "Tint", color)
            MEL.set_material_instance_scalar_parameter_value(instance, "FabricTile", tile)
            MEL.update_material_instance(instance)
            if not EAL.save_asset(path):
                raise RuntimeError("角色布料实例保存失败：" + path)
            unreal.log_warning(f"角色服装材质已生成：{cid}/{garment}")
    unreal.log_warning("角色布料材质构建完成")


if __name__ == "__main__":
    exit_code = 0
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        unreal.log_error(f"角色布料材质构建失败：{exc}")
        exit_code = 1
    finally:
        if os.environ.get("WQ_QUIT") == "1":
            unreal.SystemLibrary.execute_console_command(None, "log flush")
            os._exit(exit_code)
