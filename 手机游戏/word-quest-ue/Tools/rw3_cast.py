"""Bind authored hero performances without changing story IDs or replacing the offline-day family."""
from textbook_scene_contract import world_cm

PAIRS = {"u01a_s6": {"friend_a": "Me2026", "friend_b": "Lin"},
         "u04a_s2": {"friend_a": "Me2026", "friend_b": "Lin"}}


def performance(scene, person, tags):
    role = person["role"]
    if role.startswith(("child", "pupil", "girl_", "son_")) or person["pose"].startswith("lie"):
        return None
    if role in PAIRS.get(scene["id"], {}):
        name = PAIRS[scene["id"]][role]
    elif role == "me":
        name = "Me2026"
    elif "character:lin" in tags:
        name = "Lin"
    elif "character:me2026" in tags:
        name = "Me2026"
    else:
        return None
    # Preserve seated staging. Some scenes intentionally hide the narrator when playing first person.
    if person["pose"].startswith("sit"):
        return name + "_Seat"
    if scene["id"] in ("u01a_s1", "u01a_s2", "u01a_s8"):
        return None
    return name


def perform(u, eas, appearance, scene, person, tags, label):
    animation = u.load_asset(appearance["loop"]) if appearance["loop"] else None
    mesh = u.load_asset(appearance["path"])
    if not mesh or (appearance["loop"] and not animation):
        raise FileNotFoundError(appearance["path"])
    loc = u.Vector(*world_cm(scene, person["pos"]))
    yaw = float(person.get("yaw", 0))
    if "requested_pose" not in person:
        yaw = -yaw
    yaw += float(appearance["rotation"])
    actor_type = u.SkeletalMeshActor if animation else u.StaticMeshActor
    actor = eas.spawn_actor_from_class(actor_type, loc, u.Rotator(yaw=yaw))
    if animation:
        comp = actor.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(mesh)
        comp.override_animation_data(animation, True, True, 0., 1.)
        comp.set_update_animation_in_editor(True)
    else:
        comp = actor.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(mesh)
    comp.set_collision_profile_name("NoCollision")
    comp.set_cast_shadow(True)
    actor.set_actor_label(label)
    actor.set_actor_location(loc, False, True)
    actor.set_actor_rotation(u.Rotator(yaw=yaw), False)
    retained = [t for t in tags if not t.startswith(("needs_", "source:"))]
    actor.set_editor_property("tags", [u.Name(t) for t in retained + ["source:rw3_performance"]])
    return actor


def table_setting(u, scene, actors):
    """Align the actual tabletop and cup bases. Several scanned meshes have off-centre pivots."""
    table, = [a for a in actors if a.actor_has_tag("kit:cafe_table")]
    centre, extent = table.get_actor_bounds(False)
    scale = table.get_actor_scale3d()
    tabletop = 76.0
    table.set_actor_scale3d(u.Vector(scale.x * 42 / extent.x, scale.y * 42 / extent.y,
                                    scale.z * tabletop / (2 * extent.z)))
    items = [table]
    for actor in actors:
        if any(actor.actor_has_tag("kit:" + kit) for kit in ("coffee_cup", "tone_ripple", "chess_set")):
            items.append(actor)
        if "standing_picture_frame_01" in actor.get_actor_label():
            actor.set_actor_rotation(u.Rotator(yaw=-90.), False)
    origin = u.Vector(*world_cm(scene, [0., scene["people"][0]["pos"][1], 0.]))
    for item in items:
        offset = u.Vector(0., 0., 0. if item == table else tabletop + .12)
        if item.actor_has_tag("kit:coffee_cup"):
            offset.x = -21. if item.get_actor_location().x < origin.x else 21.
            offset.y = -4.
        elif item.actor_has_tag("kit:tone_ripple"):
            # A small sound-wave motif on the tabletop still carries the vocabulary target.
            item.set_actor_scale3d(item.get_actor_scale3d() * .20)
            offset.y = 11.
        centre, extent = item.get_actor_bounds(False)
        base = centre - u.Vector(0., 0., extent.z)
        item.set_actor_location(item.get_actor_location() + (origin + offset - base), False, True)


def fit_pair(u, scene, actors):
    """Keep a real gap for knees and shoes and put each sitter on the cushion."""
    seats = sorted((a for a in actors if a.actor_has_tag("kit:chair")), key=lambda a: a.get_actor_location().x)
    if len(seats) != 2:
        raise ValueError("双人桌座位数量异常 " + scene["id"] + " " + str(len(seats)))
    mesh = u.load_asset("/Game/Memory/Props/SM_chair")
    leads = [p for p in scene["people"] if p["role"] in PAIRS[scene["id"]]]
    if len(leads) != len(seats):
        raise ValueError("双人桌人物不符")
    table_setting(u, scene, actors)
    fitted = [p for p in scene["people"] if p not in leads]
    for chair, person in zip(seats, sorted(leads, key=lambda p: p["pos"][0])):
        x = -.75 if person["pos"][0] < 0. else .715
        pos = [x, *person["pos"][1:]]
        turn = 12. if x < 0. else -12.
        fitted.append({**person, "pos": pos, "yaw": person["yaw"] + turn})
        z = .94 if person["role"] == "friend_a" else .90
        component = chair.static_mesh_component
        component.set_static_mesh(mesh)
        component.set_editor_property("override_materials", [])
        chair.set_actor_rotation(u.Rotator(yaw=person["yaw"] - turn), False)
        chair.set_actor_scale3d(u.Vector(1., 1., z))
        origin = world_cm(scene, pos)
        origin[2] -= mesh.get_bounding_box().min.z * z
        chair.set_actor_location(u.Vector(*origin), False, True)
    return fitted


def stage_leads(u, eas, scene, actors, models):
    result = []
    people = fit_pair(u, scene, actors) if scene["id"] in PAIRS else scene.get("people", [])
    for person in people:
        role = person["role"]
        layer = "layer:" + person.get("layer", "always")
        cast = [a for a in actors if a.actor_has_tag("actor:" + role) and a.actor_has_tag(layer)]
        if not cast:
            continue
        if len(cast) != 1:
            raise ValueError("角色归属不唯一 " + scene["id"] + "/" + role)
        old = cast[0]
        tags = [str(t) for t in old.tags]
        name = performance(scene, person, tags)
        if not name:
            continue
        if name not in models:
            raise KeyError("缺少角色动作 " + name)
        if scene["id"] in PAIRS:
            tags = [tag for tag in tags if not tag.startswith("character:") and tag != "protagonist"]
            tags.extend(["character:" + name.split("_")[0].lower(), "protagonist"])
        appearance = models[name]
        label = old.get_actor_label()
        attached = []
        for part in actors:
            if not part.actor_has_tag(layer) or not any(str(t).startswith("character_part:") for t in part.tags):
                continue
            # Early sets stored a groom's relationship only as hair -> face -> actor.
            parent = part.get_attach_parent_actor()
            if parent and parent.actor_has_tag("memory_face"):
                parent = parent.get_attach_parent_actor()
            if parent == old or part.actor_has_tag("instance:" + role) or part.get_actor_label().startswith(label + "_"):
                attached.append(part)
        fresh = perform(u, eas, appearance, scene, person, tags, label + "_RW3")
        for retired in [*attached, old]:
            if not eas.destroy_actor(retired):
                raise RuntimeError("角色实例替换失败 " + label)
            actors.remove(retired)
        fresh.set_actor_label(label)
        actors.append(fresh)
        result.append({"role": role, "model": name, "loop": appearance["loop"]})
    return result
