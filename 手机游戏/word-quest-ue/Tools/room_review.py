#!/usr/bin/env python3
"""Claude · eye-level review shots inside an enclosed textbook room (Tools/room_shell.py).

Runs PIE on the section level and captures one 2K QHD frame per view, from where a person would
actually stand (eye 1.65 m), so the room is judged as a player sees it — not from outside the walls.

  python3 Tools/room_review.py u01a_s1          # all views, one UE process (serial lock, 180 s cap)
Output: Saved/RoomReview/<scene>/<view>.png
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Tools'))
from acceptance_resolution import SCENE_SIZE, png_size

ENGINE = '/Volumes/Games/Game-Engine/UE_5.9'
EYE = 1.65
CAPTURE_TIMEOUT_SECONDS = 90
REVIEW_TIMEOUT_SECONDS = 480
# scene-local metres: (eye position xy, look-at point)
VIEWS = {
    'u01a_s1': {
        'door_to_window': ([2.5, 1.2], [-3.0, 0.4, 1.3]),
        'corner_family': ([2.5, -2.2], [-0.4, 0.8, 0.6]),
        'window_to_shelf': ([-2.4, -1.6], [2.4, 2.6, 1.1]),
        'sofa_to_cabinet': ([-0.9, 2.0], [0.0, -2.6, 0.9]),
    },
}


def physical_exposure_probe_settings():
    """Transient PIE-only camera exposure for the C19 physical-camera comparison."""
    return {
        'override_auto_exposure_method': True,
        'auto_exposure_method': 'AEM_HISTOGRAM',
        'override_auto_exposure_apply_physical_camera_exposure': True,
        'auto_exposure_apply_physical_camera_exposure': True,
        'override_auto_exposure_speed_up': True,
        'auto_exposure_speed_up': 1.0,
        'override_auto_exposure_speed_down': True,
        'auto_exposure_speed_down': 0.6,
        'override_auto_exposure_bias': True,
        'auto_exposure_bias': 0.0,
    }


def room_light_probe_scale(value):
    try:
        scale = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError('room light scale must be numeric') from exc
    if not math.isfinite(scale) or not 0.5 <= scale <= 20.0:
        raise ValueError('room light scale must be between 0.5 and 20.0')
    return scale


def room_key_target_height(value):
    try:
        height = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError('key target height must be numeric') from exc
    if not math.isfinite(height) or not 0.5 <= height <= 3.0:
        raise ValueError('key target height must be between 0.5 and 3.0 metres')
    return height


def apply_physical_exposure_probe(u, pawn):
    camera = pawn.get_component_by_class(u.CineCameraComponent)
    if not camera:
        raise RuntimeError('PIE pawn has no CineCameraComponent for exposure probe')
    settings = camera.get_editor_property('post_process_settings')
    for name, value in physical_exposure_probe_settings().items():
        if name == 'auto_exposure_method':
            value = getattr(u.AutoExposureMethod, value)
        settings.set_editor_property(name, value)
    camera.set_editor_property('post_process_settings', settings)
    camera.set_editor_property('post_process_blend_weight', 1.0)
    return settings


def apply_room_light_probe(u, world, scene_id, scale, kind):
    scale = room_light_probe_scale(scale)
    if kind not in ('ambient_fill', 'window_key', 'skylight'):
        raise ValueError('unknown room light probe: ' + kind)
    actors = u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
    if kind == 'ambient_fill':
        matches = lambda actor: (actor.get_actor_label() == 'FILL_' + scene_id
                                 or actor.actor_has_tag('environment:fill'))
        minimum = 2
        minimum_components = 2
    elif kind == 'window_key':
        matches = lambda actor: actor.get_actor_label() == 'KEY_' + scene_id
        minimum = 1
        minimum_components = 1
    else:
        matches = lambda actor: actor.get_actor_label() == 'HDRI_' + scene_id
        minimum = 1
        minimum_components = 1
    selected = [actor for actor in actors if actor.actor_has_tag('set:' + scene_id) and matches(actor)]
    if len(selected) < minimum:
        raise RuntimeError(f'Expected {minimum} {kind} lights, found {len(selected)}')
    changed = []
    for actor in selected:
        component_class = u.SkyLightComponent if kind == 'skylight' else u.LightComponent
        components = actor.get_components_by_class(component_class)
        for component in components:
            original = float(component.get_editor_property('intensity'))
            if kind == 'skylight':
                component.set_editor_property('intensity', original * scale)
            else:
                component.set_intensity(original * scale)
            changed.append({'actor': actor.get_actor_label(), 'before': original,
                            'after': original * scale})
    if len(changed) < minimum_components:
        raise RuntimeError(kind + ' actors do not expose the expected light components')
    return {'kind': kind, 'scale': scale, 'lights': changed}


def apply_key_target_probe(u, world, scene, target_height):
    height = room_key_target_height(target_height)
    scene_id = scene['id']
    actors = u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
    keys = [actor for actor in actors if actor.actor_has_tag('set:' + scene_id)
            and actor.get_actor_label() == 'KEY_' + scene_id]
    if len(keys) != 1:
        raise RuntimeError(f'Expected one window KEY light, found {len(keys)}')
    from textbook_scene_contract import world_cm
    key = keys[0]
    before = key.get_actor_rotation()
    target = u.Vector(*world_cm(scene, [0, 0, height]))
    key.set_actor_rotation(u.MathLibrary.find_look_at_rotation(key.get_actor_location(), target), False)
    after = key.get_actor_rotation()
    vector = lambda rotation: {'pitch': float(rotation.pitch), 'yaw': float(rotation.yaw),
                               'roll': float(rotation.roll)}
    return {'target_height_m': height, 'before_rotation': vector(before), 'after_rotation': vector(after)}


def parse_resolution(value):
    try:
        width, height = (int(part) for part in value.lower().split("x", 1))
    except (AttributeError, ValueError) as exc:
        raise ValueError("resolution must be WIDTHxHEIGHT") from exc
    if not 640 <= width <= 4096 or not 360 <= height <= 4096:
        raise ValueError("resolution must be between 640x360 and 4096x4096")
    return width, height


def scene_and_level(sid):
    sys.path.insert(0, str(ROOT / 'Tools'))
    from textbook_scene_contract import read_unit, level_path
    data = read_unit(int(sid[1:3]))
    for article in data['articles']:
        for scene in article['scenes']:
            if scene['id'] == sid:
                return scene, level_path(data, article)
    raise SystemExit('unknown scene ' + sid)


def editor_main(u):
    sid = os.environ['WQ_ROOM_SCENE']
    width, height = parse_resolution(os.environ.get('WQ_ROOM_SIZE', str(SCENE_SIZE[0]) + 'x' + str(SCENE_SIZE[1])))
    scene, level = scene_and_level(sid)
    out = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'RoomReview' / sid
    if (width, height) != SCENE_SIZE:
        out /= f'{width}x{height}'
    probe = os.environ.get('WQ_ROOM_AUTO_PHYSICAL_EXPOSURE') == '1'
    if probe:
        out = out.with_name(out.name + '-auto-physical')
    fill_scale = os.environ.get('WQ_ROOM_AMBIENT_FILL_SCALE')
    if fill_scale is not None:
        fill_scale = room_light_probe_scale(fill_scale)
        out = out.with_name(out.name + '-fill-' + str(fill_scale).replace('.', 'p'))
    key_scale = os.environ.get('WQ_ROOM_KEY_LIGHT_SCALE')
    if key_scale is not None:
        key_scale = room_light_probe_scale(key_scale)
        out = out.with_name(out.name + '-key-' + str(key_scale).replace('.', 'p'))
    sky_scale = os.environ.get('WQ_ROOM_SKYLIGHT_SCALE')
    if sky_scale is not None:
        sky_scale = room_light_probe_scale(sky_scale)
        out = out.with_name(out.name + '-sky-' + str(sky_scale).replace('.', 'p'))
    key_target_height = os.environ.get('WQ_ROOM_KEY_TARGET_HEIGHT')
    if key_target_height is not None:
        key_target_height = room_key_target_height(key_target_height)
        out = out.with_name(out.name + '-key-target-z' + str(key_target_height).replace('.', 'p'))
    if os.environ.get('WQ_HIDE_WINDOW_GLASS') == '1':
        out = out.with_name(out.name + '-noglass')
    if os.environ.get('WQ_HIDE_HDRI_BACKDROP') == '1':
        out = out.with_name(out.name + '-nohdri')
    out.mkdir(parents=True, exist_ok=True)
    views = list(VIEWS[sid].items())
    requested_view = os.environ.get('WQ_ROOM_VIEW')
    if requested_view:
        views = [(name, shot) for name, shot in views if name == requested_view]
        if not views:
            raise ValueError(f'unknown review view {requested_view!r} for {sid}')
    les = u.get_editor_subsystem(u.LevelEditorSubsystem)
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    ues = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    assert les.load_level(level)
    if os.environ.get('WQ_HIDE_WINDOW_GLASS') == '1':
        glass = [a for a in eas.get_all_level_actors()
                 if a.actor_has_tag('set:' + sid) and a.actor_has_tag('glass')]
        if not glass:
            raise RuntimeError('window glass actors not found for diagnostic')
        for actor in glass:
            actor.set_actor_hidden_in_game(True)
    if os.environ.get('WQ_HIDE_HDRI_BACKDROP') == '1':
        backdrops = [a for a in eas.get_all_level_actors()
                     if a.actor_has_tag('set:' + sid) and a.actor_has_tag('environment:hdri_backdrop')]
        if not backdrops:
            raise RuntimeError('HDRI backdrop actor not found for diagnostic')
        for actor in backdrops:
            actor.set_actor_hidden_in_game(True)
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    st = {'phase': 'start', 'started': time.monotonic(), 'i': 0, 'captures': [],
          'light_probes': {}, 'key_target_probe': None}
    handle = []

    def cm(p):
        return u.Vector(*[(float(o) + float(v)) * 100 for o, v in zip(scene['origin'], p)])

    def finish(code):
        if handle:
            u.unregister_slate_post_tick_callback(handle[0])
        sys.stderr.flush()
        if sys.platform == 'win32':
            # Let Windows close map handles before the next editor run.
            u.SystemLibrary.execute_console_command(ues.get_editor_world(), 'QUIT_EDITOR')
            return
        os._exit(code)

    def tick(_dt):
        try:
            if time.monotonic() - st['started'] > REVIEW_TIMEOUT_SECONDS:
                raise RuntimeError('room review timeout')
            if st['phase'] == 'start':
                les.editor_request_begin_play()
                st['phase'], st['at'] = 'load', time.monotonic()
                return
            world = ues.get_game_world()
            pc = u.GameplayStatics.get_player_controller(world, 0) if world else None
            pawn = u.GameplayStatics.get_player_pawn(world, 0) if world else None
            if not pc or not pawn or time.monotonic() - st['at'] < 2:
                return
            name, (xy, target) = views[st['i']]
            capture = out / (name + '.png')
            if st['phase'] in ('load', 'next'):
                pos, look = cm([xy[0], xy[1], EYE]), cm(target)
                rot = u.MathLibrary.find_look_at_rotation(pos, look)
                if hasattr(pawn, 'place_view'):
                    pawn.place_view(pos, rot)
                else:
                    pawn.set_actor_location(pos, False, True)
                pc.set_control_rotation(rot)
                if probe:
                    apply_physical_exposure_probe(u, pawn)
                if fill_scale is not None and 'ambient_fill' not in st['light_probes']:
                    st['light_probes']['ambient_fill'] = apply_room_light_probe(
                        u, world, sid, fill_scale, 'ambient_fill')
                if key_scale is not None and 'window_key' not in st['light_probes']:
                    st['light_probes']['window_key'] = apply_room_light_probe(
                        u, world, sid, key_scale, 'window_key')
                if sky_scale is not None and 'skylight' not in st['light_probes']:
                    st['light_probes']['skylight'] = apply_room_light_probe(
                        u, world, sid, sky_scale, 'skylight')
                if key_target_height is not None and st['key_target_probe'] is None:
                    st['key_target_probe'] = apply_key_target_probe(
                        u, world, scene, key_target_height)
                if capture.exists():
                    capture.unlink()
                st['phase'], st['at'] = 'settle', time.monotonic()
                return
            if st['phase'] == 'settle':
                if time.monotonic() - st['at'] < 3.0:         # Lumen and exposure settle
                    return
                if not u.WordQuestRenderDiagnostics.request_world_capture(world, width, height, capture.as_posix()):
                    raise RuntimeError(f'PIE capture rejected: {capture}')
                st['phase'], st['at'] = 'capture', time.monotonic()
                return
            if st['phase'] == 'capture':
                if not capture.exists() or capture.stat().st_size < 1000:
                    if time.monotonic() - st['at'] > CAPTURE_TIMEOUT_SECONDS:
                        raise RuntimeError('capture missing ' + name)
                    return
                actual_size = png_size(capture)
                if actual_size != (width, height):
                    raise RuntimeError(f'PNG resolution mismatch for {name}: {actual_size}, expected {(width, height)}')
                print('WQ_ROOM_VIEW ' + name, flush=True)
                camera = pawn.get_component_by_class(u.CineCameraComponent)
                settings = camera.get_editor_property('post_process_settings') if camera else None
                st['captures'].append({
                    'view': name,
                    'camera_exposure_bias': float(settings.auto_exposure_bias) if settings else None,
                    'camera_exposure_method': str(settings.auto_exposure_method) if settings else None,
                    'camera_physical_exposure': bool(settings.auto_exposure_apply_physical_camera_exposure) if settings else None,
                    'camera_exposure_speed_up': float(settings.auto_exposure_speed_up) if settings else None,
                    'camera_exposure_speed_down': float(settings.auto_exposure_speed_down) if settings else None,
                    'viewport_exposure': dict(u.WordQuestRenderDiagnostics.view_exposure(world)),
                })
                st['i'] += 1
                if st['i'] == len(views):
                    (out / 'capture.json').write_text(json.dumps({
                        'scene': sid,
                        'resolution': [width, height],
                        'visual_acceptance': (width, height) == SCENE_SIZE,
                        'exposure_mode': 'auto_physical_camera' if probe else 'existing_camera_profile',
                        'light_probes': st['light_probes'],
                        'key_target_probe': st['key_target_probe'],
                        'captures': st['captures'],
                    }, indent=2))
                    print('WQ_ROOM_REVIEW_DONE', flush=True)
                    les.editor_request_end_play()
                    finish(0)
                st['phase'], st['at'] = 'next', time.monotonic()
        except Exception:  # noqa: BLE001 — any failure ends the run instead of spinning in tick
            import traceback
            (out / 'error.txt').write_text(traceback.format_exc())
            finish(1)

    handle.append(u.register_slate_post_tick_callback(tick))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('scene', nargs='?', default='u01a_s1')
    parser.add_argument('--resolution', default=str(SCENE_SIZE[0]) + 'x' + str(SCENE_SIZE[1]))
    parser.add_argument('--view')
    parser.add_argument('--hide-glass', action='store_true')
    parser.add_argument('--hide-hdri', action='store_true')
    parser.add_argument('--auto-physical-exposure', action='store_true',
                        help='Transient PIE comparison; does not save camera or level assets')
    parser.add_argument('--ambient-fill-scale', type=room_light_probe_scale,
                        help='Transient PIE multiplier for room FILL and ceiling bounce lights (0.5–20.0)')
    parser.add_argument('--key-light-scale', type=room_light_probe_scale,
                        help='Transient PIE multiplier for the west-window KEY light (0.5–20.0)')
    parser.add_argument('--skylight-scale', type=room_light_probe_scale,
                        help='Transient PIE multiplier for the room HDRI Skylight (0.5–20.0)')
    parser.add_argument('--key-target-height', type=room_key_target_height,
                        help='Transient PIE window KEY aim height in metres (0.5–3.0)')
    args = parser.parse_args()
    width, height = parse_resolution(args.resolution)
    sid = args.scene
    _, level = scene_and_level(sid)
    sys.path.insert(0, str(ROOT / 'Tools'))
    from ue_character_common import run_locked_editor
    log = ROOT / 'Saved/RoomReview' / f'{sid}.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    env = {'WQ_ROOM_SCENE': sid, 'WQ_ROOM_SIZE': f'{width}x{height}'}
    if args.view:
        env['WQ_ROOM_VIEW'] = args.view
    if args.hide_glass:
        env['WQ_HIDE_WINDOW_GLASS'] = '1'
    if args.hide_hdri:
        env['WQ_HIDE_HDRI_BACKDROP'] = '1'
    if args.auto_physical_exposure:
        env['WQ_ROOM_AUTO_PHYSICAL_EXPOSURE'] = '1'
    if args.ambient_fill_scale is not None:
        env['WQ_ROOM_AMBIENT_FILL_SCALE'] = str(args.ambient_fill_scale)
    if args.key_light_scale is not None:
        env['WQ_ROOM_KEY_LIGHT_SCALE'] = str(args.key_light_scale)
    if args.skylight_scale is not None:
        env['WQ_ROOM_SKYLIGHT_SCALE'] = str(args.skylight_scale)
    if args.key_target_height is not None:
        env['WQ_ROOM_KEY_TARGET_HEIGHT'] = str(args.key_target_height)
    result = run_locked_editor(__file__, env, log, engine=ENGINE, level=level, total_timeout=600)
    text = log.read_text(errors='replace')
    print('\n'.join(l for l in text.splitlines() if 'WQ_ROOM' in l))
    if result.returncode or 'WQ_ROOM_REVIEW_DONE' not in text:
        raise SystemExit('room review failed; see ' + str(log))


if __name__ == '__main__':
    try:
        import unreal
    except ImportError:
        main()
    else:
        editor_main(unreal)
