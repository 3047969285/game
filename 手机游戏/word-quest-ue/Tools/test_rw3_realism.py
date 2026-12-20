import configparser
import json
import sys
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rw3_art import hero_spec, import_surfaces, portrait_color, portrait_response, surface
from rw3_cast import performance
from rw3_environments import OPEN, ORBIT, STAGE, envelope, shell_boxes
from rw3_playthrough import WARDROBE, check_wardrobe, run_plan
from rw3_realism import build_edition


class RealismCoverage(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes, _ = run_plan([], [])
        cls.sets = {s["id"]: s for _, ss in cls.routes for s in ss}

    def test_entire_book_and_camera_routes(self):
        self.assertEqual(len(self.routes), 18)
        self.assertEqual(len(self.sets), 132)
        _, views = run_plan([], ["living", "window", "cafe", "chess", "conversation", "market",
                                 "u02a_s2.fleet", "u05a_s4.launch", "u05b_s1.far_side"])
        self.assertEqual(sum(map(len, views.values())), 9)
        with self.assertRaises(ValueError):
            run_plan(["L_U01_A"], ["market"])
        with self.assertRaises(ValueError):
            run_plan(["L_U01_A", "L_U01_A"], [])
        with self.assertRaises(ValueError):
            run_plan([], ["living", "living"])

    def test_new_walls_clear_authored_views_and_performers(self):
        count = 0
        for sid, scene in self.sets.items():
            room = envelope(scene)
            if not room:
                continue
            count += 1
            for mark in scene["people"] + scene["shots"]:
                for axis, value in zip("xy", mark["pos"]):
                    self.assertGreaterEqual(value - room[axis][0], 1.349, sid)
                    self.assertGreaterEqual(room[axis][1] - value, 1.349, sid)
            boxes = shell_boxes(room)
            self.assertEqual(sum("interactive:door" in b["tags"] for b in boxes), 1)
            self.assertEqual(sum("glass" in b["tags"] for b in boxes), 0 if sid in STAGE else 2)
            self.assertTrue(all(min(b["size"]) > 0 for b in boxes), sid)
        self.assertEqual(count, 47)

    def test_existing_enclosures_and_exteriors_do_not_get_a_second_room(self):
        for sid, scene in self.sets.items():
            if scene.get("room") or sid in OPEN | ORBIT:
                self.assertIsNone(envelope(scene), sid)

    def test_cafe_and_chess_pair(self):
        for sid in ("u01a_s6", "u04a_s2"):
            scene = self.sets[sid]
            leads = [performance(scene, p, ["character:organizer"]) for p in scene["people"][:2]]
            self.assertEqual(leads, ["Me2026_Seat", "Lin_Seat"])

    def test_face_reviews_share_the_conversation_and_target_the_correct_seat(self):
        names = ["lin_face", "me_face", "lin_turn", "me_turn", "lin_detail", "me_detail"]
        _, shots = run_plan(["L_U01_A"], names)
        self.assertEqual(list(shots), ["u01a_s6"])
        self.assertEqual([shot[0] for shot in shots["u01a_s6"]], names)
        for name, eye, aim, fov in shots["u01a_s6"]:
            self.assertLess(eye[0] * aim[0], 0.)
            self.assertEqual(aim[0] > 0., name.startswith("lin_"))
            self.assertTrue(1.1 < aim[2] < 1.35)
            if name.endswith("_detail"):
                self.assertTrue(20. <= fov < 30.)
            else:
                self.assertTrue(30. <= fov <= 42.)

    def test_painted_cloth_retains_its_texture_and_lighting(self):
        spec = dict(base_color=[.6, .72, .94], roughness=.5, metallic=0., base_texture="cloth.png")
        for name in ("Lin_Mist", "M_Me2026_Cotton", "M_Me2026_Wool"):
            u, texture = MagicMock(), object()
            u.EditorAssetLibrary.does_asset_exist.return_value = False
            mel = u.MaterialEditingLibrary
            nodes = [MagicMock() for _ in range(8 if name.endswith("_Wool") else 7)]
            mel.create_material_expression.side_effect = nodes
            result = surface(u, "/Game/Test", name, spec, {"cloth.png": texture})
            nodes[0].set_editor_property.assert_called_once_with("texture", texture)
            mel.set_material_instance_parent.assert_not_called()
            mel.connect_material_property.assert_any_call(nodes[-6], "", u.MaterialProperty.MP_BASE_COLOR)
            mel.connect_material_property.assert_any_call(nodes[-4], "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            u.EditorAssetLibrary.save_loaded_asset.assert_called_once_with(result, False)

    def test_adjacent_skin_maps_keep_one_tone_curve(self):
        face = portrait_response("Lin_Face", {})
        for name in ("Lin_Skin", "Lin_Lips"):
            self.assertEqual(face, portrait_response(name, {}))
        self.assertEqual(portrait_response("Lin_Iris_R", {}), portrait_response("Lin_Iris_L", {}))
        for part in ("Sclera", "Pupil"):
            self.assertEqual(portrait_response("M_Me2026_Iris", {}), portrait_response("M_Me2026_" + part, {}))

    def test_closeup_maps_are_resident_only_for_faces_and_hair(self):
        u = MagicMock()
        u.Texture2D = MagicMock
        maps = ["T_Lin_Face.png", "T_Lin_Skin.png", "T_Lin_Eye_R.png", "T_Me2026_Iris.png",
                "T_Lin_Silk.png", "T_Me2026_Hair.png", "T_Lin_Mist.png", "T_Me2026_Cotton.png"]
        specs = {name: {"base_texture": name} for name in maps}
        specs.update(lips=specs[maps[0]], necklace={})
        textures = [MagicMock() for _ in maps]
        textures[-2].get_editor_property.return_value = False
        with patch("rw3_art.import_file", side_effect=[(t, []) for t in textures]) as loader, patch("rw3_art.surface"):
            materials = import_surfaces(u, Path("source"), "/Game/Test", specs)
        self.assertEqual(set(materials), set(specs))
        self.assertEqual(loader.call_count, len(maps))
        for tex in textures[:-2]:
            tex.set_editor_property.assert_any_call("compression_settings", u.TextureCompressionSettings.TC_BC7)
            tex.set_editor_property.assert_any_call("never_stream", True)
            u.EditorAssetLibrary.save_loaded_asset.assert_any_call(tex, False)
        textures[-2].set_editor_property.assert_any_call("srgb", True)
        textures[-2].set_editor_property.assert_any_call("never_stream", False)
        textures[-1].set_editor_property.assert_not_called()

    def test_unsaved_portrait_texture_aborts_before_material_creation(self):
        u = MagicMock()
        u.Texture2D = MagicMock
        u.EditorAssetLibrary.save_loaded_asset.return_value = False
        with patch("rw3_art.import_file", return_value=(MagicMock(), [])), patch("rw3_art.surface") as make:
            with self.assertRaisesRegex(RuntimeError, "T_Lin_Face.png"):
                import_surfaces(u, Path("source"), "/Game/Test", {"Lin_Face": {"base_texture": "T_Lin_Face.png"}})
        make.assert_not_called()

    def test_missing_paint_and_unconnected_nodes_abort_import(self):
        u = MagicMock()
        spec = dict(base_color=[.4, .2, .18], roughness=.4, metallic=0., base_texture="face.png")
        with self.assertRaises(KeyError):
            portrait_color(u, object(), "Lin_Face", spec, {})
        u.MaterialEditingLibrary.connect_material_expressions.return_value = False
        with self.assertRaises(RuntimeError):
            portrait_color(u, object(), "Lin_Face", spec, {"face.png": object()})
        u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_wardrobe_rejects_old_fabric_or_empty_component_override(self):
        component = MagicMock()
        for identity, expected in WARDROBE.items():
            materials = []
            for name in sorted(expected):
                material = MagicMock()
                material.get_name.return_value = name
                materials.append(material)
            component.get_num_materials.return_value = len(materials)
            component.get_material.side_effect = materials.__getitem__
            self.assertEqual(check_wardrobe(component, "SK_RW3_" + identity), len(expected))
            materials[0].get_name.return_value = "Lin_Ivory" if identity == "Lin" else "M_Me2026_Cotton"
            with self.assertRaisesRegex(RuntimeError, "三视图"):
                check_wardrobe(component, "SK_RW3_" + identity + "_Seat")
            materials[0] = None
            with self.assertRaisesRegex(RuntimeError, "未绑定"):
                check_wardrobe(component, "SK_RW3_" + identity)

    def test_timeline_fade_checks_the_actual_parent_and_rejects_old_or_missing_materials(self):
        component = MagicMock()
        slots = []
        for name in sorted(WARDROBE["Lin"]):
            instance, parent = MagicMock(), MagicMock()
            instance.get_class.return_value.get_name.return_value = "MaterialInstanceDynamic"
            instance.get_editor_property.return_value = parent
            parent.get_name.return_value = name
            slots.append(instance)
        component.get_num_materials.return_value = len(slots)
        component.get_material.side_effect = slots.__getitem__
        self.assertEqual(check_wardrobe(component, "SK_RW3_Lin_Seat"), len(slots))
        for instance in slots:
            instance.get_editor_property.assert_called_once_with("parent")
        slots[0].get_editor_property.return_value.get_name.return_value = "Lin_Ivory"
        with self.assertRaisesRegex(RuntimeError, "三视图"):
            check_wardrobe(component, "SK_RW3_Lin_Seat")
        slots[0].get_editor_property.return_value = None
        with self.assertRaisesRegex(RuntimeError, "未绑定"):
            check_wardrobe(component, "SK_RW3_Lin_Seat")

    def test_layer_cues_only_fill_unconfigured_scenes(self):
        config = configparser.ConfigParser()
        config.read(Path(__file__).with_name("RW3Realism.ini"))
        missing = {key for key, scene in self.sets.items()
                   if not {"initial_layer", "then_sentence", "now_sentence"}.intersection(scene)
                   and any(item.get("layer") == "now" for item in scene["people"] + scene["props"])}
        self.assertEqual(set(config["RW3.Reveal"]), missing)
        self.assertEqual(config.getint("RW3.Reveal", "u02a_s8"), 1)
        self.assertEqual(config.getint("RW3.Reveal", "u02a_s1"), -3)
        for key in missing:
            self.assertNotEqual(config.getint("RW3.Reveal", key), 0)

    def test_literal_roles_and_reclining_people_are_preserved(self):
        scene = self.sets["u01a_s1"]
        self.assertTrue(all(performance(scene, p, ["character:paul"]) is None for p in scene["people"]))
        for role, pose in (("child_3", "stand"), ("girl_2", "lie_read"), ("me", "lie_sleep")):
            self.assertIsNone(performance({"id": "u03b_s5"}, {"role": role, "pose": pose}, ["character:lin"]))

    def test_reject_invalid_batches_before_opening_engine(self):
        for delivery in ([], ["L_U00_A"], ["props", "props"], ["heroes", "../other"]):
            with self.assertRaises(ValueError):
                build_edition(None, None, delivery)

    def test_material_inputs_fail_closed(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            spec = {"base_color": [.5, .6, .8], "metallic": .1, "roughness": .4}
            for override, error in (({"specular": 4}, ValueError), ({"roughness": float("nan")}, ValueError),
                                    ({"base_texture": "../face.png"}, ValueError),
                                    ({"base_texture": "missing.png"}, FileNotFoundError)):
                (folder / "materials.json").write_text(json.dumps({"skin": {**spec, **override}}))
                with self.assertRaises(error):
                    hero_spec(folder)
