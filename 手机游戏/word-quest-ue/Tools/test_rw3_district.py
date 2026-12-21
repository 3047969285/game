"""Regression checks for shared scenery across the full six-unit lesson selection."""

import sys
from collections import Counter
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rw3_bay_materials import DISTRICT, PAVING, SITES, Graph, import_collection, surface_code
from rw3_district import AVENUE, BANK, CAMPUS, HISTORIC, MARK, Quarter, location, setback
from rw3_environments import ORBIT, STAGE
from rw3_playthrough import run_plan


class DistrictTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes, _ = run_plan([], [])
        cls.scenes = {s["id"]: s for _, scenes in cls.routes for s in scenes}

    def test_all_book_routes_keep_their_lesson_sets(self):
        styles = Counter(map(location, self.scenes.values()))
        self.assertEqual(
            styles,
            {
                "park": 5,
                "shore": 1,
                "avenue": 2,
                "street": 19,
                "indoor": 69,
                "exhibition": 6,
                "landscape": 16,
                "space": 8,
                "fleet": 1,
                "theatre": 5,
            },
        )
        for _, scenes in self.routes:
            self.assertTrue(any(location(s) not in ("space", "fleet", "theatre") for s in scenes))
        self.assertEqual(location(self.scenes[BANK]), "shore")
        self.assertEqual({s for s, v in self.scenes.items() if location(v) == "avenue"}, AVENUE)
        self.assertEqual({s for s, v in self.scenes.items() if location(v) == "park"}, CAMPUS)

    def test_space_ocean_and_stage_keep_original_art_direction(self):
        for sid in set(ORBIT) | set(STAGE) | {"u02a_s2"}:
            stage = MagicMock()
            self.assertEqual(Quarter(stage, self.scenes[sid], []).dress(), 0)
            stage.spawn.assert_not_called()
            stage.eas.destroy_actor.assert_not_called()

    def test_historic_scenes_have_no_modern_frontage(self):
        for sid in HISTORIC:
            block = Quarter(MagicMock(), self.scenes[sid], [])
            with patch.object(block, "put") as insert:
                block.frontage()
                insert.assert_not_called()

    def test_daylight_is_shared_only_by_modern_exteriors(self):
        for sid in [BANK, "u01b_s1", "u04a_s2", "u06b_s2", "u03c_s5", "u01a_s6"]:
            with self.subTest(sid=sid):
                stage = MagicMock()
                block = Quarter(stage, self.scenes[sid], [])
                block.labels.update({"KEY_" + sid: MagicMock(), "FILL_" + sid: MagicMock()})
                block.sun()
                if sid == "u01a_s6":
                    stage.spawn.assert_not_called()
                    continue
                sun = stage.spawn.return_value.light_component
                sun.set_intensity.assert_called_once_with(7.25 if sid == "u03c_s5" else 750.0)
                sun.set_cast_shadows.assert_called_once_with(sid != "u03c_s5")
                with patch.object(block, "put") as place:
                    block.building("Arcade", 0.0, 17.0, 0.0)
                    self.assertEqual(place.call_args.kwargs, {"shadow": sid != "u03c_s5", "solid": True})

    def test_room_floor_ends_at_outer_wall(self):
        scene = self.scenes["u01a_s6"]
        floor = MagicMock(tags=[])
        floor.get_actor_label.return_value = "FLOOR_u01a_s6"
        ext = MagicMock(x=2250.0, y=2250.0, z=10.0)
        floor.get_actor_bounds.return_value = (None, ext)
        floor.get_actor_scale3d.return_value = MagicMock(x=45.0, y=45.0, z=0.2)
        block = Quarter(MagicMock(), scene, [floor])
        with patch.object(block, "place") as place, patch.object(block, "plant"), patch.object(block, "put"):
            block.courtyard()
        args, kwargs = place.call_args
        self.assertIs(args[0], floor)
        self.assertAlmostEqual(args[4], -20.1)
        # Room bounds refer to the inner wall faces, excluding the 15 cm masonry on both sides.
        self.assertAlmostEqual(args[2], 15.0)
        self.assertAlmostEqual(args[3], -70.0)
        self.assertAlmostEqual(kwargs["scale"][0], 9.0)
        self.assertAlmostEqual(kwargs["scale"][1], 9.7)
        self.assertEqual(kwargs["scale"][2], 0.2)

    def test_cam_and_dialogue_clearance_uses_every_authored_mark(self):
        for s in self.scenes.values():
            for group in ("shots", "people", "props"):
                for item in s.get(group, []):
                    far = max(abs(v) for v in item["pos"][:2])
                    self.assertGreaterEqual(setback(s) - far, 8.0)
        self.assertEqual(setback({}), 16.0)
        self.assertEqual(setback({"shots": [{"pos": [-23.1, 3.0, 440.0]}]}), 32.0)

    def test_set_tag_and_duplicate_guard(self):
        stage, existing = MagicMock(), MagicMock(tags=[MARK])
        existing.actor_has_tag.side_effect = lambda tag: tag == MARK
        block = Quarter(stage, self.scenes["u04a_s2"], [existing])
        self.assertEqual(block.tags, ["set:u04a_s2", "layer:always", MARK])
        with self.assertRaisesRegex(RuntimeError, "已经布置"):
            block.dress()
        stage.spawn.assert_not_called()

    def test_old_window_removal_must_succeed(self):
        stage, window = MagicMock(), MagicMock(tags=["environment:window_backdrop"])
        window.actor_has_tag.side_effect = lambda t: t in window.tags
        stage.eas.destroy_actor.return_value = False
        with self.assertRaisesRegex(RuntimeError, "旧窗景"):
            Quarter(stage, self.scenes["u04a_s1"], [window]).sky()
        stage.eas.destroy_actor.assert_called_once_with(window)
        stage.spawn.assert_not_called()

    def test_map_floor_and_masonry_have_world_scale_and_resolved_sizes(self):
        for key in PAVING:
            code = surface_code("Bay_" + key)
            self.assertIn("saturate(albedo)", code)
            self.assertNotIn("WIDTH", code)
            self.assertNotIn("HEIGHT", code)
        self.assertIn("float2(0.245,0.081)", surface_code("RW10_Brick"))
        self.assertIn("fwidth", surface_code("Bay_Walk"))
        self.assertNotIn("fwidth", surface_code("Bay_Meadow"))

    def test_material_graph_rejects_unconnected_output(self):
        u = MagicMock()
        u.MaterialEditingLibrary.connect_material_property.return_value = False
        graph = Graph(u, "Bay_Road")
        with self.assertRaisesRegex(RuntimeError, "Bay_Road"):
            graph.link(MagicMock(), "BASE_COLOR")
        u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_trail_preserves_lesson_actors_and_does_not_turn_mountains_into_walls(self):
        for sid, replacements in {
            "u03b_s8": {"road_sign": "Onward"},
            "u03c_s3": {"trail_sign": "Gorge", "gorge_valley": "Cirque"},
            "u03c_s5": {"base_camp_tent": "Tent", "snow_peak": "Cirque"},
        }.items():
            stage = MagicMock()
            props = {k: MagicMock(tags=["kit:" + k]) for k in replacements}
            block = Quarter(stage, self.scenes[sid], props.values())
            block.labels["FLOOR_" + sid] = MagicMock()
            with patch.object(block, "asset", side_effect=lambda name: name), patch.object(block, "plant"):
                block.trail()
            stage.spawn.assert_not_called()
            stage.eas.destroy_actor.assert_not_called()
            for key, kind in replacements.items():
                mesh = props[key].static_mesh_component
                mesh.set_static_mesh.assert_called_once_with(DISTRICT + "SM_RW3_" + kind)
                collision = "NoCollision" if kind == "Cirque" else "BlockAll"
                mesh.set_collision_profile_name.assert_called_once_with(collision)
                self.assertEqual(props[key].tags, ["kit:" + key])
            if sid == "u03c_s3":
                props["gorge_valley"].static_mesh_component.set_material.assert_called_once_with(
                    0, DISTRICT + "Terrain_Gorge"
                )

    def test_hiking_gear_keeps_four_ankle_attachments_and_face_materials(self):
        stage, face = MagicMock(), MagicMock()
        stage.u.Name.side_effect = str
        face.get_name.return_value = "Face"
        block = Quarter(stage, self.scenes["u03c_s5"], [])
        bodies = []
        for idx, role in enumerate(("zhang", "wang")):
            body, hiker = MagicMock(), MagicMock()
            body.get_name.return_value = "Body"
            bodies.append(body)
            hiker.get_components_by_class.return_value = [body, face]
            block.labels[f"ACTOR_u03c_s5_{idx:02d}_{role}"] = hiker
        with patch.object(block, "asset", side_effect=lambda name: name), patch.object(block, "put") as put:
            block.hikers()
            self.assertEqual(put.call_count, 4)
            self.assertEqual([c.args[0] for c in put.call_args_list], ["BootL", "BootR"] * 2)
            for binding in put.return_value.attach_to_component.call_args_list:
                self.assertEqual(binding.args[2:5], (stage.u.AttachmentRule.SNAP_TO_TARGET,) * 3)
            bindings = [call.args[:2] for call in put.return_value.attach_to_component.call_args_list]
            self.assertEqual(bindings, [(body, foot) for body in bodies for foot in ("foot_l", "foot_r")])
            face.set_material.assert_not_called()
            for body in bodies:
                body.set_material.assert_called_once_with(0, DISTRICT + "Thermal_Ink")
            bodies[0].does_socket_exist.return_value = False
            with self.assertRaisesRegex(RuntimeError, "踝关节"):
                block.hikers()
            bodies[0].does_socket_exist.return_value = True
            put.return_value.attach_to_component.return_value = False
            with self.assertRaisesRegex(RuntimeError, "未绑定"):
                block.hikers()

    def test_launch_camera_is_inside_tree_line(self):
        block = Quarter(MagicMock(), self.scenes["u05a_s4"], [])
        self.assertEqual(block.radius, 88.0)
        with patch.object(block, "slab"), patch.object(block, "put") as put:
            block.horizon()
        trees = [c.args for c in put.call_args_list if c.args[0] == "Grove"]
        self.assertEqual(len(trees), 9)
        for _, x, y, *rest in trees:
            self.assertGreater(x * x + y * y, (block.radius + 24.0) ** 2)

    def test_distant_rock_face_and_snow_are_distinct(self):
        alpine = surface_code("Terrain_Alpine")
        gorge = surface_code("Terrain_Gorge")
        self.assertNotEqual(alpine, gorge)
        self.assertNotIn("SNOW", alpine + gorge)
        self.assertIn("slope", alpine)

    def test_scan_fills_only_selected_surfaces(self):
        block = Quarter(MagicMock(), self.scenes[BANK], [])
        mesh = MagicMock()
        shared, unknown = MagicMock(), MagicMock()
        shared.get_name.return_value = "tree_small_02_leaves"
        unknown.get_name.return_value = "some_other_leaf"
        mesh.get_num_materials.return_value = 3
        mesh.get_material.side_effect = [unknown, None, shared]
        with patch.object(block, "asset", side_effect=lambda name: name):
            block.shade(mesh)
        mesh.set_material.assert_called_once_with(2, DISTRICT + "Bay_tree_small_02_leaves")

    def test_missing_scan_texture_stops_before_material_save(self):
        u = MagicMock()
        u.load_asset.side_effect = [MagicMock(), None]
        with self.assertRaisesRegex(FileNotFoundError, "leaves_alpha"):
            Graph(u, "Bay_tree_small_02_leaves").scanned("tree_small_02", "leaves_alpha")
        u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_building_does_not_silently_lose_material_or_collision(self):
        u, mesh = MagicMock(), MagicMock()
        slot = MagicMock(material_slot_name="RW10_Brick")
        with (
            patch("rw3_bay_materials.hero_spec", return_value={"RW10_Brick": {}}),
            patch("rw3_bay_materials.Graph"),
            patch("rw3_bay_materials.import_file", return_value=(mesh, [])),
        ):
            for slots in [[], [slot, slot], [MagicMock(material_slot_name="unknown")]]:
                mesh.get_editor_property.return_value = slots
                with self.assertRaisesRegex(ValueError, "未全部映射"):
                    import_collection(u, Path("campus"), "District10")
            mesh.get_editor_property.side_effect = lambda key: [slot] if key == "static_materials" else None
            with self.assertRaisesRegex(ValueError, "碰撞体"):
                import_collection(u, Path("campus"), "District10")
        u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_rebuilt_buildings_use_their_original_slot_names_and_walls(self):
        u, mesh, body = MagicMock(), MagicMock(), MagicMock()
        slot = MagicMock(material_slot_name="RW10_Cream.001")
        mesh.get_editor_property.side_effect = lambda key: [slot] if key == "static_materials" else body
        with (
            patch("rw3_bay_materials.hero_spec", return_value={"RW10_Cream": {}}),
            patch("rw3_bay_materials.Graph") as graph,
            patch("rw3_bay_materials.import_file", return_value=(mesh, [])) as source,
        ):
            import_collection(u, Path("campus"), "District10")
        self.assertEqual(len(source.call_args_list), 3)
        for call, stem in zip(source.call_args_list, SITES["District10"]):
            self.assertEqual(call.args[1:], (Path("campus/District10/SM_RW3_" + stem + ".fbx"), DISTRICT.rstrip("/")))
        slot.set_editor_property.assert_called_with("material_interface", graph.return_value.finish.return_value)
        body.set_editor_property.assert_called_with(
            "collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        )
        self.assertEqual(u.EditorAssetLibrary.save_loaded_asset.call_count, 3)
