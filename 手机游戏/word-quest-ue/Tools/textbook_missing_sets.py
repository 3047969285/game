"""Dress the loaded Unit 2 / 5 learning map. The caller owns import, saving and editor lifetime.

Coordinates are local metres. Scene/prop/actor identities, words and time layers
belong to the textbook. A new asset must be imported before it can be used.
"""
import json
import math

if __package__:
    from . import textbook_character_staging as staging
    from .textbook_scene_contract import ROOT, article_source_tag, prop_tags, props_for, world_cm
else:
    import textbook_character_staging as staging
    from textbook_scene_contract import ROOT, article_source_tag, prop_tags, props_for, world_cm

LIBRARY = "/Game/Memory/Props/Unit025/SM_"
MARKER = "unit025_dressing"
ARCH = "/Game/Memory/Materials/Arch/MI_Arch_"
BOX = "/Game/Memory/Props/Hero/SM_arch_box"
SLOT_MATERIALS = {
    "oak": "Hero/Materials/MI_home_desk_oak",
    "wood": "Hero/Materials/MI_chess_set_walnut",
    "rope": "Unit03/Materials/M_Unit03_hay_bale_M_straw_1",
    "red": "Materials/MI_newsstand_M_awning_red",
    "brass": "Hero/Materials/MI_reading_table_brass",
    "iron": "Hero/Materials/MI_headphones_dark",
    "steel": "Hero/Materials/MI_sink_steel",
    "chrome": "Materials/MI_office_chair_M_chrome",
    "ebony": "Hero/Materials/MI_chess_set_ebony",
    "screen": "Unit01/Materials/M_Unit01_cockpit_console_M_console_screen",
    "ink": "Unit03/Materials/M_Unit03_departure_board_M_midnight_ink",
    "white": "Materials/MI_kitchen_counter_M_cabinet_paint",
    "linen": "Hero/Materials/MI_curtains_linen",
    "wine": "Materials/MI_chair_M_chair_pad",
    "glow": "Hero/Materials/MI_floor_lamp_diffuser",
    "sea": "Unit03/Materials/M_Unit03_globe_M_globe_ocean",
    "plaster": ARCH + "plaster_warm",
    "sand": "Unit03/Materials/M_Unit03_trail_path_M_packed_gravel",
    "stone": ARCH + "concrete",
    "lunar": ARCH + "concrete",
    "rust": "Unit03/Materials/M_Unit03_village_house_M_clay_tiles",
    "brick": ARCH + "brick_red",
    "blue": "Materials/MI_library_shelf_M_book1",
    "glass": "Materials/MI_jar_M_jar_glass",
    "green": "Materials/MI_library_shelf_M_book2",
    "leather": "Hero/Materials/MI_headphones_leather",
    "leaf": "Materials/MI_brochure_rack_M_brochure_green",
    "amber": "Materials/MI_newsstand_M_mag_orange",
    "rubber": "Hero/Materials/MI_monitor_rubber",
    "teal": "Materials/MI_book_M_cover_teal",
}


def materials_for_mesh(mesh):
    """Return component/mesh overrides by the imported FBX slot name, independent of order."""
    result = {}
    for index, slot in enumerate(mesh.static_materials):
        key = str(slot.material_slot_name).split(".")[0].lower()
        if not key.startswith("wq_"):
            key = str(slot.imported_material_slot_name).split(".")[0].lower()
        if not key.startswith("wq_") or key[3:] not in SLOT_MATERIALS:
            raise ValueError(f"无法识别的材质槽 {mesh.get_name()} / {key}")
        path = SLOT_MATERIALS[key[3:]]
        result[index] = path if path.startswith("/") else "/Game/Memory/Props/" + path
    if not result:
        raise ValueError("网格缺少材质槽 " + mesh.get_name())
    return result


# Casting uses existing supporting performers. No celebrity likenesses or imported likeness data.
ROLES = {
    "me2026": "me",
    "paul": """elder_1 zheng_he grandfather worker_1 visitor_1 director soldier_1 teacher publisher
        robby guide mei_father critic_1 dan_1 chaplin officer_1 instructor trainer ground_crew_1
        yang_liwei zhai_zhigang liu_wang jing_haipeng poet soviet_engineer engineer_us engineer_2007
        engineer_relay scientist_intl student_a scientist_cn engineer_launch engineer_mars signer_cn
        astronomer_ancient citizen_1 parent_then parent_now""",
    "maria": """elder_2 foreign_ruler_2 visitor_2 audrey audrey_field audrey_bed audrey_child
        audrey_child_b student_1 assistant critic_2 dan_2 trainee_1 astronaut_rest engineer_2
        wang_yaping child_bench engineer_board engineer_now_2 scientist_jp expert_intl visitor
        student_b signer_ru astronomer_now citizen_2""",
    "jason": """journalist sailor_1 father worker_2 foreign_ruler_1 crew_1 soldier_2 producer
        audience_1 son_1 designer student_2 mei_lanfang performer dan_3 clerk_1 officer_2 trainee_2
        astronaut_suited ground_crew_2 liu_boming engineer_1 child_look poet_standing apollo_crew_1
        engineer_now_1 engineer_ussr engineer_2013 scientist_in aide citizen_3""",
    "jack": """sailor_2 zheng_he_boy emperor local_host audience_2 son_2 child_1 child_2 mei_child
        dan_4 voter_1 voter_2 technician pupil_1 pupil_2 pupil_3 astronaut_centrifuge chinese_american
        child_swing child_run engineer_desk apollo_crew_2 apollo_crew_3 child_then child_now citizen_4""",
}
CAST = {role: cid for cid, roles in ROLES.items() for role in roles.split()}
CAST_LOCAL = {
    "u02a_s5": {"emperor": "jason", "sailor_1": "maria"},
    "u02a_s6": {"local_host": "jason"},
    "u02a_s7": {"soldier_1": "maria", "worker_1": "jason"},
    "u02a_s8": {"guide": "jason"},
    "u02b_s6": {"child_2": "jason"},
    "u02c_s2": {"teacher": "jason", "mei_father": "maria"},
    "u02c_s4": {"voter_1": "paul", "voter_2": "maria"},
    "u02c_s6": {"officer_2": "jack"},
    "u05a_s1": {"pupil_2": "jason", "pupil_3": "maria"},
    "u05a_s4": {"ground_crew_1": "maria"},
    "u05a_s8": {"child_run": "paul"},
    "u05b_s3": {"apollo_crew_3": "maria"},
}
POSES = {
    "stand_look_up": "stand_upward", "sit_talk": "sit_converse", "sit_watch": "sit_screen_level",
    "sit_listen": "sit_attentive_left", "sit_look_up": "sit_upward", "sit_drive": "sit_screen_level",
}
# The authored yaw describes a rightward turn from local +Y. In UE a performer
# facing +Y turns toward +X with a negative world yaw.
FACING = {
    "u02a_s5": {"zheng_he": 61, "emperor": -118},
    "u02a_s6": {"foreign_ruler_1": -24, "foreign_ruler_2": 24},
    "u02a_s8": {"guide": 168, "visitor_1": -47, "visitor_2": 47},
    "u02b_s1": {"director": 59, "audrey": -119},
    "u02b_s3": {"teacher": -75, "audrey": 106, "producer": 18},
    "u02b_s4": {"director": 87, "audrey": -99},
    "u02b_s6": {"audrey_field": 19, "child_1": -164},
    "u02b_s7": {"designer": 44},
    "u02b_s8": {"guide": 107},
    "u02c_s2": {"mei_child": 180, "mei_father": -32, "grandfather": -25},
    "u02c_s3": {"performer": 180, "critic_1": -73, "critic_2": 74},
    "u02c_s4": {f"dan_{i}": 180 for i in range(1, 5)},
    "u02c_s5": {"mei_lanfang": -90, "chaplin": 90, "technician": 152},
    "u05a_s1": {"teacher": 144},
    "u05a_s3": {"trainer": -45},
    "u05a_s5": {"zhai_zhigang": -35, "liu_boming": 38},
    "u05a_s7": {"yang_liwei": -90, "chinese_american": 90},
    "u05b_s7": {"scientist_intl": 174, "me": -42},
    "u05c_s3": {"engineer_2": -37},
    "u05c_s8": {"citizen_1": -64, "citizen_3": 58},
}
SEAT_FOR = {
    "u02a_s3": {"zheng_he_boy"}, "u02a_s6": {"foreign_ruler_1", "foreign_ruler_2", "zheng_he"},
    "u02b_s2": {"audrey_child_b"}, "u02b_s6": {"child_1"},
    "u02c_s2": {"mei_father", "grandfather"}, "u02c_s6": {"officer_1"},
    "u05a_s1": {"pupil_1", "pupil_2", "pupil_3"},
    "u05a_s3": {"astronaut_centrifuge"}, "u05a_s4": {"yang_liwei"},
}
POSITIONS = {
    ("u02a_s8", "guide"): (1.68, 4.95, 0.),
    ("u02b_s7", "audrey_bed"): (6, 1.43, .13),
    ("u05a_s8", "child_swing"): (-6.5, -2., 0.),
    ("u05a_s4", "ground_crew_1"): (-4, -9, 1.2),
    ("u05a_s4", "ground_crew_2"): (1, -9, 1.2),
    ("u05b_s8", "me"): (0, -2.45, .8),
    ("u05c_s2", "engineer_launch"): (-6, -9, 1.2),
    ("u05c_s2", "me"): (2, -11.25, 1.2),
}
FLOOR = {
    "u02a": ("pavement", "concrete", "wood_floor", "grass", "pavement", "pavement", "concrete", "marble"),
    "u02b": ("wood_floor", "pavement", "wood_floor", "carpet", "grass", "concrete", "wood_floor", "marble"),
    "u02c": ("wood_floor", "wood_floor", "carpet", "wood_floor", "wood_floor", "marble"),
    "u05a": ("wood_floor", "wood_floor", "concrete", "concrete", "concrete", "concrete", "asphalt", "grass"),
    "u05b": ("concrete", "pavement", "concrete", "carpet", "concrete", "concrete", "marble", "concrete"),
    "u05c": ("marble", "concrete", "concrete", "carpet", "grass", "pavement", "wood_floor", "pavement"),
}
# Width, depth and height for a fitted mesh use its unrotated local axes.
REUSE = {
    "porcelain_vase": "ceramic_vase_01", "dense_trees": "tree_small_02",
    "portrait_frame": "hanging_picture_frame_01", "flower_bed": "tulip_bed",
    "bed": "motel_bed", "relief_tent": "base_camp_tent", "food_crate": "plastic_crate_01",
    "chart_table": "reading_table", "globe_model": "globe", "dressing_table": "home_desk",
    "medal_box": "keepsake_box", "straw_bed": "hay_bale",
    "mission_console": "cockpit_console", "control_console": "cockpit_console",
    "lighting_desk": "cockpit_console", "poster_board": "notice_board",
}
FINISH = {
    "stage_riser": "wood_floor", "stage_platform_small": "wood_floor", "stage_platform": "wood_floor",
    "garden_plot": "grass", "launch_pad": "concrete", "observatory_deck": "pavement",
    "ancient_platform": "brick_grey", "cellar_wall": "brick_grey", "quay": "wood_floor",
    "bulkhead_wall": "wood_floor",
}


def cast_for(scene):
    sid = scene["id"]
    for person in scene["people"]:
        role = person["role"]
        cid = CAST_LOCAL.get(sid, {}).get(role, CAST.get(role))
        if not cid or cid in staging.ASSEMBLED_HERO_BLUEPRINTS and role != "me":
            raise ValueError("缺少明确演员归属 " + sid + "/" + role)
        pose = POSES.get(person["pose"], staging.POSE_ALIAS.get(person["pose"], person["pose"]))
        yield {**person, "character": cid, "pose": pose, "requested_pose": person["pose"],
               "yaw": FACING.get(sid, {}).get(role, -person.get("yaw", 0)),
               "pos": POSITIONS.get((sid, role), person["pos"])}


def _asset(u, cache, path):
    if path not in cache:
        if not u.EditorAssetLibrary.does_asset_exist(path):
            raise FileNotFoundError(path)
        obj = u.load_asset(path)
        if obj is None:
            raise RuntimeError("加载失败 " + path)
        cache[path] = obj
    return cache[path]


def _place(u, actor, scene, pos, yaw, mesh, size):
    bb = mesh.get_bounding_box()
    spans = [getattr(bb.max, a) - getattr(bb.min, a) for a in "xyz"]
    if not all(math.isfinite(v) and v > .00001 for v in spans):
        raise ValueError("无效网格包围盒 " + mesh.get_name())
    if isinstance(size, (float, int)):
        scale = [size * 100 / max(spans)] * 3
    elif size:
        scale = [value * 100 / extent for value, extent in zip(size, spans)]
    else:
        scale = [1., 1., 1.]
    location = world_cm(scene, pos)
    # Authored FBXs have a physical pivot (e.g. tower foot, waterline).
    # Scans often have a displaced origin, so fit around their rotated bounds.
    if size:
        cx = (bb.min.x + bb.max.x) * .5 * scale[0]
        cy = (bb.min.y + bb.max.y) * .5 * scale[1]
        angle = math.radians(yaw)
        location[0] -= cx * math.cos(angle) - cy * math.sin(angle)
        location[1] -= cx * math.sin(angle) + cy * math.cos(angle)
        location[2] -= bb.min.z * scale[2]
    actor.set_actor_rotation(u.Rotator(yaw=yaw), False)
    actor.set_actor_scale3d(u.Vector(*scale))
    actor.set_actor_location(u.Vector(*location), False, True)


def _mesh_actor(ctx, scene, label, tags, path, pos, yaw=0, size=None, material=None):
    u, eas, cache = ctx
    mesh = _asset(u, cache, path)
    if not isinstance(mesh, u.StaticMesh):
        raise TypeError("不是静态网格 " + path)
    overrides = {}
    if material:
        overrides[0] = _asset(u, cache, material)
    elif path.startswith(LIBRARY):
        overrides = {slot: _asset(u, cache, mat) for slot, mat in materials_for_mesh(mesh).items()}
    actor = eas.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*world_cm(scene, pos)))
    try:
        actor.set_actor_label(label)
        values = list(dict.fromkeys(["textbook_generated", MARKER, "set:" + scene["id"], *tags]))
        actor.set_editor_property("tags", [u.Name(tag) for tag in values])
        comp = actor.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(mesh)
        for slot, override in overrides.items():
            comp.set_material(slot, override)
        if any(tag in ("kit:stage_platform", "kit:stage_riser", "kit:stage_platform_small", "kit:quay",
                       "kit:launch_pad", "kit:observatory_deck", "kit:ancient_platform") for tag in tags):
            comp.set_collision_profile_name("BlockAll")
        elif any(tag.startswith("word:") for tag in tags):
            # A saved BlockAll profile overrides per-channel responses the next time the map loads.
            comp.set_collision_profile_name("Custom")
            comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
            comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
            comp.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
        else:
            comp.set_collision_profile_name("NoCollision")
        _place(u, actor, scene, pos, yaw, mesh, size)
    except Exception:
        eas.destroy_actor(actor)
        raise
    return actor


def _stage(ctx, scene, person, index):
    u, eas, cache = ctx
    name, cid, role = scene["id"], person["character"], person["role"]
    hero = cid in staging.ASSEMBLED_HERO_BLUEPRINTS
    path = (staging.ASSEMBLED_HERO_BLUEPRINTS if hero else staging.OFFLINE_DAY_CAST_BLUEPRINTS)[cid]
    if path not in cache:
        cls = u.load_class(None, path + "." + path.split("/")[-1] + "_C")
        if not cls:
            raise FileNotFoundError(path)
        cache[path] = cls
    loc = u.Vector(*world_cm(scene, person["pos"]))
    actor = eas.spawn_actor_from_class(cache[path], loc)
    try:
        actor.set_actor_label(f"ACTOR_{name}_{index:02d}_{role}")
        values = staging.person_tags(scene, person, cid, "AssembledHeroBP" if hero else "BP")
        values = [tag for tag in values if not tag.startswith("needs_pose:")]
        values.extend([MARKER, "direction:" + person["requested_pose"]])
        actor.set_editor_property("tags", [u.Name(tag) for tag in values])
        if not hero:
            staging._apply_authored_wardrobe(u, actor, cid)
        staging._apply_pose(u, actor, person["pose"])
        actor.set_actor_rotation(u.Rotator(yaw=person["yaw"]), False)
        actor.set_actor_location(loc, False, True)
        if role in SEAT_FOR.get(name, set()):
            cockpit = person["requested_pose"] == "sit_drive"
            mesh = "/Game/Memory/Props/SM_" + ("office_chair" if cockpit else "chair")
            dims = (.59, .58, 1.055) if cockpit else (.48, .5, .844)
            _mesh_actor(ctx, scene, "SEAT_" + name + "_" + role,
                        ["seat_for:" + role, "layer:" + person["layer"]], mesh,
                        person["pos"], person["yaw"] + (180 if cockpit else 0), dims)
    except Exception:
        eas.destroy_actor(actor)
        raise
    return {"role": role, "character": cid, "pose": person["pose"], "requested_pose": person["requested_pose"]}


FLAG_SCENES = {
    "u05a_s5": ("cn",), "u05a_s8": ("cn",),
    "u05b_s4": ("us", "su", "jp", "cn", "in"),
    "u05b_s7": ("se", "de", "nl", "sa"),
    "u05c_s4": ("cn", "ru"), "u05c_s8": ("cn", "ru", "de", "se", "nl"),
}

# FBX maps Blender +Y to UE -Y. These models were built facing Blender -Y.
# Turn the open side toward the cameras, as in import_unit03_props.
FRONT_FACING = frozenset("""
    unicef_banner film_poster occupation_banner quote_wall troupe_banner name_placard opera_poster
    mission_board poem_scroll national_flag ballot_box instrument_box spacecraft_cabin spacecraft_hatch
    porthole satellite_dish radio_telescope makeup_mirror vanity_bulbs spotlight_rig film_camera
    stage_podium podium relief_truck museum_hall training_tank spacesuit centrifuge lunar_lander
    lunar_rover mars_rover moon_disc jade_rabbit treasure_ship caravel_ship supply_ship patrol_boat
    lunar_base moon_outpost biosphere_canister sample_canister chang_e1_orbiter mars_orbiter
    relay_satellite gnomon_pillar smokestack award_statue telescope
""".split())


def _restore_prop(ctx, scene, prop, index, catalog):
    u, _, _ = ctx
    kit, sid = prop["kit"], scene["id"]
    path, size, material = LIBRARY + kit, None, None
    yaw = prop.get("yaw", 0)
    pos = prop["pos"]
    if kit == "stone_hut":
        # Keep the path from the village camera to the interview open.
        pos = (pos[0], 3.52 + abs(pos[0]) * .12, 0)
    elif kit == "bulkhead_wall" and pos[0] < -5:
        pos = (8.75, pos[1], 0)
    elif kit == "national_flag":
        ordinal = sum(p["kit"] == kit for p in scene["props"][:index])
        code = FLAG_SCENES[sid][ordinal]
        path = LIBRARY + ("instrument_sa" if code == "sa" else "flag_" + code)
    elif kit == "treasure_ship_model":
        path, size, yaw = LIBRARY + "treasure_ship", 3., 90
        pos = (pos[0], pos[1], .62)
    elif kit == "wrecked_junk":
        yaw = 84
    elif kit == "relief_truck":
        pos = (9.4, -2.2, 0)
    elif kit == "mission_board" and sid == "u05b_s2":
        pos = (1.8, 2.76, 1)
    if not u.EditorAssetLibrary.does_asset_exist(path):
        if kit in FINISH:
            path, size, material = BOX, prop["size"], ARCH + FINISH[kit]
        elif kit in REUSE:
            key = REUSE[kit]
            spec = catalog["kits"].get(key, {})
            path = spec.get("asset") or catalog["clutter_imported"].get(key)
            yaw += spec.get("yaw_offset", 0)
            size = max(prop["size"]) if key in catalog["clutter_imported"] else prop["size"]
        else:
            return None
    if kit == "chart_table" and path != LIBRARY + kit:
        path = "/Game/Memory/Props/SM_reading_table"
    if kit == "portrait_frame":
        pos = [pos[0], 2.85, pos[2]]
    if kit == "launch_tower" and sid == "u05c_s2":
        yaw += 180
    if path.startswith(LIBRARY) and kit in FRONT_FACING:
        yaw += 180
    if kit in ("sea_water", "moon_surface", "mars_surface", "sand_beach"):
        pos = [pos[0], pos[1], .012]
    if kit == "sea_water":
        pos[2] = .193
    if sid == "u05b_s1":
        # Centre the flat portion beneath the cabin. The raised perimeter belongs beyond the lander.
        if kit == "moon_surface":
            pos = (0., -4., -.074)
        elif kit == "crater_rim":
            pos = (8.0, 5.2, .01)
        elif kit == "meteorite":
            pos = (-8.5, .9, .01)
    if kit == "launch_pad":
        size = (34, 24, 1.2) if sid == "u05c_s2" else size
    if kit == "globe_model":
        size = prop["size"][2]
    return _mesh_actor(ctx, scene, f"PROP_{sid}_{index:03d}_{kit}", prop_tags(scene, prop, index),
                       path, pos, yaw, size, material)


def _ground(ctx, scene, selected):
    u, _, cache = ctx
    sid = scene["id"]
    floor = next((a for a in selected if a.get_actor_label() == "FLOOR_" + sid), None)
    if floor is None or not floor.actor_has_tag("textbook_generated"):
        raise RuntimeError("关卡缺少原有地面 " + sid)
    finish = FLOOR[sid[:4]][int(sid.rsplit("s", 1)[1]) - 1]
    comp = floor.static_mesh_component
    mat = _asset(u, cache, ARCH + finish)
    floor.modify()
    comp.modify()
    comp.set_material(0, mat)
    depth = 2 * max([50] + [abs(shot["pos"][1]) + 7 for shot in scene["shots"]])
    floor.set_actor_scale3d(u.Vector(55, depth, .2))
    floor.set_actor_location(u.Vector(*world_cm(scene, [0, 0, -.104])), False, True)
    return finish


# Keep single-piece seats where the scan was split across several independent assets.
# For the two-seater swing the origin is between, not on, the two seat planks.
SUPPORT_MESHES = {
    "chair": ("SM_chair", (.475, .5, .838)), "office_chair": ("SM_office_chair", (.59, .58, 1.055)),
    "board_table": ("Unit01/SM_board_table", (5., 1.4, .75)),
    "sofa": ("SM_sofa", (2.05, .9, .757)), "office_desk": ("SM_office_desk", (1.4, .75, .75)),
    "photo_album": ("SM_photo_album", (.30, .24, .05)),
    "document_stack": ("SM_document_stack", (.22, .30, .04)), "notebook": ("SM_notebook", (.18, .24, .015)),
}
REPOSITION = {
    ("u05a_s8", "school_bag"): (4.54, -2., .464), ("u05b_s8", "notebook"): (2.01, -1.8, 1.264),
    ("u05a_s7", "storefront"): (17., 2.6, 0),
}
DETAILS = {
    "u02a_s1": (("sea_water", 0, 25.4, .007, (54, 43, .19), 0, "always"),
                ("tree_small_02", -5.8, .2, 0, 4.65, 30, "now"),
                ("tree_small_02", 5.67, .4, 0, 5.34, -39, "now"),
                ("shrub_01", 4.6, -.48, 0, 1.37, 25, "now")),
    "u02a_s5": (("sea_water", 0, -23, .009, (54, 46, .18), 0, "always"),
                ("cargo_crate", -2.25, 1.5, 1.17, .72, 5, "always")),
    "u02a_s6": (("sea_water", 13, -23, .009, (28, 46, .18), 0, "always"),
                ("plastic_crate_01", -10.8, 5.4, 0, .76, -18, "always"),
                ("tree_small_02", 14.2, 6.8, 0, 5.43, 0, "always")),
    "u02a_s8": (("marble", 0, 6.5, 0, (3.36, 1.38, .61), 0, "now"),),
    "u02b_s2": (("cardboard_box_01", 4.3, 1.65, 0, .83, -9, "always"),
                ("street_lamp_01", -8.67, 4.76, 0, 4.51, 75, "always")),
    "u02b_s5": (("tree_small_02", 5.72, 4.1, 0, 5.69, 31, "always"),
                ("tree_small_02", -6.22, 2.65, 0, 5.11, -71, "always"),
                ("shrub_01", 5.08, 4.94, 0, 1.93, -25, "always"),
                ("shrub_01", 3.39, 5.53, 0, 1.57, 9, "always")),
    "u02b_s6": (("cardboard_box_01", 3.67, 2.13, 0, .74, 8, "always"),
                ("plastic_crate_01", 9.71, 2.18, 0, .63, 12, "always")),
    "u05a_s7": (("street_lamp_01", 13.77, 2.17, 0, 4.72, -36, "always"),
                ("planter_box_01", 19.78, .8, 0, 1.81, 0, "always")),
    "u05a_s8": (("tree_small_02", -8.6, 3.37, 0, 5.75, 26, "always"),
                ("tree_small_02", 7.95, 4.13, 0, 5.13, -35, "always")),
    "u05b_s2": (("plaster", 0, 3.17, 0, (6, .18, 3), 0, "now"),),
    "u05c_s4": (("plaster", 0, 4.42, 0, (8.42, .2, 3.21), 0, "always"),),
    "u05c_s8": (("planter_box_01", 4.91, 2, 0, 1.62, -15, "always"),
                ("planter_box_01", -4.91, 2, 0, 1.62, 16, "always")),
}


def _align_support(ctx, scene, actor, prop):
    u, _, cache = ctx
    sid, kit = scene["id"], prop["kit"]
    if not actor.actor_has_tag("textbook_generated") or actor.actor_has_tag(MARKER):
        return
    key = sid, kit
    if key not in REPOSITION and kit not in SUPPORT_MESHES and kit not in ("armchair", "bench", "student_desk"):
        return
    pos = REPOSITION.get(key, prop["pos"])
    yaw = -prop["yaw"]
    actor.modify()
    component = actor.static_mesh_component
    component.modify()
    if kit in SUPPORT_MESHES:
        suffix, size = SUPPORT_MESHES[kit]
        mesh = _asset(u, cache, "/Game/Memory/Props/" + suffix)
        component.set_static_mesh(mesh)
        component.set_editor_property("override_materials", [])
    else:
        mesh = component.get_editor_property("static_mesh")
        size = (1.6, .59, .81) if kit == "bench" else prop["size"]
    if key == ("u02b_s7", "chair"):
        yaw = FACING[sid]["designer"]
    if kit == "office_chair":
        yaw += 180
    _place(u, actor, scene, pos, yaw, mesh, size)


def _accents(ctx, scene, selected, catalog):
    sid = scene["id"]
    count = 0
    for index, (model, x, y, z, size, yaw, layer) in enumerate(DETAILS.get(sid, ())):
        tag = f"unit025_detail:{index}"
        if any(actor.actor_has_tag(tag) for actor in selected):
            continue
        material = None
        if model in ("marble", "plaster"):
            path = BOX
            material = ARCH + model
        else:
            path = catalog["clutter_imported"].get(model, LIBRARY + model)
        if not ctx[0].EditorAssetLibrary.does_asset_exist(path):
            continue
        _mesh_actor(ctx, scene, f"ACCENT_{sid}_{index:02d}", [tag, "layer:" + layer, "clutter"],
                    path, (x, y, z), yaw, size, material)
        count += 1
    return count


def _dress_scene(ctx, scene, selected, catalog):
    sid = scene["id"]
    report = {"scene": sid, "missing_kits": [], "unstaged_roles": [], "cast": [],
              "added_props": 0, "retained_props": 0, "added_details": 0, "retained_roles": []}
    report["ground"] = _ground(ctx, scene, selected)
    for i, prop in enumerate(props_for(scene)):
        found = [a for a in selected if a.actor_has_tag(f"prop:{i}")]
        if len(found) > 1 or found and not found[0].actor_has_tag("kit:" + prop["kit"]):
            raise ValueError(f"已有道具与剧本不符 {sid} / {i}")
        if found:
            _align_support(ctx, scene, found[0], prop)
            report["retained_props"] += 1
            continue
        actor = _restore_prop(ctx, scene, prop, i, catalog)
        if actor is None:
            report["missing_kits"].append(prop["kit"])
        else:
            report["added_props"] += 1
    report["added_details"] = _accents(ctx, scene, selected, catalog)
    for i, person in enumerate(cast_for(scene)):
        role = person["role"]
        existing = [actor for actor in selected if actor.actor_has_tag("actor:" + role)]
        if len(existing) > 1:
            raise ValueError(f"同一幕的演员归属不唯一 {sid} / {role}")
        if existing:
            report["retained_roles"].append(role)
        else:
            report["cast"].append(_stage(ctx, scene, person, i))
    return report


def dress_article(u, eas, data, article):
    """Apply one verified article in place. Never load, save, delete or switch maps."""
    if data["unit"] not in (2, 5) or article not in data["articles"]:
        raise ValueError("仅用于第 2、5 单元原有学习关卡")
    actors = list(eas.get_all_level_actors())
    source = article_source_tag(data, article)
    if not any(a.actor_has_tag(source) and a.actor_has_tag("textbook_learning_level") for a in actors):
        raise ValueError("当前关卡与学习版课文来源不匹配 " + article["level"])
    catalog = json.loads((ROOT / "Content/Data/memory/kit_assets.json").read_text(encoding="utf-8"))
    report = {"unit": data["unit"], "level": article["level"], "scenes": [],
              "missing_kits": [], "unstaged_roles": []}
    report["limitations"] = [
        "使用现有配角演员和已制姿态，未制作传记人物肖像、年代服装或完整表演。",
        "新物件按图文重建，未经实物扫描。部分时间层只按标签切换，未配置渐隐材质。",
    ]
    if article["level"] == "L_U05_B":
        report["limitations"].append("仪器箱的沙特国别用英文展签，尚缺正式旗面。")
    if article["level"] == "L_U05_C":
        report["limitations"].append("末幕五国组合为展陈选取，教材没有指明具体五国。")
    ctx = (u, eas, {})
    for scene in article["scenes"]:
        selected = [a for a in actors if a.actor_has_tag("set:" + scene["id"])]
        row = _dress_scene(ctx, scene, selected, catalog)
        report["scenes"].append(row)
        report["missing_kits"].extend(row["missing_kits"])
        report["unstaged_roles"].extend(row["unstaged_roles"])
    report["missing_kits"] = sorted(set(report["missing_kits"]))
    return report
