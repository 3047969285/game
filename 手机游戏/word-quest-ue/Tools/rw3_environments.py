"""Daylight, architectural envelopes and scaled dressing for the RW3 memory maps."""
from collections import defaultdict

from room_shell import ARCH_MI, ARCH_MESH, GLASS, shell_boxes, spawn_dressing
from textbook_environment import scene_hdri_path, spawn_hdri_sky
from textbook_scene_contract import world_cm

MARKER = "rw3_architecture"
# A few vignettes cut between locations within a single set. Keep their cross-set routes open.
OPEN = set("u01b_s1 u01b_s8 u02a_s8 u02b_s8 u03a_s5 u05b_s4 u05b_s7 u06c_s4".split())
INSIDE = set("u01a_s8 u01b_s2 u01b_s4 u01c_s4 u01c_s5".split())
STAGE = set("u02b_s1 u02b_s4 u02c_s2 u02c_s3 u02c_s5".split())
ORBIT = set("u05a_s5 u05a_s6 u05b_s1 u05b_s3 u05b_s5 u05b_s6 u05b_s8 u05c_s3".split())
STREET = set("u01b_s7 u01c_s1 u01c_s3 u03a_s3 u04b_s3 u04b_s4 u04b_s6 u04b_s7 "
             "u06a_s5 u06c_s1 u06c_s7".split())


def envelope(scene):
    sid = scene["id"]
    if scene.get("room") or sid in OPEN or sid in ORBIT:
        return None
    if scene["light"].get("type") != "interior" and sid not in INSIDE:
        return None
    marks = [obj["pos"] for key in ("shots", "people", "props") for obj in scene.get(key, [])]
    wide = sid in STAGE or sid in ("u01b_s2", "u05a_s1", "u05a_s2")
    bounds = {}
    for i, axis in enumerate("xy"):
        coords = [float(m[i]) for m in marks]
        radius = 5.25 if wide else 3.35
        bounds[axis] = [min(-radius, min(coords) - 1.35), max(radius, max(coords) + 1.35)]
    x0, x1 = bounds["x"]
    y0, y1 = bounds["y"]
    if max(x1 - x0, y1 - y0) > 34:
        raise ValueError("布景超出本幕边界 " + sid)
    height = max(5.7 if sid in STAGE else 3.25, max(float(p[2]) for p in marks) + .65)
    cold = sid.startswith("u05") or sid in ("u01a_s3", "u01a_s5", "u01c_s2", "u03c_s4")
    wall = "brick_grey" if sid == "u01a_s6" else "plaster" if cold else "plaster_warm"
    bounds.update(height=height, materials={"wall": wall, "trim": "plaster" if cold else "wood_floor"},
                  openings=[{"type": "door", "wall": "east", "center": y0 + 1.6, "width": 1.05,
                             "height": 2.2, "hinge": "south"}])
    if sid not in STAGE:
        span = y1 - y0
        width = min(3.2, span * .32)
        for offset in (.29, .71):
            bounds["openings"].append({"type": "window", "wall": "west", "center": y0 + span * offset,
                                       "width": width, "sill": .78, "height": 1.95, "mullions": 2})
    return bounds


def actor_groups(actors):
    groups = defaultdict(list)
    for actor in actors:
        for tag in actor.tags:
            if str(tag).startswith("set:"):
                groups[str(tag)[4:]].append(actor)
                break
    return groups


class SetBuilder:
    """A map-local asset cache. Never carry references across an editor world change."""
    def __init__(self, u, eas):
        self.u = u
        self.eas = eas
        self.resources = {}

    def spawn(self, kind, label, location, tags=()):
        actor = self.eas.spawn_actor_from_class(kind, self.u.Vector(*location))
        if not actor:
            raise RuntimeError("无法创建 " + label)
        actor.set_actor_location(self.u.Vector(*location), False, True)
        actor.set_actor_rotation(self.u.Rotator(), False)
        actual = actor.get_actor_location()
        if any(abs(getattr(actual, axis) - value) > .01 for axis, value in zip("xyz", location)):
            raise RuntimeError("关卡元素坐标不符 " + label)
        actor.set_actor_label(label)
        actor.set_editor_property("tags", [self.u.Name(t) for t in (MARKER, *tags)])
        return actor

    def panel(self, scene, piece):
        u = self.u
        mat = piece["material"]
        model = ARCH_MESH
        surface = GLASS if mat == "GLASS" else ARCH_MI + mat
        for path in (model, surface):
            if path not in self.resources:
                self.resources[path] = u.load_asset(path)
                if not self.resources[path]:
                    raise FileNotFoundError(path)
        mesh = self.resources[model]
        bounds = mesh.get_bounds()
        scale = [size * 50 / getattr(bounds.box_extent, axis) for size, axis in zip(piece["size"], "xyz")]
        centre = world_cm(scene, piece["pos"])
        pivot = [cm - size * getattr(bounds.origin, axis) for cm, size, axis in zip(centre, scale, "xyz")]
        sid = scene["id"]
        tags = ["set:" + sid, "layer:always", "room_shell", *piece["tags"]]
        actor = self.spawn(u.StaticMeshActor, "Detail_" + sid + "_" + piece["name"], pivot, tags)
        comp = actor.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(mesh)
        comp.set_material(0, self.resources[surface])
        actor.set_actor_scale3d(u.Vector(*scale))
        if mat == "GLASS":
            comp.set_cast_shadow(False)
            comp.set_editor_property("disallow_nanite", True)
        if "trim" in piece["tags"]:
            comp.set_collision_profile_name("NoCollision")

    def architecture(self, scene, actors, room):
        sid = scene["id"]
        # Preserve the original walking floor, lesson props, word targets and time-switch actors.
        for actor in list(actors):
            if sid == "u01a_s6" and actor.actor_has_tag("surface_dressing"):
                if actor.get_actor_label().startswith(("SURFACE_u01a_s6_01_", "SURFACE_u01a_s6_02_")):
                    if not self.eas.destroy_actor(actor):
                        raise RuntimeError("无法更换咖啡厅侧墙")
                    actors.remove(actor)
                    continue
            if actor.get_actor_label() == "FLOOR_" + sid:
                floor = "carpet" if sid in STAGE else "marble" if sid.startswith("u05") else "wood_floor"
                actor.static_mesh_component.set_material(0, self.u.load_asset(ARCH_MI + floor))
                actor.set_actor_location(self.u.Vector(*world_cm(scene, (0, 0, -.101))), False, True)
                actor.set_actor_scale3d(self.u.Vector(45., 45., .2))
        pieces = [p for p in shell_boxes(room) if p["name"] != "FLOOR"]
        x0, x1 = room["x"]
        y0, y1 = room["y"]
        h = room["height"]
        for index, y in enumerate((y0 + .1, y1 - .1)):
            pieces.append({"name": f"reveal_{index}", "pos": [(x0+x1)/2, y, h-.085],
                           "size": [x1-x0, .2, .13], "material": room["materials"]["trim"], "tags": ["trim"]})
        for piece in pieces:
            self.panel(scene, piece)
        return len(pieces)

    def decorate(self, scene, room):
        sid = scene["id"]
        items = []
        if room:
            x0, x1 = room["x"]
            y0, y1 = room["y"]
            if sid not in STAGE:
                items = [("potted_plant_02", x0+.6, y1-.65, 1.22, 21),
                         ("potted_plant_01", x1-.55, y1-.61, .88, -43)]
            if sid in ("u01a_s6", "u01a_s2", "u03a_s7", "u03b_s2"):
                items.extend([("modern_arm_chair_01", x1-1.05, y1-1.09, .97, 135),
                              ("side_table_01", x1-2.11, y1-.8, .62, 0)])
            if sid not in STAGE:
                for x in (-1.6, 1.6):
                    items.append(("modern_ceiling_lamp_01", x, -.5, .67, 0))
        elif sid == "u04a_s2":
            items = [("tree_small_02", -3.45, 3.73, 5.21, 18), ("tree_small_02", 2.92, 5.22, 5.76, 195),
                     ("tree_small_02", .68, 8.25, 6.3, -54), ("shrub_01", -2.74, 2.9, 1.2, 37),
                     ("shrub_01", 1.83, 4.26, 1.37, -26), ("shrub_01", 3.3, 3.92, 1.52, 116),
                     ("painted_wooden_bench", -2.36, 5.46, 1.42, -24)]
        elif sid == "u06b_s2":
            items = [("planter_box_01", .25, 4.1, 1.68, 4), ("shrub_01", .22, 4.16, 1.45, 9),
                     ("tree_small_02", 2.72, 5.24, 4.88, 37), ("tree_small_02", -3.9, 5.25, 4.36, 198),
                     ("street_lamp_01", 3.21, 2.95, 3.98, 5), ("plastic_crate_01", -2.25, .84, .42, 6)]
        elif sid in STREET:
            items = [("street_lamp_01", -7.4, 6.5, 4.9, 30), ("street_lamp_01", 8.6, 6.5, 4.9, 155),
                     ("planter_box_01", -8.1, 5.5, 1.5, 0), ("tree_small_02", -8.1, 5.5, 4.4, 61),
                     ("tree_small_02", 7.2, 7.7, 5.5, -89), ("metal_trash_can", 8., 6.1, .98, 20)]
        if not items:
            return 0
        props = [{"id": f"accent_{i}", "model": model, "pos": [x, y, 0.0], "size": size, "yaw": angle,
                  "mount": "ceiling" if "ceiling" in model else "floor"}
                 for i, (model, x, y, size, angle) in enumerate(items)]
        for item in props:
            model = item["model"]
            if model.startswith("potted_plant") or model in ("metal_trash_can", "tree_small_02", "shrub_01"):
                library = f"/Game/PolyHaven/Models/{model}/{model}_2k/StaticMeshes"
                paths = self.u.EditorAssetLibrary.list_assets(library, recursive=False)
                item["parts"] = [p.split(".")[0] for p in sorted(paths) if "_rust" not in p]
        layout = {**scene, "room": {**(room or {}), "dressing": props}}
        placed = spawn_dressing(self.u, self.spawn, layout, world_cm)
        if placed["missing"]:
            raise RuntimeError(str(placed["missing"]))
        return len(placed["spawned"])

    def museum_caption(self, scene, actors):
        """Keep the alpine exhibit in Unit 3 and fit a separate plate to the ship's plinth."""
        u = self.u
        plaque, = [a for a in actors if a.actor_has_tag("kit:museum_plaque")]
        comp = plaque.static_mesh_component
        comp.set_static_mesh(u.load_asset(ARCH_MESH))
        comp.set_editor_property("override_materials", [])
        comp.set_material(0, u.load_asset(ARCH_MI + "asphalt"))
        comp.set_collision_profile_name("NoCollision")
        plaque.set_actor_rotation(u.Rotator(), False)
        bounds = comp.get_editor_property("static_mesh").get_bounds()
        scale = u.Vector(68./bounds.box_extent.x, 1.4/bounds.box_extent.y, 13./bounds.box_extent.z)
        plaque.set_actor_scale3d(scale)
        centre = u.Vector(*world_cm(scene, (0., 5.795, .342)))
        plaque.set_actor_location(centre - bounds.origin * scale, False, True)
        label = self.spawn(u.TextRenderActor, "TreasureFleetCaption", world_cm(scene, (0., 5.774, .34)),
                           ["set:" + scene["id"], "layer:now", "exhibit_caption"])
        label.set_actor_rotation(u.Rotator(yaw=-90.), False)
        text = label.get_component_by_class(u.TextRenderComponent)
        text.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
        text.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
        text.set_world_size(7.)
        text.set_text("ZHENG HE  /  TREASURE FLEET")
        text.set_text_render_color(u.Color(248, 224, 176, 255))

    def finish_hair(self, actors):
        u = self.u
        for actor in actors:
            if not actor.actor_has_tag("character:maria") and not actor.actor_has_tag("actor:maria"):
                continue
            hair = next((c for c in actor.get_components_by_class(u.GroomComponent) if c.get_name() == "Hair"), None)
            face = next((c for c in actor.get_components_by_class(u.SkeletalMeshComponent)
                         if c.get_name() == "Face"), None)
            if not hair or not face:
                continue
            # This groom has independent strands. Transfer them once to the performer's scalp.
            path = "/Game/MetaHumans/jason/Grooms/Hair_S_Messy"
            target = face.get_skeletal_mesh_asset()
            key = "/Game/Memory/Characters/ScalpBindings/RW3Short_" + target.get_name()
            groom = u.load_asset(path)
            if u.EditorAssetLibrary.does_asset_exist(key):
                binding = u.load_asset(key)
            else:
                source = u.load_asset(path + "_Binding").get_editor_property("target_skeletal_mesh")
                binding = u.GroomLibrary.create_new_groom_binding_asset_with_path(key, groom, target, 100, source, 0)
                if not binding or not u.EditorAssetLibrary.save_loaded_asset(binding, False):
                    raise RuntimeError("发型绑定未保存 " + key)
            if binding.get_editor_property("target_skeletal_mesh") != target:
                raise RuntimeError("头部骨架与发型不匹配 " + key)
            actor.modify()
            hair.modify()
            hair.set_binding_asset(None)
            hair.set_groom_asset(groom)
            hair.set_binding_asset(binding)
            hair.set_editor_property("use_cards", False)
            pigment = u.load_asset("/Game/Memory/Materials/OfflineDay/MI_OfflineDayHair_paul")
            if not pigment or hair.get_editor_property("groom_asset") != groom:
                raise RuntimeError("缺少发型或发色材质 " + actor.get_actor_label())
            for index in range(len(groom.get_editor_property("hair_groups_materials"))):
                hair.set_material(index, pigment)
            u.log("RW3_HAIR " + actor.get_actor_label() + " " + groom.get_name())

    def daylight(self, scene, actors, room, mapping):
        u = self.u
        sid = scene["id"]
        tags = ["set:" + sid]
        by_name = {a.get_actor_label(): a for a in actors}
        key = by_name["KEY_" + sid]
        fill = by_name["FILL_" + sid].light_component
        if not scene.get("room") and sid not in ORBIT and "HDRI_" + sid not in by_name:
            sky_scene = scene
            if sid.startswith("u02a_") and sid != "u02a_s8":
                sky_scene = {**scene, "light": {**scene["light"], "hdri": "morning"}}
            path = scene_hdri_path(sky_scene, mapping)
            cube = u.load_asset(path)
            if not cube:
                raise FileNotFoundError(path)
            backdrop = spawn_hdri_sky(u, self.spawn, scene, cube)
            backdrop.set_actor_scale3d(u.Vector(250., 250., 250.))
            sky = self.spawn(u.SkyLight, "HDRI_" + sid, world_cm(scene, [0, 0, 0]), tags+["environment:hdri"])
            light = sky.get_component_by_class(u.SkyLightComponent)
            light.set_mobility(u.ComponentMobility.MOVABLE)
            light.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
            light.set_editor_property("cubemap", cube)
            light.set_editor_property("real_time_capture", False)
            light.set_editor_property("intensity", .5 if room else .88)
            light.recapture_sky()
            actors.extend((backdrop, sky))
        if room:
            self.room_sources(scene, key, fill, room)
        elif sid == "u02a_s2":
            self.fleet(scene, actors, key, fill)
        elif sid == "u01a_s1":
            key.light_component.set_intensity(3750.)
            key.light_component.set_editor_property("source_width", 185.)
            key.light_component.set_editor_property("source_height", 138.)
            fill.set_cast_shadows(False)
            fill.set_light_color(u.LinearColor(.91, .96, 1., 1.))
            fill.set_intensity(1200.)
            fill.set_editor_property("source_radius", 68.)
        elif sid in ORBIT:
            for a in actors:
                if any(a.actor_has_tag("environment:" + tag) for tag in ("sky", "fog", "hdri")):
                    self.eas.destroy_actor(a)
            self.space(scene, key, fill, actors)
        elif not scene.get("room"):
            self.exterior(scene, actors, key, fill, by_name.get("FLOOR_" + sid))
        finish_lens(by_name["GRADE_" + sid])

    def fleet(self, scene, actors, key, fill):
        u = self.u
        timber = u.load_asset(ARCH_MI + "wood_floor")
        for actor in actors:
            if actor.actor_has_tag("environment:hdri_backdrop"):
                actor.set_actor_scale3d(u.Vector(3000., 3000., 3000.))
            if not any(actor.actor_has_tag("kit:" + k) for k in
                       ("treasure_ship", "supply_ship", "caravel_ship", "patrol_boat")):
                continue
            comp = actor.static_mesh_component
            for i, slot in enumerate(comp.get_material_slot_names()):
                if str(slot).lower() in ("wq_oak", "wq_wood"):
                    comp.set_material(i, timber)
        # A mast is taller than the default key position. Illuminate the whole fleet from above.
        location = u.Vector(*world_cm(scene, (21., -26., 41.)))
        key.set_actor_location(location, False, True)
        key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(location, u.Vector(*world_cm(scene, (0, 3, 5)))), False)
        light = key.light_component
        light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        light.set_editor_property("attenuation_radius", 12300.)
        light.set_editor_property("source_width", 730.)
        light.set_editor_property("source_height", 630.)
        light.set_intensity(52400.)
        fill.get_owner().set_actor_location(u.Vector(*world_cm(scene, (-14., -24., 20.))), False, True)
        fill.set_cast_shadows(False)
        fill.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        fill.set_editor_property("attenuation_radius", 8700.)
        fill.set_light_color(u.LinearColor(.83, .91, 1., 1.))
        fill.set_intensity(14200.)
        self.sky_bounce(scene, actors, 4.)
        self.sea_horizon(scene)

    def sea_horizon(self, scene):
        """Continue beyond the sculpted waves. Distant water reflects more of the sky at grazing angles."""
        u = self.u
        folder = "/Game/Memory/Materials"
        name = "M_RW3_OpenWater"
        path = folder + "/" + name
        if not u.EditorAssetLibrary.does_asset_exist(path):
            mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
            mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
            mel = u.MaterialEditingLibrary
            blend = mel.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -220, 20)
            for i, rgb in enumerate(((.07, .38, .71), (.76, 1.62, 2.35))):
                color = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -560, -210+i*180)
                color.set_editor_property("constant", u.LinearColor(*rgb, 1.))
                mel.connect_material_expressions(color, "", blend, ("A", "B")[i])
            angle = mel.create_material_expression(mat, u.MaterialExpressionFresnel, -560, 190)
            angle.set_editor_property("exponent", 8.)
            mel.connect_material_expressions(angle, "", blend, "Alpha")
            mel.connect_material_property(blend, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
                raise RuntimeError(path)
        water = self.spawn(u.StaticMeshActor, "OpenWater", world_cm(scene, [0, 0, .023]),
                           ["set:" + scene["id"], "layer:always"])
        comp = water.static_mesh_component
        comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))
        comp.set_collision_profile_name("NoCollision")
        comp.set_cast_shadow(False)
        comp.set_material(0, u.load_asset(path))
        water.set_actor_scale3d(u.Vector(2400., 2400., 1.))

    def sky_bounce(self, scene, actors, sun):
        u = self.u
        sid = scene["id"]
        # Exposure is set for illuminated faces. Give the photographic horizon its own luminance.
        for actor in actors:
            if actor.actor_has_tag("environment:hdri_backdrop"):
                mesh = actor.static_mesh_component
                material = mesh.get_material(0)
                path = "/Game/Memory/Materials/Outdoor/" + material.get_name()
                if path not in self.resources:
                    eal = u.EditorAssetLibrary
                    outdoor = u.load_asset(path) if eal.does_asset_exist(path) else eal.duplicate_asset(material.get_path_name(), path)
                    if not outdoor or not u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                            outdoor, "SkyLuminance", 24.):
                        raise RuntimeError("无法设置天际线亮度 " + sid)
                    if not eal.save_loaded_asset(outdoor, False):
                        raise RuntimeError(path)
                    self.resources[path] = outdoor
                mesh.set_material(0, self.resources[path])
            if actor.actor_has_tag("environment:hdri"):
                actor.get_component_by_class(u.SkyLightComponent).set_editor_property("intensity", 3.8)
        if sid == "u02a_s2":
            return
        bounce = self.spawn(u.RectLight, "SkyBounce_" + sid, world_cm(scene, (0., 0., 9.)), ["set:" + sid])
        bounce.set_actor_rotation(u.Rotator(pitch=-90.), False)
        light = bounce.light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        light.set_editor_property("source_width", 1240.)
        light.set_editor_property("source_height", 1240.)
        light.set_editor_property("attenuation_radius", 3100.)
        light.set_editor_property("specular_scale", .14)
        light.set_cast_shadows(False)
        light.set_light_color(u.LinearColor(.86, .93, 1., 1.))
        light.set_intensity(245. * sun)

    def exterior(self, scene, actors, key, fill, ground):
        u = self.u
        sid = scene["id"]
        if ground and not sid.startswith(("u05", "u02")):
            ground.set_actor_scale3d(u.Vector(76., 76., .2))
            ground.set_actor_location(u.Vector(*world_cm(scene, [0., 0., -.102])), False, True)
        if sid == "u04a_s2":
            turf = u.load_asset(ARCH_MI + "grass")
            for actor in actors:
                if actor == ground or actor.actor_has_tag("kit:lawn"):
                    actor.static_mesh_component.set_material(0, turf)
        # Keep each finite sun on the side opposite the incoming direction.
        direction = scene["light"].get("dir", [-.4, .5, -.8])
        distance = 8. / max(.28, abs(direction[2]))
        loc = u.Vector(*world_cm(scene, [-distance*v for v in direction]))
        key.set_actor_location(loc, False, True)
        key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, u.Vector(*world_cm(scene, [0, 0, 1]))), False)
        light = key.light_component
        light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        light.set_editor_property("source_width", 165.)
        light.set_editor_property("source_height", 165.)
        light.set_editor_property("attenuation_radius", 3600.)
        sun = float(scene["light"].get("intensity", 6.))
        light.set_intensity(sun * 370.)
        self.sky_bounce(scene, actors, sun)
        fill.get_owner().set_actor_location(u.Vector(*world_cm(scene, [0., -2.55, 3.3])), False, True)
        fill.set_cast_shadows(False)
        fill.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        fill.set_editor_property("source_radius", 135.)
        fill.set_editor_property("specular_scale", .24)
        fill.set_light_color(u.LinearColor(.86, .925, 1., 1.))
        fill.set_intensity(sun * 48.)

    def space(self, scene, key, fill, actors):
        u = self.u
        sid = scene["id"]
        folder, name = "/Game/Memory/Materials", "M_RW3_Starfield"
        path = folder + "/" + name
        if not u.EditorAssetLibrary.does_asset_exist(path):
            mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
            mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
            mat.set_editor_property("two_sided", True)
            mat.set_editor_property("is_sky", True)
            mel = u.MaterialEditingLibrary
            sample = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -600, 30)
            sample.set_editor_property("texture", u.load_asset("/Engine/EngineSky/T_Sky_Stars"))
            uv = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -900, 30)
            uv.set_editor_property("u_tiling", 5.)
            uv.set_editor_property("v_tiling", 2.5)
            mel.connect_material_expressions(uv, "", sample, "UVs")
            scale = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -320, 30)
            scale.set_editor_property("const_b", .09)
            mel.connect_material_expressions(sample, "RGB", scale, "A")
            mel.connect_material_property(scale, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
                mel.recompile_material(mat)
            if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
                raise RuntimeError(path)
        sky = self.spawn(u.StaticMeshActor, "Stars_" + sid, world_cm(scene, (0, 0, 0)),
                         ["set:" + sid, "environment:sky", "layer:always"])
        comp = sky.static_mesh_component
        comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Sphere"))
        comp.set_material(0, u.load_asset(path))
        comp.set_cast_shadow(False)
        comp.set_collision_profile_name("NoCollision")
        sky.set_actor_scale3d(u.Vector(260., 260., 260.))
        start = u.Vector(*world_cm(scene, (-8., -4., 6.)))
        key.set_actor_location(start, False, True)
        key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(start, u.Vector(*world_cm(scene, [0, 0, .8]))), False)
        key.light_component.set_editor_property("source_width", 23.)
        key.light_component.set_editor_property("source_height", 23.)
        key.light_component.set_editor_property("attenuation_radius", 4600.)
        key.light_component.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        key.light_component.set_intensity(3900.)
        fill.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        fill.set_intensity(127.)
        fill.set_cast_shadows(False)
        if sid == "u05b_s1":
            self.observation_deck(scene, actors)

    def observation_deck(self, scene, actors):
        # The narrator observes the landing site from behind a sealed, panoramic window.
        u = self.u
        surface, = [a for a in actors if a.actor_has_tag("kit:moon_surface")]
        surface.set_actor_scale3d(u.Vector(1.22, 2.26, .84))
        parts = [("deck", (0, -11.9, -.076), (15.8, 15.6, .16), "concrete"),
                 ("sill", (0, -4.18, .235), (15.8, .26, .47), "asphalt"),
                 ("cap", (0, -4.28, .482), (15.8, .42, .055), "plaster"),
                 ("visor", (0, -4.18, 2.45), (15.8, .012, 3.88), "GLASS"),
                 ("upper", (0, -4.18, 4.49), (15.8, .34, .21), "plaster"),
                 ("roof", (0, -11.9, 4.64), (15.8, 15.6, .18), "concrete"),
                 ("bulkhead", (0, -19.65, 2.3), (15.8, .23, 4.6), "plaster")]
        for side in (-1, 1):
            parts.extend([("rib" + str(side), (side*4.1, -4.17, 2.43), (.115, .21, 3.98), "asphalt"),
                          ("wall" + str(side), (side*7.9, -11.9, 2.3), (.22, 15.6, 4.6), "plaster")])
        for name, pos, size, mat in parts:
            self.panel(scene, {"name": name, "pos": pos, "size": size, "material": mat, "tags": ["habitat"]})
        lamp = self.spawn(u.RectLight, "DeckLight", world_cm(scene, (0, -8., 4.44)), ["set:" + scene["id"]])
        lamp.set_actor_rotation(u.Rotator(pitch=-90.), False)
        light = lamp.light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property("source_width", 460.)
        light.set_editor_property("source_height", 125.)
        light.set_editor_property("attenuation_radius", 1000.)
        light.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        light.set_light_color(u.LinearColor(.75, .87, 1., 1.))
        light.set_intensity(1450.)
        light.set_cast_shadows(False)

    def room_sources(self, scene, key, fill, room):
        u = self.u
        sid = scene["id"]
        stage = sid in STAGE
        x, y = room["x"][0], room["y"][0]
        source = [0, y+.4, room["height"]-.2] if stage else [x+.12, room["openings"][1]["center"], 1.8]
        start = u.Vector(*world_cm(scene, source))
        aim = u.Vector(*world_cm(scene, (0, .7, 1.05)))
        key.set_actor_location(start, False, True)
        key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(start, aim), False)
        light = key.light_component
        light.set_editor_property("source_width", 95. if stage else 215.)
        light.set_editor_property("source_height", 66. if stage else 170.)
        light.set_editor_property("volumetric_scattering_intensity", .22)
        light.set_light_color(u.LinearColor(1., .75, .51, 1.) if stage else u.LinearColor(.91, .95, 1., 1.))
        light.set_intensity(9300. if stage else 4900.)
        fill.set_cast_shadows(False)
        fill.set_intensity(145.)
        fill.set_editor_property("source_radius", 58.)
        fill.set_light_color(u.LinearColor(.95, .85, .74, 1.))
        if sid == "u01a_s6":
            start = u.Vector(*world_cm(scene, (-2.15, -2.25, 2.02)))
            key.set_actor_location(start, False, True)
            key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(start, aim), False)
            light.set_light_color(u.LinearColor(1., .935, .84, 1.))
            light.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
            light.set_intensity(225.)
            fill.get_owner().set_actor_location(u.Vector(*world_cm(scene, (.77, -1.9, 1.95))), False, True)
            fill.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
            fill.set_editor_property("source_radius", 98.)
            fill.set_editor_property("attenuation_radius", 780.)
            fill.set_intensity(123.)
            fill.set_editor_property("specular_scale", .15)
        if not stage:
            for i, offset in enumerate((-1.6, 1.6)):
                lamp = self.spawn(u.PointLight, "Pendant_" + sid + "_" + str(i),
                                  world_cm(scene, [offset, -.5, room["height"]-.72]), ["set:"+sid])
                comp = lamp.light_component
                comp.set_mobility(u.ComponentMobility.MOVABLE)
                comp.set_editor_property("intensity_units", u.LightUnits.LUMENS)
                comp.set_editor_property("attenuation_radius", 355.)
                comp.set_editor_property("source_radius", 11.)
                comp.set_light_color(u.LinearColor(1., .67, .39, 1.))
                comp.set_intensity(400. if sid == "u01a_s6" else 650.)
                comp.set_cast_shadows(False)


def finish_lens(actor):
    settings = actor.get_editor_property("settings")
    for name, value in (("vignette_intensity", .08), ("film_grain_intensity", 0.),
                        ("scene_fringe_intensity", 0.), ("bloom_intensity", .16),
                        ("motion_blur_amount", 0.)):
        settings.set_editor_property("override_" + name, True)
        settings.set_editor_property(name, value)
    actor.set_editor_property("settings", settings)
