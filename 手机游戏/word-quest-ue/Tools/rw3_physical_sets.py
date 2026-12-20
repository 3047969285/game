"""Seat real props on their supports, keeping the lesson actors and their vocabulary bindings."""
from room_shell import ARCH_MI, ARCH_MESH
from rw3_campus import MODEL, NORTH, STREET, TREE, daylight, north_bank
from textbook_scene_contract import world_cm

PROPS = "/Game/Memory/Props/"
HERO = PROPS + "Hero/"
OAK = HERO + "Materials/MI_reading_table_oak"
LEATHER = HERO + "Materials/MI_headphones_leather"
TEA = "/Game/PolyHaven/Models/tea_set_01/tea_set_01_2k/StaticMeshes/tea_set_01_"
PHONE = HERO + "SM_phone"
NOTEBOOK = PROPS + "SM_notebook"
BOOK = PROPS + "SM_book"
LAMP = "/Game/PolyHaven/Models/street_lamp_01/street_lamp_01_2k/StaticMeshes/street_lamp_01_2k"
PLANTER = "/Game/PolyHaven/Models/planter_box_01/planter_box_01_2k/StaticMeshes/planter_box_01_2k"
BENCH = "/Game/PolyHaven/Models/painted_wooden_bench/painted_wooden_bench_2k/StaticMeshes/painted_wooden_bench_2k"
REPLACEMENTS = {"bubble", "message_drop", "tone_ripple", "network_node", "speech_bubble"}


class PhysicalSet:
    def __init__(self, stage, scene, actors):
        self.stage, self.scene, self.u = stage, scene, stage.u
        self.origin = self.u.Vector(*world_cm(scene, (0., 0., 0.)))
        self.labels = {a.get_actor_label(): a for a in actors}
        self.items = {}
        for actor in actors:
            for tag in actor.tags:
                if str(tag).startswith("kit:"):
                    self.items.setdefault(str(tag)[4:], []).append(actor)
        for group in self.items.values():
            group.sort(key=lambda a: a.get_actor_label())

    def asset(self, path):
        if path not in self.stage.resources:
            obj = self.u.load_asset(path)
            if obj is None:
                raise FileNotFoundError(path)
            self.stage.resources[path] = obj
        return self.stage.resources[path]

    def place(self, actor, path, x, y, bottom, yaw=0., scale=1., material=None):
        """Local centimetres. Mesh pivots in the scanned sets can be far outside their bounds."""
        u = self.u
        if isinstance(actor, str):
            label = "Interior_" + self.scene["id"] + "_" + actor
            if label not in self.labels:
                self.labels[label] = self.stage.spawn(u.StaticMeshActor, label, world_cm(self.scene, (0., 0., 0.)),
                                                     ["set:" + self.scene["id"], "layer:always", "interior_detail"])
            actor = self.labels[label]
            actor.static_mesh_component.set_collision_profile_name("NoCollision")
        actor.modify()
        comp = actor.static_mesh_component
        comp.modify()
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        if path:
            mesh = self.asset(path)
            comp.set_static_mesh(mesh)
            comp.set_editor_property("override_materials", [])
        if material:
            comp.set_material(0, self.asset(material))
        actor.set_actor_rotation(u.Rotator(yaw=yaw), False)
        actor.set_actor_scale3d(u.Vector(*(scale if isinstance(scale, tuple) else (scale,) * 3)))
        centre, extent = actor.get_actor_bounds(False)
        target = self.origin + u.Vector(x, y, bottom + extent.z)
        actor.set_actor_location(actor.get_actor_location() + (target - centre), False, True)
        measured, half = actor.get_actor_bounds(False)
        if (measured - target).length() > .15 or min(half.x, half.y, half.z) <= 0.:
            raise RuntimeError("物件未落到支撑面 " + actor.get_actor_label())
        return bottom + 2 * half.z

    def cafe(self):
        u = self.u
        centre, extent = self.items["cafe_table"][0].get_actor_bounds(False)
        top = centre.z + extent.z - self.origin.z
        drops = self.items["message_drop"]
        for chair in self.items["chair"]:
            chair.static_mesh_component.set_material(0, self.asset(OAK))
            chair.static_mesh_component.set_material(1, self.asset(LEATHER))
        cups = sorted(self.items["coffee_cup"], key=lambda a: a.get_actor_location().x)
        # The handle offsets the centre of the cup's measured box by 13 mm.
        for i, sign in enumerate((-1, 1)):
            x = sign * 22
            self.place(drops[2 * i], PHONE, x, -17., top, -sign * 73.)
            self.place(drops[2 * i + 1], TEA + "saucer_circular_03", x, 1., top)
            self.place(cups[i], TEA + "cup_small_01", x + 1.3 * sign, 1., top + .57, sign * 90.)
        # Keep each lid in the same local frame as the body of its original scanned set.
        pot = self.items["tone_ripple"][0]
        self.place(pot, TEA + "teapot_01", -3., 11., top, -40.)
        self.place(drops[5], TEA + "teapot_01_lid", -3.20, 10.22, top + 11.65, -40.)
        self.place(drops[4], TEA + "sugar_cup_01", 14., 17., top, -14.)
        self.place(self.items["chess_set"][0], TEA + "sugar_cup_01_lid", 14., 17., top + 6.65, -14.)
        counter = self.labels["SURFACE_u01a_s6_08_marble"]
        c, h = counter.get_actor_bounds(False)
        shelf = c.z + h.z - self.origin.z
        jug = "/Game/PolyHaven/Models/jug_01/jug_01_2k/StaticMeshes/jug_01_2k"
        self.place(drops[6], jug, -34., 290., shelf, 23.)
        self.place(self.labels["DETAIL_u01a_s6_04_standing_picture_frame_01_0"], TEA + "cup_small_02",
                   -8., 286., shelf, -51.)
        for i in range(3):
            self.place("Cup" + str(i), TEA + "cup_small_01", 7. + 14. * i, 286., shelf, -32. + 11. * i)
        for i in range(4):
            path = "/Game/PolyHaven/Models/book_encyclopedia_set_01/book_encyclopedia_set_01_2k/StaticMeshes/"
            self.place("Book" + str(i), path + f"book_encyclopedia_set_01_book{i + 5:02d}",
                       82.4 + 5.5 * i, 288., shelf, 0., .86)
        self.cafe_lighting()

    def cafe_lighting(self):
        u = self.u
        key = self.labels["KEY_u01a_s6"]
        start = self.origin + u.Vector(-338., -145., 221.)
        key.set_actor_location(start, False, True)
        key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(start, self.origin + u.Vector(0., 20., 93.)), False)
        light = key.light_component
        light.set_light_color(u.LinearColor(.92, .96, 1., 1.))
        light.set_editor_property("source_width", 212.)
        light.set_editor_property("source_height", 168.)
        light.set_editor_property("contact_shadow_length", .035)
        light.set_intensity(315.)
        fill = self.labels["FILL_u01a_s6"].light_component
        fill.set_light_color(u.LinearColor(1., .87, .74, 1.))
        fill.set_intensity(96.)
        for side in (0, 1):
            lamp = self.labels["Pendant_u01a_s6_" + str(side)].light_component
            lamp.set_intensity(530.)
            lamp.set_editor_property("source_radius", 14.)
        # A shallow wall wash gives the counter a separate light source from the window.
        name = "Interior_u01a_s6_Counter"
        if name not in self.labels:
            self.labels[name] = self.stage.spawn(u.RectLight, name, world_cm(self.scene, [.16, 2.29, 2.65]),
                                                ["set:u01a_s6", "layer:always", "interior_detail"])
        actor = self.labels[name]
        actor.set_actor_rotation(u.Rotator(pitch=-69., yaw=90.), False)
        source = actor.light_component
        source.set_mobility(u.ComponentMobility.MOVABLE)
        source.set_editor_property("source_width", 158.)
        source.set_editor_property("source_height", 24.)
        source.set_editor_property("attenuation_radius", 261.)
        source.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        source.set_light_color(u.LinearColor(1., .67, .39, 1.))
        source.set_intensity(160.)
        # The original partitions stopped below the ceiling. Extend them to the enclosing shell.
        for suffix, y in [("00_brick_red", 321.), ("03_plaster_warm", -488.)]:
            wall = self.labels["SURFACE_u01a_s6_" + suffix]
            half = wall.static_mesh_component.get_editor_property("static_mesh").get_bounds().box_extent
            scale = (449.99 / half.x, 8.5 / half.y, 202.5 / half.z)
            self.place(wall, None, 15., y, 0., scale=scale)

    def readers(self):
        """Keep the authored student and engineer roles with fully dressed, rigged supporting actors."""
        from textbook_missing_sets import _stage
        from rw3_environments import actor_groups
        eas = self.stage.eas
        roles = {"student_3": "maria", "engineer_1": "paul", "engineer_2": "jack"}
        for i, person in enumerate(self.scene["people"]):
            role = person["role"]
            if role not in roles:
                continue
            root, = [a for a in self.labels.values() if a.actor_has_tag("actor:" + role)]
            if root.actor_has_tag("source:MHC_snapshot"):
                attached = []
                for part in self.labels.values():
                    if not any(str(t).startswith("character_part:") for t in part.tags):
                        continue
                    parent = part.get_attach_parent_actor()
                    if parent and parent.actor_has_tag("memory_face"):
                        parent = parent.get_attach_parent_actor()
                    if parent == root or part.actor_has_tag("instance:" + role):
                        attached.append(part)
                label = root.get_actor_label()
                item = dict(person, character=roles[role], requested_pose=person["pose"])
                _stage((self.u, eas, self.stage.resources), self.scene, item, i)
                for old in [*attached, root]:
                    self.labels.pop(old.get_actor_label())
                    if not eas.destroy_actor(old):
                        raise RuntimeError("未移除旧配角 " + label)
                group = actor_groups(eas.get_all_level_actors())[self.scene["id"]]
                root, = [a for a in group if a.actor_has_tag("actor:" + role)]
                root.set_actor_label(label)
                self.labels[label] = root
                self.stage.finish_hair([root])
            body, = [c for c in root.get_components_by_class(self.u.SkeletalMeshComponent)
                     if c.get_name().lower() == "body"]
            fingers = [body.get_socket_location("middle_02_" + side) for side in ("l", "r")]
            centre = (fingers[0] + fingers[1]) * .5 - self.origin
            self.u.log(f"RW3_READER {role} {centre} {fingers[0] - fingers[1]}")
            if person["pose"] == "sit_phone":
                name = "Held_" + role
                self.place(name, PHONE, centre.x, centre.y, centre.z - .72)
                phone = self.labels["Interior_" + self.scene["id"] + "_" + name]
                phone.set_actor_rotation(self.u.Rotator(roll=-72., yaw=float(person["yaw"])), False)

    def library(self):
        self.readers()
        bubbles = self.items["bubble"]
        for i, shelf in enumerate(self.items["library_shelf"]):
            self.place(shelf, PROPS + "SM_library_shelf", -394. + i * 309., 309., 0.)
            covers = {"wood": OAK, "book0": HERO + "Materials/MI_recipe_book_cover",
                      "book3": HERO + "Materials/MI_recipe_book_cloth",
                      "book4": HERO + "Materials/MI_recipe_book_paper"}
            for index, mat in enumerate(shelf.static_mesh_component.get_materials()):
                part = mat.get_name().rsplit("_", 1)[-1]
                if part in covers:
                    shelf.static_mesh_component.set_material(index, self.asset(covers[part]))
        self.place("DeskPanel", ARCH_MESH, -240., 80., 23., scale=(2.26, .04, .48), material=OAK)
        self.place(bubbles[0], PHONE, -288., 56., 75., 24.)
        self.place(bubbles[1], BOOK, -193., 54., 75., -9.)
        self.place(bubbles[2], NOTEBOOK, -244., 109., 75., 4.)
        self.place(bubbles[3], PLANTER, 381., 8., 2.1, 90.)
        self.place(bubbles[4], PLANTER, 968., -45., 2.1, 90.)
        self.place(self.labels["CLUTTER_u01a_s4_00_jug_01"], BOOK, -343., 103., 75., 6.)
        self.place(self.labels["CLUTTER_u01a_s4_01_tea_set_01"], PHONE, -199., 103., 75., -14.)

        self.place("Ceiling", ARCH_MESH, -240., 136., 322., scale=(6.9, 4.39, .16), material=ARCH_MI + "plaster")
        self.place("Stone", ARCH_MESH, -240., 136., -4., scale=(6.9, 4.39, .04), material=ARCH_MI + "wood_floor")
        self.place("Beam", ARCH_MESH, -240., -58., 300., scale=(6.9, .19, .22), material=OAK)
        for i, x in enumerate((-569., 93.)):
            self.place("Column" + str(i), ARCH_MESH, x, -58., 0., scale=(.21, .21, 3.), material=ARCH_MI + "plaster_warm")
        for i, (x, y, width, depth) in enumerate([(-240., 347., 6.9, .17), (-570., 137., .17, 4.1)]):
            self.place("Lintel" + str(i), ARCH_MESH, x, y, 295., scale=(width, depth, .27),
                       material=ARCH_MI + "plaster_warm")
        light_name = "Interior_u01a_s4_Reading"
        if light_name not in self.labels:
            self.labels[light_name] = self.stage.spawn(self.u.RectLight, light_name, world_cm(self.scene, (-2.4, -.25, 2.92)),
                                                       ["set:u01a_s4", "layer:always", "interior_detail"])
        lamp = self.labels[light_name]
        lamp.set_actor_rotation(self.u.Rotator(pitch=-57., yaw=90.), False)
        light = lamp.light_component
        light.set_mobility(self.u.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity_units", self.u.LightUnits.LUMENS)
        light.set_editor_property("source_width", 221.)
        light.set_editor_property("source_height", 72.)
        light.set_editor_property("attenuation_radius", 512.)
        light.set_light_color(self.u.LinearColor(1., .92, .84, 1.))
        light.set_intensity(1250.)
        if self.u.EditorAssetLibrary.does_asset_exist(NORTH + "/" + MODEL):
            north_bank(self)
            for i, x in enumerate((-576., 1698.)):
                self.place("Lantern" + str(i), LAMP, x, 827., 0., 90.)

    def street(self):
        daylight(self, 9700., 265000., 118000.)
        self.place("Paving", ARCH_MESH, 0., 8400., -24., scale=(310., 220., .22), material=ARCH_MI + "asphalt")
        self.place("Sidewalk", ARCH_MESH, 0., 1030., -2., scale=(41., 3.6, .12), material=ARCH_MI + "concrete")
        height = self.asset(TREE).get_bounds().box_extent.z * 2
        for i, x in enumerate((-1900., -1340., -807., 843., 1370., 1890.)):
            self.place("PlaneTree" + str(i), TREE, x, 1290., -1., 117.5 * i, (607. + i % 3 * 47.) / height)
        for i, x in enumerate((-683., 692.)):
            self.place("Corner" + str(i), LAMP, x, 926., 10., 90.)
        self.place("Median", ARCH_MESH, 0., 2280., -3., scale=(88., 2., .17), material=ARCH_MI + "grass")
        for i, x in enumerate((-2540., -1860., -1120., -590., 420., 1140., 1830., 2550.)):
            self.place("MedianTree" + str(i), TREE, x, 2280., 12., i * 137., (520. + 70. * (i % 3)) / height)
        for i in range(-5, 6):
            self.place("Crossing" + str(i), ARCH_MESH, 0., 1725. + i * 78., -.75,
                       scale=(3.4, .36, .009), material=ARCH_MI + "plaster")
        street = NORTH + "/" + STREET
        for a in self.items["city_skyline"]:
            old = a.actor_has_tag("layer:then")
            if self.u.EditorAssetLibrary.does_asset_exist(street):
                self.place(a, street, -950. if old else 0., 10850. if old else 9950., -2.)
            else:
                self.place(a, HERO + "SM_city_skyline", -880. if old else 0., 7250., -2., scale=4.8 if old else 5.6)
        nodes = self.items["network_node"]
        if self.scene["id"] == "u01b_s1":
            self.place(nodes[0], LAMP, -501., 542., 2., 90.)
            self.place(nodes[1], PLANTER, -170., 541., 2.)
            self.place(nodes[2], LAMP, 492., 542., 2., 90.)
        else:
            top = self.place(self.items["coffee_table"][0], None, 0., 0., 0., 90.)
            self.place(self.items["photo_album"][0], PROPS + "SM_photo_album", 0., 0., top, -8.)
            phone = self.labels["CLUTTER_u01b_s8_00_chess_set"]
            self.place(phone, PHONE, -35., -3., top, 12.)
            tags = [t for t in phone.tags if not str(t).startswith("layer:")]
            phone.set_editor_property("tags", [*tags, self.u.Name("layer:then")])
            for i, sign in enumerate((-1, 1)):
                self.place(nodes[i], LAMP, sign * 500., 715., 0., 90.)
                self.place(nodes[2 + i], PLANTER, sign * 346., 531., 0.)
                self.place(nodes[4 + i], BENCH, sign * 218., 422., 0., sign * 18., .85)

    def dining(self):
        atlas = NORTH + "/SM_RW3_Atlas"
        if self.u.EditorAssetLibrary.does_asset_exist(atlas):
            self.place(self.items["world_map"][0], atlas, 0., 287.3, 120.)
        top = self.place(self.items["dining_table"][0], PROPS + "SM_dining_table", 0., 80., 0.)
        self.place(self.items["coffee_cup"][0], TEA + "cup_small_01", -37., 72., top, -60.)
        self.place(self.items["speech_bubble"][0], PHONE, 45., 58., top, 7.)
        self.place(self.labels["CLUTTER_u03b_s3_00_stationery_supplies"], NOTEBOOK, -10., 74., top, 8.)
        self.place(self.labels["CLUTTER_u03b_s3_01_tea_set_01"], TEA + "cup_small_02", 47., 89., top, 48.)


LAYOUTS = {"u01a_s4": PhysicalSet.library, "u01a_s6": PhysicalSet.cafe, "u01b_s1": PhysicalSet.street,
           "u01b_s8": PhysicalSet.street, "u03b_s3": PhysicalSet.dining}


def furnish(stage, scene, actors):
    sid = scene["id"]
    if sid not in LAYOUTS:
        return 0
    interior = PhysicalSet(stage, scene, actors)
    if sid in ("u01a_s4", "u03b_s3"):
        # The imported antique chair measured only 28 cm across. Match the seat to an adult pelvis.
        for i, chair in enumerate(interior.items.get("chair", [])):
            pos = chair.get_actor_location() - interior.origin
            interior.place(chair, PROPS + "SM_chair", pos.x, pos.y, 0., 180. if i < 2 else 0., (1.1, 1., .92))
            chair.static_mesh_component.set_material(0, interior.asset(OAK))
            chair.static_mesh_component.set_material(1, interior.asset(LEATHER))
    targets = [actor for name in REPLACEMENTS for actor in interior.items.get(name, [])]
    expected = sum(p["kit"] in REPLACEMENTS for p in scene["props"])
    if len(targets) != expected:
        raise ValueError(f"{sid} 需要 {expected} 个教学实物，找到 {len(targets)} 个")
    LAYOUTS[sid](interior)
    for actor in targets:
        mesh = actor.static_mesh_component.get_editor_property("static_mesh")
        if not mesh or mesh.get_name().removeprefix("SM_") in REPLACEMENTS:
            raise ValueError("教学实物未就位 " + actor.get_actor_label())
    return len(targets)
