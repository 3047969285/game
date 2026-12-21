"""Build the realistic edition from untouched maps, using the campaign's own game module."""
import json
import os
from pathlib import Path
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rw3_art import HEROES, fix_scanned_furniture, import_hero, import_props
from rw3_cast import stage_leads
from rw3_campus import import_campus
from rw3_bay_materials import DISTRICT, SITES, import_collection
from rw3_district import Quarter
from rw3_physical_sets import LAYOUTS, furnish
from rw3_environments import MARKER, SetBuilder, actor_groups, envelope, finish_lens, spawn_dressing
from textbook_reference_audit import require_references
from textbook_scene_contract import ROOT, level_path, read_unit, world_cm


def dress_opening(u, eas):
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    stage = SetBuilder(u, eas)
    scene = {"id": "opening2090", "origin": [0, 0, 0]}
    if not any(a.actor_has_tag("opening_memory_anchor") for a in actors.values()):
        raise ValueError("序幕缺少相册锚点")
    for i, x in enumerate((-2.79, -1.4, 0., 1.4, 2.79)):
        stage.panel(scene, {"name": f"jamb_{i}", "pos": (x, -3.18, 1.7), "size": (.052, .11, 1.7),
                            "tags": ["trim"], "material": "wood_floor"})
    for i, z in enumerate((.85, 2.27, 2.54)):
        stage.panel(scene, {"name": f"rail_{i}", "pos": (0., -3.18, z), "size": (5.68, .14, .052),
                            "tags": ["trim"], "material": "wood_floor"})
    stage.panel(scene, {"name": "ledge", "pos": (0., -3.05, .85), "size": (5.82, .45, .055),
                        "tags": ["trim"], "material": "marble"})
    stage.panel(scene, {"name": "glass", "pos": (0., -3.23, 1.7), "size": (5.6, .012, 1.69),
                        "tags": ["glass"], "material": "GLASS"})
    objects = [("tea_set_01", [2.72, -.7, .603], .23, -24),
               ("standing_picture_frame_01", [1.02, -2.06, .769], .215, 12),
               ("stationery_supplies", [1.61, -1.712, .771], .148, 25),
               ("ceramic_vase_01", [-1.92, -3.05, .881], .326, 12),
               ("alarm_clock_01", [2.41, -3., .881], .197, 22)]
    items = [{"id": "keepsake_" + str(i), "model": model, "pos": pos, "size": size, "yaw": yaw}
             for i, (model, pos, size, yaw) in enumerate(objects)]
    scene["room"] = {"height": 3., "dressing": items}
    detail = spawn_dressing(u, stage.spawn, scene, world_cm)
    if detail["missing"]:
        raise FileNotFoundError(detail["missing"])
    for key, width, height, power in (("Task", 23., 15., 390.), ("Window", 410., 146., 2100.),
                                      ("Fill", 230., 202., 340.)):
        comp = actors["Opening_Light" + key].light_component
        comp.set_editor_property("source_width", width)
        comp.set_editor_property("source_height", height)
        comp.set_intensity(power)
    finish_lens(actors["Opening_Exposure"])
    return {"keepsakes": len(detail["spawned"]), "window_parts": 10}


def dress_book_map(u, eas, data, article, catalog, mapping):
    from textbook_missing_sets import cast_for, dress_article
    report = {"level": article["level"], "scenes": []}
    if data["unit"] in (2, 5):
        report["recovery"] = dress_article(u, eas, data, article)
        if report["recovery"]["missing_kits"] or report["recovery"]["unstaged_roles"]:
            raise ValueError("布景或角色不完整 " + article["level"])
    stage = SetBuilder(u, eas)
    groups = actor_groups(eas.get_all_level_actors())
    coastal = u.EditorAssetLibrary.does_asset_exist(DISTRICT + "M_BaySky")
    for scene in article["scenes"]:
        sid = scene["id"]
        actors = groups[sid]
        if not actors:
            raise RuntimeError("地图没有对应场景 " + sid)
        if data["unit"] in (2, 5):
            scene = {**scene, "people": list(cast_for(scene))}
        cast = stage_leads(u, eas, scene, actors, catalog)
        if sid == "u02a_s8":
            stage.museum_caption(scene, actors)
        stage.finish_hair(actors)
        room = envelope(scene)
        pieces = stage.architecture(scene, actors, room) if room else 0
        props = stage.decorate(scene, room)
        stage.daylight(scene, actors, room, mapping)
        physical = 0
        if sid in LAYOUTS:
            actors = actor_groups(eas.get_all_level_actors())[sid]
            physical = furnish(stage, scene, actors)
        backdrop = 0
        if coastal:
            current = actor_groups(eas.get_all_level_actors())[sid]
            backdrop = Quarter(stage, scene, current).dress()
        report["scenes"].append({"scene": sid, "leads": cast, "architecture": pieces,
                                 "props": props, "physical": physical, "district": backdrop})
    return report


def load_and_save(u, levels, eas, package, build):
    if not levels.load_level(package):
        raise RuntimeError("关卡未加载 " + package)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world.get_path_name().split(".")[0] != package:
        raise RuntimeError("UE 当前关卡不匹配 " + package)
    if any(actor.actor_has_tag(MARKER) for actor in eas.get_all_level_actors()):
        raise RuntimeError("请从原关卡的独立副本开始，避免重复布置 " + package)
    result = build()
    if not levels.save_current_level():
        raise RuntimeError("关卡未保存 " + package)
    u.log("RW3_MAP_SAVED " + package)
    return result


def build_edition(u, project, delivery):
    valid = {"heroes", "props", "surfaces", "opening", "campus", "district"} | {f"L_U0{i}_{s}" for i in range(1, 7) for s in "ABC"}
    if not delivery or set(delivery) - valid or len(delivery) != len(set(delivery)):
        raise ValueError("构建目标无效或重复")
    assets = Path(os.environ["WQ_DRESS_DIR"]).resolve(strict=True)
    if project.samefile(ROOT) or (project / "Content").is_symlink() or (project / "Content").samefile(ROOT / "Content"):
        raise RuntimeError("只允许写入独立工程的专属 Content")
    if not (project / "Saved/RW3Reality.local").is_file():
        raise RuntimeError("缺少本机独立工程标记")
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    reports = project / "Saved/Realism"
    reports.mkdir(exist_ok=True)
    if "surfaces" in delivery:
        paths = fix_scanned_furniture(u)
        (reports / "surfaces.json").write_text(json.dumps(paths, indent=2))
        u.log("RW3_SURFACES " + str(len(paths)))
    if "campus" in delivery:
        import_campus(u, assets / "campus")
    if "district" in delivery:
        for group in SITES:
            import_collection(u, assets / "campus", group)
    if "heroes" in delivery:
        catalog = {}
        for folder, identity in HEROES.items():
            version = f"{folder}/Sheet"
            source = assets / os.environ.get("RW3_" + folder.upper(), version)
            catalog.update(import_hero(u, source, identity))
        for name, entry in catalog.items():
            entry["rotation"] = float(os.environ.get("RW3_YAW_" + name.upper(), "0"))
        (reports / "cast.json").write_text(json.dumps(catalog, indent=2))
        u.log("RW3_CAST " + str(list(catalog)))
    if "props" in delivery:
        props = import_props(u, assets / "sets/Props")
        (reports / "props.json").write_text(json.dumps(props, indent=2))
        u.log("RW3_PROPS " + str(len(props)))
    if "opening" in delivery:
        result = load_and_save(u, levels, eas, "/Game/Maps/L_Opening2090", lambda: dress_opening(u, eas))
        (reports / "opening.json").write_text(json.dumps(result, indent=2))
    if any(s.startswith("L_U") for s in delivery):
        catalog = json.loads((reports / "cast.json").read_text())
        mapping = json.loads((project / "Content/Data/memory/kit_assets.json").read_text())
        for level in [s for s in delivery if s.startswith("L_U")]:
            data = read_unit(int(level[3:5]))
            article = next(a for a in data["articles"] if a["level"] == level)
            require_references(data, article["section"])
            package = level_path(data, article)
            result = load_and_save(u, levels, eas, package,
                                   lambda: dress_book_map(u, eas, data, article, catalog, mapping))
            (reports / (level + ".json")).write_text(json.dumps(result, indent=2))
            u.SystemLibrary.collect_garbage()
    u.log("RW3_EDITION_DONE " + " ".join(delivery))


if __name__ == "__main__":
    import unreal
    try:
        target = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
        build_edition(unreal, target, os.environ["RW3_BUILD"].split(","))
    except Exception:
        unreal.log_error("RW3_FAILURE " + traceback.format_exc())
        sys.stderr.flush()
        os._exit(1)
