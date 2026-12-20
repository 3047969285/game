"""Import local, UV-mapped models into a separate playable book. No source images in the game."""
import json
import math

HERO_ROOT = "/Game/Memory/Portraits"
PROP_ROOT = "/Game/Memory/Props/Unit025"
HEROES = {"male": "Me2026", "female": "Lin"}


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


def surface(u, folder, name, spec, textures):
    tools = u.AssetToolsHelpers.get_asset_tools()
    mel = u.MaterialEditingLibrary
    prop = u.MaterialProperty
    color = u.LinearColor(*spec["base_color"], 1.0)
    path = folder + "/" + name
    material = u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if name.endswith(("_Cotton", "_Wool", "_Ivory")):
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
            material = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
        mel.delete_all_material_expressions(material)
        if spec.get("base_texture"):
            node = mel.create_material_expression(material, u.MaterialExpressionTextureSample, -460, 15)
            node.set_editor_property("texture", textures[spec["base_texture"]])
            output = "RGB"
        else:
            node = mel.create_material_expression(material, u.MaterialExpressionConstant3Vector, -460, 15)
            node.set_editor_property("constant", color)
            output = ""
        if not mel.connect_material_property(node, output, prop.MP_BASE_COLOR):
            raise RuntimeError(path)
        for index, key in enumerate(("roughness", "metallic", "specular")):
            node = mel.create_material_expression(material, u.MaterialExpressionConstant, -310, 260 + index * 95)
            node.set_editor_property("r", float(spec.get(key, .34)))
            if not mel.connect_material_property(node, "", getattr(prop, "MP_" + key.upper())):
                raise RuntimeError(path + " " + key)
        if name.endswith(("_Hair", "_Burgundy", "_Garnet", "_Merlot", "_Lashes", "_Brow", "_Brows")):
            material.set_editor_property("two_sided", True)
        mel.set_material_usage(material, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            mel.recompile_material(material)
    if not u.EditorAssetLibrary.save_loaded_asset(material, False):
        raise RuntimeError("材质保存失败 " + name)
    return material


def import_hero(u, directory, identity):
    destination = HERO_ROOT + "/" + identity
    specs = hero_spec(directory)
    textures = {}
    for item in specs.values():
        source = item.get("base_texture")
        if source and source not in textures:
            texture, _ = import_file(u, directory / source, destination + "/Textures")
            if not isinstance(texture, u.Texture2D):
                raise TypeError(source)
            textures[source] = texture
    materials = {name: surface(u, destination + "/Materials", name, spec, textures)
                 for name, spec in specs.items()}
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
            for clip in loops:
                # These loops are in place. Keep the centimetre scale of the bind pose on the root.
                clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
                clip.set_editor_property("force_root_lock", True)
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
