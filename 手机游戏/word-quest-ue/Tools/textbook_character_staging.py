"""Read-only MHC staging for textbook sets. Importable without Unreal.

The caller owns the editor process/lock and saves the current level. Never keep
MHC editor actors: the subsystem destroys them when its edit session closes.
"""
from contextlib import contextmanager
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Claude 2026-11-02: the Offline-day family has its own faces (Tools/char_v2.py cast specs) — the leads are
# the player and his classmate and must never double as story NPCs.
CAST = ('me2026', 'lin', 'mei', 'an', 'rui', 'organizer', 'old2090', 'paul', 'maria', 'jason', 'jack')
WHO = {'me2026': 'male', 'lin': 'female'}
ALIASES = {'me': 'me2026', 'male': 'me2026', 'female': 'lin'}
ASSEMBLED_HERO_BLUEPRINTS = {
    'me2026': '/Game/MetaHumans/v2/me2026s_v2/BP_me2026s_v2',
    'lin': '/Game/MetaHumans/v2/lins_v2/BP_lins_v2',
}
OFFLINE_DAY_CAST_BLUEPRINTS = {
    cid: f'/Game/MetaHumans/{cid}/BP_{cid}' for cid in ('paul', 'maria', 'jason', 'jack')
}
SNAPSHOT_VERSION = "skin_v4"
_TEMPLATES = {}
WARDROBE_MATERIALS = {
    cid: {
        "shirt": f"/Game/Memory/Materials/Characters/MI_CharacterCloth_{cid}_shirt",
        "lower": f"/Game/Memory/Materials/Characters/MI_CharacterCloth_{cid}_lower",
    }
    for cid in ("paul", "maria", "jason", "jack")
}


def resolve_cast(person, scene_id=''):
    """Resolve only explicitly authored character mappings."""
    role = str(person.get('role', ''))
    if not re.fullmatch(r'[A-Za-z0-9_-]+', role):
        raise ValueError('Unsafe/empty person role: ' + role)
    explicit = person.get('character', person.get('character_id'))
    if explicit is not None:
        if explicit not in CAST:
            raise ValueError('Unknown explicit MetaHuman: ' + str(explicit))
        return explicit
    if scene_id.startswith(('u01b_', 'u01c_')) and role in UNIT01_SUPPORTING_CAST:
        return UNIT01_SUPPORTING_CAST[role]
    travel_cast = UNIT03_TRAVEL_CAST.get(scene_id[:4], {})
    if role in travel_cast:
        return travel_cast[role]
    if scene_id.startswith('u04'):
        cast = UNIT04_CAST.get(scene_id[:4], {})
        if role in cast:
            return cast[role]
    if scene_id.startswith('u06'):
        cast = UNIT06_CAST.get(scene_id[:4], {})
        if role in cast:
            return cast[role]
    if role in CAST:
        return role
    if role in ALIASES:
        return ALIASES[role]
    raise ValueError('No explicit MetaHuman mapping for story role: ' + role)


def source_signature(cid, root=ROOT):
    if cid not in CAST:
        raise ValueError('Unknown MetaHuman id: ' + str(cid))
    path = Path(root) / 'Content/Characters' / cid / ('MHC_' + cid + '.uasset')
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def person_tags(scene, person, cid, source):
    result = ['textbook_generated', 'set:' + scene['id'], 'actor:' + person['role'],
              'character:' + cid, 'instance:' + person['role'], 'layer:' + person.get('layer', 'always'),
              'pose:' + person.get('pose', 'stand'), 'source:' + source, 'memory_speaker']
    if source == 'MHC_snapshot':
        result.append('needs_rig')
    if cid in ASSEMBLED_HERO_BLUEPRINTS:
        result.append('protagonist')
    if person.get('pose', 'stand') not in ('stand', 'idle'):
        result.append('needs_pose:' + person['pose'])
    return list(dict.fromkeys(result))


@contextmanager
def mhc_session(subsystem, character):
    if not subsystem.try_add_object_to_edit(character):
        raise RuntimeError('MHC edit session unavailable: ' + character.get_path_name())
    try:
        yield subsystem.spawn_meta_human_actor(character, True)
    finally:
        subsystem.remove_object_to_edit(character)


def _asset_path(obj):
    return str(obj.get_path_name()) if obj else ''


def _persistent(obj):
    path = _asset_path(obj)
    return bool(path and not path.startswith(('/Engine/Transient', '/Temp/', 'Transient.')))


class SnapshotAssets:
    """Clone only transient dependencies into a source-hash-versioned directory."""
    def __init__(self, u, cid, digest):
        self.u = u
        self.folder = f'/Game/Memory/Characters/{cid}/{digest[:16]}_{SNAPSHOT_VERSION}'
        self.tools = u.AssetToolsHelpers.get_asset_tools()
        self.cache = {}
        self.paths = []
        self.character = None

    def clone(self, source, hint):
        if source is None or (_persistent(source) and not self.u.WordQuestCharacterStagingLibrary.requires_persistent_snapshot(source)):
            return source
        key = _asset_path(source)
        if key in self.cache:
            return self.cache[key]
        u = self.u
        name = re.sub(r'[^A-Za-z0-9_]', '_', hint)
        path = self.folder + '/' + name
        existing = u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
        if existing:
            self.cache[key] = existing
            self.paths.append(path)
            return existing
        if isinstance(source, u.MaterialInstance):
            if isinstance(source, u.MaterialInstanceConstant):
                target = u.WordQuestCharacterStagingLibrary.duplicate_preview_asset(source, self.folder, name)
            else:
                target = self.tools.create_asset(name, self.folder, u.MaterialInstanceConstant,
                                                 u.MaterialInstanceConstantFactoryNew())
            if not target:
                raise RuntimeError('Cannot snapshot material: ' + key)
            self.cache[key] = target
            parent = self.clone(source.get_editor_property('parent'), hint + '_Parent')
            if not parent:
                raise RuntimeError('Transient skin material has no parent: ' + key)
            u.MaterialEditingLibrary.set_material_instance_parent(target, parent)
            if not u.WordQuestCharacterStagingLibrary.copy_preview_material(target, source):
                raise RuntimeError('Could not copy complete preview material: ' + key)
            # Only replace transient texture references. Scalar/vector/static
            # parameters were copied natively with their full associations.
            textures = {}
            dynamic = isinstance(source, u.MaterialInstanceDynamic)
            for parameter in u.MaterialEditingLibrary.get_texture_parameter_names(source):
                value = (source.get_texture_parameter_value(parameter) if dynamic else
                         u.MaterialEditingLibrary.get_material_instance_texture_parameter_value(source, parameter))
                if value:
                    copied = self.clone(value, hint + '_' + str(parameter))
                    if copied != value:
                        textures[parameter] = copied
            if textures and not u.WordQuestCharacterStagingLibrary.apply_preview_material_parameters(target, {}, {}, textures):
                raise RuntimeError('Could not remap preview textures: ' + key)
        else:
            target = u.WordQuestCharacterStagingLibrary.duplicate_preview_asset(source, self.folder, name)
            if not target:
                raise RuntimeError('Cannot snapshot transient asset: ' + key)
            self.cache[key] = target
            if isinstance(source, getattr(u, 'Texture2D', ())):
                if not u.WordQuestCharacterStagingLibrary.persist_preview_texture(target, source, self.character, hint):
                    raise RuntimeError('Cannot persist texture source payload: ' + key)
            if isinstance(source, u.SkeletalMesh):
                for prop in ('skeleton', 'physics_asset'):
                    dependency = source.get_editor_property(prop)
                    if dependency:
                        copied = self.clone(dependency, hint + '_' + prop)
                        if not u.WordQuestCharacterStagingLibrary.set_preview_mesh_dependency(target,prop,copied):
                            raise RuntimeError('Cannot persist skeletal mesh dependency: '+prop)
                materials = target.get_editor_property('materials')
                for index, slot in enumerate(materials):
                    old = slot.get_editor_property('material_interface')
                    slot.set_editor_property('material_interface', self.clone(old, f'{hint}_M{index}'))
                target.set_editor_property('materials', materials)
                # MHC's per-mesh user data can point to a separately generated
                # transient DNA asset. Its instanced wrapper was duplicated
                # with the mesh; only replace the clone's external reference.
                for data in target.get_editor_property('asset_user_data'):
                    if str(data.get_class().get_name()) == 'DNAAssetUserData':
                        dna = data.get_editor_property('dna_asset')
                        if dna:
                            data.set_editor_property('dna_asset', self.clone(dna, hint + '_DNA'))
        if not u.EditorAssetLibrary.save_loaded_asset(target):
            raise RuntimeError('Snapshot save failed: ' + path)
        self.paths.append(path)
        return target


def _set_tags(u, actor, values, callback):
    if callback:
        callback(actor, values)
    else:
        actor.set_editor_property('tags', [u.Name(value) for value in values])


def _attach(u, child, parent):
    child.attach_to_actor(parent, u.Name('None'), u.AttachmentRule.KEEP_WORLD,
                          u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)


def _attach_head(u, child, body_actor):
    """Follow the body's head bone (snapshot parts and grooms), so a posed body carries face, eyes and hair.
    Attach while the body is still in its reference pose; the pose is applied afterwards."""
    comp = body_actor.skeletal_mesh_component if hasattr(body_actor, 'skeletal_mesh_component') else None
    if comp is None or comp.get_bone_index('head') < 0:
        _attach(u, child, body_actor)
        return
    child.attach_to_component(comp, u.Name('head'), u.AttachmentRule.KEEP_WORLD,
                              u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)


def _capture_template(u, preview, snapshot, cid):
    components = [c for c in preview.get_components_by_class(u.SkeletalMeshComponent)
                  if c.get_skeletal_mesh_asset()]
    if not components:
        raise RuntimeError('MHC preview has no skeletal meshes')
    # Body root first: face/teeth/eyes preserve their preview-space transforms.
    components.sort(key=lambda c: (0 if 'body' in str(c.get_name()).lower() else 1, str(c.get_name())))
    parts = []
    wardrobe = set()
    for index, component in enumerate(components):
        name = str(component.get_name())
        mesh = snapshot.clone(component.get_skeletal_mesh_asset(), 'SK_' + name)
        materials = []
        for slot, material in enumerate(component.get_materials()):
            material_path = _asset_path(material)
            if "DefaultGarment" in material_path:
                if cid not in WARDROBE_MATERIALS:
                    raise RuntimeError("MetaHuman 默认衣料缺少明确角色服装映射：" + cid)
                garment = "shirt" if "_Shirt" in material_path else "lower" if "_Short" in material_path else None
                if garment is None:
                    raise RuntimeError("无法识别 MetaHuman 默认衣料部位：" + material_path)
                replacement_path = WARDROBE_MATERIALS[cid][garment]
                replacement = u.load_asset(replacement_path)
                if replacement is None:
                    raise FileNotFoundError("缺少已制作的角色服装材质：" + replacement_path)
                material = replacement
                wardrobe.add(garment)
            materials.append(_asset_path(snapshot.clone(material, f'MI_{name}_{slot}')) if material else None)
        loc, rot, scale = component.get_world_location(), component.get_world_rotation(), component.get_world_scale()
        parts.append({'name': name, 'mesh': _asset_path(mesh), 'materials': materials,
                      'location': [loc.x, loc.y, loc.z], 'rotation': [rot.pitch, rot.yaw, rot.roll],
                      'scale': [scale.x, scale.y, scale.z],
                      'face': component.get_bone_index('FACIAL_L_Eye') >= 0})
    if wardrobe != {"shirt", "lower"}:
        raise RuntimeError(f"MetaHuman 衣料槽未完整映射：{cid}，已映射={sorted(wardrobe)}")
    return {'parts': parts, 'snapshot_assets': snapshot.paths,
            'wardrobe_materials': WARDROBE_MATERIALS[cid]}


def _spawn_snapshot(u, eas, template, base_tags, set_tags):
    root, parts = None, []
    for part in template['parts']:
        actor = eas.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(*part['location']),
                                           u.Rotator(*part['rotation']))
        actor.set_actor_scale3d(u.Vector(*part['scale']))
        actor.skeletal_mesh_component.set_skeletal_mesh_asset(u.load_asset(part['mesh']))
        for slot, material in enumerate(part['materials']):
            if material:
                actor.skeletal_mesh_component.set_material(slot, u.load_asset(material))
        actor.skeletal_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if root is None:
            root = actor
            values = base_tags
        else:
            _attach(u, actor, root)
            values = [x for x in base_tags if not x.startswith('actor:')] + ['character_part:' + part['name']]
            if not part['face']:
                child_body = actor.skeletal_mesh_component
                root_body = root.skeletal_mesh_component
                child_body.set_leader_pose_component(root_body, True)
        if part['face']:
            values = list(values) + ['memory_face']
        _set_tags(u, actor, values, set_tags)
        parts.append(actor)
    return root, parts


def _apply_authored_wardrobe(u, actor, cid):
    """Replace only explicitly identified default-garment slots on an assembled cast Blueprint."""
    if cid not in WARDROBE_MATERIALS:
        raise RuntimeError("缺少角色服装配置：" + cid)
    resolved = {}
    for component in actor.get_components_by_class(u.SkeletalMeshComponent):
        for slot, current in enumerate(component.get_materials()):
            path = _asset_path(current)
            for garment, expected_path in WARDROBE_MATERIALS[cid].items():
                if path == expected_path or path.startswith(expected_path + '.'):
                    resolved[garment] = expected_path
                    break
            if "DefaultGarment" not in path:
                continue
            garment = "shirt" if "_Shirt" in path else "lower" if "_Short" in path else None
            if garment is None:
                raise RuntimeError("无法识别默认服装部位：" + path)
            replacement_path = WARDROBE_MATERIALS[cid][garment]
            replacement = u.load_asset(replacement_path)
            if replacement is None:
                raise FileNotFoundError("缺少已制作的角色服装材质：" + replacement_path)
            component.set_material(slot, replacement)
            resolved[garment] = replacement_path
    if set(resolved) != {"shirt", "lower"}:
        raise RuntimeError(f"角色服装槽未完整应用：{cid}，已应用={sorted(resolved)}")
    return resolved


def _template(u, mh, character, cid, digest):
    key = (cid, digest)
    if key in _TEMPLATES:
        return _TEMPLATES[key]
    manifest = ROOT / 'Saved/Textbook/characters' / (cid + '-' + digest[:16] + '-' + SNAPSHOT_VERSION + '.json')
    if manifest.exists():
        data = json.loads(manifest.read_text())
        paths = [p['mesh'] for p in data.get('parts', [])]
        paths += [x for p in data.get('parts', []) for x in p.get('materials', []) if x]
        if paths and all(not path.startswith(('/Engine/Transient','/Temp/','Transient.')) and u.EditorAssetLibrary.does_asset_exist(path) for path in paths):
            _TEMPLATES[key] = data
            return data
    snapshot = SnapshotAssets(u, cid, digest)
    snapshot.character = character
    with mhc_session(mh, character) as preview:
        if not preview:
            raise RuntimeError('MHC preview spawn failed: ' + character.get_path_name())
        preview.set_actor_location(u.Vector(), False, False)
        if character.get_editor_property('preview_material_type') == u.MetaHumanCharacterSkinPreviewMaterial.DEFAULT:
            helper = u.get_default_object(u.WordQuestRefCameraRig)
            if not helper.use_preview_skin(character):
                raise RuntimeError('Cannot display MHC authored skin')
        data = _capture_template(u, preview, snapshot, cid)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(data, indent=2), encoding='utf-8')
    _TEMPLATES[key] = data
    return data


def _stage_grooms(u, eas, cid, root, base_tags, set_tags):
    who = WHO.get(cid, cid)
    paths = []
    required = {'groom'} | ({'brows'} if cid in ('me2026', 'lin') else set())
    for kind in ('groom', 'brows'):
        if kind == 'brows' and kind not in required:
            continue
        path = f'/Game/Blueprints/Characters/Imported/{cid}/{who}_{kind}'
        if not u.EditorAssetLibrary.does_asset_exist(path):
            raise FileNotFoundError('Required character Groom asset is missing: ' + path)
        groom = u.load_asset(path)
        if groom is None:
            raise RuntimeError('Could not load character Groom asset: ' + path)
        actor = eas.spawn_actor_from_class(u.GroomActor, u.Vector())
        actor.groom_component.set_groom_asset(groom)
        _attach_head(u, actor, root)
        actor.set_actor_label(root.get_actor_label() + '_' + kind)
        values = [x for x in base_tags if not x.startswith('actor:')] + [
            'character_part:' + kind, 'needs_groom_binding']
        _set_tags(u, actor, values, set_tags)
        paths.append(path)
    return paths


POSES = '/Game/Memory/Characters/Poses'
SEATED_IDLE_CLIPS = {'sit_chess_reach', 'sit_chess_listen', 'sit_read_book'}
POSE_ALIAS = {
    'stand_idle': 'stand', 'walk': 'stand', 'run': 'stand', 'stand_wait': 'stand',
    'stand_sell': 'stand', 'cook': 'stand', 'cook_hectic': 'stand', 'wash_dishes': 'stand',
    'sit_chess': 'sit', 'sit_drive': 'sit', 'sit_game': 'sit', 'sit_listen': 'sit',
    'sit_look_up': 'sit', 'sit_talk': 'sit', 'sit_watch': 'sit', 'play_swing': 'sit',
    'sit_text_under_table': 'sit_read', 'sit_headphones': 'sit', 'sit_laptop': 'sit_laptop',
    'sit_video_call': 'sit_tablet', 'sit_browse': 'sit_tablet', 'type': 'sit_type',
    'stand_look_up': 'stand_look', 'stand_point': 'stand_look', 'stand_talk': 'stand_look',
    'stand_watch': 'stand_look',
    'talk': 'stand_look', 'walk_phone': 'stand_phone', 'scan_pay': 'stand_phone',
    'scan_bike': 'stand_phone',
}


# Apply story direction only where the original generic poses were reused
# for a different intent. Key by role because some faces appear repeatedly.
UNIT01_GAZE = {
    'u01a_s1': {'paul': 'sit_read_book', 'maria': 'sit_attentive_left', 'jason': 'sit_chess_reach', 'jack': 'sit_chess_listen'},
    'u01a_s2': {'jason': 'sit_screen_level', 'jack': 'sit_phone_glance'},
    'u01a_s3': {'executive_1': 'sit_attentive_right', 'executive_2': 'sit_converse',
                'executive_3': 'sit_attentive_left', 'executive_5': 'sit_attentive_right'},
    'u01a_s4': {'student_1': 'sit_screen_level', 'engineer_2': 'sit_screen_level'},
    'u01a_s5': {'associate_0': 'sit_screen_level', 'associate_2': 'sit_screen_level',
                'associate_4': 'sit_screen_level', 'associate_5': 'sit_attentive_left'},
    'u01a_s6': {'friend_a': 'sit_converse', 'friend_b': 'sit_attentive_right'},
    'u01a_s7': {'family_a': 'sit_attentive_left', 'family_b': 'sit_converse',
                'driver': 'sit_screen_level', 'passenger': 'sit_attentive_right',
                'colleague_a': 'sit_attentive_left', 'colleague_b': 'sit_attentive_right'},
    'u01a_s8': {'paul': 'sit_upward', 'maria': 'sit_upward',
                'jason': 'sit_attentive_left', 'jack': 'sit_attentive_right'},
    'u01b_s2': {'pupil_1': 'sit_upward', 'pupil_2': 'sit_attentive_right'},
    'u01b_s3': {'child_1': 'sit_screen_level', 'child_2': 'sit_attentive_left', 'child_3': 'sit_upward'},
    'u01b_s4': {'sibling_1': 'sit_upward', 'sibling_2': 'sit_converse'},
    'u01b_s5': {'worker_1': 'sit_screen_level', 'remote_worker': 'sit_screen_level'},
    'u01b_s8': {'me': 'stand_upward'},
    'u01c_s4': {'me': 'sit_attentive_left'},
    'u01c_s5': {'me': 'stand_upward'},
    'u01c_s6': {'me': 'sit_screen_level'},
}


UNIT03_TRAVEL_DIRECTION = {
    'u03a_s1': {'traveler_a': 'sit_phone_glance', 'traveler_b': 'stand'},
    'u03a_s2': {'passenger_a': 'sit_upward'},
    'u03a_s3': {'traveler': 'sit_attentive_left'},
    'u03a_s4': {'local_a': 'stand_upward', 'local_b': 'stand_look'},
    'u03a_s5': {'passenger': 'sit_attentive_right'},
    'u03b_s2': {'sister': 'sit_attentive_right'},
    'u03b_s4': {'young_woman': 'stand_look'},
    'u03b_s5': {'flashback_boy': 'stand_look', 'girl_2': 'stand', 'girl_4': 'stand',
                'girl_snorer': 'stand', 'girl_3': 'stand_look', 'me': 'stand_look'},
    'u03b_s6': {'me': 'stand_look'},
    'u03b_s7': {role: 'sit_converse' for role in
                ('me', 'brit', 'aussie_1', 'aussie_2', 'norwegian_1', 'norwegian_2')},
    'u03b_s8': {'me': 'stand_upward'},
    'u03c_s1': {'wang': 'sit_read'},
}


def select_scene_pose(scene_id, role, authored_pose):
    if scene_id in UNIT03_TRAVEL_DIRECTION:
        return UNIT03_TRAVEL_DIRECTION[scene_id].get(role, authored_pose)
    return UNIT01_GAZE.get(scene_id, {}).get(role, authored_pose)


def refresh_character_pose(u, actors):
    """Refresh MetaHuman face and clothing meshes after editor-only pose evaluation."""
    for actor in actors:
        for component in actor.get_components_by_class(u.SkeletalMeshComponent):
            component.set_update_animation_in_editor(True)

def freeze_face_meshes(u, actors):
    """Disable the face graph before applying the same authored pose as the body."""
    for actor in actors:
        for component in actor.get_components_by_class(u.SkeletalMeshComponent):
            mesh=component.get_skeletal_mesh_asset()
            if not mesh or not any(part in str(mesh.get_name()) for part in ('FaceMesh', 'SK_Face')):
                continue
            component.set_editor_property('anim_class',None)
            component.set_editor_property('animation_mode',u.AnimationMode.ANIMATION_SINGLE_NODE)
            component.set_update_animation_in_editor(True)


def _apply_pose(u, root, pose):
    """Apply one authored pose to the body and its face so stills cannot split the head from the neck."""
    name = POSE_ALIAS.get(pose, pose)
    path = f'{POSES}/A_MH_{name}'
    if not u.EditorAssetLibrary.does_asset_exist(path):
        raise FileNotFoundError('Required character pose is missing: ' + path)
    anim = u.load_asset(path)
    freeze_face_meshes(u,[root])
    components = [c for c in root.get_components_by_class(u.SkeletalMeshComponent)
                  if c.get_skeletal_mesh_asset()]
    bodies = [c for c in components if 'body' in str(c.get_name()).lower()]
    if not bodies and hasattr(root, 'skeletal_mesh_component'):      # MHC snapshot: the root actor IS the body
        bodies = [root.skeletal_mesh_component]
    if not bodies:
        raise RuntimeError('Character has no skeletal body to pose: ' + root.get_path_name())
    pose_components = list(bodies[:1])
    pose_components.extend(c for c in components if 'FaceMesh' in str(c.get_skeletal_mesh_asset().get_name()))
    for component in pose_components:
        if not u.WordQuestCharacterStagingLibrary.evaluate_preview_pose(component,anim):
            raise RuntimeError('Pose skeleton incompatible or evaluation failed: '+path+' on '+str(component.get_name()))
    refresh_character_pose(u,[root])
    if name in SEATED_IDLE_CLIPS:
        if anim.get_play_length() < 2.0:
            raise RuntimeError('坐姿动画缺少完整循环：' + path)
        for component in pose_components:
            component.override_animation_data(anim, True, True, 0., 1.)
            component.stop()
            component.set_update_animation_in_editor(False)
    return path


def _apply_snapshot_face_pose(u, actor, pose):
    """Pose a face snapshot in body-root space; face geometry is not a head-bone attachment."""
    path = f'{POSES}/A_MH_{POSE_ALIAS.get(pose, pose)}'
    if not u.EditorAssetLibrary.does_asset_exist(path):
        raise FileNotFoundError('Required character face pose is missing: ' + path)
    anim = u.load_asset(path)
    components = [c for c in actor.get_components_by_class(u.SkeletalMeshComponent)
                  if c.get_skeletal_mesh_asset() and 'Face' in str(c.get_skeletal_mesh_asset().get_name())]
    if len(components) != 1:
        raise RuntimeError('Expected exactly one face snapshot mesh: ' + actor.get_path_name())
    freeze_face_meshes(u, [actor])
    if not u.WordQuestCharacterStagingLibrary.evaluate_preview_pose(components[0], anim):
        raise RuntimeError('Pose skeleton incompatible or evaluation failed: '+path+' on '+str(actor.get_path_name()))
    refresh_character_pose(u, [actor])
    return path


def share_snapshot_torso_pose(u, body, face, actor_id):
    """Keep the neck, clavicles and chest on the same component-space pose."""
    common = ('spine_05', 'clavicle_l', 'clavicle_r', 'neck_01', 'neck_02', 'head')
    anchors = [bone for bone in common
               if body.get_bone_index(bone) >= 0 and face.get_bone_index(bone) >= 0]
    if 'head' not in anchors or 'neck_01' not in anchors or len(anchors) < 3:
        raise RuntimeError(f'脸和身体缺少接缝处的公共骨骼：{actor_id}/{anchors}')
    face.set_editor_property('anim_class', None)
    face.set_leader_pose_component(body, True, False)
    errors = [(face.get_socket_location(bone) - body.get_socket_location(bone)).length()
              for bone in anchors]
    residual = max(errors)
    if residual > .5:
        raise RuntimeError(f'颈肩公共骨骼尚未对齐：{actor_id}，误差 {residual:.2f} cm')
    return residual


def refresh_scene_characters(u, actors, scene_id):
    """Pose saved actors and align the independently evaluated face to its body."""
    selected = [actor for actor in actors if actor.actor_has_tag('set:' + scene_id)]

    def identity(actor, prefix):
        return next((str(tag)[len(prefix):] for tag in actor.tags
                     if str(tag).startswith(prefix)), None)

    faces = {}
    for part in selected:
        if not part.actor_has_tag('memory_face'):
            continue
        instance = identity(part, 'instance:')
        if not instance:
            # Older saved sets lack instance tags on faces. Migrate using
            # their stored parent actor, never by model name or proximity.
            parent = part.get_attach_parent_actor()
            if (parent is None or not parent.actor_has_tag('set:' + scene_id)
                    or identity(parent, 'character:') != identity(part, 'character:')):
                raise RuntimeError(f'脸部缺少已保存的演员归属：{scene_id}/{part.get_actor_label()}')
            instance = identity(parent, 'actor:')
            if instance:
                part.set_editor_property('tags', [*part.tags, u.Name('instance:' + instance)])
        if not instance or instance in faces:
            raise RuntimeError(f'脸部缺少唯一演员标识：{scene_id}/{instance}')
        faces[instance] = part

    from textbook_hair_fit import (
        FIT_TAG, GROOM_FITS, SCALP_TAG, SCALP_STYLES, bind_complete_style, fit_snapshot_hair, install_mei_style,
    )
    hair = {}
    for part in selected:
        if not part.actor_has_tag('character_part:groom'):
            continue
        owner = part.get_attach_parent_actor()
        if owner and (part.actor_has_tag(FIT_TAG) or part.actor_has_tag(SCALP_TAG)):
            owner = owner.get_attach_parent_actor()
        instance = identity(owner, 'actor:') if owner else None
        if not instance or instance in hair:
            raise RuntimeError(f'发型缺少唯一的角色父级：{scene_id}/{part.get_actor_label()}')
        hair[instance] = part

    aligned = []
    for actor in selected:
        role = identity(actor, 'actor:')
        if not role:
            continue
        character = identity(actor, 'character:')
        pose = select_scene_pose(scene_id, role, identity(actor, 'pose:') or 'stand')
        if character in WARDROBE_MATERIALS:
            _apply_authored_wardrobe(u, actor, character)
        _apply_pose(u, actor, pose)
        if not actor.actor_has_tag('source:MHC_snapshot'):
            continue
        face = faces.pop(role, None)
        if face is None or identity(face, 'character:') != character:
            raise RuntimeError(f'找不到属于该演员的脸部：{scene_id}/{role}')
        face.detach_from_actor(u.DetachmentRule.KEEP_WORLD)
        _attach(u, face, actor)
        face.set_actor_location(actor.get_actor_location(), False, False)
        face.set_actor_rotation(actor.get_actor_rotation(), False)
        face.set_actor_scale3d(actor.get_actor_scale3d())
        body_mesh = actor.skeletal_mesh_component
        face_mesh = face.skeletal_mesh_component
        if scene_id.startswith('u01'):
            residual = share_snapshot_torso_pose(u, body_mesh, face_mesh, f'{scene_id}/{role}')
            report = {'role': role, 'pose': pose, 'pose_source': 'body_leader', 'residual_cm': residual}
        else:
            _apply_snapshot_face_pose(u, face, pose)
            if any(mesh.get_bone_index('head') < 0 for mesh in (body_mesh, face_mesh)):
                raise RuntimeError(f'头部骨骼缺失：{scene_id}/{role}')
            delta = body_mesh.get_socket_location('head') - face_mesh.get_socket_location('head')
            face.set_actor_location(face.get_actor_location() + delta, False, False)
            residual = (body_mesh.get_socket_location('head') - face_mesh.get_socket_location('head')).length()
            if residual > .5:
                raise RuntimeError(f'脸部对齐失败：{scene_id}/{role}，残差 {residual:.2f} cm')
            report = {'role': role, 'pose': pose, 'offset_cm': delta.length(), 'residual_cm': residual}
        if character in GROOM_FITS:
            groom = hair.pop(role, None)
            if groom is None:
                raise RuntimeError(f'未找到演员发型：{scene_id}/{role}')
            if scene_id.startswith('u01') and character == 'mei':
                report['hair_fit'] = install_mei_style(u, groom, face)
            elif scene_id.startswith('u01') and character in SCALP_STYLES:
                report['hair_fit'] = bind_complete_style(u, groom, face, character)
            else:
                report['hair_fit'] = fit_snapshot_hair(u, groom, face, character)
        aligned.append(report)
    if faces:
        raise RuntimeError(f'场景存在无法归属的脸部：{scene_id}/{sorted(faces)}')
    refresh_character_pose(u, selected)
    return aligned


# Actor casting is independent of the persona used for dialogue.
UNIT01_SUPPORTING_CAST = {
    'teacher': 'maria', 'pupil_1': 'jason', 'pupil_2': 'jack',
    'child_1': 'jack', 'child_2': 'jason', 'child_3': 'lin', 'child_4': 'me2026',
    'parent': 'paul', 'sibling_1': 'jason', 'sibling_2': 'jack',
    'worker_1': 'paul', 'worker_2': 'maria', 'remote_worker': 'lin',
    'travel_agent': 'maria', 'queue_1': 'paul', 'queue_2': 'lin',
    'stall_owner': 'paul', 'cashier': 'maria', 'waitress': 'lin',
}


UNIT03_TRAVEL_CAST = {
    'u03a': {'traveler': 'me2026', 'traveler_a': 'me2026', 'traveler_b': 'lin',
             'agent': 'maria', 'passenger_a': 'jason', 'passenger_b': 'lin',
             'waiter': 'jason', 'local_a': 'paul', 'local_b': 'maria',
             'clerk': 'maria', 'passenger': 'lin', 'parent': 'paul'},
    'u03b': {'sister': 'maria', 'friend_a': 'lin', 'friend_b': 'jason',
             'desk_clerk': 'paul', 'young_woman': 'lin', 'friend_c': 'maria', 'friend_d': 'jason',
             'girl_snorer': 'maria', 'girl_2': 'lin', 'girl_3': 'lin', 'girl_4': 'maria',
             'flashback_boy': 'jack', 'clerk': 'paul', 'brit': 'paul',
             'aussie_1': 'maria', 'aussie_2': 'lin', 'norwegian_1': 'jason', 'norwegian_2': 'jack'},
    'u03c': {'wang': 'jason', 'zhang': 'paul', 'foreign_tourist': 'lin', 'staff': 'maria'},
}


UNIT04_CAST = {
    'u04a': {'worker_a': 'paul', 'worker_b': 'maria', 'friend_a': 'me2026',
             'friend_b': 'lin', 'passerby': 'jason', 'gardener': 'paul', 'mayor': 'maria',
             'laborer_a': 'jason', 'commuter_1': 'paul', 'commuter_2': 'maria',
             'commuter_3': 'lin', 'commuter_4': 'me2026', 'aristocrat': 'paul',
             'modern_laborer': 'jason', 'teacher': 'maria', 'student_1': 'lin',
             'student_2': 'jason', 'student_3': 'jack', 'graduate': 'me2026',
             'recruiter_left': 'maria', 'recruiter_right': 'paul'},
    'u04b': {'cobbler': 'paul', 'child_1': 'jack', 'child_2': 'jason',
             'child_3': 'lin', 'child_4': 'me2026'},
    'u04c': {'xing': 'paul', 'xing_young': 'jason', 'master_tian': 'paul',
             'coworker_a': 'maria', 'guide': 'lin', 'visitor_1': 'me2026',
             'visitor_2': 'maria', 'visitor_3': 'lin', 'master_li': 'jason',
             'master_zhao': 'me2026', 'son_1': 'jason', 'son_2': 'jack'},
}


UNIT06_CAST = {
    'u06a': {'sue': 'maria', 'friend_a': 'lin', 'cashier': 'paul'},
    'u06b': {'executive_0': 'paul', 'executive_1': 'maria', 'worker_1': 'me2026',
             'worker_2': 'lin', 'executive_2': 'paul', 'executive_3': 'maria',
             'family_a': 'maria', 'family_b': 'paul', 'associate_3': 'me2026',
             'associate_4': 'lin', 'executive_4': 'maria', 'executive_5': 'paul',
             'engineer_1': 'lin', 'engineer_2': 'me2026', 'child_1': 'jack',
             'friend_b': 'maria'},
    'u06c': {'student_1': 'lin', 'student_2': 'me2026', 'student_3': 'jason',
             'pupil_1': 'jack', 'cashier': 'maria', 'associate_5': 'paul',
             'engineer_2': 'paul'},
}


def stage_people(u, eas, scene, world_cm, tags=None):
    """Build persistent actor snapshots and fail on any missing or invalid character asset.

    ``world_cm(scene, local_position)`` is the builder's existing conversion.
    No proxy actor is created when character staging fails.
    """
    report = {'scene': scene['id'], 'people': [], 'errors': []}
    mh = None
    for index, person in enumerate(scene.get('people', [])):
        supporting = scene['id'].startswith(('u01b_', 'u01c_', 'u03a_', 'u03b_', 'u03c_', 'u04a_', 'u04b_', 'u04c_', 'u06a_', 'u06b_', 'u06c_'))
        cid = resolve_cast(person, scene['id'])
        hero_bp = cid in ASSEMBLED_HERO_BLUEPRINTS
        bp = ASSEMBLED_HERO_BLUEPRINTS.get(cid, '')
        if (supporting or scene['id'] == 'u01a_s1') and cid in OFFLINE_DAY_CAST_BLUEPRINTS:
            bp = OFFLINE_DAY_CAST_BLUEPRINTS[cid]
        cls = u.load_class(None, bp + '.' + bp.split('/')[-1] + '_C') if u.EditorAssetLibrary.does_asset_exist(bp) else None
        if cls and hasattr(u, 'WordQuestAnimationPreview') and isinstance(u.get_default_object(cls), u.WordQuestAnimationPreview):
            cls = None
        source = 'AssembledHeroBP' if hero_bp else ('BP' if cls else 'MHC_snapshot')
        base_tags = person_tags(scene, person, cid, source)
        if supporting and person['role'] != 'me' and 'protagonist' in base_tags:
            base_tags.remove('protagonist')
        record = {'role': person['role'], 'character': cid, 'source': source,
                  'requested_pose': person.get('pose', 'stand'),
                  'needs_rig': cls is None and not hero_bp, 'source_asset': bp, 'snapshot_assets': [], 'grooms': []}
        root = None
        parts = []
        try:
            if bp and not cls:
                raise RuntimeError('Assembled character Blueprint unavailable: ' + bp)
            if cls:
                root = eas.spawn_actor_from_class(cls, u.Vector(*world_cm(scene, person['pos'])))
                if cid in WARDROBE_MATERIALS:
                    record['wardrobe_materials'] = _apply_authored_wardrobe(u, root, cid)
                _set_tags(u, root, base_tags, tags)
            else:
                owned, digest = source_signature(cid)
                mh_path = f'/Game/Characters/{cid}/MHC_{cid}'
                record['source_asset'] = mh_path
                if not u.EditorAssetLibrary.does_asset_exist(mh_path):
                    raise RuntimeError('MHC asset missing: ' + mh_path)
                if mh is None:
                    mh = u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
                character = u.load_asset(mh_path)
                template = _template(u, mh, character, cid, digest)
                root, parts = _spawn_snapshot(u, eas, template, base_tags, tags)
                if hashlib.sha256(owned.read_bytes()).hexdigest() != digest:
                    raise RuntimeError('Author MHC changed while staging: ' + mh_path)
                record['source_sha256'] = digest
                record['snapshot_assets'] = template['snapshot_assets']
                record['parts'] = len(parts)
                root.set_actor_label(f"ACTOR_{scene['id']}_{index:02d}_{person['role']}")
                record['grooms'] = _stage_grooms(u, eas, cid, root, base_tags, tags)
                record['pose_asset'] = _apply_pose(u, root, person.get('pose', 'stand'))   # after head attachments
                for part in parts:
                    if part is not root and part.actor_has_tag('memory_face'):
                        part.set_actor_location(root.get_actor_location(), False, False)
                        part.set_actor_rotation(root.get_actor_rotation(), False)
                        part.set_actor_scale3d(root.get_actor_scale3d())
                        record['pose_asset'] = _apply_snapshot_face_pose(u, part, person.get('pose', 'stand'))
            root.set_actor_label(f"ACTOR_{scene['id']}_{index:02d}_{person['role']}")
            if cls:
                pose = person.get('pose', 'stand')
                if supporting:
                    pose = select_scene_pose(scene['id'], person['role'], pose)
                record['pose_asset'] = _apply_pose(u, root, pose)
            root.set_actor_location(u.Vector(*world_cm(scene, person['pos'])), False, False)
            yaw = float(person.get('yaw', 0))
            if scene['id'] == 'u03b_s5' and person.get('pose') in ('lie_sleep', 'lie_read'):
                feet = list(person['pos'])
                feet[0] += .78
                feet[2] += .15
                root.set_actor_location(u.Vector(*world_cm(scene, feet)), False, False)
                root.set_actor_rotation(u.Rotator(pitch=90., yaw=yaw), False)
                for part in parts:
                    if part is not root and part.actor_has_tag('memory_face'):
                        part.set_actor_location(root.get_actor_location(), False, False)
                        part.set_actor_rotation(root.get_actor_rotation(), False)
            else:
                root.set_actor_rotation(u.Rotator(yaw=yaw), False)
            record['actor'] = root.get_actor_label()
            record['status'] = 'staged_needs_rig' if source == 'MHC_snapshot' else 'staged'
        except Exception as exc:
            error = f"{scene['id']}/{person['role']}: {exc}"
            record.update(status='FAIL', error=error)
            report['errors'].append(error)
            if root is not None:
                # never leave a half-staged person behind: failed BPs used to pile up at the set origin
                # (two heads / four arms in the 11-02 review)
                eas.destroy_actor(root)
            raise RuntimeError(error) from exc
        report['people'].append(record)
    return report
