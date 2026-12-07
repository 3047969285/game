"""Author body poses and seated idle loops on the MetaHuman skeleton (Blender 4.5).

Blender -b -P Tools/props/pose_author.py      (needs SourceArt/Poses/SKM_MH_Body.fbx from Tools/export_mh_body.py)

Poses are written as limb DIRECTIONS in the character frame (F forward, L character-left, U up) rather than local
bone rotations, because the UE bone axes are not Blender-friendly. Each limb bone is turned about its own joint so
that joint -> child-joint points along the target (shortest arc, parents first, so twist is kept). Sitting lowers the
pelvis onto a 0.46 m seat; head/neck pitch and yaw are explicit rotations about L / U.
Output: SourceArt/Poses/A_MH_<pose>.fbx (armature only) for Tools/import_poses.py.
Pose names match the scene JSON people[].pose values.
"""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
UE_ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(UE_ROOT, "SourceArt", "Poses", "SKM_MH_Body.fbx")
OUT = os.path.join(UE_ROOT, "SourceArt", "Poses")

F, L, U = Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))   # MetaHuman faces -Y after FBX import
CHAIN = {  # bone -> child joint that defines its direction
    "thigh": "calf", "calf": "foot", "foot": "ball", "upperarm": "lowerarm", "lowerarm": "hand", "hand": "middle_metacarpal",
}


def d(f, l, u, side=1):
    """Direction from (forward, left, up) components; side=-1 mirrors left/right."""
    return (F * f + L * (l * side) + U * u).normalized()


ARMS_DOWN = {"upperarm": (0.06, 0.13, -1.0), "lowerarm": (0.3, 0.06, -1.0), "hand": (0.3, 0.0, -1.0)}
LEGS_STAND = {"thigh": (0.0, 0.05, -1.0), "calf": (-0.02, 0.02, -1.0), "foot": (1.0, 0.05, -0.55)}
LEGS_SIT = {"thigh": (1.0, 0.1, -0.06), "calf": (0.1, 0.04, -1.0), "foot": (1.0, 0.06, -0.45)}
POSES = {
    "stand": {"limbs": {**ARMS_DOWN, **LEGS_STAND}},
    "idle": {"limbs": {**ARMS_DOWN, **LEGS_STAND}},
    "stand_look": {"limbs": {**ARMS_DOWN, **LEGS_STAND}, "head_yaw": 28, "head_pitch": -4},
    "stand_phone": {"limbs": {"upperarm": (0.35, 0.1, -1.0), "lowerarm": (0.55, -0.4, 0.8), "hand": (0.4, -0.4, 0.8), **LEGS_STAND},
                    "head_pitch": 24},
    "sit": {"limbs": {"upperarm": (0.28, 0.1, -1.0), "lowerarm": (1.0, -0.12, -0.25), "hand": (1.0, -0.05, -0.3), **LEGS_SIT},
            "sit": True},
    "sit_type": {"limbs": {"upperarm": (0.4, 0.12, -1.0), "lowerarm": (1.0, -0.14, 0.04), "hand": (1.0, -0.05, -0.12), **LEGS_SIT},
                 "sit": True, "spine_pitch": 7, "head_pitch": 12},
    "sit_laptop": {"limbs": {"upperarm": (0.4, 0.12, -1.0), "lowerarm": (1.0, -0.14, 0.04), "hand": (1.0, -0.05, -0.12), **LEGS_SIT},
                   "sit": True, "spine_pitch": 9, "head_pitch": 16},
    "sit_phone": {"limbs": {"upperarm": (0.45, 0.08, -1.0), "lowerarm": (0.6, -0.38, 0.72), "hand": (0.5, -0.3, 0.75), **LEGS_SIT},
                  "sit": True, "spine_pitch": 10, "head_pitch": 26},
    "sit_tablet": {"limbs": {"upperarm": (0.4, 0.1, -1.0), "lowerarm": (0.9, -0.32, 0.3), "hand": (1.0, -0.2, 0.2), **LEGS_SIT},
                   "sit": True, "spine_pitch": 8, "head_pitch": 22},
    "sit_read": {"limbs": {"upperarm": (0.4, 0.1, -1.0), "lowerarm": (0.8, -0.3, 0.45), "hand": (0.8, -0.2, 0.5), **LEGS_SIT},
                 "sit": True, "spine_pitch": 6, "head_pitch": 18},
}
# Interaction poses keep a relaxed torso and different head directions. The
# slight upward pitch counters the forward lean rather than looking at the sky.
for name, pitch_deg, yaw_deg, lean in (
    ("sit_converse", -4, 0, 2),
    ("sit_attentive_left", -7, 13, 3),
    ("sit_attentive_right", -6, -14, 2),
    ("sit_upward", -12, 0, 1),
):
    POSES[name] = {**POSES["sit"], "spine_pitch": lean,
                   "head_pitch": pitch_deg, "head_yaw": yaw_deg}
POSES["sit_screen_level"] = {**POSES["sit_laptop"], "spine_pitch": 4, "head_pitch": 3}
POSES["sit_phone_glance"] = {**POSES["sit_phone"], "spine_pitch": 4, "head_pitch": 9, "head_yaw": -8}
POSES["stand_upward"] = {**POSES["stand"], "head_pitch": -15, "head_yaw": 9}

POSES["sit_chess_reach"] = {
    "limbs": {**LEGS_SIT, "upperarm": (.26, .13, -1.),
              "lowerarm": (1., -.04, -.32), "hand": (1., 0., -.20)},
    "right_arm": {"upperarm": (.49, .12, -.93), "lowerarm": (1., -.21, -.13),
                  "hand": (.9, -.12, -.26)},
    "sit": True, "spine_pitch": 5, "head_pitch": -5, "head_yaw": 5, "finger_flex": 4, "rest_hands": (.147, .160),
}
POSES["sit_chess_listen"] = {
    "limbs": {**LEGS_SIT, "upperarm": (.20, .13, -1.),
              "lowerarm": (1., -.10, -.36), "hand": (1., -.08, -.28)},
    "right_arm": {"upperarm": (.26, .19, -1.), "lowerarm": (1., -.17, -.31),
                  "hand": (1., -.10, -.23)},
    "sit": True, "spine_pitch": 2, "head_pitch": -2, "head_yaw": 9, "finger_flex": 5, "rest_hands": (.127, .155),
}

POSES["sit_read_book"] = {
    **POSES["sit_read"], "spine_pitch": 5, "head_pitch": -5, "head_yaw": -3,
    "book_height": .83, "finger_flex": 3,
}

# Keyframes at 24 fps. Keep the planted lower body fixed; each endpoint equals
# the opening pose so the breathing and gaze loops do not jump.
SEATED_LOOPS = {
    "sit_read_book": (
        (1, 0., 0., 0., 0.), (34, .45, 1., -2., .006),
        (65, .20, 11., 2., .010), (90, .55, 10., 2., .009),
        (124, .2, 0., 4., .004), (181, 0., 0., 0., 0.),
    ),
    "sit_chess_reach": (
        (1, 0., 0., 0., 0.), (34, .45, 0., -2., .005), (63, .32, 7., 2., -.010),
        (90, -.4, 6., 4., -.009), (122, -.2, 0., 7., .007), (169, 0., 0., 0., 0.),
    ),
    "sit_chess_listen": (
        (1, 0., 0., 0., 0.), (42, .55, 0., -2., -.007), (76, .1, 6., -4., -.009),
        (110, .4, 5., -4., -.008), (145, .14, 0., 2., .006), (193, 0., 0., 0., 0.),
    ),
}

SEAT = 0.46


def joint(arm, name):
    pb = arm.pose.bones.get(name)
    return arm.matrix_world @ pb.head if pb else None


def rotate_about(arm, pb, q, pivot):
    """Rotate pose bone pb (armature space) by world quaternion q around pivot (world)."""
    mw = arm.matrix_world
    piv = mw.inverted() @ pivot
    rq = (mw.inverted().to_3x3() @ q.to_matrix() @ mw.to_3x3()).to_4x4()
    pb.matrix = Matrix.Translation(piv) @ rq @ Matrix.Translation(-piv) @ pb.matrix
    bpy.context.view_layer.update()


def aim(arm, bone, child, target):
    pb = arm.pose.bones.get(bone)
    a, b = joint(arm, bone), joint(arm, child)
    if pb is None or b is None:
        return
    cur = (b - a).normalized()
    rotate_about(arm, pb, cur.rotation_difference(target), a)


def pitch(arm, bone, deg, axis):
    pb = arm.pose.bones.get(bone)
    if pb is not None:
        rotate_about(arm, pb, Quaternion(axis, math.radians(deg)), joint(arm, bone))


DIGITS = ("index", "middle", "ring", "pinky")


def palm_normal(arm, suffix):
    forward = joint(arm, "middle_01" + suffix) - joint(arm, "hand" + suffix)
    thumb_side = joint(arm, "index_01" + suffix) - joint(arm, "pinky_01" + suffix)
    # In the reference hand the four fingers curl toward this mirrored normal.
    return forward.cross(thumb_side).normalized() * (1 if suffix == "_l" else -1)


def relax_fingers(arm, suffix, degrees):
    """Add a small curl around the palm's axes and preserve the thumb rest pose."""
    inward = palm_normal(arm, suffix)
    for digit in DIGITS:
        for segment, amount in ((1, 1.), (2, .65)):
            bone = f"{digit}_{segment:02d}{suffix}"
            child = f"{digit}_{segment+1:02d}{suffix}"
            span = (joint(arm, child) - joint(arm, bone)).normalized()
            bend_axis = span.cross(inward)
            if bend_axis.length_squared < 1e-6:
                raise RuntimeError(f"Cannot compute finger bend axis: {bone}")
            curve = Quaternion(bend_axis.normalized(), math.radians(degrees * amount))
            rotate_about(arm, arm.pose.bones[bone], curve, joint(arm, bone))


def rest_hand_on_thigh(arm, suffix, side, offset):
    """Solve a thigh-relative wrist position with fixed upper and lower arm lengths."""
    knee = joint(arm, "calf" + suffix)
    hip = joint(arm, "thigh" + suffix)
    thigh = (knee - hip).normalized()
    wrist = knee - thigh * offset + U * .084
    forward = (thigh - U * .12 - L * (.10 * side)).normalized()
    return aim_arm_at_wrist(arm, suffix, wrist, forward, -L * side)


def aim_arm_at_wrist(arm, suffix, wrist, forward, palm_across):
    """Bend the elbow while preserving both bone lengths and a palm direction."""
    shoulder = joint(arm, "upperarm" + suffix)
    previous_elbow = joint(arm, "lowerarm" + suffix)
    upper = (previous_elbow - shoulder).length
    lower = (joint(arm, "hand" + suffix) - previous_elbow).length
    offset_to_wrist = wrist - shoulder
    distance = offset_to_wrist.length
    if not abs(upper - lower) + .001 < distance < upper + lower - .001:
        raise RuntimeError(f"Unsupported seated reach {suffix}: {distance:.3f} m / {(upper+lower):.3f} m")
    direction = offset_to_wrist / distance
    old_bend = previous_elbow - shoulder
    pole = (old_bend - direction * old_bend.dot(direction)).normalized()
    along = (upper * upper - lower * lower + distance * distance) / (2 * distance)
    elbow = shoulder + direction * along + pole * math.sqrt(upper * upper - along * along)
    aim(arm, "upperarm" + suffix, "lowerarm" + suffix, (elbow - shoulder).normalized())
    aim(arm, "lowerarm" + suffix, "hand" + suffix, (wrist - elbow).normalized())
    hand = joint(arm, "hand" + suffix)
    error = (hand - wrist).length
    if error > .003:
        raise RuntimeError(f"Seated wrist drift {suffix}: {error:.4f} m")
    aim(arm, "hand" + suffix, "middle_metacarpal" + suffix, forward)
    across = joint(arm, "index_01" + suffix) - joint(arm, "pinky_01" + suffix)
    across = (across - forward * across.dot(forward)).normalized()
    target = (palm_across - forward * palm_across.dot(forward)).normalized()
    angle = math.atan2(forward.dot(across.cross(target)), across.dot(target))
    rotate_about(arm, arm.pose.bones["hand" + suffix], Quaternion(forward, angle), hand)
    return error


def apply_pose(arm, spec):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    if spec.get("sit"):
        pel = arm.pose.bones["pelvis"]
        hip_h = joint(arm, "pelvis").z
        drop = hip_h - (SEAT + 0.1)
        pel.matrix = Matrix.Translation(arm.matrix_world.inverted().to_3x3() @ Vector((0, 0.06, -drop))) @ pel.matrix
        bpy.context.view_layer.update()
    if spec.get("spine_pitch"):
        pitch(arm, "spine_01", spec["spine_pitch"], L)
    errors = []
    for side, sfx in ((1, "_l"), (-1, "_r")):
        limbs = spec["limbs"] if side == 1 else {**spec["limbs"], **spec.get("right_arm", {})}
        for part in ("thigh", "calf", "foot", "upperarm", "lowerarm", "hand"):
            if part in limbs:
                aim(arm, part + sfx, CHAIN[part] + sfx, d(*limbs[part], side=side))
        if "rest_hands" in spec:
            index = 0 if side == 1 else 1
            errors.append(rest_hand_on_thigh(arm, sfx, side, spec["rest_hands"][index]))
        if "book_height" in spec:
            wrist = F * .335 + L * (.111 * side) + U * spec["book_height"]
            palm = (F * .83 - L * (.55 * side) + U * .24).normalized()
            errors.append(aim_arm_at_wrist(arm, sfx, wrist, palm, -L * side + U * .47))
        if spec.get("finger_flex"):
            relax_fingers(arm, sfx, spec["finger_flex"])
    if spec.get("head_pitch"):
        pitch(arm, "neck_01", spec["head_pitch"] * 0.4, L)
        pitch(arm, "head", spec["head_pitch"] * 0.6, L)
    if spec.get("head_yaw"):
        pitch(arm, "neck_01", spec["head_yaw"] * 0.4, U)
        pitch(arm, "head", spec["head_yaw"] * 0.6, U)
    return errors


# Base pitch, glance pitch delta, glance yaw delta and duration in frames.
# Keep the spine and wrists fixed for authored furniture and handheld props.
GLANCES = {
    "stand_phone": (2, 11, -3, 163), "stand_upward": (-10, 4, -8, 185),
    "sit_type": (-5, 6, 3, 153),
    "stand": (0, 2, 8, 192), "stand_look": (-4, 3, -9, 168),
    "sit": (0, 3, -6, 182), "sit_converse": (-4, 5, 4, 140),
    "sit_attentive_left": (-7, 4, -6, 156), "sit_attentive_right": (-6, 5, 7, 174),
    "sit_upward": (-12, 6, 4, 180), "sit_screen_level": (-2, 5, -3, 162),
    "sit_phone": (-8, 11, 2, 172), "sit_phone_glance": (-3, 9, 6, 151),
    "sit_tablet": (-6, 10, -3, 187), "sit_read": (-4, 11, 2, 198),
}


def glance_keys(name):
    base, nod, turn, duration = GLANCES[name]
    for phase, pitch_weight, yaw_weight in (
        (0, 0, 0), (.14, 0, 0), (.24, .35, .85), (.31, 1, 1),
        (.39, .78, .96), (.61, .9, .72), (.71, .12, .25),
        (.79, -.05, -.06), (.91, 0, 0), (1, 0, 0),
    ):
        yield 1 + round(duration * phase), 0., base + nod * pitch_weight, turn * yaw_weight, 0.


def bake_and_export(arm, name):
    spec = POSES[name]
    loop = SEATED_LOOPS.get(name, ((1, 0., 0., 0., 0.), (2, 0., 0., 0., 0.)))
    if name in GLANCES:
        loop = list(glance_keys(name))
    act = bpy.data.actions.new(f"A_MH_{name}")
    arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = loop[0][0], loop[-1][0]
    samples = []
    head_rest = (arm.matrix_world @ arm.data.bones["head"].matrix_local).to_quaternion()
    face_forward = head_rest.inverted() @ F
    down_angles = []
    finger_angles = []
    for frame, spine, head_pitch, head_yaw, right_wrist in loop:
        scene.frame_set(frame)
        animated = dict(spec)
        if name in SEATED_LOOPS:
            animated = {**spec, "spine_pitch": spec["spine_pitch"] + spine,
                        "head_pitch": spec["head_pitch"] + head_pitch, "head_yaw": spec["head_yaw"] + head_yaw}
            if "book_height" in spec:
                animated["book_height"] += right_wrist
            else:
                left, right = spec["rest_hands"]
                animated["rest_hands"] = left, right + right_wrist
        elif name in GLANCES:
            animated.update(head_pitch=head_pitch, head_yaw=spec.get("head_yaw", 0) + head_yaw,
                            finger_flex=3 if "phone" in name or name == "sit_tablet" else 5)
        errors = apply_pose(arm, animated)
        if name in SEATED_LOOPS or name in GLANCES:
            face = ((arm.matrix_world @ arm.pose.bones["head"].matrix).to_quaternion() @ face_forward).normalized()
            down_angles.append(math.degrees(math.asin(max(-1., min(1., -face.z)))))
            for suffix in ("_l", "_r"):
                inward = palm_normal(arm, suffix)
                for digit in DIGITS:
                    a, b, c = (joint(arm, f"{digit}_{n:02d}{suffix}") for n in (1, 2, 3))
                    proximal, middle = (b-a).normalized(), (c-b).normalized()
                    angle = math.degrees(proximal.angle(middle))
                    finger_angles.append(angle if (middle-proximal).dot(inward) >= 0 else -angle)
            samples.append(([joint(arm, bone).copy() for bone in ("foot_l", "foot_r", "hand_l", "hand_r", "head")],
                            max(errors, default=0.)))
        for pb in arm.pose.bones:
            pb.keyframe_insert("location", frame=frame)
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("scale", frame=frame)
    if samples:
        feet = max((current[i] - samples[0][0][i]).length for current, _ in samples for i in (0, 1))
        loop_gap = max((a - b).length for a, b in zip(samples[0][0], samples[-1][0]))
        wrists = max(error for _, error in samples)
        hand_travel = max((current[3] - samples[0][0][3]).length for current, _ in samples)
        if name in GLANCES:
            wrists = max((current[i] - samples[0][0][i]).length for current, _ in samples for i in (2, 3))
        if max(feet, loop_gap, wrists) > .003 or (name in SEATED_LOOPS and hand_travel < .004):
            raise RuntimeError(f"Invalid seated loop: {name}")
        if (name in SEATED_LOOPS and (abs(down_angles[0]) > 2 or min(down_angles) < -4)
                or max(down_angles) > 14 or min(down_angles) < -12):
            raise RuntimeError(f"Unexpected gaze range: {name}: {down_angles}")
        if min(finger_angles) < 0 or max(finger_angles) > 35:
            raise RuntimeError(f"Finger bends outside relaxed range: {name}: {finger_angles}")
        print(f"SEATED_GAZE_HANDS {name} start={down_angles[0]:.2f} "
              f"gaze={min(down_angles):.2f}..{max(down_angles):.2f} "
              f"finger={min(finger_angles):.2f}..{max(finger_angles):.2f}", flush=True)
        print(f"SEATED_CONTACT {name} foot_drift_cm={feet*100:.4f} loop_gap_cm={loop_gap*100:.4f} "
              f"wrist_target_error_cm={wrists*100:.4f} hand_travel_cm={hand_travel*100:.3f}", flush=True)
    scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    path = os.path.join(OUT, f"A_MH_{name}.fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                             bake_anim_force_startend_keying=True, primary_bone_axis="Y", secondary_bone_axis="X",
                             armature_nodetype="NULL", apply_unit_scale=True)
    print(f"POSE {name} -> {path}", flush=True)


def preview(arm, name):
    """Quick viewport-free check: write key joint heights for the log (sit -> knees ~0.5 m, hands near desk)."""
    j = {k: joint(arm, k) for k in ("pelvis", "calf_l", "hand_l", "head")}
    print(f"   {name}: " + ", ".join(f"{k} z={v.z:.2f} y={v.y:.2f}" for k, v in j.items() if v), flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=SRC, automatic_bone_orientation=False, primary_bone_axis="Y", secondary_bone_axis="X")
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        bpy.data.objects.remove(o, do_unlink=True)
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    names = os.environ.get("WQ_POSE_NAMES")
    selected = names.split(",") if names else list(POSES)
    for name in selected:
        spec = POSES[name]
        apply_pose(arm, spec)
        preview(arm, name)
        bake_and_export(arm, name)
    print("POSES DONE", len(selected), flush=True)


main()
