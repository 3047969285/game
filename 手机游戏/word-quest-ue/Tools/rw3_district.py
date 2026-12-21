"""The same shore, public gardens and street frontage across independently loaded lessons."""

import math

from rw3_bay_materials import DISTRICT, SCANS
from rw3_campus import MESH_ORIGIN, MODEL, NORTH, STREET, TREE, survey_cm
from rw3_environments import ORBIT, STAGE, envelope
from rw3_physical_sets import BENCH, LAMP, NOTEBOOK, OAK, PLANTER, PhysicalSet
from textbook_scene_contract import world_cm

MARK = "rw3_seaside"
BANK = "u01a_s4"
AVENUE = {"u01b_s1", "u01b_s8"}
HISTORIC = {
    "u02a_s1",
    "u02a_s3",
    "u02a_s4",
    "u02a_s5",
    "u02a_s6",
    "u02a_s7",
    "u02b_s2",
    "u02b_s5",
    "u02b_s6",
    "u02b_s7",
    "u02b_s8",
    "u03b_s7",
    "u03c_s3",
    "u03c_s5",
    "u05a_s4",
    "u05a_s8",
    "u05c_s2",
    "u05c_s5",
}
CAMPUS = {"u01a_s7", "u01b_s3", "u04a_s2", "u04a_s3", "u06c_s4"}
MUSEUM = {"u02a_s8", "u05b_s4", "u05b_s7", "u05c_s6", "u05c_s8", "u05a_s7"}
SURF = {"u02a_s1", "u02a_s4", "u02a_s5", "u02a_s6", "u02a_s8"}
SHRUB = "/Game/PolyHaven/Models/shrub_01/shrub_01_2k/StaticMeshes/shrub_01_2k"


def location(scene):
    sid = scene["id"]
    if sid in ORBIT or sid == "u02a_s2":
        return "space" if sid in ORBIT else "fleet"
    if sid in STAGE:
        return "theatre"
    if scene.get("room") or envelope(scene):
        return "indoor"
    if sid in HISTORIC:
        return "landscape"
    if sid in MUSEUM:
        return "exhibition"
    if sid == BANK:
        return "shore"
    if sid in CAMPUS:
        return "park"
    return "avenue" if sid in AVENUE else "street"


def setback(scene):
    """Keep paths and facades beyond the authored camera moves and all question targets."""
    marks = [p["pos"] for group in ("shots", "props", "people") for p in scene.get(group, [])]
    furthest = max([max(abs(p[0]), abs(p[1])) for p in marks] + [0.0])
    return max(16.0, math.ceil(furthest) + 8.0)


class Quarter(PhysicalSet):
    def __init__(self, stage, scene, actors):
        super().__init__(stage, scene, actors)
        self.tags = ["set:" + scene["id"], "layer:always", MARK]
        self.style = location(scene)
        self.count = 0
        self.indoor = self.style == "indoor"
        self.daylight = self.style in ("street", "avenue", "shore", "park")
        self.radius = setback(scene)

    def put(self, model, x, y, z=0.0, yaw=0.0, scale=1.0, surface=None, *, shadow=True, solid=False):
        """UE mesh origins stay intact, so measured facades share the lake's survey origin."""
        u = self.u
        if not model.startswith("/"):
            model = DISTRICT + "SM_RW3_" + model
        pos = world_cm(self.scene, (x, y, z))
        label = f"Bay_{self.scene['id']}_{self.count:03d}_{model.rsplit('/', 1)[1]}"
        actor = self.stage.spawn(u.StaticMeshActor, label, pos, self.tags)
        c = actor.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(self.asset(model))
        c.set_collision_profile_name("BlockAll" if solid else "NoCollision")
        c.set_editor_property("cast_shadow", shadow)
        if surface:
            c.set_material(0, self.asset(surface))
        actor.set_actor_rotation(u.Rotator(yaw=yaw), False)
        actor.set_actor_scale3d(u.Vector(*(scale if isinstance(scale, tuple) else (scale,) * 3)))
        self.count += 1
        return actor

    def slab(self, mat, x, y, top, w, d, h=0.06, solid=False):
        if not mat.startswith("/"):
            mat = DISTRICT + "Bay_" + mat
        return self.put(
            "/Engine/BasicShapes/Cube",
            x,
            y,
            top - 0.5 * h,
            scale=(w, d, h),
            surface=mat,
            solid=solid,
            shadow=h > 0.15 and max(w, d) < 30.0,
        )

    def plant(self, model, x, y, bottom, height, yaw):
        size = 2.0 * self.asset(model).get_bounds().box_extent.z
        scale = 100.0 * height / size
        cast = (model == TREE and self.daylight) or math.hypot(x, y) < 15.0
        tree = self.put(model, x, y, bottom, yaw, scale, shadow=cast)
        center, ext = tree.get_actor_bounds(False)
        fix = self.origin + self.u.Vector(x * 100.0, y * 100.0, bottom * 100.0 + ext.z) - center
        tree.set_actor_location(tree.get_actor_location() + fix, False, True)
        self.shade(tree.static_mesh_component)

    def shade(self, mesh):
        for slot in range(mesh.get_num_materials()):
            material = mesh.get_material(slot)
            if material and material.get_name() in SCANS:
                mesh.set_material(slot, self.asset(DISTRICT + "Bay_" + material.get_name()))

    def sky(self):
        sid, u = self.scene["id"], self.u
        backdrop = self.labels.get("HDRI_BACKGROUND_" + sid)
        for actor in self.labels.values():
            legacy = actor.actor_has_tag("environment:window_backdrop") or isinstance(actor, u.VolumetricCloud)
            if legacy and not self.stage.eas.destroy_actor(actor):
                raise RuntimeError("旧窗景或云层未移除 " + sid)
        sky = self.asset(DISTRICT + "M_BaySky")
        if not backdrop:
            backdrop = self.put("/Engine/BasicShapes/Sphere", 0.0, 0.0, 1.6, scale=6400.0, shadow=False)
            backdrop.set_editor_property("tags", [u.Name(k) for k in self.tags + ["environment:sky"]])
        backdrop.modify()
        backdrop.set_actor_scale3d(u.Vector(6400.0, 6400.0, 6400.0))
        backdrop.static_mesh_component.set_material(0, sky)
        self.put("Headlands", 0.0, 0.0, 0.0, shadow=False)
        if sid not in SURF and sid not in ("u03c_s3", "u03c_s5"):
            self.put("Greenbelt", 0.0, 0.0, 0.0, shadow=False)
        if sid not in HISTORIC and sid not in SURF:
            self.put("Shoreline", 0.0, 0.0, 0.0, shadow=False)
            if sid != BANK:
                east, north = survey_cm(*MESH_ORIGIN)
                self.put(NORTH + "/" + MODEL, east / 100.0, north / 100.0, -0.12, shadow=False)

    def sun(self):
        u, sid = self.u, self.scene["id"]
        sky = self.labels.get("HDRI_" + sid)
        if sky:
            comp = sky.get_component_by_class(u.SkyLightComponent)
            comp.modify()
            comp.set_editor_property("cubemap", self.asset("/Game/PolyHaven/HDRI/kloofendal_overcast_4k"))
            comp.set_editor_property("intensity", 1.25 if self.indoor else 4.9)
        if self.indoor:
            return
        sun = self.stage.spawn(u.DirectionalLight, "BaySun_" + sid, world_cm(self.scene, (6.0, -6.0, 29.0)), self.tags)
        light = sun.light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        sun.set_actor_rotation(u.Rotator(pitch=-41.0, yaw=53.0), False)
        light.set_light_color(u.LinearColor(1.0, 0.927, 0.805, 1.0))
        # The museum, snowfield and historic sets retain their authored key and fill.
        light.set_intensity(750.0 if self.daylight else 7.25)
        light.set_cast_shadows(self.daylight)
        light.set_editor_property("light_source_angle", 2.5)
        light.set_editor_property("atmosphere_sun_light", False)
        key = self.labels["KEY_" + sid]
        if sid in AVENUE or sid == BANK:
            distant = self.labels.get("Interior_" + sid + "_NorthLight")
            if distant:
                distant.light_component.set_intensity(distant.light_component.get_editor_property("intensity") * 1.65)
            return
        if sid in HISTORIC:
            fill = self.labels["FILL_" + sid].light_component
            fill.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
            fill.set_intensity(425.0)
            if sid in ("u03c_s5", "u03c_s3", "u02a_s1"):
                fill.get_owner().set_actor_location(self.origin + u.Vector(70.0, -295.0, 220.0), False, True)
                fill.set_editor_property("attenuation_radius", 1420.0)
                fill.set_editor_property("source_radius", 95.0)
                fill.set_intensity(2460.0 if sid == "u03c_s5" else 760.0)
            fill.set_cast_shadows(False)
        if sid not in HISTORIC and sid not in MUSEUM:
            actor = self.origin + u.Vector(-850.0, -1030.0, 1140.0)
            key.set_actor_location(actor, False, True)
            aim = u.MathLibrary.find_look_at_rotation(actor, self.origin + u.Vector(0.0, 180.0, 100.0))
            key.set_actor_rotation(aim, False)
            key.light_component.set_intensity(12400.0)
            key.light_component.set_editor_property("attenuation_radius", 5100.0)
            key.light_component.set_editor_property("source_width", 510.0)
            key.light_component.set_editor_property("source_height", 420.0)

    def horizon(self):
        sid = self.scene["id"]
        snow = sid == "u03c_s5"
        terrain = "Snow" if snow else "Dune" if sid in SURF else "Meadow"
        self.slab(terrain, 0.0, 0.0, -0.245, 2500.0, 2500.0, 0.11)
        if sid in SURF:
            water = DISTRICT + "M_BayWater"
            self.slab(water, 0.0, 818.0, -0.016, 2550.0, 1626.0)
            accent = self.labels.get("ACCENT_" + sid + "_00")
            if accent and "globe_ocean" in accent.static_mesh_component.get_material(0).get_name():
                accent.static_mesh_component.set_material(0, self.asset(water))
        if sid in SURF or snow:
            ground = self.labels.get("FLOOR_" + sid)
            if ground:
                ground.static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_" + terrain))
            return
        if sid == "u03c_s3":
            return
        # Plant a second tree line beyond the paths. The central axis stays open to the clock tower.
        # The launch sequence has an 80 m camera track. Keep whole canopies beyond its nearest edge.
        distance = max(1.0, (self.radius + 30.0) / 56.0)
        for i, (x, y, yaw) in enumerate(
            (
                (-50, 51, 15),
                (37, 62, -7),
                (64, 15, 90),
                (65, -25, 84),
                (42, -51, 11),
                (9, -62, 0),
                (-31, -58, -18),
                (-63, -31, 64),
                (-64, 8, 99),
            )
        ):
            if sid == BANK and (y >= 0 or x < -42):
                continue
            self.put("Grove", x * distance, y * distance, -0.27, yaw, 1.0 + 0.12 * (i % 3), shadow=False)

    def building(self, kind, x, y, yaw):
        # The collision follows the stair treads and recessed doorway, not the roof overhang.
        self.put(kind, x, y, -0.075, yaw, shadow=self.daylight, solid=True)

    def trail(self):
        # Keep the lesson actor and its attachment point. The sign includes its support all the way to ground.
        sid, u = self.scene["id"], self.u
        replacements = {
            "u03b_s8": [("road_sign", "Onward", 1.4, 0.0, 0.024)],
            "u03c_s3": [("gorge_valley", "Cirque", 0.0, 0.0, 0.0), ("trail_sign", "Gorge", 1.6, 0.0, 0.0)],
            "u03c_s5": [("snow_peak", "Cirque", 0.0, 0.0, 0.0), ("base_camp_tent", "Tent", -1.0, 2.0, 0.0)],
        }
        for kit, kind, x, y, z in replacements[sid]:
            (actor,) = self.items[kit]
            actor.modify()
            comp = actor.static_mesh_component
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            comp.set_editor_property("override_materials", [])
            comp.set_static_mesh(self.asset(DISTRICT + "SM_RW3_" + kind))
            comp.set_editor_property("cast_shadow", kind != "Cirque")
            comp.set_collision_profile_name("NoCollision" if kind == "Cirque" else "BlockAll")
            actor.set_actor_rotation(u.Rotator(yaw=0.0), False)
            actor.set_actor_location(u.Vector(*world_cm(self.scene, (x, y, z))), False, True)
            scale = (1.0, 1.0, 1.0)
            if kit == "gorge_valley":
                comp.set_material(0, self.asset(DISTRICT + "Terrain_Gorge"))
                scale = (0.8, 0.8, 0.67)
            actor.set_actor_scale3d(u.Vector(*scale))
        if sid == "u03c_s3":
            for i, (x, y) in enumerate(((-9.4, 5.0), (-6.4, 9.0), (8.0, 6.5), (13.0, 13.0))):
                self.plant(TREE, x, y, -0.09, 5.5 + 0.42 * i, 61.0 * i)
            self.labels["FLOOR_" + sid].static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_Meadow"))

    def cottage(self):
        # The imported house has a blank rear wall facing the path and shutters facing the hills.
        (house,) = self.items["village_house"]
        house.static_mesh_component.set_material(0, self.asset(DISTRICT + "RW10_Cream"))
        house.static_mesh_component.set_material(2, self.asset(DISTRICT + "RW10_Clay"))
        self.slab(DISTRICT + "RW10_Walnut", -2.5, 3.18, 1.86, 0.89, 0.16, 1.86)
        self.slab(DISTRICT + "RW10_Oak", -2.5, 3.08, 1.79, 0.735, 0.06, 1.77)
        self.slab(DISTRICT + "Trail_Bronze", -2.25, 3.04, 1.01, 0.06, 0.06, 0.09)
        self.slab("Stone", -2.5, 2.91, 0.12, 1.04, 0.45, 0.15)
        for x in (-3.45, -1.55):
            self.slab(DISTRICT + "RW10_Walnut", x, 3.18, 1.65, 0.76, 0.16, 0.86)
            self.slab(DISTRICT + "RW10_Sky", x, 3.09, 1.60, 0.665, 0.056, 0.76)
            self.slab(DISTRICT + "RW10_Oak", x, 3.052, 1.60, 0.034, 0.033, 0.77)
            self.slab(DISTRICT + "RW10_Oak", x, 3.051, 1.27, 0.68, 0.036, 0.043)
            self.slab("Stone", x, 3.08, 0.837, 0.86, 0.32, 0.069)
            self.put("Bloom", x, 2.79, 0.029, scale=(0.14, 0.27, 0.62))
        (path,) = self.items["trail_path"]
        path.static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_Dune"))
        self.slab("Dune", 0.0, 1.5, 0.018, 70.0, 2.97)

    def hikers(self):
        # Each shoe is authored in its ankle's local frame. The blueprint rebinds sockets on load.
        u, sid = self.u, self.scene["id"]
        base = self.asset(DISTRICT + "Thermal_Ink")
        for idx, role in enumerate(("zhang", "wang")):
            hiker = self.labels[f"ACTOR_{sid}_{idx:02d}_{role}"]
            parts = hiker.get_components_by_class(u.SkeletalMeshComponent)
            (body,) = (part for part in parts if part.get_name() == "Body")
            top = self.asset(DISTRICT + ("Thermal_Copper" if idx else "Thermal_Glacier"))
            for part in parts:
                if part == body:
                    part.modify()
                    part.set_material(0, base)
                elif part.get_name().startswith("SkeletalMesh"):
                    part.modify()
                    for slot, material in enumerate(part.get_materials()):
                        if material and "MI_CharacterCloth_" in material.get_name():
                            part.set_material(slot, top if material.get_name().endswith("_shirt") else base)
            for side in ("l", "r"):
                foot = "foot_" + side
                toe = "ball_" + side
                if not body.does_socket_exist(foot) or not body.does_socket_exist(toe):
                    raise RuntimeError("登山者缺少踝关节或趾骨 " + role)
                boot = self.put("Boot" + side.upper(), 0.0, 0.0)
                rule = u.AttachmentRule.SNAP_TO_TARGET
                if not boot.attach_to_component(body, u.Name(foot), rule, rule, rule, False):
                    raise RuntimeError("登山靴未绑定 " + role + " " + side)

    def coastal_village(self):
        # Shutters sit either side of the existing door. Keep the teaching props and the entrance free.
        for hut in self.items["stone_hut"]:
            center, half = hut.get_actor_bounds(False)
            offset = center - self.origin
            x, y = offset.x * 0.01, (offset.y - half.y) * 0.01
            hut.static_mesh_component.set_material(0, self.asset(DISTRICT + "RW10_Cream"))
            self.slab(DISTRICT + "RW10_Honey", x, y + 2.94, 2.17, 2.89, 0.14, 2.20)
            for sign in (-1, 1):
                self.slab(DISTRICT + "RW10_Walnut", x + 0.99 * sign, y + 0.20, 1.58, 0.66, 0.58, 0.77)
                for j in range(7):
                    self.slab(DISTRICT + "RW10_Teal", x + 0.99 * sign, y - 0.096, 0.95 + 0.09 * j, 0.535, 0.024, 0.077)
                self.slab("Stone", x + 0.99 * sign, y - 0.085, 0.854, 0.76, 0.28, 0.065)
        for x in (-9.8, 8.75):
            self.put("Grove", x, -14.0, -0.21, 12.0 * x, scale=(0.66, 0.66, 0.72), shadow=False)

    def launch_site(self):
        # The finite key for a seated reader does not reach the top of the 61 m gantry.
        key = self.labels["KEY_" + self.scene["id"]]
        source = self.origin + self.u.Vector(-3400.0, -5550.0, 6030.0)
        key.set_actor_location(source, False, True)
        aim = self.u.MathLibrary.find_look_at_rotation(source, self.origin + self.u.Vector(0.0, 0.0, 2700.0))
        key.set_actor_rotation(aim, False)
        light = key.light_component
        light.set_editor_property("intensity_units", self.u.LightUnits.CANDELAS)
        light.set_editor_property("source_width", 895.0)
        light.set_editor_property("source_height", 1285.0)
        light.set_editor_property("attenuation_radius", 17700.0)
        light.set_intensity(245000.0)
        (console,) = self.items["cockpit_console"]
        _, half = console.get_actor_bounds(False)
        if half.x < 6.0:
            size = console.get_actor_scale3d() * 100.0
            self.place(console, None, 2000.0, 90.0, 90.0, scale=(size.x, size.y, size.z))

    def courtyard(self):
        sid, r = self.scene["id"], self.radius
        ground = self.labels.get("FLOOR_" + sid)
        bounds = envelope(self.scene)
        if ground and bounds:
            # Only the generated shells have a legacy 45 m square domestic floor.
            x0, x1 = bounds["x"]
            y0, y1 = bounds["y"]
            _, extent = ground.get_actor_bounds(False)
            prev = ground.get_actor_scale3d()
            scale = (prev.x * (x1 - x0) * 50.0 / extent.x, prev.y * (y1 - y0) * 50.0 / extent.y, prev.z)
            self.place(ground, None, 50.0 * (x0 + x1), 50.0 * (y0 + y1), -2.0 * extent.z - 0.1, scale=scale)
        if sid in HISTORIC:
            return
        for i, (sign, kind) in enumerate(((-1, "College"), (1, "Arcade"))):
            self.building(kind, sign * (r + 11.0), 0.4, -90 * sign)
            self.put("Grove", sign * (r + 28.0), -4.0, -0.2, 90.0, 1.4, shadow=False)
            self.plant(TREE, sign * (r - 3.0), 5.2, -0.19, 7.2 + 1.5 * i, 100.0 * i)
            self.plant(LAMP, sign * (r - 2.0), -4.75, -0.21, 3.82, sign * 90.0)
            self.slab("Walk", sign * (r + 1.0), 0.0, -0.083, 8.7, 56.0)
            self.slab("Walk", sign * 10.5, 0.12, -0.09, 15.0, 3.5)
            self.raised_bed(sign * 8.35, -3.95, -0.235)
        self.building("Corner", 4.0, -r - 17.0, 180.0)
        self.building("College", -3.0, r + 14.0, 0.0)

    def frontage(self):
        r, sid = self.radius, self.scene["id"]
        if self.style == "shore":
            self.building("College", -4.0, -28.0, 180.0)
            self.building("Arcade", 25.0, -28.0, 180.0)
            self.building("Corner", 34.0, -7.4, -90.0)
            self.put("Grove", -36.0, -18.0, -0.21, 38.0)
            return
        if self.style in ("landscape", "exhibition"):
            return
        park = self.style == "park"
        if self.indoor:
            self.courtyard()
            return
        far = 34.0 if sid in AVENUE else r + (11.0 if park else 7.0)
        left = "College" if park else "Arcade"
        right = "Arcade" if park else "Corner"
        for model, x, y, a in (
            (left, -11.0, far, 0.0),
            (right, 15.0, far + 0.75, 0.0),
            ("College", 6.0, -far - 9.0, 180.0),
            ("Arcade", -20.0, -far - 9.0, 180.0),
            ("Corner", -far - 13.0, -0.6, 90.0),
            ("College", far + 15.0, 2.0, -90.0),
        ):
            self.building(model, x, y, a)
        for x, y, a in (
            (-38.0, 34.0, -23.0),
            (35.0, -27.0, -17.0),
            (-1.0, -45.0, 7.0),
            (48.0, 20.0, 86.0),
            (-45.0, -19.0, 90.0),
        ):
            self.put("Grove", x, y, -0.18, a, 1.24, shadow=False)

    def raised_bed(self, x, y, level):
        self.slab("Stone", x, y, level + 0.38, 6.28, 1.76, 0.42, True)
        self.slab("Loam", x, y, level + 0.395, 6.04, 1.53, 0.04)
        self.put("Bloom", x, y, level + 0.385, scale=(1.0, 1.0, 1.12))
        for sign in (-1, 1):
            self.slab("Stone", x, y + sign * 0.817, level + 0.435, 6.34, 0.175, 0.09)

    def promenade(self):
        sid = self.scene["id"]
        if sid == BANK:
            self.labels["Interior_" + sid + "_Lake"].static_mesh_component.set_material(
                0, self.asset(DISTRICT + "M_BayWater")
            )
            self.labels["FLOOR_" + sid].static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_Walk"))
            for key in ("Walk", "Promenade"):
                self.labels["Interior_" + sid + "_" + key].static_mesh_component.set_material(
                    0, self.asset(DISTRICT + "Bay_Stone")
                )
            for i, x in enumerate((-19.0, -11.0, 0.0, 13.0, 20.0)):
                self.raised_bed(x, 11.5, 0.0)
                self.plant(LAMP, x + 1.4, 12.78, 0.0, 3.55, i * 180.0)
            self.slab("Walk", 0.0, -21.0, -0.06, 89.0, 14.0, 0.18, True)
            self.slab("Walk", 0.0, 104.0, -0.085, 240.0, 3.9)
            for i in range(-3, 4):
                self.put("Grove", i * 30.0 - 3.0, 94.0, -0.24, 4.0 * i, scale=(1.0, 0.68, 0.49), shadow=False)
            return
        self.slab("Walk", 0.0, -7.0, 0.012, 86.0, 3.18, 0.07)
        self.slab("Walk", 0.0, 10.0, 0.016, 86.0, 3.45, 0.07)
        self.slab("Walk", 0.0, -27.7, 0.004, 62.0, 5.7, 0.076)
        for x in (-1.0, 1.0):
            self.slab("Walk", 9.0 * x, -4.72, 0.02, 3.2, 48.0, 0.07)
            self.slab("Walk", 31.0 * x, -4.0, 0.029, 3.05, 51.0, 0.07)
            self.raised_bed(x * 5.2, -22.6, 0.0)
            self.plant(BENCH, x * 13.7, -4.72, 0.0, 0.94, 180.0)
            self.raised_bed(x * 4.15, 6.78, 0.0)
            self.raised_bed(x * 18.65, -9.43, 0.0)
            self.plant(TREE, x * 21.7, 5.26, -0.05, 9.36, 75.0 * x)
            self.plant(LAMP, x * 10.8, -13.7, 0.0, 3.55, 90.0 * x)
            self.plant(LAMP, x * 6.7, 7.8, 0.0, 3.64, 90.0 * x)
            self.plant(BENCH, x * 4.8, -4.8, 0.0, 0.94, 180.0)
            self.plant(TREE, x * 5.75, -9.8, -0.02, 7.66, 137.0 * x)
            self.plant(TREE, x * 12.8, 1.35, -0.02, 9.52, 18.0 + 70.0 * x)
            self.plant(TREE, x * 12.3, 14.58, -0.02, 8.4, 120.0 + 53.0 * x)
        self.slab("Walk", 0.0, 19.23, 0.004, 64.0, 5.6, 0.076)
        if sid == "u04a_s2":
            vase = self.labels.get("CLUTTER_" + sid + "_00_ceramic_vase_01")
            if vase:
                self.place(vase, None, -30.0, 80.0, 76.0, 36.0, 0.32)

    def street(self):
        sid, r = self.scene["id"], self.radius
        self.slab("Road", 0.0, 0.0, -0.075, 128.0, 132.0, 0.12)
        if sid not in AVENUE:
            for actor in self.items.get("city_skyline", []):
                self.place(actor, NORTH + "/" + STREET, 0.0, 9500.0, -12.0)
            for actor in self.items.get("street", []):
                actor.static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_Walk"))
            self.slab("Walk", 0.0, 1.9, 0.013, 74.0, 8.35, 0.09)
            self.slab("Walk", 0.0, r - 0.6, 0.022, 68.0, 5.0, 0.09)
            for sign in (-1, 1):
                self.slab("Stone", 0.0, 1.9 + sign * 4.27, 0.026, 74.0, 0.22, 0.14)
                self.slab("Stone", 0.0, r - 0.6 + sign * 2.48, 0.03, 68.0, 0.22, 0.14)
                self.plant(LAMP, sign * 6.2, r - 2.12, 0.0, 4.26, 90.0 * sign)
                self.raised_bed(sign * 8.05, 4.86, 0.02)
            for k in range(-4, 5):
                self.slab("Chalk", k * 5.4, 9.8, 0.006, 2.5, 0.098, 0.018)
            for i in range(7):
                self.slab("Chalk", -3.6, 6.95 + i * 0.86, 0.007, 2.36, 0.37, 0.02)
            for i, x in enumerate((-20.0, -13.0, -7.75, 1.5, 11.5, 18.6)):
                self.plant(TREE, x, r - 1.0, 0.0, 6.7 + 1.3 * (i % 3), i * 139.0)
        for i, x in enumerate((-17.0, -8.0, 4.0, 15.0)):
            self.plant(TREE, x, -13.5, 0.0, 7.43 + i * 0.59, 110.0 * i)
        for x in (-12.0, 12.0):
            self.plant(LAMP, x, -9.0, 0.0, 3.9, 0.0)
        self.slab("Walk", 0.0, -10.5, 0.018, 70.0, 4.0, 0.09)
        if sid == "u06b_s2":
            self.market()

    def market(self):
        # Keep both original learning targets, including the eye as a tabletop optical exhibit.
        (eye,) = self.items["eye_model"]
        (shelf,) = self.items["market_shelf"]
        self.slab("Stone", 1.887, 1.49, 0.853, 1.82, 0.77, 0.83, True)
        self.slab(OAK, 1.887, 1.49, 0.899, 1.9, 0.83, 0.058)
        self.place(eye, None, 189.0, 149.0, 90.0, 0.0, 0.195)
        self.put(NOTEBOOK, 1.42, 1.48, 0.905, -8.0)
        self.place(shelf, None, -140.0, 180.0, 2.0)
        self.slab(OAK, 0.0, 2.43, 2.88, 5.73, 0.30, 0.28)
        for i, x in enumerate((-2.68, 2.68)):
            self.slab(OAK, x, 2.36, 2.76, 0.16, 0.21, 2.75, True)
            self.slab(OAK, x, 1.57, 2.73, 0.106, 2.11, 0.15)
        for i in range(24):
            mat = DISTRICT + ("RW10_Teal" if i % 2 == 0 else "RW10_Linen")
            x = (i - 11.5) * 0.25
            self.slab(mat, x, 1.49, 2.90, 0.25, 2.44, 0.044)
            self.slab(mat, x, 0.27, 2.89, 0.25, 0.024, 0.22)
        self.plant(PLANTER, 3.09, 1.74, 0.022, 0.84, 90.0)
        self.plant(SHRUB, 3.09, 1.74, 0.77, 0.58, 39.0)

    def dress(self):
        sid = self.scene["id"]
        if self.style in ("space", "fleet", "theatre"):
            return 0
        if any(actor.actor_has_tag(MARK) for actor in self.labels.values()):
            raise RuntimeError("已经布置街区 " + sid)
        self.sky()
        if not self.indoor:
            for actor in self.labels.values():
                if isinstance(actor, self.u.StaticMeshActor) and self.u.SystemLibrary.is_valid(actor):
                    self.shade(actor.static_mesh_component)
        self.sun()
        self.horizon()
        self.frontage()
        if sid in ("u03b_s8", "u03c_s3", "u03c_s5"):
            self.trail()
        if sid == "u03c_s3":
            self.cottage()
        if sid in ("u03c_s3", "u03c_s5"):
            self.hikers()
        if sid == "u02a_s1":
            self.coastal_village()
        if sid == "u05a_s4":
            self.launch_site()
        ground = self.labels.get("FLOOR_" + sid)
        if self.style in ("shore", "park"):
            if self.style == "park" and ground:
                ground.static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_Meadow"))
            self.promenade()
        elif self.style in ("street", "avenue"):
            if ground:
                ground.static_mesh_component.set_material(0, self.asset(DISTRICT + "Bay_Road"))
            self.street()
        return self.count
