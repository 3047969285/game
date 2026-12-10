"""Connect the existing Unit 1 Blender exports to the actual game kit map."""
import json
import os
from pathlib import Path
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textbook_scene_contract import ROOT, read_unit, props_for

DEST = "/Game/Memory/Props/Unit01"
SOURCE = ROOT / "SourceArt/Props"
MAP = ROOT / "Content/Data/memory/kit_assets.json"
NEEDS_IMPORT_HERO = {
    "brochure_rack", "chalk_tray", "coupon_card", "device_box", "dish_rack",
    "duster", "griddle", "headphones", "keyboard", "payment_sign", "qr_sign",
    "queue_rope", "recipe_book", "sandwich_plate", "school_bag", "sink", "wifi_router",
}


def import_mesh(u, kit, tools, editor, destination=DEST):
    data = json.loads((SOURCE / f"SM_{kit}.materials.json").read_text())
    path = f"{destination}/SM_{kit}"
    task = u.AssetImportTask()
    task.filename = str(SOURCE / f"SM_{kit}.fbx")
    task.destination_path = destination
    task.destination_name = f"SM_{kit}"
    task.automated = True
    task.replace_existing = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    task.options = opts
    tools.import_asset_tasks([task])
    mesh = u.load_asset(path)
    if not isinstance(mesh, u.StaticMesh) or not task.imported_object_paths:
        raise RuntimeError(f"未导入静态网格：{path}")
    for index, slot in enumerate(mesh.static_materials):
        slot_name = str(slot.material_slot_name).split(".")[0]
        spec = data["materials"][slot_name]
        mesh.set_material(index, make_material(u, tools, editor, kit, slot_name, spec, destination))
    if not mesh.static_materials or not editor.save_loaded_asset(mesh, False):
        raise RuntimeError(f"无法保存道具：{path}")
    return path


def linear_color(u, value):
    channels = [int(value.removeprefix("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return u.LinearColor(*(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in channels), 1.0)


def make_material(u, tools, editor, kit, slot, spec, destination=DEST):
    mel = u.MaterialEditingLibrary
    name = f"M_{destination.rsplit('/', 1)[-1]}_{kit}_{slot}"
    path = f"{destination}/Materials/{name}"
    if editor.does_asset_exist(path):
        return u.load_asset(path)
    mat = tools.create_asset(name, f"{destination}/Materials", u.Material, u.MaterialFactoryNew())

    def vector(parameter, color, prop):
        node = mel.create_material_expression(mat, u.MaterialExpressionVectorParameter)
        node.set_editor_property("parameter_name", parameter)
        node.set_editor_property("default_value", linear_color(u, color))
        mel.connect_material_property(node, "RGB", prop)
        return node

    def scalar(parameter, value):
        node = mel.create_material_expression(mat, u.MaterialExpressionScalarParameter)
        node.set_editor_property("parameter_name", parameter)
        node.set_editor_property("default_value", value)
        return node

    mp = u.MaterialProperty
    vector("BaseColor", spec["color"], mp.MP_BASE_COLOR)
    for parameter, key, prop in (("Roughness", "roughness", mp.MP_ROUGHNESS),
                                  ("Metallic", "metallic", mp.MP_METALLIC)):
        mel.connect_material_property(scalar(parameter, spec[key]), "", prop)
    if spec["alpha"] < 1:
        mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        mel.connect_material_property(scalar("Opacity", spec["alpha"]), "", mp.MP_OPACITY)
    if spec["emission"]:
        emission = mel.create_material_expression(mat, u.MaterialExpressionVectorParameter)
        emission.set_editor_property("parameter_name", "EmissiveColor")
        emission.set_editor_property("default_value", linear_color(u, spec["emission"]))
        product = mel.create_material_expression(mat, u.MaterialExpressionMultiply)
        mel.connect_material_expressions(emission, "RGB", product, "A")
        mel.connect_material_expressions(scalar("EmissiveStrength", spec["emission_strength"]), "", product, "B")
        mel.connect_material_property(product, "", mp.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    if not editor.save_loaded_asset(mat, False):
        raise RuntimeError(f"无法保存材质：{path}")
    return mat


def main(u):
    from import_hero_props import SRC, master_pbr, master_screen, import_kit
    doc = json.loads(MAP.read_text())
    editor = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    kits = {p["kit"] for article in read_unit(1)["articles"]
            for scene in article["scenes"] for p in props_for(scene)
            if p["kit"] not in scene.get("room", {}).get("replaces", [])}
    for kit in sorted(kits):
        old = doc["kits"][kit]
        asset = old.get("asset")
        completed = old.get("unit01_source_scale") is not None
        imported = (asset or "").startswith(DEST + "/")
        recovered_hero = old.get("source") == "code_hero" and old.get("unit01_source_scale") is None
        manifest = Path(SRC) / f"SM_{kit}.hero.json"
        if completed:
            if asset and editor.does_asset_exist(asset):
                continue
            raise FileNotFoundError(asset)
        if asset and editor.does_asset_exist(asset) and not imported and kit != "board_table":
            if not recovered_hero or not manifest.is_file():
                continue
            if kit not in NEEDS_IMPORT_HERO:
                continue
        target = f"/Game/Memory/Props/Hero/SM_{kit}" if manifest.is_file() else f"{DEST}/SM_{kit}"
        if not editor.does_asset_exist(target):
            if manifest.is_file():
                if not import_kit(str(manifest), master_pbr(), master_screen()):
                    raise RuntimeError(f"贴图或材质槽缺失：{kit}")
            else:
                import_mesh(u, kit, tools, editor)
        mesh = u.load_asset(target)
        if not isinstance(mesh, u.StaticMesh) or any(mesh.get_material(i) is None for i in range(len(mesh.static_materials))):
            raise RuntimeError(f"道具材质未完整接入：{kit}")
        if manifest.is_file():
            size_m = json.loads(manifest.read_text())["size_m"]
        else:
            size_m = json.loads((SOURCE / f"SM_{kit}.materials.json").read_text())["dims_m"]
        box = mesh.get_bounding_box()
        measured_cm = max(box.max.x - box.min.x, box.max.y - box.min.y, box.max.z - box.min.z)
        scale = 100 * max(size_m) / measured_cm
        if not (0.90 <= scale <= 1.10 or 90 <= scale <= 110):
            raise ValueError(f"道具导入尺寸不符合 Blender 源文件：{kit} ({scale})")
        scale = 1.0 if scale < 2 else 100.0
        doc["kits"][kit] = {**old, "source": "code_hero" if manifest.is_file() else "code",
                            "asset": target, "scale": scale, "yaw_offset": 0, "materials": {},
                            "quality_verified": False, "unit01_source_scale": scale}
        u.log(f"已接入第一单元道具 {kit}：{target}，厘米换算 {scale}")
    pending = MAP.with_suffix(".json.tmp")
    pending.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    pending.replace(MAP)


if __name__ == "__main__":
    try:
        import unreal
        main(unreal)
        print("WQ_U01_PROP_IMPORT_DONE", flush=True)
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)
    os._exit(0)
