"""PIE walk through the actual book. Keep QA progress separate from local players."""
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_resolution import png_size
from textbook_scene_contract import level_path, read_unit, shot_camera, world_cm

STATE = re.compile(r"unit=(\d+) section=(\S+) scene=(\d+).*?paused=(\d+) transition=(\d+).*?error=(.*)$")
ENDINGS = ("本篇完成", "第一单元完成", "全书完成")
WARDROBE = {
    "Lin": {"Lin_Mist", "Lin_Face", "Lin_Burgundy", "Lin_Iris_L", "Lin_Iris_R"},
    "Me2026": {"M_Me2026_Cotton_Painted", "M_Me2026_Wool_Painted", "M_Me2026_Hair", "M_Me2026_Iris"},
}
CUTS = {
    "campus_north": ("u01a_s4", (6.5, 7.5, 1.68), (0., 115., 17.), 56.),
    "campus_library": ("u01a_s4", (8., 8., 1.7), (61., 167., 7.), 32.),
    "living": ("u01a_s1", (2.5, -2.2, 1.65), (-.4, .8, .7), 69.),
    "window": ("u01a_s1", (2.15, 1.15, 1.65), (-3., .4, 1.25), 69.),
    "cafe": ("u01a_s6", (0., -2.1, 1.4), (0., .03, 1.05), 59.),
    "lin_face": ("u01a_s6", (-.39, -.23, 1.26), (.62, -.02, 1.19), 37.),
    "me_face": ("u01a_s6", (.39, -.24, 1.32), (-.65, -.02, 1.245), 37.),
    "lin_detail": ("u01a_s6", (-.115, -.182, 1.21), (.62, -.026, 1.164), 29.),
    "me_detail": ("u01a_s6", (.155, -.19, 1.275), (-.65, -.026, 1.225), 29.),
    "lin_turn": ("u01a_s6", (-.15, -.9, 1.26), (.63, -.03, 1.18), 35.),
    "me_turn": ("u01a_s6", (.15, -.9, 1.33), (-.66, -.03, 1.23), 35.),
    "chess": ("u04a_s2", (.05, -1.56, 1.36), (0., .8, 1.12), 48.),
    "conversation": ("u06b_s2", (.1, -.93, 1.58), (.1, .3, 1.54), 62.),
    "market": ("u06b_s2", (.2, -2.42, 1.55), (.2, .3, 1.29), 53.),
}


def check_wardrobe(component, mesh):
    """Check the components actually in play, including any per-actor material override."""
    identity = mesh.removeprefix("SK_RW3_").removesuffix("_Seat")
    required = WARDROBE[identity]
    assigned = set()
    for index in range(component.get_num_materials()):
        material = component.get_material(index)
        # UpdateLayers creates one dynamic instance per slot to fade between timelines.
        if material and material.get_class().get_name() == "MaterialInstanceDynamic":
            material = material.get_editor_property("parent")
        if not material:
            raise RuntimeError(f"未绑定人物材质 {mesh} {index}")
        assigned.add(material.get_name())
    if required - assigned:
        raise RuntimeError(f"人物材质与三视图版本不符 {mesh} 缺少 {sorted(required - assigned)}，实际 {sorted(assigned)}")
    return len(assigned)


def run_plan(levels, shots):
    if len(levels) != len(set(levels)) or len(shots) != len(set(shots)):
        raise ValueError("检测到重复篇章或机位")
    routes, cameras = [], defaultdict(list)
    catalog = {}
    for unit in range(1, 7):
        book = read_unit(unit)
        for article in book["articles"]:
            name = article["level"]
            catalog[name] = (level_path(book, article), article["scenes"])
    for level in levels or list(catalog):
        routes.append(catalog[level])
    for key in shots:
        if key in CUTS:
            sid, pos, target, fov = CUTS[key]
        else:
            sid, camera = key.split(".", 1)
            scene = next(s for _, scenes in routes for s in scenes if s["id"] == sid)
            shot = next(v for v in scene["shots"] if v["name"] == camera)
            pos, target = shot_camera(scene, shot)
            fov = float(shot.get("fov", 52))
        if not any(s["id"] == sid for _, scenes in routes for s in scenes):
            raise ValueError("机位与测试篇章不符 " + sid)
        cameras[sid].append((key, pos, target, fov))
    return routes, cameras


class BookCheck:
    def __init__(self, u):
        if os.environ.get("WQ_TEXTBOOK_ENGINE_QA") != "1":
            raise PermissionError("需要独立验收存档")
        self.u = u
        self.ues = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        self.les = u.get_editor_subsystem(u.LevelEditorSubsystem)
        self.started = self.at = time.monotonic()
        views = os.getenv("RW3_VIEWS", "").split()
        self.routes, self.shots = run_plan(os.getenv("RW3_LEVELS", "").split(), views)
        self.review_only = os.getenv("RW3_REVIEW_ONLY") == "1" and bool(views)
        self.reference_pose = self.review_only and all(view.startswith(("lin_", "me_")) for view in views)
        self.preview = os.getenv("RW3_PREVIEW_SCENE") if self.review_only else None
        if self.preview:
            ids = [scene["id"] for _, scenes in self.routes for scene in scenes]
            if self.preview not in ids:
                raise ValueError("预览起点不在取帧篇章中")
            for _, scenes in self.routes:
                names = [s["id"] for s in scenes]
                if self.preview in names and any(self.shots.get(s) for s in names[:names.index(self.preview)]):
                    raise ValueError("所选机位早于预览起点")
        self.out = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Realism" / "Reviews"
        self.out /= os.environ.get("RW3_REVIEW", time.strftime("%Y%m%d-%H%M%S"))
        self.out.mkdir(parents=True, exist_ok=False)
        self.width, self.height = map(int, os.environ.get("RW3_SIZE", "1600x900").split("x"))
        self.results = {}
        self.captured = []
        self.route = 0
        self.phase = "start"
        self.step = 0
        self.release = False
        self.last_state = ""
        self.pending_pose = []

    def start(self):
        if not self.les.load_level(self.routes[0][0]):
            raise RuntimeError(self.routes[0][0])
        self.u.EditorPythonScripting.set_keep_python_script_alive(True)
        self.handle = self.u.register_slate_post_tick_callback(self.tick)

    def check_entry(self, world, scene, pawn):
        sid = scene["id"]
        if sid in self.results:
            return
        u = self.u
        state = pawn.get_first_person_state()
        if "body_state=rw3_portrait_head_hidden" not in state:
            raise RuntimeError("第一人称没有使用三视图人物 " + state)
        actors = u.GameplayStatics.get_all_actors_with_tag(world, u.Name("set:" + sid))
        if not actors:
            raise RuntimeError("空场景 " + sid)
        if sid in ("u02a_s1", "u02a_s8"):
            target = "kit:stone_hut" if sid == "u02a_s1" else "kit:museum_plaque"
            objects = [a for a in actors if a.actor_has_tag(target)]
            if not objects or any(a.get_editor_property("hidden") for a in objects):
                raise RuntimeError("首句未显示当代场景 " + sid)
            if sid == "u02a_s8" and not any(a.actor_has_tag("exhibit_caption") for a in actors):
                raise RuntimeError("航海展签缺失")
        cast = {}
        for actor in actors:
            if not actor.actor_has_tag("source:rw3_performance"):
                continue
            comp = actor.skeletal_mesh_component
            track = comp.get_editor_property("animation_data")
            motion = track.get_editor_property("anim_to_play")
            if not comp.get_skeletal_mesh_asset() or not motion or not track.get_editor_property("saved_playing"):
                raise RuntimeError("角色丢失骨骼或动画 " + actor.get_name())
            if not motion.get_editor_property("force_root_lock") or comp.get_bone_index("head") < 0:
                raise RuntimeError("角色骨架与原地动作不兼容 " + actor.get_name())
            # A blink partway through temporal sampling makes eyelids impossible to compare.
            if self.reference_pose and self.shots.get(sid):
                comp.set_play_rate(0.)
                comp.set_position(0., False)
                if abs(comp.get_position()) > .001 or comp.get_play_rate() != 0.:
                    raise RuntimeError("人物参考姿态未锁定 " + actor.get_name())
                u.log("RW3_REFERENCE_POSE " + motion.get_name())
            centre, extent = actor.get_actor_bounds(False)
            height = float(2 * extent.z)
            if not 90. < height < 245.:
                raise RuntimeError(f"人物高度错误 {sid} {actor.get_name()} {height}")
            role = next(str(t)[6:] for t in actor.tags if str(t).startswith("actor:"))
            layer = next(str(t)[6:] for t in actor.tags if str(t).startswith("layer:"))
            if layer != "always":
                role += "@" + layer
            mesh = comp.get_skeletal_mesh_asset().get_name()
            cast[role] = {"mesh": mesh, "materials": check_wardrobe(comp, mesh), "animation": motion.get_name(),
                          "height_cm": height, "yaw": actor.get_actor_rotation().yaw, "center": str(centre)}
            self.pending_pose.append((actor, comp, cast[role]))
        if sid in ("u01a_s6", "u04a_s2"):
            if not {"friend_a", "friend_b"}.issubset(cast):
                raise RuntimeError("双人对话缺少演员 " + sid)
            if any(a.actor_has_tag("character_part:groom") and not a.get_attach_parent_actor() for a in actors):
                raise RuntimeError("未绑定的旧发型 " + sid)
        self.results[sid] = {"actors": len(actors), "cast": cast, "exercises": 0, "interaction": False}
        u.log(f"RW3_ENTER {sid} actors={len(actors)} cast={cast}")

    def capture(self, world, scene, pawn):
        u = self.u
        name, pos, aim, fov = self.shots[scene["id"]][0]
        path = self.out / (name + ".png")
        if self.phase == "play":
            pc = u.GameplayStatics.get_player_controller(world, 0)
            eye = u.Vector(*world_cm(scene, pos))
            rot = u.MathLibrary.find_look_at_rotation(eye, u.Vector(*world_cm(scene, aim)))
            pawn.get_component_by_class(u.CharacterMovementComponent).set_movement_mode(u.MovementMode.MOVE_FLYING)
            pawn.place_view(eye, rot)
            pc.set_control_rotation(rot)
            camera = pawn.get_component_by_class(u.CineCameraComponent)
            camera.set_editor_property("current_focal_length", 18. / math.tan(math.radians(fov / 2)))
            self.at, self.phase = time.monotonic(), "wait"
        elif self.phase == "wait" and time.monotonic()-self.at > 3.5:
            if not u.WordQuestRenderDiagnostics.request_world_capture(world, self.width, self.height, str(path)):
                raise RuntimeError("场景取帧失败 " + name)
            self.at, self.phase = time.monotonic(), "write"
        elif self.phase == "write" and path.exists() and path.stat().st_size > 1000:
            if png_size(path) != (self.width, self.height):
                raise ValueError("截图像素尺寸异常 " + name)
            self.captured.append(name)
            u.log("RW3_FRAME " + name)
            self.shots[scene["id"]].pop(0)
            if self.review_only and not any(self.shots.values()):
                u.log(f"RW3_REVIEW_DONE captures={len(self.captured)}")
                sys.stdout.flush()
                os._exit(0)
            self.phase = "play"
            if not self.shots[scene["id"]]:
                pawn.get_component_by_class(u.CharacterMovementComponent).set_movement_mode(u.MovementMode.MOVE_WALKING)
        if time.monotonic()-self.at > 120:
            raise TimeoutError(name)

    def press_label(self, world, row):
        u = self.u
        labels = u.GameplayStatics.get_all_actors_with_tag(world, "memory_scene_interaction")
        for label in labels:
            component = label.get_component_by_class(u.WidgetComponent)
            if component and component.get_widget():
                component.get_widget().call_method("Press")
                row["interaction"] = True
                return
        raise RuntimeError("场景任务没有可点击的三维标签")

    def complete(self, world, scenes):
        ids = [scene["id"] for scene in scenes]
        if self.preview in ids:
            scenes = scenes[ids.index(self.preview):]
        for scene in scenes:
            row = self.results[scene["id"]]
            if scene.get("interaction") and not row["interaction"]:
                raise RuntimeError("遗漏场景交互 " + scene["id"])
        if self.preview not in ids and not any(self.results[s["id"]]["exercises"] for s in scenes):
            raise RuntimeError("未执行练习")
        event = "RW3_REVIEW_NEXT " if self.review_only else "RW3_FINISHED "
        self.u.log(event + self.routes[self.route][0])
        self.route += 1
        (self.out / "play.json").write_text(json.dumps(self.results, indent=2))
        if self.route == len(self.routes):
            if any(self.shots.values()):
                raise RuntimeError("缺少预设视角")
            self.u.log(f"RW3_PLAY_DONE articles={self.route} scenes={len(self.results)} captures={len(self.captured)}")
            sys.stdout.flush()
            os._exit(0)
        self.u.GameplayStatics.open_level(world, self.routes[self.route][0])

    def update(self, world, director):
        self.last_state = director.get_playback_state()
        m = STATE.search(self.last_state)
        if not m or m[6]:
            raise RuntimeError(self.last_state)
        level, scenes = self.routes[self.route]
        if not level.endswith(f"L_U{int(m[1]):02}_{m[2][-1].upper()}"):
            return
        self.step += 1
        task = director.get_learning_task()
        if task.startswith(ENDINGS):
            self.complete(world, scenes)
            return
        if m[5] == "1":
            director.skip_transition()
            return
        scene = scenes[int(m[3])]
        pawn = self.u.GameplayStatics.get_player_pawn(world, 0)
        self.check_entry(world, scene, pawn)
        if self.pending_pose:
            for actor, comp, appearance in self.pending_pose:
                if "head_cm" not in appearance:
                    appearance["head_cm"] = None
                    continue
                z = comp.get_socket_location("head").z - actor.get_actor_location().z
                if not 0.67 * appearance["height_cm"] < z < 1.05 * appearance["height_cm"]:
                    raise RuntimeError(f"动画播放时人物比例异常 {scene['id']} {appearance['mesh']} head={z}")
                appearance["head_cm"] = z
            if any(row["head_cm"] is None for _, _, row in self.pending_pose):
                return
            self.pending_pose.clear()
        row = self.results[scene["id"]]
        if self.shots[scene["id"]] and m[4] == "0":
            self.capture(world, scene, pawn)
        elif "对准道具标签" in task:
            self.press_label(world, row)
        elif task.startswith("场景任务完成"):
            self.release = self.u.WordQuestRenderDiagnostics.inject_navigation_key(world, "Enter", True, 1.)
        elif m[4] == "1":
            if not director.run_exercise_probe(""):
                raise RuntimeError(director.get_exercise_result())
            row["exercises"] += 1
            director.finish_exercise_probe()
        else:
            director.advance()

    def tick(self, dt):
        try:
            if time.monotonic()-self.started > 1700 or self.step > 18000:
                raise TimeoutError(self.last_state)
            if self.phase == "start":
                self.les.editor_request_begin_play()
                self.phase = "play"
                return
            world = self.ues.get_game_world()
            game = self.u.GameplayStatics.get_game_mode(world) if world else None
            if not game:
                return
            director = game.get_component_by_class(self.u.WordQuestMemoryDirector)
            if not director:
                raise RuntimeError("未进入课文")
            if self.release:
                self.u.WordQuestRenderDiagnostics.inject_navigation_key(world, "Enter", False, 0.)
                self.release = False
                return
            self.update(world, director)
        except Exception:
            self.u.log_error("RW3_PLAY_FAILED " + self.last_state + "\n" + traceback.format_exc())
            sys.stderr.flush()
            os._exit(1)


if __name__ == "__main__":
    import unreal
    BookCheck(unreal).start()
