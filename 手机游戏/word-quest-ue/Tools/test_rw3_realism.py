import configparser
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rw3_art import (facial_light_code, hero_spec, import_hero, import_surfaces, portrait_color, portrait_fill_code,
                     portrait_response, surface)
from rw3_campus import MESH_ORIGIN, STREET, import_campus, import_site_prop, survey_cm
from rw3_cast import performance
from rw3_environments import OPEN, ORBIT, STAGE, envelope, shell_boxes
from rw3_physical_sets import LAYOUTS, REPLACEMENTS, furnish
from rw3_playthrough import BookCheck, WARDROBE, check_wardrobe, run_plan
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

    def test_north_bank_uses_same_coordinates_as_lake(self):
        self.assertEqual(survey_cm(*MESH_ORIGIN), (600., 6000.))
        self.assertEqual(survey_cm(0., 0.), (-24600., 10600.))
        self.assertEqual(survey_cm(-246., -106.), (0., 0.))
        self.assertEqual(survey_cm(-241., 8.), (-500., 11400.))
        _, shots = run_plan(["L_U01_A"], ["campus_north", "campus_library"])
        self.assertEqual(list(shots), ["u01a_s4"])
        for name, eye, target, fov in shots["u01a_s4"]:
            self.assertTrue(1.55 <= eye[2] <= 1.8, name)
            self.assertGreater(target[1], 100.)
            self.assertLess(fov, 80.)

    def test_north_bank_rejects_missing_or_repeated_materials(self):
        mesh, slot = MagicMock(), MagicMock()
        slot.material_slot_name = "YTU_Stone"
        with patch("rw3_campus.import_file", return_value=(mesh, [])), \
                patch("rw3_campus.hero_spec", return_value={"YTU_Stone": {}, "YTU_EaveRed": {}}):
            for slots in ([slot], [slot, slot]):
                mesh.get_editor_property.return_value = slots
                with self.assertRaisesRegex(ValueError, "清单"):
                    import_campus(MagicMock(), Path("campus"))
        mesh.set_material.assert_not_called()

    def test_symbol_replacement_covers_every_affected_lesson(self):
        counts = {sid: sum(p["kit"] in REPLACEMENTS for p in s["props"]) for sid, s in self.sets.items()}
        targets = {sid: n for sid, n in counts.items() if n}
        self.assertEqual(targets, {"u01a_s4": 5, "u01a_s6": 8, "u01b_s1": 3, "u01b_s8": 6, "u03b_s3": 1})
        self.assertEqual(set(targets), set(LAYOUTS))
        self.assertEqual(furnish(None, self.sets["u01a_s1"], []), 0)
        for sid in targets:
            with self.assertRaisesRegex(ValueError, "教学实物"):
                furnish(MagicMock(), self.sets[sid], [])

    def test_atlas_and_street_require_distinct_complete_materials(self):
        shared = ["YTU_Bronze", "YTU_GlassMist", "YTU_Limestone"]
        specific = {STREET: "YTU_GlassSky", "SM_RW3_Atlas": "YTU_Brass"}
        specs = {name: {} for name in shared + list(specific.values())}
        for stem, required in specific.items():
            source = Path(stem + ".fbx")
            mesh, editor = MagicMock(), MagicMock()
            slots = [MagicMock(material_slot_name=name) for name in shared]
            mesh.get_editor_property.return_value = slots
            with patch("rw3_campus.import_file", return_value=(mesh, [])):
                with self.assertRaisesRegex(RuntimeError, "未完整保存"):
                    import_site_prop(editor, source, specs)
                editor.EditorAssetLibrary.save_loaded_asset.assert_not_called()
                slots.append(MagicMock(material_slot_name=required))
                mesh.set_material.reset_mock()
                import_site_prop(editor, source, specs)
                self.assertEqual(mesh.set_material.call_count, len(slots))
                editor.EditorAssetLibrary.save_loaded_asset.assert_called_once_with(mesh, False)
                slots.append(MagicMock(material_slot_name=required + ".001"))
                with self.assertRaisesRegex(ValueError, "材质槽不匹配"):
                    import_site_prop(editor, source, specs)
                slots.pop()
                editor.load_asset.return_value = None
                with self.assertRaisesRegex(RuntimeError, "缺少场景材质"):
                    import_site_prop(editor, source, specs)

    def test_stale_symbol_cannot_pass_as_a_physical_replacement(self):
        actor = MagicMock()
        actor.get_actor_label.return_value = "Phone"
        actor.tags = ["set:u03b_s3", "kit:speech_bubble", "word:family"]
        model = actor.static_mesh_component.get_editor_property.return_value
        with patch.dict(LAYOUTS, {"u03b_s3": lambda room: None}):
            model.get_name.return_value = "SM_speech_bubble"
            with self.assertRaisesRegex(ValueError, "未就位"):
                furnish(MagicMock(), self.sets["u03b_s3"], [actor])
            model.get_name.return_value = "SM_phone"
            self.assertEqual(furnish(MagicMock(), self.sets["u03b_s3"], [actor]), 1)
            self.assertIn("word:family", actor.tags)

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

    def test_only_standalone_face_comparisons_hold_the_opening_pose(self):
        scenarios = [("1", "lin_turn me_detail", True), ("1", "me_face", True), ("0", "lin_turn", False),
                     ("1", "lin_detail cafe", False), ("1", "cafe", False), ("0", "", False)]
        with tempfile.TemporaryDirectory() as tmp:
            u = MagicMock()
            u.Paths.convert_relative_path_to_full.return_value = tmp
            for i, (review, views, expected) in enumerate(scenarios):
                env = dict(WQ_TEXTBOOK_ENGINE_QA="1", RW3_LEVELS="L_U01_A", RW3_REVIEW=str(i),
                           RW3_REVIEW_ONLY=review, RW3_VIEWS=views)
                with self.subTest(review=review, views=views), patch.dict(os.environ, env):
                    self.assertEqual(BookCheck(u).reference_pose, expected)

    def test_mid_article_review_advances_without_claiming_book_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            u = MagicMock()
            u.Paths.convert_relative_path_to_full.return_value = tmp
            env = dict(WQ_TEXTBOOK_ENGINE_QA="1", RW3_LEVELS="L_U01_A L_U01_B", RW3_REVIEW="from-campus",
                       RW3_REVIEW_ONLY="1", RW3_PREVIEW_SCENE="u01a_s4", RW3_VIEWS="campus_north u01b_s1.city")
            with patch.dict(os.environ, env):
                review = BookCheck(u)
            level, scenes = review.routes[0]
            review.results = {s["id"]: {"exercises": 0, "interaction": True} for s in scenes[3:]}
            review.complete("world", scenes)
            self.assertEqual(review.route, 1)
            u.log.assert_called_once_with("RW3_REVIEW_NEXT " + level)
            u.GameplayStatics.open_level.assert_called_once_with("world", review.routes[1][0])
            with patch.dict(os.environ, dict(env, RW3_VIEWS="living")), self.assertRaisesRegex(ValueError, "早于"):
                BookCheck(u)
            with patch.dict(os.environ, dict(env, RW3_PREVIEW_SCENE="u03b_s3")), self.assertRaisesRegex(ValueError, "不在"):
                BookCheck(u)

    def test_entire_book_still_demands_every_exercise_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            u = MagicMock()
            u.Paths.convert_relative_path_to_full.return_value = tmp
            env = dict(WQ_TEXTBOOK_ENGINE_QA="1", RW3_REVIEW_ONLY="0", RW3_VIEWS="", RW3_PREVIEW_SCENE="u01a_s4")
            with patch.dict(os.environ, env):
                check = BookCheck(u)
            self.assertIsNone(check.preview)
            _, scenes = check.routes[0]
            check.results = {s["id"]: {"exercises": 0, "interaction": True} for s in scenes}
            with self.assertRaisesRegex(RuntimeError, "未执行练习"):
                check.complete("world", scenes)
            u.GameplayStatics.open_level.assert_not_called()

    def test_reference_capture_rejects_an_actor_still_advancing(self):
        u, actor, pawn = MagicMock(), MagicMock(), MagicMock()
        actor.get_name.return_value = "Me2026_Seat"
        pawn.get_first_person_state.return_value = "body_state=rw3_portrait_head_hidden"
        u.GameplayStatics.get_all_actors_with_tag.return_value = [actor]
        comp = actor.skeletal_mesh_component
        comp.get_bone_index.return_value = 5
        comp.get_position.return_value = .15
        with tempfile.TemporaryDirectory() as tmp:
            u.Paths.convert_relative_path_to_full.return_value = tmp
            env = dict(WQ_TEXTBOOK_ENGINE_QA="1", RW3_VIEWS="me_detail", RW3_LEVELS="L_U01_A",
                       RW3_REVIEW="test", RW3_REVIEW_ONLY="1")
            with patch.dict(os.environ, env), self.assertRaisesRegex(RuntimeError, "参考姿态未锁定"):
                BookCheck(u).check_entry(object(), self.sets["u01a_s6"], pawn)
        comp.set_position.assert_called_once_with(0., False)
        comp.set_play_rate.assert_called_once_with(0.)

    def test_painted_cloth_retains_its_texture_and_lighting(self):
        spec = dict(base_color=[.6, .72, .94], roughness=.5, metallic=0., base_texture="cloth.png")
        for name in ("Lin_Mist", "M_Me2026_Cotton", "M_Me2026_Wool"):
            u, texture = MagicMock(), object()
            u.EditorAssetLibrary.does_asset_exist.return_value = False
            mel = u.MaterialEditingLibrary
            wool = name.endswith("_Wool")
            nodes = [MagicMock() for _ in range(11)]
            mel.get_material_expression_input_names.return_value = ["LightValue"]
            mel.create_material_expression.side_effect = nodes
            result = surface(u, "/Game/Test", name, spec, {"cloth.png": texture})
            nodes[0].set_editor_property.assert_called_once_with("texture", texture)
            mel.set_material_instance_parent.assert_not_called()
            lift, diffuse, strength = nodes[1:4]
            lift.set_editor_property.assert_called_once_with("const_exponent", portrait_response(name, {})[3])
            mel.connect_material_expressions.assert_any_call(nodes[0], "RGB", lift, "Base")
            for target in (diffuse, strength):
                mel.connect_material_expressions.assert_any_call(lift, "", target, "A")
            mel.connect_material_property.assert_any_call(diffuse, "", u.MaterialProperty.MP_BASE_COLOR)
            bounce = nodes[7] if wool else nodes[4]
            mel.connect_material_property.assert_any_call(bounce, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            if name == "M_Me2026_Cotton":
                result.set_editor_property.assert_any_call("two_sided", True)
            else:
                result.set_editor_property.assert_not_called()
            if wool:
                edge, glint, gain = nodes[4:7]
                for source, end, pin in [(edge, glint, "A"), (glint, gain, "A"), (gain, strength, "B")]:
                    mel.connect_material_expressions.assert_any_call(source, "", end, pin)
                mel.connect_material_expressions.assert_any_call(strength, "", bounce, "LightValue")
            else:
                custom, normal, view = nodes[5:8]
                for source, pin in ((strength, "C"), (normal, "N"), (view, "V")):
                    mel.connect_material_expressions.assert_any_call(source, "", custom, pin)
                mel.connect_material_expressions.assert_any_call(custom, "", bounce, "LightValue")
            u.EditorAssetLibrary.save_loaded_asset.assert_called_once_with(result, False)

    def test_fold_lighting_is_limited_to_the_two_light_fabrics(self):
        cotton = portrait_fill_code("M_Me2026_Cotton")
        dress = portrait_fill_code("Lin_Mist")
        self.assertNotEqual(cotton, dress)
        for code in (cotton, dress):
            self.assertIn("fold", code)
            self.assertIn("dot(N, V)", code)
        for name in ("Other_Cotton", "Other_Mist", "M_Me2026_Wool", "Lin_Ivory"):
            self.assertIsNone(portrait_fill_code(name))

    def test_broken_cloth_normal_cannot_be_saved(self):
        for name in ("M_Me2026_Cotton", "Lin_Mist"):
            u = MagicMock()
            spec = dict(base_color=[.72, .76, .81], metallic=0., roughness=.5, base_texture="cloth.png")
            u.MaterialEditingLibrary.connect_material_expressions.side_effect = lambda *args: args[-1] != "N"
            with self.assertRaisesRegex(RuntimeError, name + " N"):
                surface(u, "/Game/Test", name, spec, {"cloth.png": object()})
            u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_footwear_and_button_light_stays_off_unrelated_materials(self):
        for name in ("M_Me2026_Leather", "Lin_Shoe_Pearl"):
            self.assertIn("softbox", portrait_fill_code(name))
            self.assertGreater(portrait_response(name, {})[1], 1.)
        for name in ("M_Me2026_Pearl", "Lin_Pendant", "Lin_Shoe_Seam", "Lin_Shoe_Edge", "Lin_Shoe_Lining"):
            self.assertIsNone(portrait_fill_code(name))
            self.assertGreater(portrait_response(name, {})[1], portrait_response("Other_Pearl", {})[1])
        for name in ("Other_Leather", "Other_Pearl", "Other_Shoe_Pearl", "Other_Pendant"):
            self.assertIsNone(portrait_fill_code(name))
            self.assertEqual(portrait_response(name, {"specular": .31})[:3], (.62, .17, .31))

    def test_wool_cannot_save_a_partial_rim_or_change_unrelated_fabrics(self):
        u = MagicMock()
        mel = u.MaterialEditingLibrary
        mel.connect_material_expressions.side_effect = [True, True, False]
        spec = dict(base_color=[.03, .04, .05], roughness=.7, metallic=0., base_texture="cloth.png")
        with self.assertRaisesRegex(RuntimeError, "织物反光未接入 M_Me2026_Wool"):
            surface(u, "/Game/Test", "M_Me2026_Wool", spec, {"cloth.png": object()})
        u.EditorAssetLibrary.save_loaded_asset.assert_not_called()
        self.assertEqual(portrait_response("Other_Wool", {}), (.157, .84, .085, .82))
        self.assertEqual(portrait_response("Other_Cotton", {}), (.157, .84, .085, 1.))
        self.assertNotEqual(portrait_response("M_Me2026_Wool", {}), portrait_response("Other_Wool", {}))

    def test_eye_glints_and_wardrobe_curves_are_limited_to_each_atlas(self):
        male = portrait_fill_code("M_Me2026_Iris")
        female = portrait_fill_code("Lin_Iris_L")
        self.assertIn("C.r - C.b", male)
        self.assertNotIn("C.r - C.b", female)
        self.assertIn("sclera", male)
        self.assertIn("sclera", female)
        self.assertIsNone(portrait_fill_code("Other_Iris"))
        for actor, material in (("Lin", "Mist"), ("M_Me2026", "Cotton"), ("M_Me2026", "Brow")):
            hero = portrait_response(actor + "_" + material, {})
            other = portrait_response("Other_" + material, {})
            self.assertGreater(hero[1], other[1])
        self.assertEqual(portrait_response("Other_Brow", {}), (.105, .88, .04, 1.))

    def test_male_mouth_folds_render_both_sides_without_changing_other_faces(self):
        data = dict(base_color=[.44, .21, .18], roughness=.51, metallic=0., base_texture="skin.png")
        for name in ("M_Me2026_Skin", "Lin_Face", "Lin_Skin", "Other_Skin"):
            with self.subTest(name=name):
                u = MagicMock()
                u.EditorAssetLibrary.does_asset_exist.return_value = False
                mat = surface(u, "/Game/Test", name, data, {"skin.png": object()})
                if name == "M_Me2026_Skin":
                    mat.set_editor_property.assert_any_call("two_sided", True)
                else:
                    mat.set_editor_property.assert_not_called()
                u.EditorAssetLibrary.save_loaded_asset.assert_called_once_with(mat, False)

    def test_hair_keeps_painted_color_and_follows_view_at_the_edges(self):
        for name in ("M_Me2026_Hair", "Lin_Burgundy", "Lin_Garnet", "Lin_Merlot"):
            with self.subTest(name=name):
                u, texture = MagicMock(), object()
                mel = u.MaterialEditingLibrary
                tex, lift, diffuse, strength, rim, glint, gain, bounce = (MagicMock() for _ in range(8))
                custom, normal, view = MagicMock(), MagicMock(), MagicMock()
                mel.get_material_expression_input_names.return_value = ["LightValue"]
                mel.create_material_expression.side_effect = [
                    tex, lift, diffuse, strength, rim, glint, gain, bounce, custom, normal, view, MagicMock(), MagicMock()
                ]
                portrait_color(u, object(), name, {"base_texture": "strands.png"}, {"strands.png": texture})
                tex.set_editor_property.assert_called_once_with("texture", texture)
                rim.set_editor_property.assert_any_call("base_reflect_fraction", 0.)
                gain.set_editor_property.assert_called_once_with("const_b", portrait_response(name, {})[1])
                for source, destination, pin in [(rim, glint, "A"), (glint, gain, "A"), (gain, strength, "B"),
                                                  (lift, strength, "A"), (lift, diffuse, "A"),
                                                  (strength, custom, "C"), (normal, custom, "N"),
                                                  (view, custom, "V"), (custom, bounce, "LightValue")]:
                    mel.connect_material_expressions.assert_any_call(source, "", destination, pin)
                self.assertIn("TangentToWorld[1]", portrait_fill_code(name))
                mel.connect_material_property.assert_any_call(bounce, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    def test_red_hair_samples_root_to_tip_only_on_its_own_atlas(self):
        locks = ("Lin_Burgundy", "Lin_Garnet", "Lin_Merlot")
        for name in (*locks, "Other_Garnet", "M_Me2026_Hair", "Lin_Face", "Lin_Iris_L"):
            with self.subTest(name=name):
                u, coords = MagicMock(), object()
                mel = u.MaterialEditingLibrary
                mel.create_material_expression.side_effect = lambda _, kind, x, y: (
                    coords if kind is u.MaterialExpressionTextureCoordinate else MagicMock())
                portrait_color(u, object(), name, {"base_texture": "silk.png"}, {"silk.png": object()})
                links = [c.args for c in mel.connect_material_expressions.call_args_list if c.args[-1] == "HairUV"]
                code = portrait_fill_code(name)
                if name in locks:
                    self.assertEqual(len(links), 1)
                    self.assertIs(links[0][0], coords)
                    self.assertIn("HairUV.y", code)
                    self.assertIn("fwidth(along)", code)
                else:
                    self.assertEqual(links, [])
                    self.assertNotIn("HairUV", code)

    def test_lins_contact_bake_uses_rgb_and_its_own_identification_channel(self):
        for name in ("Lin_Face", "Lin_Skin", "Lin_Lips", "Lin_Garnet", "M_Me2026_Skin", "Other_Skin"):
            with self.subTest(name=name):
                u, color = MagicMock(), object()
                mel = u.MaterialEditingLibrary
                mel.create_material_expression.side_effect = lambda _, kind, x, y: (
                    color if kind is u.MaterialExpressionVertexColor else MagicMock())
                spec = {"base_texture": "face.png"}
                if name in ("Lin_Face", "Lin_Skin", "Lin_Lips"):
                    spec["contact_layer"] = "LinContact"
                portrait_color(u, object(), name, spec, {"face.png": object()})
                links = [(c.args[1], c.args[3]) for c in mel.connect_material_expressions.call_args_list
                         if c.args[0] is color]
                shader = portrait_fill_code(name, spec.get("contact_layer")) or ""
                if name in ("Lin_Face", "Lin_Skin", "Lin_Lips"):
                    self.assertEqual(links, [("", "SkinContact"), ("A", "ContactTag")])
                    self.assertIn("abs(ContactTag - .625)", shader)
                    self.assertIn("saturate(SkinContact)", shader)
                else:
                    self.assertEqual(links, [])
                    self.assertNotIn("SkinContact", shader)
                    self.assertNotIn("ContactTag", shader)

    def test_lin_legacy_colour_layers_cannot_cast_shadows_on_the_face(self):
        for name in ("Lin_Face", "Lin_Lips", "Lin_Skin"):
            u = MagicMock()
            mel = u.MaterialEditingLibrary
            portrait_color(u, object(), name, {"base_color": [.6, .3, .2]}, {})
            pins = {c.args[3] for c in mel.connect_material_expressions.call_args_list}
            self.assertFalse(pins & {"ContactTag", "SkinContact"})
            self.assertNotIn("SkinContact", portrait_fill_code(name))

    def test_lin_contact_requires_the_same_layer_on_each_skin_slot(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            material = {"base_color": [.5, .3, .25], "roughness": .47, "metallic": 0.}
            slots = ("Lin_Skin", "Lin_Lips", "Lin_Face")
            for selected, layer in [(slots, "LinContact"), (slots[:2], "LinContact"), (slots, "OldBlush"),
                                     (("M_Me2026_Skin",), "LinContact"), ((), None)]:
                data = {key: dict(material) for key in slots}
                for key in selected:
                    data[key] = dict(material, contact_layer=layer)
                (folder / "materials.json").write_text(json.dumps(data))
                if not selected or (selected == slots and layer == "LinContact"):
                    self.assertEqual(hero_spec(folder), data)
                else:
                    with self.assertRaisesRegex(ValueError, "LinContact"):
                        hero_spec(folder)

    def test_strand_reflections_are_filtered_and_limited_to_the_correct_groom(self):
        for name in ("Lin_Garnet", "M_Me2026_Hair", "Other_Hair", "Other_Merlot", "Lin_Face"):
            shader = portrait_fill_code(name)
            if name in ("Lin_Garnet", "M_Me2026_Hair"):
                self.assertIn("rsqrt(max(dot(strand, strand)", shader)
                self.assertIn("fwidth(along)", shader)
            self.assertEqual("HairUV.x" in shader, name == "Lin_Garnet")
            self.assertEqual("float crest" in shader, name == "M_Me2026_Hair")

    def test_hair_and_skin_take_local_positions_only_from_lins_rig(self):
        locks = ("Lin_Burgundy", "Lin_Garnet", "Lin_Merlot")
        skin = ("Lin_Face", "Lin_Lips", "Lin_Skin")
        for name in (*locks, *skin, "Other_Garnet", "M_Me2026_Hair", "M_Me2026_Skin", "Lin_Mist"):
            with self.subTest(name=name):
                u, position = MagicMock(), object()
                mel = u.MaterialEditingLibrary
                mel.create_material_expression.side_effect = lambda _, kind, x, y: (
                    position if kind is u.MaterialExpressionLocalPosition else MagicMock())
                portrait_color(u, object(), name, {"base_texture": "silk.png"}, {"silk.png": object()})
                code = portrait_fill_code(name)
                for targets, pin in ((locks, "LockPosition"), (skin, "SkinPosition")):
                    connected = [c.args[0] for c in mel.connect_material_expressions.call_args_list
                                 if c.args[-1] == pin]
                    self.assertEqual(connected, [position] if name in targets else [])
                    if name in targets:
                        self.assertIn(f"PreSkinnedLocalBoundsMax.z - {pin}.z", code)
                    else:
                        self.assertNotIn(pin, code)

    def test_broken_strand_coordinate_aborts_before_material_save(self):
        spec = dict(base_color=[.058, .011, .014], roughness=.55, metallic=0.)
        for pin in ("HairUV", "LockPosition"):
            with self.subTest(pin=pin):
                u = MagicMock()
                u.MaterialEditingLibrary.connect_material_expressions.side_effect = lambda *args: args[-1] != pin
                with self.assertRaisesRegex(RuntimeError, "Lin_Garnet " + pin):
                    surface(u, "/Game/Test", "Lin_Garnet", spec, {})
                u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_broken_hair_reflection_aborts_instead_of_saving_a_partial_material(self):
        u = MagicMock()
        u.MaterialEditingLibrary.connect_material_expressions.side_effect = [True, False]
        with self.assertRaisesRegex(RuntimeError, "发丝反光"):
            surface(u, "/Game/Test", "Lin_Burgundy", {"base_color": [.18, .04, .07]}, {})
        u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_sky_fill_targets_the_male_skin_atlas_only(self):
        shader = portrait_fill_code("M_Me2026_Skin")
        self.assertIn("float transition =", shader)
        self.assertIn("blush", shader)
        self.assertNotIn("float transition =", portrait_fill_code("Lin_Face"))
        for name in ("M_Me2026_Skin", "Lin_Face", "Lin_Skin"):
            self.assertIn("float scatter =", portrait_fill_code(name))
        self.assertIsNone(portrait_fill_code("Other_Skin"))
        self.assertEqual(portrait_response("Other_Skin", {}), (.065, 1.28, .036, .652))
        self.assertLess(portrait_response("M_Me2026_Skin", {})[3], portrait_response("Other_Skin", {})[3])
        self.assertGreater(portrait_response("Lin_Mist", {})[1], portrait_response("Other_Mist", {})[1])

    def test_adjacent_skin_maps_keep_one_tone_curve(self):
        face = portrait_response("Lin_Face", {})
        for name in ("Lin_Skin", "Lin_Lips"):
            self.assertEqual(face, portrait_response(name, {}))
        # Keep one response across the neck seam without applying eye and lip corrections to body UVs.
        shared = portrait_fill_code("Lin_Face").replace(facial_light_code("Lin_Face"), "")
        self.assertEqual(shared, portrait_fill_code("Lin_Skin"))
        self.assertEqual(portrait_fill_code("Lin_Face"), portrait_fill_code("Lin_Lips"))
        self.assertEqual(portrait_response("Lin_Iris_R", {}), portrait_response("Lin_Iris_L", {}))
        for part in ("Sclera", "Pupil"):
            self.assertEqual(portrait_response("M_Me2026_Iris", {}), portrait_response("M_Me2026_" + part, {}))

    def test_portrait_reflection_affects_only_the_intended_materials(self):
        for group in (("Lin_Iris_R", "Lin_Iris_L"), ("M_Me2026_Sclera", "M_Me2026_Iris", "M_Me2026_Pupil")):
            eye_shader = portrait_fill_code(group[0])
            self.assertIn("catchlight", eye_shader)
            for name in group:
                self.assertEqual(portrait_fill_code(name), eye_shader)
        for name in ("Lin_Brows", "Lin_Pendant", "M_Me2026_Lid"):
            self.assertIsNone(portrait_fill_code(name))
        for part in ("UpperCrowns", "LowerCrowns", "Tongue"):
            direct, fill, *_ = portrait_response("Lin_" + part, {})
            self.assertLess(direct, portrait_response("Lin_Lips", {})[0])
            self.assertLess(fill, portrait_response("Lin_Lips", {})[1])
        self.assertIn("blush", portrait_fill_code("M_Me2026_Skin"))
        self.assertNotEqual(portrait_fill_code("M_Me2026_Skin"), portrait_fill_code("Lin_Face"))

    def test_lin_highlights_and_lid_tuning_stay_on_her_own_textures(self):
        self.assertIn("smoothstep(0.445, 0.63, C.b)", portrait_fill_code("Lin_Iris_R"))
        self.assertNotIn("smoothstep(0.445, 0.63, C.b)", portrait_fill_code("M_Me2026_Iris"))
        self.assertNotEqual(portrait_response("Lin_Lid", {}), portrait_response("M_Me2026_Lid", {}))
        self.assertNotEqual(portrait_response("Lin_Lashes", {}), portrait_response("Other_Lashes", {}))
        for shade in ("Lin_Burgundy", "Lin_Garnet", "Lin_Merlot"):
            self.assertEqual(portrait_fill_code(shade), portrait_fill_code("Lin_Burgundy"))
            self.assertNotEqual(portrait_fill_code(shade), portrait_fill_code("M_Me2026_Hair"))

    def test_portrait_rejects_each_disconnected_fill_input_before_save(self):
        spec = dict(base_color=[.5, .3, .25], roughness=.47, metallic=0.)
        spec["contact_layer"] = "LinContact"
        for pin in ("C", "N", "V", "SkinUV", "SkinPosition", "SkinContact", "ContactTag"):
            with self.subTest(pin=pin):
                u = MagicMock()
                mel = u.MaterialEditingLibrary
                mel.connect_material_expressions.side_effect = lambda *args: args[-1] != pin
                with self.assertRaisesRegex(RuntimeError, "Lin_Face " + pin):
                    surface(u, "/Game/Test", "Lin_Face", spec, {})
                u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_surface_detail_follows_the_face_atlas_and_fades_before_minification(self):
        names = ("Lin_Face", "Lin_Lips", "Lin_Skin", "M_Me2026_Skin")
        for name in (*names, "Other_Skin", "Lin_Iris_L", "Lin_Garnet", "M_Me2026_Lid"):
            with self.subTest(name=name):
                u = MagicMock()
                mel = u.MaterialEditingLibrary
                coords = object()
                mel.create_material_expression.side_effect = lambda _, kind, x, y: (
                    coords if kind is u.MaterialExpressionTextureCoordinate else MagicMock())
                portrait_color(u, object(), name, {"base_texture": "face.png"}, {"face.png": object()})
                links = [call.args for call in mel.connect_material_expressions.call_args_list
                         if call.args[-1] == "SkinUV"]
                code = portrait_fill_code(name) or ""
                if name in names:
                    self.assertEqual(len(links), 1)
                    self.assertIs(links[0][0], coords)
                    self.assertIn("SkinUV", code)
                    self.assertIn("fwidth(p)", code)
                    self.assertIn("relief * coverage", code)
                else:
                    self.assertEqual(links, [])
                    self.assertNotIn("SkinUV", code)

    def test_local_scatter_is_confined_to_the_correct_uv_chart(self):
        male = facial_light_code("M_Me2026_Skin")
        female = facial_light_code("Lin_Face")
        self.assertIn("septum", male)
        self.assertNotIn("septum", female)
        self.assertIn("orbit", female)
        self.assertNotIn("orbit", male)
        self.assertIn("lerp(baseDiffuse, diffuse, interior)", female)
        self.assertIn("lerp(baseGloss, gloss, interior)", female)
        self.assertNotIn("interior", male)
        for name in ("Lin_Face", "Lin_Lips", "M_Me2026_Skin"):
            self.assertEqual(portrait_fill_code(name).count(facial_light_code(name)), 1)
        for name in ("Lin_Skin", "M_Me2026_Lips", "Other_Skin", "Lin_Lid", "Lin_Lashes"):
            self.assertEqual(facial_light_code(name), "")

    def test_eye_atlas_uses_its_own_uvs_on_both_sides_of_the_limbus(self):
        for name in ("Lin_Iris_L", "Lin_Iris_R", "M_Me2026_Iris", "M_Me2026_Sclera", "M_Me2026_Pupil"):
            with self.subTest(name=name):
                u, coords = MagicMock(), object()
                mel = u.MaterialEditingLibrary
                mel.create_material_expression.side_effect = lambda _, kind, x, y: (
                    coords if kind is u.MaterialExpressionTextureCoordinate else MagicMock())
                portrait_color(u, object(), name, {"base_texture": "eye.png"}, {"eye.png": object()})
                links = [call.args for call in mel.connect_material_expressions.call_args_list
                         if call.args[-1].endswith("UV")]
                self.assertEqual(len(links), 1)
                self.assertIs(links[0][0], coords)
                self.assertEqual(links[0][-1], "EyeUV")
                code = portrait_fill_code(name)
                self.assertIn("EyeUV", code)
                self.assertEqual("fwidth(radial.x)" in code, name.startswith("Lin_Iris_"))
        self.assertNotIn("EyeUV", portrait_fill_code("Lin_Face"))
        self.assertIsNone(portrait_fill_code("Other_Iris"))

    def test_disconnected_eye_uv_cannot_save_the_material(self):
        spec = dict(base_color=[.18, .04, .07], roughness=.41, metallic=0.)
        for name in ("Lin_Iris_R", "M_Me2026_Sclera"):
            with self.subTest(name=name):
                u = MagicMock()
                u.MaterialEditingLibrary.connect_material_expressions.side_effect = lambda *args: args[-1] != "EyeUV"
                with self.assertRaisesRegex(RuntimeError, name + " EyeUV"):
                    surface(u, "/Game/Test", name, spec, {})
                u.EditorAssetLibrary.save_loaded_asset.assert_not_called()

    def test_tear_duct_tone_is_limited_to_me2026(self):
        default = portrait_response("Extra_Lid", {})
        self.assertEqual(default, (.065, .92, .048, .85))
        self.assertGreater(portrait_response("M_Me2026_Lid", {})[1], default[1])
        self.assertNotEqual(portrait_response("M_Me2026_Lid", {}), portrait_response("Lin_Lid", {}))

    def test_eye_animation_keys_are_preserved_in_both_poses_for_each_lead(self):
        for role in ("Lin", "Me2026", "Extra"):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as folder:
                u, setting = MagicMock(), object()
                u.AnimSequence = MagicMock
                paths = [f"/Actors/SK_RW3_{role}{suffix}_Anim" for suffix in ("", "_Seat")]
                clips = {path: MagicMock() for path in paths}
                for path, clip in clips.items():
                    (Path(folder) / (path.split("/")[-1].removesuffix("_Anim") + ".fbx")).touch()
                    clip.get_play_length.return_value = 6.
                    clip.get_path_name.return_value = path
                u.EditorAssetLibrary.list_assets.return_value = paths
                settings = "/Engine/Animation/DefaultRecorderBoneCompression"
                u.load_asset.side_effect = {**clips, settings: setting}.__getitem__
                mesh, slot = MagicMock(), MagicMock()
                slot.material_slot_name = "Skin"
                mesh.get_editor_property.return_value = [slot]
                with patch("rw3_art.hero_spec"), patch("rw3_art.import_surfaces", return_value={"Skin": object()}), \
                        patch("rw3_art.import_file", return_value=(mesh, [])):
                    result = import_hero(u, Path(folder), role)
                self.assertEqual([item["loop"] for item in result.values()], paths)
                self.assertEqual(sum(args[0][0] == settings for args in u.load_asset.call_args_list), int(role != "Extra"))
                for clip in clips.values():
                    props = dict(call.args for call in clip.set_editor_property.call_args_list)
                    self.assertTrue(props["force_root_lock"])
                    if role != "Extra":
                        self.assertIs(props["bone_compression_settings"], setting)
                        self.assertIs(props["allow_frame_stripping"], False)
                    else:
                        self.assertNotIn("bone_compression_settings", props)
                        self.assertNotIn("allow_frame_stripping", props)

    def test_missing_eyelid_compression_settings_abort_animated_import(self):
        for role in ("Lin", "Me2026"):
            u, clip = MagicMock(), MagicMock()
            u.AnimSequence = MagicMock
            clip.get_play_length.return_value = 6.
            u.EditorAssetLibrary.list_assets.return_value = [f"/Actors/SK_RW3_{role}_Anim"]
            u.load_asset.side_effect = [clip, None]
            with self.subTest(role=role), tempfile.TemporaryDirectory() as folder, patch("rw3_art.hero_spec"), \
                    patch("rw3_art.import_surfaces"), patch("rw3_art.import_file", return_value=(MagicMock(), [])):
                (Path(folder) / f"SK_RW3_{role}.fbx").touch()
                with self.assertRaisesRegex(RuntimeError, "眼睑动作压缩设置"):
                    import_hero(u, Path(folder), role)
            clip.set_editor_property.assert_not_called()

    def test_closeup_maps_reside_with_the_collar_and_dress_only(self):
        u = MagicMock()
        u.Texture2D = MagicMock
        maps = ["T_Lin_Face.png", "T_Lin_Skin.png", "T_Lin_Eye_R.png", "T_Me2026_Iris.png",
                "T_Lin_Silk.png", "T_Me2026_Hair.png", "T_Lin_Mist.png", "T_Me2026_Cotton.png",
                "T_Other_Mist.png", "T_Other_Cotton.png"]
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
