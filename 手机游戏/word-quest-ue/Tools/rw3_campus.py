"""North bank of Sanyuan Lake. Coordinates are metres in the local YTU survey frame."""
from room_shell import ARCH_MI, ARCH_MESH
from rw3_art import hero_spec, import_file

NORTH = "/Game/Memory/NorthShore"
MODEL = "SM_RW3_YTU_North"
STREET = "SM_RW3_Street"
BLOCKS = "/Game/Memory/World/YTU/Blocks/"
TREE = "/Game/PolyHaven/Models/tree_small_02/tree_small_02_2k/StaticMeshes/tree_small_02_2k"
# The local map uses north along +Y and west along +X.
CAMPUS_ORIGIN = (-246., -106.)
MESH_ORIGIN = (-252., -46.)


def north_surface(u, name, spec):
    path = NORTH + "/" + name
    mel = u.MaterialEditingLibrary
    if u.EditorAssetLibrary.does_asset_exist(path):
        mat = u.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        tools = u.AssetToolsHelpers.get_asset_tools()
        mat = tools.create_asset(name, NORTH, u.Material, u.MaterialFactoryNew())
    color = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -340, 0)
    color.set_editor_property("constant", u.LinearColor(*spec["base_color"], 1.))
    if not mel.connect_material_property(color, "", u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("建筑颜色未接入 " + name)
    # Distant buildings fall outside the range of the near-field sky bounce on the Mac profile.
    gain = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -780, 420)
    gain.set_editor_property("const_b", .36 if name.startswith("YTU_Glass") else .125)
    bounce = mel.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -450, 420)
    pin = str(mel.get_material_expression_input_names(bounce)[0])
    mel.connect_material_expressions(color, "", gain, "A")
    mel.connect_material_expressions(gain, "", bounce, pin)
    if not mel.connect_material_property(bounce, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("远处环境光未接入 " + name)
    for index, key in enumerate(("roughness", "metallic")):
        node = mel.create_material_expression(mat, u.MaterialExpressionConstant, -340, 140 + index * 115)
        node.set_editor_property("r", float(spec[key]))
        if not mel.connect_material_property(node, "", getattr(u.MaterialProperty, "MP_" + key.upper())):
            raise RuntimeError("建筑着色参数未接入 " + name)
    if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
        mel.recompile_material(mat)
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError("建筑材质保存失败 " + name)
    return mat


def import_campus(u, folder):
    specs = hero_spec(folder)
    mesh, _ = import_file(u, folder / (MODEL + ".fbx"), NORTH)
    bounds = mesh.get_bounds()
    u.log(f"RW3_CAMPUS_BOUNDS {bounds}")
    slots = list(mesh.get_editor_property("static_materials"))
    names = []
    for slot in slots:
        name = str(slot.material_slot_name).split(".")[0]
        if name not in specs:
            name = str(slot.imported_material_slot_name).split(".")[0]
        names.append(name)
    if len(slots) != len(specs) or set(names) != set(specs):
        raise ValueError(f"校园建筑材质槽与清单不符 {names}")
    for index, name in enumerate(names):
        mesh.set_material(index, north_surface(u, name, specs[name]))
    if not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
        raise RuntimeError("建筑模型保存失败 " + MODEL)
    u.log(f"RW3_CAMPUS_READY {MODEL} {len(slots)}")
    for part in ("atlas/SM_RW3_Atlas.fbx", "street/" + STREET + ".fbx"):
        if (folder / part).is_file():
            import_site_prop(u, folder / part, specs)


def import_site_prop(u, source, specs):
    mesh, _ = import_file(u, source, NORTH)
    expected = {"YTU_Bronze", "YTU_GlassMist", "YTU_Limestone"}
    expected.add("YTU_GlassSky" if source.stem == STREET else "YTU_Brass")
    slots = mesh.get_editor_property("static_materials")
    seen = set()
    for index, slot in enumerate(slots):
        name = str(slot.material_slot_name).split(".")[0]
        if name not in specs or name in seen:
            raise ValueError("场景模型材质槽不匹配 " + name)
        surface = u.load_asset(NORTH + "/" + name)
        if not surface:
            raise RuntimeError("缺少场景材质 " + name)
        mesh.set_material(index, surface)
        seen.add(name)
    if expected - seen or not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
        raise RuntimeError("未完整保存 " + source.stem)
    u.log(f"RW3_SITE_PROP {source.stem} {mesh.get_bounds()}")


def survey_cm(east, north):
    return (CAMPUS_ORIGIN[0] - east) * 100., (north - CAMPUS_ORIGIN[1]) * 100.


LAKE_NORMAL = """
float2 p = float2(LocationCm.xy) * 0.01;
float t = PhaseTime;
float a = p.y * 7.71 + p.x * 1.09 + sin(p.x*1.71 + t*.56) + t*1.7;
float b = p.y * 14.22 - p.x * 4.31 + cos(p.y*2.16 + p.x + t*.3) - t*1.9;
float c = p.y * 4.39 + p.x*.66 + sin(p.x*3.0 + p.y*2.11 - t*.7);
return normalize(float3(.026*cos(b)-.018*sin(c), .044*cos(a)+.031*cos(b)+.059*sin(c), 1.0));
"""


def lake_water(u):
    """Blend sky and depth by the wave normal. Ripples stay in metres as the camera moves."""
    name = "M_SanyuanWater"
    path = NORTH + "/" + name
    mel = u.MaterialEditingLibrary
    if u.EditorAssetLibrary.does_asset_exist(path):
        return path
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, NORTH, u.Material, u.MaterialFactoryNew())
    surface = mel.create_material_expression(mat, u.MaterialExpressionCustom, -560, 50)
    surface.set_editor_property("description", "Wind ripples in world metres")
    surface.set_editor_property("code", LAKE_NORMAL)
    nodes = (("LocationCm", u.MaterialExpressionWorldPosition), ("PhaseTime", u.MaterialExpressionTime))
    inputs = []
    for pin_name, kind in nodes:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", pin_name)
        inputs.append(pin)
    surface.set_editor_property("inputs", inputs)
    for i, (pin_name, kind) in enumerate(nodes):
        node = mel.create_material_expression(mat, kind, -920, 120 + i * 180)
        if not mel.connect_material_expressions(node, "", surface, pin_name):
            raise RuntimeError("湖面输入未连接 " + pin_name)
    mat.set_editor_property("tangent_space_normal", False)
    mel.connect_material_property(surface, "", u.MaterialProperty.MP_NORMAL)
    angle = mel.create_material_expression(mat, u.MaterialExpressionFresnel, -350, -150)
    angle.set_editor_property("exponent", 4.5)
    mel.connect_material_expressions(surface, "", angle, "Normal")
    tint = mel.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -90, -370)
    for i, rgb in enumerate(((.018, .085, .080), (.17, .325, .375))):
        color = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -500, -540 + i * 170)
        color.set_editor_property("constant", u.LinearColor(*rgb, 1.))
        mel.connect_material_expressions(color, "", tint, ("A", "B")[i])
    mel.connect_material_expressions(angle, "", tint, "Alpha")
    mel.connect_material_property(tint, "", u.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, u.MaterialExpressionConstant, -100, 250)
    rough.set_editor_property("r", .21)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(path)
    return path


def north_bank(room):
    u = room.u
    daylight(room, 13400., 402000., 145000.)
    # Geometry keeps its exported pivot. Rotating the OSM shoreline by 180° puts both in the same frame.
    campus = room.items["glass_building"][0]
    room.place(campus, NORTH + "/" + MODEL, 0., 0., 0.)
    campus.set_actor_location(room.origin + u.Vector(*survey_cm(*MESH_ORIGIN), 0.), False, True)
    campus.static_mesh_component.set_collision_profile_name("NoCollision")
    room.place("Lake", BLOCKS + "G_water_984462539", 0., 0., 0., 180., material=lake_water(u))
    lake = room.labels["Interior_u01a_s4_Lake"]
    lake.set_actor_location(room.origin + u.Vector(*survey_cm(0., 0.), -8.), False, True)
    for actor in (campus, lake):
        centre, half = actor.get_actor_bounds(False)
        u.log(f"RW3_NORTH {actor.get_actor_label()} {centre - room.origin} {half}")
    room.place("Lawn", ARCH_MESH, 0., 9200., -32., scale=(450., 400., .24), material=ARCH_MI + "grass")
    room.place(room.labels["FLOOR_u01a_s4"], None, 0., -100., -20.2, scale=(47., 30., .2))
    room.place("Coping", ARCH_MESH, 0., 1395., -26., scale=(47., .44, .41), material=ARCH_MI + "concrete")
    room.place("Promenade", ARCH_MESH, 650., -50., -5., scale=(10.8, 3.1, .078), material=ARCH_MI + "pavement")
    room.place("Walk", ARCH_MESH, 625., 685., -.5, scale=(28., 2.3, .027), material=ARCH_MI + "pavement")
    for i, y in enumerate((564., 806.)):
        room.place("Edge" + str(i), ARCH_MESH, 625., y, -.5, scale=(28., .12, .046), material=ARCH_MI + "concrete")
    tree_height = room.asset(TREE).get_bounds().box_extent.z * 2
    row = [(-98, 102, 8), (-83, 103, 10), (-70, 103, 8), (-60, 103, 9), (-50, 105, 7),
           (-42, 105, 10), (-33, 105, 9), (-24, 105, 7), (-17, 105, 6), (9, 106, 8),
           (19, 106, 9), (26, 108, 7), (33, 109, 6), (52, 109, 8), (58, 109, 10),
           (65, 108, 8), (74, 107, 10), (85, 106, 9), (94, 106, 9), (-8, 11, 8), (19, 12, 7)]
    for i, (x, y, height) in enumerate(row):
        room.place(f"Bank{i:02d}", TREE, x * 100., y * 100., -1., i * 137.5, height * 100. / tree_height)


def coastal_sky(u):
    """Use the sky portion of the panorama. Keep clouds readable as the eye moves indoors."""
    name = "M_RW3_Morning"
    path = NORTH + "/" + name
    if u.EditorAssetLibrary.does_asset_exist(path):
        return path
    mel = u.MaterialEditingLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(name, NORTH, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("is_sky", True)
    texture = u.load_asset("/Game/PolyHaven/HDRI/kloofendal_overcast_4k")
    tex = mel.create_material_expression(mat, u.MaterialExpressionTextureSampleParameterCube, -830, -80)
    tex.set_editor_property("parameter_name", "Morning")
    tex.set_editor_property("texture", texture)
    ray = mel.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1460, -40)
    sky_ray = mel.create_material_expression(mat, u.MaterialExpressionSubtract, -1100, -80)
    offset = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1450, -250)
    offset.set_editor_property("constant", u.LinearColor(0., 0., .36, 1.))
    mel.connect_material_expressions(offset, "", sky_ray, "A")
    mel.connect_material_expressions(ray, "", sky_ray, "B")
    mel.connect_material_expressions(sky_ray, "", tex, "UVs")
    lift = mel.create_material_expression(mat, u.MaterialExpressionPower, -590, -40)
    lift.set_editor_property("const_exponent", .63)
    mel.connect_material_expressions(tex, "RGB", lift, "Base")
    gain = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -390, -75)
    gain.set_editor_property("const_b", .53)
    mel.connect_material_expressions(lift, "", gain, "A")
    haze = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -380, 140)
    haze.set_editor_property("constant", u.LinearColor(.14, .215, .315, 1.))
    blend = mel.create_material_expression(mat, u.MaterialExpressionAdd, -150, 0)
    mel.connect_material_expressions(gain, "", blend, "A")
    mel.connect_material_expressions(haze, "", blend, "B")
    eye = mel.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, 60, 0)
    pin = str(mel.get_material_expression_input_names(eye)[0])
    if not mel.connect_material_expressions(blend, "", eye, pin):
        raise RuntimeError("未接入天光曝光")
    if not mel.connect_material_property(eye, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("全景天空未接入")
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(path)
    return path


def daylight(room, distance, power, bounce):
    """Put the sky beyond the farthest mesh. Keep both sources in the active lesson only."""
    sid, u = room.scene["id"], room.u
    # This panorama already contains clouds. The separate, unlit volume darkens the skyline twice.
    volume = room.labels.get("CLOUD_" + sid)
    if volume and isinstance(volume, u.VolumetricCloud):
        if not room.stage.eas.destroy_actor(volume):
            raise RuntimeError("重复的云层未移除 " + sid)
    sky = room.labels["HDRI_BACKGROUND_" + sid]
    sky.set_actor_scale3d(u.Vector(980., 980., 980.))
    sky.static_mesh_component.set_material(0, room.asset(coastal_sky(u)))
    name = "Interior_" + sid + "_NorthLight"
    tags = ["set:" + sid, "layer:always", "interior_detail"]
    origin = (room.origin.x, room.origin.y, room.origin.z)
    if name not in room.labels:
        room.labels[name] = room.stage.spawn(u.RectLight, name, origin, tags)
    actor = room.labels[name]
    location = room.origin + u.Vector(-7000., distance - 8300., 8000.)
    actor.set_actor_location(location, False, True)
    actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(location, room.origin + u.Vector(0., distance, 900.)), False)
    sun = actor.light_component
    sun.set_mobility(u.ComponentMobility.MOVABLE)
    sun.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    sun.set_editor_property("source_width", 530.)
    sun.set_editor_property("source_height", 530.)
    sun.set_editor_property("attenuation_radius", 26300.)
    sun.set_light_color(u.LinearColor(1., .945, .86, 1.))
    sun.set_intensity(power)
    name = "Interior_" + sid + "_Diffuse"
    if name not in room.labels:
        room.labels[name] = room.stage.spawn(u.PointLight, name, origin, tags)
    ambient = room.labels[name]
    ambient.set_actor_location(room.origin + u.Vector(4380., distance - 5210., 3210.), False, True)
    fill = ambient.light_component
    fill.set_mobility(u.ComponentMobility.MOVABLE)
    fill.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    fill.set_editor_property("attenuation_radius", 15800.)
    fill.set_editor_property("source_radius", 1140.)
    fill.set_editor_property("specular_scale", .1)
    fill.set_cast_shadows(False)
    fill.set_light_color(u.LinearColor(.78, .89, 1., 1.))
    fill.set_intensity(bounce)
