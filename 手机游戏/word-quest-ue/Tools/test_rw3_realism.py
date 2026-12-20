import configparser
import json
import sys
import tempfile
from pathlib import Path
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rw3_art import hero_spec
from rw3_cast import performance
from rw3_environments import OPEN, ORBIT, STAGE, envelope, shell_boxes
from rw3_playthrough import run_plan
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
