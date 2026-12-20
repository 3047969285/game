"""Import local, UV-mapped models into a separate playable book. No source images in the game."""
import json
import math

HERO_ROOT = "/Game/Memory/Portraits"
PROP_ROOT = "/Game/Memory/Props/Unit025"
HEROES = {"male": "Me2026", "female": "Lin"}
HAIR_SUFFIXES = ("_Hair", "_Burgundy", "_Garnet", "_Merlot")
PORTRAIT_MAPS = ("_Skin.png", "_Face.png", "_Eye_L.png", "_Eye_R.png", "_Iris.png", "_Hair.png", "_Silk.png")


def fix_scanned_furniture(u):
    """Keep each scan's PBR maps. A project-local GLTF parent can compile the Nanite permutation."""
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    base = "/Game/Memory/Materials/Scans/"
    master = base + "M_RW3_Scan"
    if not eal.does_asset_exist(master):
        mat = eal.duplicate_asset("/InterchangeAssets/gltf/M_Default", master)
        if not mat:
            raise RuntimeError("无法为扫描件创建独立母材质")
        mat.set_editor_property("used_with_nanite", True)
        if not eal.save_loaded_asset(mat, False):
            raise RuntimeError(master)
    mat = u.load_asset(master)
    if not mat.get_editor_property("used_with_nanite"):
        raise RuntimeError("扫描件母材质缺少 Nanite 着色器")
    instances = {}
    for mode in ("Opaque", "Mask"):
        name = "MI_Default_" + mode + "_DS"
        original = "/InterchangeAssets/gltf/MaterialInstances/" + name
        path = base + name
        local = u.load_asset(path) if eal.does_asset_exist(path) else eal.duplicate_asset(original, path)
        mel.set_material_instance_parent(local, mat)
        if not eal.save_loaded_asset(local, False):
            raise RuntimeError(path)
        instances[original] = local
    repaired = []
    for path in eal.list_assets("/Game/PolyHaven/Models", recursive=True):
        if "/Materials/" not in path:
            continue
        surface = u.load_asset(path)
        if not isinstance(surface, u.MaterialInstanceConstant):
            continue
        parent = surface.get_editor_property("parent")
        if not parent or parent.get_path_name().split(".")[0] not in instances:
            continue
        mel.set_material_instance_parent(surface, instances[parent.get_path_name().split(".")[0]])
        if not eal.save_loaded_asset(surface, False):
            raise RuntimeError(path)
        repaired.append(path)
    return repaired


def hero_spec(folder):
    entries = json.loads((folder / "materials.json").read_text(encoding="utf-8"))
    if not entries:
        raise ValueError(f"没有材质定义 {folder.name}")
    for name, item in entries.items():
        rgb = item["base_color"]
        values = [*rgb, item["metallic"], item["roughness"], item.get("specular", .5)]
        if len(rgb) != 3 or not all(math.isfinite(v) and 0 <= v <= 1 for v in values):
            raise ValueError("非法材质参数 " + name)
        texture = item.get("base_texture")
        if texture:
            source = folder / texture
            if source.resolve().parent != folder.resolve() or source.suffix.lower() != ".png":
                raise ValueError("贴图必须位于角色目录内")
            if not source.is_file():
                raise FileNotFoundError(texture)
    return entries


def import_file(u, source, destination, skeletal=False):
    if not source.is_file():
        raise FileNotFoundError(source)
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = destination
    task.destination_name = source.stem
    task.automated = True
    task.replace_existing = True
    task.save = True
    if source.suffix.lower() == ".fbx":
        options = u.FbxImportUI()
        options.automated_import_should_detect_type = False
        options.import_mesh = True
        options.import_materials = False
        options.import_textures = False
        options.import_as_skeletal = skeletal
        options.import_animations = skeletal
        if skeletal:
            options.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
            options.create_physics_asset = False
            settings = options.skeletal_mesh_import_data
            settings.set_editor_property("import_meshes_in_bone_hierarchy", True)
        else:
            options.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            settings = options.static_mesh_import_data
            settings.combine_meshes = True
            settings.generate_lightmap_u_vs = False
            settings.auto_generate_collision = False
        settings.set_editor_property("convert_scene", True)
        settings.set_editor_property("convert_scene_unit", True)
        settings.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        task.options = options
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    files = list(task.imported_object_paths)
    key = destination + "/" + source.stem
    if not files or not u.EditorAssetLibrary.does_asset_exist(key):
        raise RuntimeError("资源未导入 " + key)
    return u.load_asset(key), files


def portrait_response(name, spec):
    """Diffuse gain, exposure-compensated fill, specular strength and colour exponent."""
    part = "Iris" if "Iris" in name else name.rsplit("_", 1)[-1]
    # Lin's face and neck meet across two UV charts. Different tone curves expose that seam.
    if name in ("Lin_Skin", "Lin_Face", "Lin_Lips"):
        return .069, 1.16, .045, .721
    if part == "Skin":
        return .065, 1.28, .036, .652
    if part == "Hair":
        return .084, 1.21, .132, .569
    if part in ("Burgundy", "Garnet", "Merlot"):
        return .044, 1.06, .047, .635
    if part in ("UpperCrowns", "LowerCrowns", "Tongue"):
        # A closed mouth shields the teeth from the room lights.
        return .026, .105, .024, 1.
    if name == "Lin_Lid":
        return .062, 1.42, .035, .72
    if part in ("Lips", "Lid", "LipShadow"):
        return .065, .92, .048, .85
    # Eye parts that share an atlas must retain the same shading across the limbus.
    if name.startswith("Lin_Iris_"):
        return .044, .705, .030, .52
    if part in ("Iris", "Sclera", "Pupil"):
        return .082, .79, .051, .54
    if part in ("Mist", "Cotton", "Wool"):
        return .157, .84, .085, .82 if part == "Wool" else 1.
    if name == "Lin_Brows":
        return .071, 1.31, .030, .69
    if name == "Lin_Lashes":
        return .069, 1.23, .033, .66
    if part == "Lashes":
        return .085, 1.08, .035, .8
    if part in ("Brow", "Brows"):
        return .105, .88, .04, 1.
    return .62, .17, float(spec.get("specular", .34)), .9 if part == "Leather" else 1.


def portrait_fill_code(name):
    """Directional fill on the two supplied portraits, before UE compensates exposure."""
    if name in ("Lin_Iris_L", "Lin_Iris_R", "M_Me2026_Iris", "M_Me2026_Pupil", "M_Me2026_Sclera"):
        # Lin's iris atlas includes small neutral highlights above the sclera range.
        spark = " + 1.78 * smoothstep(0.445, 0.63, C.b)" if name.startswith("Lin_") else ""
        return f"""
float catchlight = pow(saturate(dot(N, normalize(V + left * 0.31 + up * 0.30))), 1120.0);
float window = pow(saturate(dot(N, normalize(V - left * 0.18 + up * 0.35))), 48.0);
float glint = pow(saturate(dot(N, normalize(V - left * 0.27 + up * 0.27))), 3100.0);
float white = smoothstep(0.26, 0.50, min(C.r, min(C.g, C.b)));
float lid = smoothstep(0.09, 0.43, dot(N, up));
float falloff = smoothstep(0.52, 0.97, dot(N, V));
float3 warm = lerp(float3(2.38, 2.03, 1.98), float3(1.08, 1.06, 1.11), smoothstep(0.055, 0.24, C.r));
float3 sclera = white * falloff * float3(1.75, 1.31, 1.28);
float gloss = 2.45 * catchlight + 0.94 * glint + 0.18 * window{spark};
return C * (warm + sclera) * (1.0 - 0.43 * lid) + gloss;
"""
    if name.endswith(HAIR_SUFFIXES):
        gain = "float3(1.23, 1.16, 1.04)" if name.endswith("_Hair") else "float3(.85, 1.04, .96)"
        glimmer = "float3(0.167, 0.145, 0.141)" if name.endswith("_Hair") else "float3(.168, .103, .097)"
        return f"""
// Texture fibres run in the V direction on both characters.
float3 strand = Parameters.TangentToWorld[1];
float3 halfView = normalize(V + left * 0.48 + up * 0.43);
float along = dot(strand, halfView);
float broad = pow(saturate(1.0 - along * along), 22.0);
float tilt = along + 0.13 * dot(N, halfView);
float fine = pow(saturate(1.0 - tilt * tilt), 145.0);
float rim = pow(1.0 - saturate(dot(N, V)), 2.0);
float edge = rim * smoothstep(-0.22, 0.88, dot(N, left));
float3 sheen = {glimmer} * (0.26 * broad + 0.52 * fine + 2.5 * edge);
float weight = saturate(0.26 + 0.85 * dot(N, halfView)) * saturate(29.0 * C.r);
return C * {gain} + sheen * weight;
"""
    if name in ("Lin_Skin", "Lin_Face", "Lin_Lips", "M_Me2026_Skin"):
        tint = "float3(1.91, 1.38, 1.235)" if name.startswith("Lin_") else "float3(1.49, 1.18, 1.11)"
        detail = """
// Keep a narrow highlight on curved skin above the broad fill.
float spec = pow(saturate(dot(N, normalize(V + left * 0.23 + up * 0.22))), 235.0);
float3 soft = C * float3(0.089, 0.132, 0.133) * (1.0 - wrap);
reflection += soft + spec * float3(0.254, 0.239, 0.231);
""" if name.startswith("Lin_") else ""
        return f"""
float facing = saturate(dot(N, V));
float key = dot(N, normalize(V * 0.65 + left * 0.67 + up * 0.4));
float wrap = saturate((key + 0.45) / 1.45);
float lobe = pow(saturate(dot(N, normalize(V + left * 0.40 + up * 0.38))), 38.0);
float edge = pow(1.0 - facing, 2.0) * smoothstep(0.03, 0.8, dot(N, left));
float ambient = 0.35 + 0.71 * wrap + 0.16 * facing;
float3 reflection = float3(1.0, 0.94, 0.9) * (0.14 * lobe + 0.70 * edge);
float blush = smoothstep(0.41, 0.68, (C.r - C.g) / max(C.r, 0.01));
float3 skin = C * {tint} * ambient;
float3 makeup = C * float3(1.06, 1.27, 1.23) * (0.92 + 0.08 * wrap);
{detail}return lerp(skin, makeup, blush) + reflection * smoothstep(0.04, 0.45, C.g);
"""
    return None


def portrait_fill(u, material, name, strength):
    code = portrait_fill_code(name)
    if not code:
        return strength
    mel = u.MaterialEditingLibrary
    custom = mel.create_material_expression(material, u.MaterialExpressionCustom, -320, 160)
    custom.set_editor_property("description", name + " soft fill")
    custom.set_editor_property("code", """
float3 up = float3(0.0, 0.0, 1.0);
float3 left = cross(up, V);
""" + code)
    normal = mel.create_material_expression(material, u.MaterialExpressionPixelNormalWS, -570, 710)
    view = mel.create_material_expression(material, u.MaterialExpressionCameraVectorWS, -570, 880)
    entries = (("C", strength), ("N", normal), ("V", view))
    inputs = []
    for key, _ in entries:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", key)
        inputs.append(pin)
    custom.set_editor_property("inputs", inputs)
    for key, node in entries:
        if not mel.connect_material_expressions(node, "", custom, key):
            raise RuntimeError("角色补光输入未接入 " + name + " " + key)
    return custom


def portrait_color(u, material, name, spec, textures):
    mel = u.MaterialEditingLibrary
    direct, fill, specular, exponent = portrait_response(name, spec)
    if spec.get("base_texture"):
        node = mel.create_material_expression(material, u.MaterialExpressionTextureSample, -1100, 10)
        node.set_editor_property("texture", textures[spec["base_texture"]])
        output = "RGB"
        # The film curve can crush dark hair to black. Lift the low values before shading.
        if exponent != 1.:
            lift = mel.create_material_expression(material, u.MaterialExpressionPower, -800, 10)
            lift.set_editor_property("const_exponent", exponent)
            if not mel.connect_material_expressions(node, output, lift, "Base"):
                raise RuntimeError("人物暗部层次未接入 " + name)
            node, output = lift, ""
    else:
        node = mel.create_material_expression(material, u.MaterialExpressionConstant3Vector, -890, 10)
        color = [value ** exponent for value in spec["base_color"]]
        node.set_editor_property("constant", u.LinearColor(*color, 1.))
        output = ""
    diffuse = mel.create_material_expression(material, u.MaterialExpressionMultiply, -550, 0)
    diffuse.set_editor_property("const_b", direct)
    if not mel.connect_material_expressions(node, output, diffuse, "A"):
        raise RuntimeError("人物底色未接入 " + name)
    if not mel.connect_material_property(diffuse, "", u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("人物漫反射未接入 " + name)
    # Compensate only the broad fill. Direct light and cast shadows still track each room.
    strength = mel.create_material_expression(material, u.MaterialExpressionMultiply, -550, 160)
    if name.endswith(HAIR_SUFFIXES):
        # Modulate the textured strands, so reflections follow the head as it turns.
        edge = mel.create_material_expression(material, u.MaterialExpressionFresnel, -1070, 410)
        edge.set_editor_property("exponent", 2.65)
        edge.set_editor_property("base_reflect_fraction", 0.0)
        glint = mel.create_material_expression(material, u.MaterialExpressionMultiply, -800, 410)
        glint.set_editor_property("const_b", 1.97 if name.endswith("_Hair") else 1.26)
        gain = mel.create_material_expression(material, u.MaterialExpressionAdd, -655, 335)
        gain.set_editor_property("const_b", fill)
        for start, end, pin in [(edge, glint, "A"), (glint, gain, "A"), (gain, strength, "B")]:
            if not mel.connect_material_expressions(start, "", end, pin):
                raise RuntimeError("发丝反光未接入 " + name)
    else:
        strength.set_editor_property("const_b", fill)
    bounce = mel.create_material_expression(material, u.MaterialExpressionEyeAdaptationInverse, -120, 160)
    inputs = mel.get_material_expression_input_names(bounce)
    if not mel.connect_material_expressions(node, output, strength, "A"):
        raise RuntimeError("人物补光缺少底色 " + name)
    adjusted = portrait_fill(u, material, name, strength)
    if not mel.connect_material_expressions(adjusted, "", bounce, str(inputs[0])):
        raise RuntimeError("人物补光未接入 " + name)
    if not mel.connect_material_property(bounce, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("人物补光未输出 " + name)
    return specular


def surface(u, folder, name, spec, textures):
    tools = u.AssetToolsHelpers.get_asset_tools()
    mel = u.MaterialEditingLibrary
    prop = u.MaterialProperty
    color = u.LinearColor(*spec["base_color"], 1.0)
    # The old plain fabrics were material instances, so use distinct packages for painted fabric.
    fabric = name.endswith(("_Cotton", "_Wool", "_Ivory"))
    asset_name = name + "_Painted" if fabric and spec.get("base_texture") else name
    path = folder + "/" + asset_name
    material = u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if fabric and not spec.get("base_texture"):
        parent = u.load_asset("/Game/Memory/Materials/Characters/M_CharacterCloth")
        if not material:
            material = tools.create_asset(name, folder, u.MaterialInstanceConstant,
                                          u.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(material, parent)
        if name.endswith(("_Cotton", "_Ivory")):
            neutral = u.load_asset("/Engine/EngineResources/WhiteSquareTexture")
            if not neutral or not mel.set_material_instance_texture_parameter_value(material, "BaseColor", neutral):
                raise RuntimeError("白色织物底色未设置 " + name)
        mel.set_material_instance_vector_parameter_value(material, "Tint", color)
        mel.set_material_instance_scalar_parameter_value(material, "FabricTile", 6.0)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            mel.update_material_instance(material)
    else:
        if not material:
            material = tools.create_asset(asset_name, folder, u.Material, u.MaterialFactoryNew())
        mel.delete_all_material_expressions(material)
        specular = portrait_color(u, material, name, spec, textures)
        for index, key in enumerate(("roughness", "metallic", "specular")):
            node = mel.create_material_expression(material, u.MaterialExpressionConstant, -310, 360 + index * 95)
            node.set_editor_property("r", specular if key == "specular" else float(spec[key]))
            if not mel.connect_material_property(node, "", getattr(prop, "MP_" + key.upper())):
                raise RuntimeError(path + " " + key)
        if name.endswith(HAIR_SUFFIXES + ("_Lashes", "_Brow", "_Brows")):
            material.set_editor_property("two_sided", True)
        mel.set_material_usage(material, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            mel.recompile_material(material)
    if not u.EditorAssetLibrary.save_loaded_asset(material, False):
        raise RuntimeError("材质保存失败 " + name)
    return material


def import_surfaces(u, directory, destination, specs):
    textures = {}
    for item in specs.values():
        source = item.get("base_texture")
        if not source or source in textures:
            continue
        texture, _ = import_file(u, directory / source, destination + "/Textures")
        if not isinstance(texture, u.Texture2D):
            raise TypeError(source)
        # Different mip levels on the face and neck reveal both UV seams in close-up.
        portrait = source.endswith(PORTRAIT_MAPS)
        if portrait or not texture.get_editor_property("srgb"):
            compression = u.TextureCompressionSettings
            texture.set_editor_property("compression_settings", compression.TC_BC7 if portrait else compression.TC_DEFAULT)
            texture.set_editor_property("srgb", True)
            texture.set_editor_property("never_stream", portrait)
            if not u.EditorAssetLibrary.save_loaded_asset(texture, False):
                raise RuntimeError("无法保存人物颜色贴图 " + source)
        textures[source] = texture
    return {name: surface(u, destination + "/Materials", name, spec, textures)
            for name, spec in specs.items()}


def import_hero(u, directory, identity):
    destination = HERO_ROOT + "/" + identity
    materials = import_surfaces(u, directory, destination, hero_spec(directory))
    compression = None
    result = {}
    for suffix in ("", "_Seat"):
        model = directory / f"SK_RW3_{identity}{suffix}.fbx"
        animated = model.is_file()
        if not animated:
            if suffix:
                continue
            model = directory / f"SM_RW3_{identity}.fbx"
        mesh, files = import_file(u, model, destination, animated)
        if animated:
            paths = u.EditorAssetLibrary.list_assets(destination, recursive=False)
            files = [p for p in paths if p.split("/")[-1].startswith(model.stem + "_")
                     and ("_Seat" in p) == bool(suffix)]
        clips = [u.load_asset(path) for path in files if u.EditorAssetLibrary.does_asset_exist(path)]
        loops = [asset for asset in clips if isinstance(asset, u.AnimSequence) and asset.get_play_length() > .5]
        if animated and not loops:
            raise ValueError(f"没有可播放动作 {model.stem} {files}")
        if animated:
            skeleton = mesh.get_editor_property("skeleton")
            if not skeleton or not u.EditorAssetLibrary.save_loaded_asset(skeleton, False):
                raise RuntimeError("无法保存骨架 " + model.stem)
            # Lin's short lid movements lose their closed pose with the default compressor.
            if identity == "Lin" and compression is None:
                compression = u.load_asset("/Engine/Animation/DefaultRecorderBoneCompression")
                if not compression:
                    raise RuntimeError("缺少女主眼睑动作压缩设置 " + model.stem)
            for clip in loops:
                # These loops are in place. Keep the centimetre scale of the bind pose on the root.
                clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
                clip.set_editor_property("force_root_lock", True)
                if compression is not None:
                    clip.set_editor_property("allow_frame_stripping", False)
                    clip.set_editor_property("bone_compression_settings", compression)
                if not u.EditorAssetLibrary.save_loaded_asset(clip, False):
                    raise RuntimeError("无法保存角色动作 " + clip.get_name())
        slots = list(mesh.get_editor_property("materials" if animated else "static_materials"))
        if not slots:
            raise ValueError("空材质槽 " + model.stem)
        for index, slot in enumerate(slots):
            key = str(slot.material_slot_name).split(".")[0]
            if key not in materials:
                key = str(slot.imported_material_slot_name).split(".")[0]
            if animated:
                slot.set_editor_property("material_interface", materials[key])
            else:
                mesh.set_material(index, materials[key])
        if animated:
            mesh.set_editor_property("materials", slots)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
            raise RuntimeError("人物保存失败 " + model.stem)
        bounds = mesh.get_bounds()
        u.log(f"RW3_MESH {model.stem} {bounds} {files}")
        result[identity + suffix] = {"path": mesh.get_path_name(), "slots": len(slots),
                                     "loop": loops[0].get_path_name() if loops else None}
    return result


def import_props(u, folder):
    from textbook_missing_sets import materials_for_mesh
    imported = []
    for source in sorted(folder.glob("SM_*.fbx")):
        mesh, _ = import_file(u, source, PROP_ROOT)
        slots = list(mesh.get_editor_property("static_materials"))
        for slot, path in materials_for_mesh(mesh).items():
            material = u.load_asset(path)
            if not material:
                raise FileNotFoundError(path)
            slots[slot].set_editor_property("material_interface", material)
        # Rebuilding the complete distance field after every single hull or sail slot is very costly.
        mesh.set_editor_property("static_materials", slots)
        body = mesh.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
            raise RuntimeError("道具保存失败 " + source.stem)
        imported.append(source.stem)
    if len(imported) != 105:
        raise FileNotFoundError(f"补充场景道具缺失，实际 {len(imported)} 件")
    return imported
