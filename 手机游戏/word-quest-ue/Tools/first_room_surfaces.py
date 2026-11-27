"""Production surface wear for the Unit 1 Offline Day room."""
from pathlib import Path

from room_shell import SKIRT_D
from textbook_scene_contract import ROOT, world_cm

SCENE = "u01a_s1"
MASK_NAME = "T_OfflineDayWearMasks"
ASSET_DIR = "/Game/Memory/Materials/OfflineDay"
MASK_SOURCE = ROOT / "SourceArt/Arch" / (MASK_NAME + ".png")

# Fields are label, variant, anchor, local u/v, width, height and yaw offset.
# Anchors determine the actual surface plane, independent of actor origin.
MARKS = (
    ("basket_parquet", "Oak", "floor", 2.32, -1.41, .31, .13, -17),
    ("passage_parquet", "Oak", "floor", 1.69, -.97, .36, .18, 19),
    ("chair_parquet", "Oak", "floor", -1.78, -.18, .29, .12, -11),
    ("near_entry_parquet", "Oak", "floor", 2.48, 1.73, .41, .22, 12),
    ("console_parquet", "Oak", "floor", .69, -1.99, .32, .09, 8),
    ("window_skirting", "Paint", "west_skirt", -1.30, .054, .20, .046, 0),
    ("hall_skirting", "Paint", "east_skirt", .81, .062, .24, .052, 0),
    ("sofa_wall", "Paint", "north_wall", -1.96, .18, .28, .11, 0),
    ("tea_table_cup_ring", "Ring", "tea_table", 2.24, -.63, .095, .095, 19),
    ("reading_table_wiped_ring", "Ring", "reading_table", -2.29, -.88, .098, .091, -34),
)

# Linear tints, mask channel, target roughness, and peak opacity.
WEAR = {
    "Oak": ((.32, .225, .145), (1., 0., 0.), .61, .28),
    "Paint": ((.29, .255, .215), (0., 1., 0.), .85, .36),
    "Ring": ((.19, .105, .051), (0., 0., 1.), .65, .28),
}


def write_masks(path: Path):
    """Write the original linear RGB masks without using external photographs."""
    import math
    import random
    from PIL import Image

    size = 512
    grain = random.Random(138)
    data = bytearray()
    for row in range(size):
        y = 2 * row / (size - 1) - 1
        for col in range(size):
            x = 2 * col / (size - 1) - 1
            envelope = max(0., 1. - (x*x + y*y)) ** 1.9
            noise = grain.uniform(.56, 1.)
            direction = y + .14 * x + .09 * math.sin(7 * x)
            lanes = .50 + .31 * math.sin(53 * direction) + .19 * math.sin(111 * direction + 19 * x)
            oak = envelope * (.30 + .70 * lanes) * noise

            paint = envelope * math.exp(-2.6 * (y + .11 * math.sin(10 * x))**2)
            paint *= (.50 + .26 * math.sin(13 * x - 7 * y) + .24 * math.sin(32 * x + 30 * y)) * noise

            angle = math.atan2(y, x)
            t = math.hypot(x, y) - .59 - .017 * math.sin(5 * angle) - .011 * math.cos(8 * angle)
            arc = .58 + .22 * math.sin(angle * 3 + .5) + .20 * math.sin(angle * 11 - .8)
            ring = math.exp(-((t / .047)**2)) * arc * noise
            ring += .22 * math.exp(-(((t + .046) / .088)**2)) * arc
            data.extend(round(255 * min(1., max(0., amount))) for amount in (oak, paint, ring))
    Image.frombytes("RGB", (size, size), bytes(data)).save(path, optimize=True)


def _texture(u):
    path = ASSET_DIR + "/" + MASK_NAME
    texture = u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if texture is None:
        if not MASK_SOURCE.is_file():
            raise FileNotFoundError(MASK_SOURCE)
        task = u.AssetImportTask()
        task.filename = str(MASK_SOURCE)
        task.destination_path = ASSET_DIR
        task.destination_name = MASK_NAME
        task.automated = True
        task.save = False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture = u.load_asset(path)
        if not isinstance(texture, u.Texture2D):
            raise RuntimeError("客厅磨痕遮罩导入失败")
        texture.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("srgb", False)
        if not u.EditorAssetLibrary.save_loaded_asset(texture):
            raise RuntimeError("无法保存客厅磨痕遮罩")
    return texture


def _master(u):
    name = "M_OfflineDayWear"
    path = ASSET_DIR + "/" + name
    if u.EditorAssetLibrary.does_asset_exist(path):
        return u.load_asset(path)
    mel = u.MaterialEditingLibrary
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ASSET_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)

    def node(kind, x, y, **props):
        n = mel.create_material_expression(mat, kind, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    image = node(u.MaterialExpressionTextureSample, -650, -260, texture=_texture(u),
                 sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    channels = node(u.MaterialExpressionVectorParameter, -650, 20, parameter_name="WearMask")
    rgb_channels = node(u.MaterialExpressionComponentMask, -490, 20, r=True, g=True, b=True, a=False)
    mix = node(u.MaterialExpressionDotProduct, -390, -190)
    opacity = node(u.MaterialExpressionScalarParameter, -390, 80, parameter_name="WearOpacity", default_value=.28)
    product = node(u.MaterialExpressionMultiply, -130, -170)
    color = node(u.MaterialExpressionVectorParameter, -310, -450, parameter_name="WearColor")
    roughness = node(u.MaterialExpressionScalarParameter, -310, 240,
                     parameter_name="WearRoughness", default_value=.65)
    wires = (
        mel.connect_material_expressions(image, "RGB", mix, "A"),
        mel.connect_material_expressions(channels, "", rgb_channels, ""),
        mel.connect_material_expressions(rgb_channels, "", mix, "B"),
        mel.connect_material_expressions(mix, "", product, "A"),
        mel.connect_material_expressions(opacity, "", product, "B"),
        mel.connect_material_property(product, "", u.MaterialProperty.MP_OPACITY),
        mel.connect_material_property(color, "", u.MaterialProperty.MP_BASE_COLOR),
        mel.connect_material_property(roughness, "", u.MaterialProperty.MP_ROUGHNESS),
    )
    if not all(wires):
        raise RuntimeError("客厅磨痕材质图连接失败")
    mel.recompile_material(mat)
    if not u.EditorAssetLibrary.save_loaded_asset(mat):
        raise RuntimeError("无法保存客厅磨痕材质")
    return mat


def _materials(u):
    master = _master(u)
    mel = u.MaterialEditingLibrary
    materials = {}
    for key, (rgb, channel, roughness, opacity) in WEAR.items():
        name = "MI_OfflineDayWear_" + key
        path = ASSET_DIR + "/" + name
        if u.EditorAssetLibrary.does_asset_exist(path):
            materials[key] = u.load_asset(path)
            continue
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, ASSET_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mat, master)
        mel.set_material_instance_vector_parameter_value(mat, "WearMask", u.LinearColor(*channel, 0.))
        mel.set_material_instance_vector_parameter_value(mat, "WearColor", u.LinearColor(*rgb, 1.))
        mel.set_material_instance_scalar_parameter_value(mat, "WearRoughness", roughness)
        mel.set_material_instance_scalar_parameter_value(mat, "WearOpacity", opacity)
        if not u.EditorAssetLibrary.save_loaded_asset(mat):
            raise RuntimeError("无法保存客厅磨痕材质实例 " + name)
        materials[key] = mat
    return materials


def room_boxwood(u):
    """Keep the light pieces readable under the room's window and fill lights."""
    name = "M_OfflineDayBoxwood"
    path = ASSET_DIR + "/" + name
    if u.EditorAssetLibrary.does_asset_exist(path):
        return u.load_asset(path)

    grain = u.load_asset("/Game/Memory/Props/Hero/Textures/T_chess_set_boxwood_BaseColor")
    normal = u.load_asset("/Game/Memory/Props/Hero/Textures/T_chess_set_boxwood_Normal")
    if not all(isinstance(texture, u.Texture2D) for texture in (grain, normal)):
        raise RuntimeError("浅黄杨木棋子缺少木纹或法线贴图")

    mel = u.MaterialEditingLibrary
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ASSET_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("used_with_nanite", True)
    tint = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -550, -350)
    tint.set_editor_property("constant", u.LinearColor(.70, .55, .36, 1.))
    sample = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -550, -150)
    sample.set_editor_property("texture", grain)
    blend = mel.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -230, -180)
    blend.set_editor_property("const_alpha", .22)
    relief = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, 150)
    relief.set_editor_property("texture", normal)
    relief.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    rough = mel.create_material_expression(mat, u.MaterialExpressionConstant, -220, 110)
    rough.set_editor_property("r", .42)
    spec = mel.create_material_expression(mat, u.MaterialExpressionConstant, -220, 240)
    spec.set_editor_property("r", .34)
    wires = (
        mel.connect_material_expressions(tint, "", blend, "A"),
        mel.connect_material_expressions(sample, "RGB", blend, "B"),
        mel.connect_material_property(blend, "", u.MaterialProperty.MP_BASE_COLOR),
        mel.connect_material_property(relief, "RGB", u.MaterialProperty.MP_NORMAL),
        mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS),
        mel.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR),
    )
    if not all(wires):
        raise RuntimeError("浅黄杨木棋子材质图连接失败")
    mel.recompile_material(mat)
    if not u.EditorAssetLibrary.save_loaded_asset(mat):
        raise RuntimeError("无法保存浅黄杨木棋子材质")
    return mat


def apply_room_wear(u, eas, scene, tea_table, reading_table):
    material = _materials(u)
    tags = list(map(u.Name, ("textbook_generated", "set:" + SCENE, "layer:always",
                            "decal", "first_room_finish", "source:authored")))
    table_actors = {"tea_table": tea_table, "reading_table": reading_table}
    room = scene["room"]
    for label, kind, anchor, a, b, width, height, rotation in MARKS:
        if anchor in table_actors:
            c, e = table_actors[anchor].get_actor_bounds(False)
            loc = world_cm(scene, (a, b, 0))
            loc[2] = c.z + e.z + .12
            if abs(loc[0] - c.x) + width * 50 > e.x or abs(loc[1] - c.y) + height * 50 > e.y:
                raise RuntimeError("茶渍超出桌面：" + label)
            pitch, yaw = -90., rotation
        elif anchor == "floor":
            loc = world_cm(scene, (a, b, .0012))
            pitch, yaw = -90., rotation
        elif anchor == "north_wall":
            loc = world_cm(scene, (a, room["y"][1] - .0012, b))
            pitch, yaw = 0., 90.
        elif anchor in ("west_skirt", "east_skirt"):
            side = -1 if anchor == "west_skirt" else 1
            edge = room["x"][0 if side < 0 else 1]
            loc = world_cm(scene, (edge - side * (SKIRT_D + .0012), a, b))
            pitch, yaw = 0., (180. if side < 0 else 0.)
        else:
            raise ValueError("未知客厅磨痕承托面：" + anchor)
        actor = eas.spawn_actor_from_class(u.DecalActor, u.Vector(*loc), u.Rotator(pitch=pitch, yaw=yaw))
        actor.set_actor_label("WEAR_" + SCENE + "_" + label)
        actor.set_editor_property("tags", tags)
        decal = actor.decal
        decal.set_decal_material(material[kind])
        decal.set_editor_property("decal_size", u.Vector(1.2, width * 50, height * 50))
        decal.set_editor_property("fade_screen_size", .008)
    return len(MARKS)


if __name__ == "__main__":
    write_masks(MASK_SOURCE)
