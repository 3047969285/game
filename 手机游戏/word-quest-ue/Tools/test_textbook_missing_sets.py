"""Exercise the actual dressing entry point with mock UE and the checked-in six learning maps."""
import json
import math
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

if __package__:
    from . import textbook_missing_sets as sets
    from .textbook_scene_contract import ROOT, article_source_tag, prop_tags, read_asset_map, read_unit
else:
    import textbook_missing_sets as sets
    from textbook_scene_contract import ROOT, article_source_tag, prop_tags, read_asset_map, read_unit

SLOTS = json.loads((ROOT / "Tools/props/unit025/material_slots.json").read_text())
ORIGINAL = read_asset_map()


def exists(path):
    if path.startswith(sets.LIBRARY):
        return path[len(sets.LIBRARY):] in SLOTS
    return path.startswith("/Game/") and (ROOT / "Content" / (path[6:] + ".uasset")).is_file()


class Mesh:
    def __init__(self, path):
        self.path = path
        keys = SLOTS.get(path.removeprefix(sets.LIBRARY), [])
        self.static_materials = [NS(material_slot_name="WQ_" + key, imported_material_slot_name=key) for key in keys]

    def get_bounding_box(self):
        return NS(min=NS(x=-27, y=-33, z=-4), max=NS(x=73, y=67, z=96))

    def get_name(self):
        return self.path.split("/")[-1]


class Actor:
    def __init__(self, label, tags, mesh=None):
        self.label = label
        self.tags = list(tags)
        self.static_mesh_component = Mock()
        self.static_mesh_component.get_editor_property.return_value = mesh

    def actor_has_tag(self, tag):
        return tag in self.tags

    def get_actor_label(self):
        return self.label

    def set_actor_label(self, label):
        self.label = label

    def set_editor_property(self, name, values):
        setattr(self, name, values)

    def set_actor_location(self, pos, *unused):
        self.pos = pos

    def set_actor_rotation(self, rot, *unused):
        self.rotation = rot

    def set_actor_scale3d(self, scale):
        self.scale = scale

    def modify(self):
        self.changed = True


class LearningMap:
    def __init__(self, data, article):
        self.actors = [Actor("source", [article_source_tag(data, article), "textbook_learning_level"])]
        for scene in article["scenes"]:
            sid = scene["id"]
            self.actors.append(Actor("FLOOR_" + sid, ["textbook_generated", "set:" + sid, "layer:always"]))
            for index, prop in enumerate(scene["props"]):
                path = ORIGINAL.get(prop["kit"], {}).get("asset")
                if path and exists(path):
                    self.actors.append(Actor("existing", prop_tags(scene, prop, index), Mesh(path)))

    def get_all_level_actors(self):
        return list(self.actors)

    def spawn_actor_from_class(self, cls, pos):
        actor = Actor("new", [])
        actor.pos = pos
        self.actors.append(actor)
        return actor

    def destroy_actor(self, actor):
        self.actors.remove(actor)


class DressingContract(unittest.TestCase):
    def setUp(self):
        self.u = NS(
            Vector=lambda *xyz: xyz, Rotator=NS, StaticMeshActor=Actor, StaticMesh=Mesh,
            Name=str, EditorAssetLibrary=NS(does_asset_exist=exists), load_asset=Mesh,
            load_class=lambda _, path: Actor if exists(path.split(".")[0]) else None,
            ComponentMobility=NS(MOVABLE=1), CollisionEnabled=NS(QUERY_ONLY=1, NO_COLLISION=0),
            CollisionResponseType=NS(ECR_IGNORE=0, ECR_BLOCK=1), CollisionChannel=NS(ECC_VISIBILITY=3),
        )
        self.data = read_unit(2)
        self.article = self.data["articles"][0]
        for name in ("_apply_pose", "_apply_authored_wardrobe"):
            replacement = patch.object(sets.staging, name)
            replacement.start()
            self.addCleanup(replacement.stop)

    def test_all_articles_idempotent(self):
        scenes, props, roles, words = 0, 0, 0, 0
        for unit in (2, 5):
            data = read_unit(unit)
            before = json.dumps(data)
            for article in data["articles"]:
                umap = ROOT / "Content/Memory/Scenes" / f"U{unit:02d}" / (article["level"] + ".umap")
                if umap.is_file():
                    self.assertIn(article_source_tag(data, article).encode(), umap.read_bytes())
                level = LearningMap(data, article)
                report = sets.dress_article(self.u, level, data, article)
                self.assertEqual(report["missing_kits"], [])
                self.assertEqual(report["unstaged_roles"], [])
                json.dumps(report, allow_nan=False)
                first = list(level.actors)
                repeated = sets.dress_article(self.u, level, data, article)
                self.assertEqual(level.actors, first)
                for row in repeated["scenes"]:
                    self.assertEqual((row["added_details"], row["added_props"], row["cast"]), (0, 0, []))
                for scene in article["scenes"]:
                    actors = [a for a in level.actors if a.actor_has_tag("set:" + scene["id"])]
                    floor, = [a for a in actors if a.label.startswith("FLOOR_")]
                    for shot in scene["shots"]:
                        self.assertLess(abs(shot["pos"][1]), floor.scale[1] * .5)
                    for index, prop in enumerate(scene["props"]):
                        matches = [a for a in actors if a.actor_has_tag(f"prop:{index}")]
                        self.assertEqual(len(matches), 1, (scene["id"], index, prop["kit"]))
                        self.assertTrue(all(t in matches[0].tags for t in prop_tags(scene, prop, index)))
                        props += 1
                        words += int(bool(prop.get("word")))
                    for person in sets.cast_for(scene):
                        self.check_person(scene, actors, person)
                        roles += 1
                    scenes += 1
            self.assertEqual(json.dumps(data), before)
        self.assertEqual((scenes, props, roles), (46, 311, 158))
        self.assertGreater(words, 39)

    def test_moon_surface_does_not_block_the_camera(self):
        data = read_unit(5)
        article = next(a for a in data["articles"] if a["level"] == "L_U05_B")
        level = LearningMap(data, article)
        sets.dress_article(self.u, level, data, article)
        terrain = [a for a in level.actors if a.actor_has_tag("kit:moon_surface")]
        self.assertGreaterEqual(len(terrain), 2)
        first, = [a for a in terrain if a.actor_has_tag("set:u05b_s1")]
        self.assertIn("word:desolate", first.tags)
        comp = first.static_mesh_component
        comp.set_collision_profile_name.assert_called_once_with("Custom")
        comp.set_collision_enabled.assert_called_once_with(self.u.CollisionEnabled.QUERY_ONLY)
        comp.set_collision_response_to_all_channels.assert_called_once_with(self.u.CollisionResponseType.ECR_IGNORE)
        comp.set_collision_response_to_channel.assert_called_once_with(
            self.u.CollisionChannel.ECC_VISIBILITY, self.u.CollisionResponseType.ECR_BLOCK)
        for actor in terrain:
            if actor is not first:
                actor.static_mesh_component.set_collision_profile_name.assert_called_once_with("NoCollision")

    def check_person(self, scene, actors, person):
        role = person["role"]
        cast, = [actor for actor in actors if actor.actor_has_tag("actor:" + role)]
        self.assertIn("layer:" + person["layer"], cast.tags)
        self.assertIn("character:" + person["character"], cast.tags)
        self.assertEqual(role == "me", "protagonist" in cast.tags)
        self.assertEqual(cast.pos, tuple(sets.world_cm(scene, person["pos"])))
        self.assertTrue(exists(sets.staging.POSES + "/A_MH_" + person["pose"]))
        if role in sets.SEAT_FOR.get(scene["id"], ()):
            seat, = [a for a in actors if "seat_for:" + role in a.tags]
            self.assertIn("layer:" + person["layer"], seat.tags)
            self.assertTrue(all(math.isfinite(x) and x > 0 for x in seat.scale))

    def test_all_mesh_materials_resolve(self):
        for name, keys in SLOTS.items():
            mesh = Mesh(sets.LIBRARY + name)
            mesh.static_materials.reverse()
            mapped = sets.materials_for_mesh(mesh)
            self.assertEqual(len(mapped), len(keys))
            for index, path in mapped.items():
                self.assertTrue(exists(path), (name, index, path))
                self.assertTrue(path.endswith(sets.SLOT_MATERIALS[keys[-index - 1]]))
        mesh.static_materials = [NS(material_slot_name="None", imported_material_slot_name="WQ_oak")]
        self.assertTrue(exists(sets.materials_for_mesh(mesh)[0]))
        mesh.static_materials[0].imported_material_slot_name = "WQ_unknown"
        with self.assertRaises(ValueError):
            sets.materials_for_mesh(mesh)

    def test_directional_meshes_face_the_authored_cameras(self):
        for unit, article_index, sid, kit in (
            (2, 0, "u02a_s8", "museum_hall"), (2, 1, "u02b_s1", "film_poster"),
            (5, 0, "u05a_s4", "spacecraft_cabin"), (5, 1, "u05b_s7", "national_flag"),
        ):
            data = read_unit(unit)
            article = data["articles"][article_index]
            scene = next(s for s in article["scenes"] if s["id"] == sid)
            prop = next(p for p in scene["props"] if p["kit"] == kit)
            level = LearningMap(data, article)
            sets.dress_article(self.u, level, data, article)
            actor = next(a for a in level.actors if "set:" + sid in a.tags and "kit:" + kit in a.tags)
            shot = min(scene["shots"], key=lambda s: math.dist(prop["pos"], s["look"]))
            x, y = (shot["pos"][i] - prop["pos"][i] for i in range(2))
            angle = math.radians(actor.rotation.yaw)
            self.assertGreater(-x * math.sin(angle) + y * math.cos(angle), 0, (sid, kit))

    def test_wrong_article_stops_before_modification(self):
        level = LearningMap(self.data, self.article)
        before = list(level.actors)
        with self.assertRaises(ValueError):
            sets.dress_article(self.u, level, self.data, self.data["articles"][1])
        self.assertEqual(level.actors, before)
        self.assertFalse(any(hasattr(a, "changed") for a in level.actors))

    def test_missing_kit_reported_without_proxy(self):
        level = LearningMap(self.data, self.article)
        self.u.EditorAssetLibrary.does_asset_exist = lambda path: exists(path) and path != sets.LIBRARY + "giraffe"
        report = sets.dress_article(self.u, level, self.data, self.article)
        self.assertEqual(report["missing_kits"], ["giraffe"])
        self.assertFalse(any("kit:giraffe" in actor.tags for actor in level.actors))

    def test_unknown_actor_never_cast_as_protagonist(self):
        first = self.article["scenes"][0]
        unknown = {**first["people"][0], "role": "unknown_guest"}
        with self.assertRaises(ValueError):
            list(sets.cast_for({**first, "people": [unknown]}))

    def test_failed_pose_removes_partially_spawned_actor(self):
        level = LearningMap(self.data, self.article)
        before = list(level.actors)
        scene = self.article["scenes"][0]
        with patch.object(sets.staging, "_apply_pose", side_effect=RuntimeError("pose failed")):
            with self.assertRaisesRegex(RuntimeError, "pose failed"):
                sets._stage((self.u, level, {}), scene, next(sets.cast_for(scene)), 0)
        self.assertEqual(level.actors, before)


if __name__ == "__main__":
    unittest.main()
