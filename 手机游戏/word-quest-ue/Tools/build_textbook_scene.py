"""C7: idempotent data-driven textbook sets. python3 Tools/build_textbook_scene.py --unit 1.
Only generated actors are replaced; authored assets and manual actors are preserved.
Every referenced kit must resolve to its final mapped mesh and material.
"""
import os,sys,math,argparse,json,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from textbook_scene_contract import ROOT,read_unit,world_cm,shot_camera,shot_fov,scene_fog_density,prop_tags,level_path,read_asset_map,asset_spec,props_for,mapped_surface_clutter,kit_surface_role,scene_surface_role,article_source_tag
from textbook_environment import spawn_hdri_sky,should_spawn_hdri_dome
from room_shell import apply_room_lighting
from textbook_reveal_materials import set_solid_reveal_mask,textured_reveal

# Low-intensity bounced light at the main cast blocking, in scene-local metres.
# Scene key, weather and exposure remain independently authored.
TEXT_A_CAST_FILL = {
    'u01a_s1': ((0.0, 1.0, 2.3), 720.0),
    'u01a_s2': ((0.3, 0.7, 2.1), 950.0),
    'u01a_s3': ((0.0, 0.5, 2.3), 1300.0),
    'u01a_s6': ((0.0, 0.2, 1.9), 780.0),
    'u01a_s8': ((0.0, 0.9, 2.2), 810.0),
}


def apply_text_a_cast_fill(u, scene, fill):
    location, lumens = TEXT_A_CAST_FILL[scene['id']]
    fill.modify()
    fill.set_actor_location(u.Vector(*world_cm(scene, location)), False, False)
    light = fill.light_component
    light.modify()
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_editor_property('intensity_units', u.LightUnits.LUMENS)
    light.set_intensity(lumens)
    light.set_editor_property('attenuation_radius', 460.0)
    light.set_editor_property('source_radius', 45.0)
    light.set_editor_property('volumetric_scattering_intensity', 0.0)
    light.set_cast_shadows(False)
    light.set_light_color(u.LinearColor(0.84, 0.88, 0.94, 1.0))


def scene_exposure_profile(light):
    """Keep the authored grade responsive to light changes instead of locking exposure."""
    raw=light.get('exposure',-3)
    try:
        bias=float(raw if isinstance(raw,(float,int)) else raw.get('compensation',-3))
    except (AttributeError,TypeError,ValueError) as exc:
        raise ValueError('Scene exposure must be a number or an object with numeric compensation') from exc
    if not math.isfinite(bias) or not -10.0<=bias<=10.0:
        raise ValueError('Scene exposure bias must be finite and between -10 and 10 EV')
    return {'method':'AEM_HISTOGRAM','physical_camera':True,'bias':bias}

def reuse_staged_people(u, scene, actors):
    from textbook_character_staging import resolve_cast

    existing = [actor for actor in actors if actor.actor_has_tag('set:' + scene['id'])
                and any(str(tag).startswith('actor:') for tag in actor.tags)]
    if len(existing) != len(scene.get('people', [])):
        raise RuntimeError('现有关卡演员数量与剧本不符：' + scene['id'])
    people = []
    for person in scene.get('people', []):
        role = person['role']
        cid = resolve_cast(person, scene['id'])
        required = ('actor:' + role, 'character:' + cid,
                    'pose:' + person.get('pose', 'stand'), 'layer:' + person.get('layer', 'always'))
        matches = [actor for actor in existing if all(actor.actor_has_tag(tag) for tag in required)]
        if len(matches) != 1:
            raise RuntimeError(f"现有关卡角色匹配数应为 1：{scene['id']}/{role}，实际 {len(matches)}")
        actor = matches[0]
        existing.remove(actor)
        actor.set_actor_location(u.Vector(*world_cm(scene, person['pos'])), False, False)
        actor.set_actor_rotation(u.Rotator(yaw=float(person.get('yaw', 0))), False)
        source = next(str(tag).split(':', 1)[1] for tag in actor.tags if str(tag).startswith('source:'))
        people.append({'role': role, 'character': cid, 'actor': actor.get_actor_label(),
                       'source': source, 'status': 'retained', 'needs_rig': actor.actor_has_tag('needs_rig')})
    return {'scene': scene['id'], 'people': people, 'errors': []}


def require_article_inputs(article, mapping, asset_exists):
    from textbook_character_staging import resolve_cast

    issues = []
    for scene in article['scenes']:
        sid = scene['id']
        replaced = scene.get('room', {}).get('replaces', ())
        for kit in sorted({prop['kit'] for prop in props_for(scene)} - set(replaced)):
            spec = asset_spec(mapping, kit)
            asset = spec.get('asset') or spec.get('path')
            if not asset or not asset_exists(asset):
                issues.append(f'{sid} 缺少道具 {kit}（{asset or "未映射"}）')
                continue
            overrides = spec.get('materials', {})
            paths = overrides.values() if isinstance(overrides, dict) else overrides
            for path in paths:
                if not asset_exists(path):
                    issues.append(f'{sid} 的 {kit} 缺少材质 {path}')
        for person in scene.get('people', ()):
            try:
                resolve_cast(person, sid)
            except ValueError as error:
                issues.append(f'{sid} 角色 {person["role"]}：{error}')
    if issues:
        raise ValueError('篇章缺少构建资源\n' + '\n'.join(dict.fromkeys(issues)))


def editor_main(u, sections=None, exit_on_success=True, learning_levels=False):
    data=read_unit(int(os.environ.get('WQ_TEXTBOOK_UNIT','1')),os.environ.get('WQ_TEXTBOOK_SOURCE'))
    from textbook_reference_audit import require_references
    if learning_levels and data['unit'] not in (2, 5):
        raise ValueError('学习关卡构建仅用于第 2、5 单元')
    selected = os.environ.get('WQ_TEXTBOOK_SECTION')
    sections = sections if sections is not None else (selected,) if selected else None
    for section in sections or (None,):
        require_references(data,section)
    eas=u.get_editor_subsystem(u.EditorActorSubsystem); les=u.get_editor_subsystem(u.LevelEditorSubsystem)
    mapping=read_asset_map(); mesh_editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem); nanite_done=set()
    staging_reports=[]
    retain_cast=os.environ.get("WQ_TEXTBOOK_REUSE_CAST")=="1"
    mapping_doc=json.loads((ROOT/'Content/Data/memory/kit_assets.json').read_text(encoding='utf-8'))
    details = None
    detail_surfaces = None
    if data['unit'] == 1:
        from refine_unit01_sets import dress_cafe_table, ground_cockpit_headphones, load_detail_meshes, place_cockpit_chairs, place_details
        details = load_detail_meshes(u, mapping_doc['clutter_imported'])
        from textbook_set_surfaces import apply_surfaces, load_surfaces
        detail_surfaces = load_surfaces(u)
    assets=u.AssetToolsHelpers.get_asset_tools()
    def material(name,color,reveal=False):
        path='/Game/Memory/Materials/'+name
        if u.EditorAssetLibrary.does_asset_exist(path): return u.load_asset(path)
        m=assets.create_asset(name,'/Game/Memory/Materials',u.Material,u.MaterialFactoryNew())
        c=u.MaterialEditingLibrary.create_material_expression(m,u.MaterialExpressionConstant3Vector)
        c.set_editor_property('constant',color)
        u.MaterialEditingLibrary.connect_material_property(c,'',u.MaterialProperty.MP_BASE_COLOR)
        r=u.MaterialEditingLibrary.create_material_expression(m,u.MaterialExpressionScalarParameter)
        r.set_editor_property('parameter_name','MemoryReveal'); r.set_editor_property('default_value',1.)
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        u.MaterialEditingLibrary.connect_material_property(r,'',u.MaterialProperty.MP_OPACITY_MASK)
        u.MaterialEditingLibrary.recompile_material(m); u.EditorAssetLibrary.save_asset(path)
        return m
    def reveal_material(source):
        """Separate reveal instances preserve the prop library; never edit Claude's materials."""
        textured = textured_reveal(u, assets, source)
        if textured is not None:
            return textured
        translucent=source.get_blend_mode()==u.BlendMode.BLEND_TRANSLUCENT
        name='M_TextbookRevealGlass' if translucent else 'M_TextbookRevealSolid'
        parent_path='/Game/Memory/Materials/'+name
        if not u.EditorAssetLibrary.does_asset_exist(parent_path):
            m=assets.create_asset(name,'/Game/Memory/Materials',u.Material,u.MaterialFactoryNew())
            m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if translucent else u.BlendMode.BLEND_MASKED)
            def scalar(n,default):
                e=u.MaterialEditingLibrary.create_material_expression(m,u.MaterialExpressionScalarParameter);e.set_editor_property('parameter_name',n);e.set_editor_property('default_value',default);return e
            def vector(n):
                e=u.MaterialEditingLibrary.create_material_expression(m,u.MaterialExpressionVectorParameter);e.set_editor_property('parameter_name',n);return e
            for n,property in [('BaseColor',u.MaterialProperty.MP_BASE_COLOR),('EmissiveColor',u.MaterialProperty.MP_EMISSIVE_COLOR)]:
                e=vector(n);u.MaterialEditingLibrary.connect_material_property(e,'',property)
            for n,default,property in [('Roughness',.6,u.MaterialProperty.MP_ROUGHNESS),('Metallic',0.,u.MaterialProperty.MP_METALLIC)]:
                e=scalar(n,default);u.MaterialEditingLibrary.connect_material_property(e,'',property)
            if translucent:
                reveal=scalar('MemoryReveal',1.)
                opacity=scalar('Opacity',.3);mul=u.MaterialEditingLibrary.create_material_expression(m,u.MaterialExpressionMultiply)
                u.MaterialEditingLibrary.connect_material_expressions(reveal,'',mul,'A');u.MaterialEditingLibrary.connect_material_expressions(opacity,'',mul,'B');u.MaterialEditingLibrary.connect_material_property(mul,'',u.MaterialProperty.MP_OPACITY)
            else:
                set_solid_reveal_mask(u, m)
            u.MaterialEditingLibrary.recompile_material(m);u.EditorAssetLibrary.save_loaded_asset(m)
        parent=u.load_asset(parent_path)
        if not translucent and set_solid_reveal_mask(u, parent):
            u.MaterialEditingLibrary.recompile_material(parent)
            if not u.EditorAssetLibrary.save_loaded_asset(parent):
                raise RuntimeError('无法保存回忆显隐材质：'+parent_path)
        dest='/Game/Memory/Materials/MI_Reveal_'+source.get_name()
        mi=u.load_asset(dest) if u.EditorAssetLibrary.does_asset_exist(dest) else assets.create_asset('MI_Reveal_'+source.get_name(),'/Game/Memory/Materials',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        u.MaterialEditingLibrary.set_material_instance_parent(mi,parent)
        if isinstance(source,u.MaterialInstance):
            for n in ['BaseColor','EmissiveColor']:
                v=u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(source,n)
                if n=='EmissiveColor':
                    strength=u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(source,'EmissiveStrength');v=u.LinearColor(v.r*strength,v.g*strength,v.b*strength,1)
                u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi,n,v)
            for n in ['Roughness','Metallic','Opacity']:u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi,n,u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(source,n))
        elif re.match(r'^M_Unit[0-9]{2}_', source.get_name()):
            # The imported Blender materials declare their defaults in a
            # sidecar. Seed the reveal instance with those same values.
            kit, slot = source.get_name().split('_', 2)[2].split('_M_', 1)
            sidecar = ROOT/'SourceArt/Props'/f'SM_{kit}.materials.json'
            spec = json.loads(sidecar.read_text())['materials']['M_'+slot]
            from import_unit01_scene_props import linear_color
            mel = u.MaterialEditingLibrary
            mel.set_material_instance_vector_parameter_value(mi,'BaseColor',linear_color(u,spec['color']))
            if spec['emission']:
                emission = linear_color(u,spec['emission'])
                strength = spec['emission_strength']
                mel.set_material_instance_vector_parameter_value(mi,'EmissiveColor',u.LinearColor(emission.r*strength,emission.g*strength,emission.b*strength,1))
            for name,key in (('Roughness','roughness'),('Metallic','metallic'),('Opacity','alpha')):
                mel.set_material_instance_scalar_parameter_value(mi,name,spec[key])
        u.EditorAssetLibrary.save_loaded_asset(mi);return mi
    dark=material('M_TextbookVoid',u.LinearColor(.004,.006,.011,1))
    cube=u.load_asset('/Engine/BasicShapes/Cube')
    def tags(actor,values): actor.set_editor_property('tags',[u.Name(x) for x in values])
    def spawn(cls,label,loc,values):
        a=eas.spawn_actor_from_class(cls,u.Vector(*loc)); a.set_actor_location(u.Vector(*loc),False,True);a.set_actor_label(label); tags(a,['textbook_generated']+values); return a
    def color(value):
        h=value.lstrip('#'); return u.LinearColor(*[int(h[i:i+2],16)/255 for i in (0,2,4)],1.)
    def polyhaven_material(role):
        texture_id=mapping_doc.get('textures_polyhaven',{}).get(role)
        if not texture_id: raise KeyError(f"No Poly Haven material mapping for surface role {role}")
        path=f'/Game/PolyHaven/Materials/{texture_id}/MI_{texture_id}'
        material_asset=u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
        if material_asset is None: raise FileNotFoundError(f"Required Poly Haven material is missing: {path}")
        return material_asset
    for article in data['articles']:
        if sections is not None and article['section'] not in sections: continue
        if learning_levels:
            if any(scene.get('interaction') or scene.get('room') for scene in article['scenes']):
                raise ValueError('交互任务或封闭房间需要完整布景：'+article['section'])
        else:
            require_article_inputs(article, mapping, u.EditorAssetLibrary.does_asset_exist)
        path=level_path(data,article)
        exists = u.EditorAssetLibrary.does_asset_exist(path)
        if exists:
            if not les.load_level(path): raise RuntimeError('Load failed: '+path)
        elif not les.new_level(path): raise RuntimeError('Create failed: '+path)
        actors = list(eas.get_all_level_actors())
        if learning_levels and exists and not any(
            actor.actor_has_tag('textbook_learning_level') for actor in actors
        ):
            raise ValueError('学习关卡构建不能替换已制作的地图：'+path)
        retained_people = []
        for a in actors:
            if not a.actor_has_tag('textbook_generated'):
                continue
            is_cast = any(str(tag).startswith(('actor:', 'character_part:')) for tag in a.tags)
            if retain_cast and is_cast:
                retained_people.append(a)
            else:
                eas.destroy_actor(a)
        metadata = [article_source_tag(data, article)]
        if learning_levels:
            metadata.append('textbook_learning_level')
        spawn(u.TargetPoint,'TEXTBOOK_SOURCE_METADATA',[0,0,0],metadata)
        for scene in article['scenes']:
            sid=scene['id']; base=['set:'+sid]
            room=scene.get('room')
            missing_kits = set()
            for i,p in enumerate(props_for(scene)):
                if room and p['kit'] in room.get('replaces',[]): continue   # the enclosed room shell supersedes stage-set walls
                spec=asset_spec(mapping,p['kit']); asset=spec.get('asset',spec.get('path',''))
                if not asset or not u.EditorAssetLibrary.does_asset_exist(asset):
                    if learning_levels:
                        missing_kits.add(p['kit'])
                        continue
                    raise FileNotFoundError(f"Required final mesh missing for kit {p['kit']}: {asset or '<unmapped>'}")
                mesh=u.load_asset(asset)
                if not mesh: raise RuntimeError(f"Could not load final mesh for kit {p['kit']}: {asset}")
                loc=world_cm(scene,p['pos']); size=p.get('size',[1,1,1]); scale=p.get('scale',1.)
                a=spawn(u.StaticMeshActor,f"PROP_{sid}_{i:03d}_{p['kit']}",loc,prop_tags(scene,p,i)+(['clutter'] if p.get('clutter') else []))
                c=a.static_mesh_component; c.set_mobility(u.ComponentMobility.MOVABLE); c.set_static_mesh(mesh)
                correction=spec.get('rotation',[0,spec.get('yaw_offset',0),0]); a.set_actor_rotation(u.Rotator(pitch=correction[0],yaw=p.get('yaw',0)+correction[1],roll=correction[2]),False)
                correction_scale=spec.get('scale',1.); correction_scale=[correction_scale]*3 if isinstance(correction_scale,(int,float)) else correction_scale
                a.set_actor_scale3d(u.Vector(*[scale*x for x in correction_scale]))
                if p.get('fit_to_size') or spec.get('fit')=='size':
                    # architecture kits (walls, ground, streets): stretch the unit mesh to this placement's size;
                    # their world-aligned materials keep texel density constant, so nothing smears
                    bb=mesh.get_bounding_box(); ext=[bb.max.x-bb.min.x,bb.max.y-bb.min.y,bb.max.z-bb.min.z]
                    fitted_scale = [scale*size[k]*100./max(ext[k],1e-3) for k in range(3)]
                    a.set_actor_scale3d(u.Vector(*fitted_scale))
                    if p.get('fit_to_size'):
                        a.set_actor_location(u.Vector(loc[0], loc[1], loc[2] - bb.min.z*fitted_scale[2]), False, True)
                overrides=spec.get('materials',{})
                overrides=overrides.items() if isinstance(overrides,dict) else enumerate(overrides)
                for slot,override in overrides:
                    slot=int(slot) if str(slot).isdigit() else c.get_material_index(str(slot))
                    if slot<0: raise RuntimeError('Unknown material slot '+str(slot))
                    if not u.EditorAssetLibrary.does_asset_exist(override): raise RuntimeError('Missing override material '+override)
                    c.set_material(slot,u.load_asset(override))
                if p.get('layer','always')!='always':
                    for slot in range(c.get_num_materials()):
                        source=c.get_material(slot)
                        if source is None:
                            raise RuntimeError(f"Required material missing on {asset} slot {slot}")
                        c.set_material(slot,reveal_material(source))
                if mesh and mesh.get_path_name().startswith('/Game/') and mesh.get_path_name() not in nanite_done:
                    materials=[c.get_material(slot) for slot in range(c.get_num_materials())]
                    nanite_supported=all(not mat or mat.get_blend_mode()!=u.BlendMode.BLEND_TRANSLUCENT for mat in materials)
                    settings=mesh_editor.get_nanite_settings(mesh)
                    if settings.get_editor_property('enabled') != nanite_supported:
                        settings.set_editor_property('enabled',nanite_supported)
                        mesh_editor.set_nanite_settings(mesh,settings,True)
                        if not u.EditorAssetLibrary.save_loaded_asset(mesh):
                            raise RuntimeError('Could not save Nanite settings for '+asset)
                    if not nanite_supported: tags(a,[str(t) for t in a.tags]+['nanite_unsupported:translucent_material'])
                    nanite_done.add(mesh.get_path_name())
            # Scene JSON owns story props; mapped CC0 clutter fills empty
            # tabletops deterministically without changing the authored file.
            from living_room_dressing import spawn_room_dressing
            if sid=='u01a_s1':
                room_report=spawn_room_dressing(u,spawn,scene,mapping_doc)
                u.log('WQ_ROOM_DRESSING '+json.dumps({'scene':sid,'spawned':len(room_report['spawned']),'missing':room_report['missing']},ensure_ascii=False))
            for i,item in enumerate([] if sid=='u01a_s1' else mapped_surface_clutter(scene,mapping_doc.get('clutter_imported',{}))):
                mesh=u.load_asset(item['asset'])
                if not mesh: raise FileNotFoundError(f"Required clutter mesh missing: {item['asset']}")
                bounds=mesh.get_bounds(); extent=bounds.box_extent
                max_dimension=max(abs(float(extent.x)),abs(float(extent.y)),abs(float(extent.z)))*2
                if max_dimension<=0: raise ValueError(f"Degenerate clutter mesh bounds: {item['asset_id']}")
                scale=item['target_max_m']*100/max_dimension
                loc=world_cm(scene,item['pos'])
                local_bottom=float(bounds.origin.z)-float(extent.z)
                loc[2]-=local_bottom*scale
                a=spawn(u.StaticMeshActor,f"CLUTTER_{sid}_{i:02d}_{item['asset_id']}",loc,base+['clutter','source:polyhaven_cc0','kit:'+item['asset_id']])
                a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
                a.static_mesh_component.set_static_mesh(mesh)
                a.set_actor_scale3d(u.Vector(scale,scale,scale))
                a.set_actor_rotation(u.Rotator(yaw=item['yaw']),False)
                if mesh.get_path_name() not in nanite_done:
                    slots=[a.static_mesh_component.get_material(slot) for slot in range(a.static_mesh_component.get_num_materials())]
                    supported=all(not mat or mat.get_blend_mode()!=u.BlendMode.BLEND_TRANSLUCENT for mat in slots)
                    settings=mesh_editor.get_nanite_settings(mesh);settings.set_editor_property('enabled',supported);mesh_editor.set_nanite_settings(mesh,settings,True)
                    if not supported: tags(a,[str(t) for t in a.tags]+['nanite_unsupported:translucent_material'])
                    nanite_done.add(mesh.get_path_name());u.EditorAssetLibrary.save_loaded_asset(mesh)
            if room:
                # Claude: enclosed real-world room (Tools/room_shell.py) instead of one wall on an endless floor
                from room_shell import spawn_room_shell
                shell=spawn_room_shell(u,spawn,scene,world_cm)
                u.log('WQ_ROOM_SHELL '+json.dumps({'scene':sid,'spawned':len(shell['spawned']),'missing':shell['missing']}))
            else:
                floor=spawn(u.StaticMeshActor,'FLOOR_'+sid,world_cm(scene,[0,0,-.12]),base+['layer:always'])
                floor.static_mesh_component.set_static_mesh(cube); floor.set_actor_scale3d(u.Vector(22,22,.2))
                ground_surface=polyhaven_material(scene_surface_role(scene))
                floor.static_mesh_component.set_material(0,ground_surface)
            # C14: every person must stage from an authored MetaHuman snapshot or assembled Blueprint.
            from textbook_character_staging import stage_people
            if learning_levels:
                staged = {'scene': sid, 'people': [], 'missing_story_kits': sorted(missing_kits),
                          'unstaged_roles': [person['role'] for person in scene.get('people', ())],
                          'learning_level': True}
            elif retain_cast:
                staged = reuse_staged_people(u, scene, retained_people)
            else:
                staged = stage_people(u,eas,scene,world_cm,tags=tags)
            if details is not None:
                from textbook_character_staging import refresh_scene_characters
                staged['head_anchors'] = refresh_scene_characters(u, eas.get_all_level_actors(), sid)
                place_details(u, eas, scene, details)
                if sid == "u01a_s5":
                    ground_cockpit_headphones(u, scene, eas.get_all_level_actors())
                    place_cockpit_chairs(u, eas, scene)
                elif sid == "u01a_s6":
                    dress_cafe_table(u, scene, eas.get_all_level_actors())
            staging_reports.append(staged)
            light=scene.get('light',{}); lc=color(light.get('color','#B8D1D5')); intensity=float(light.get('intensity',6.))
            # Local rect sunlight avoids cross-set directional-light leakage (60 m separation).
            lamp=spawn(u.RectLight,'KEY_'+sid,world_cm(scene,(room or {}).get('key_light',[-3,-3,5])),base)   # a room's sun comes in through its window
            target=u.Vector(*world_cm(scene,[0,0,.8])); lamp.set_actor_rotation(u.MathLibrary.find_look_at_rotation(lamp.get_actor_location(),target),False)
            c=lamp.light_component; c.set_mobility(u.ComponentMobility.MOVABLE); c.set_intensity(intensity*900); c.set_light_color(lc)
            c.set_editor_property('attenuation_radius',2200.);c.set_editor_property('volumetric_scattering_intensity',1.5)
            if light.get('dir') and not room:   # in a room the key stays aimed through the window at the set
                d=light['dir']; lamp.set_actor_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(),u.Vector(*d)),False)
            fill=spawn(u.PointLight,'FILL_'+sid,world_cm(scene,(room or {}).get('fill_light',[3,1,3])),base)
            fill.light_component.set_intensity(intensity*float(light.get('fill',.6))*350); fill.light_component.set_editor_property('attenuation_radius',1600.)
            if room: fill.light_component.set_cast_shadows(False)   # ambient bounce only; a shadowing fill behind the pendant shade striped every wall
            sky_value=light.get('sky','#1A2433'); sky_value=sky_value.get('color','#1A2433') if isinstance(sky_value,dict) else sky_value
            fill.light_component.set_light_color(color(sky_value))
            for i,decal in enumerate(scene.get('decals',[])):
                mat=decal.get('material',decal.get('asset','')); actor=spawn(u.DecalActor,f'DECAL_{sid}_{i}',world_cm(scene,decal['pos']),base+['decal'])
                if not mat or not u.EditorAssetLibrary.does_asset_exist(mat):
                    tags(actor,['textbook_generated']+base+['decal','needs_final_asset']);continue
                dc=actor.decal;dc.set_decal_material(u.load_asset(mat));dc.set_editor_property('decal_size',u.Vector(*[x*100 for x in decal.get('size',[.3,.3,.3])]))
                rot=decal.get('rotation',[-90,0,0]);actor.set_actor_rotation(u.Rotator(pitch=rot[0],yaw=rot[1],roll=rot[2]),False)
            localfog=spawn(u.LocalFogVolume,'ATMOSPHERE_'+sid,world_cm(scene,[0,0,2]),base+['environment:fog'])
            localfog.set_actor_scale3d(u.Vector(2,2,2))
            lf=localfog.get_component_by_class(u.LocalFogVolumeComponent);lf.set_editor_property('radial_fog_extinction',scene_fog_density(scene))
            sky=spawn(u.SkyAtmosphere,'SKY_'+sid,world_cm(scene,[0,0,0]),base+['environment:sky'])
            clouds=spawn(u.VolumetricCloud,'CLOUD_'+sid,world_cm(scene,[0,0,0]),base+['environment:sky'])
            hdri_roles=mapping_doc.get('hdris_polyhaven',{}); hdri_assets=mapping_doc.get('hdris_imported',{})
            explicit_hdri=light.get('hdri') or (room or {}).get('exterior_hdri')
            if explicit_hdri:
                hdri_role=explicit_hdri
            else:
                title=(scene.get('title','')+' '+scene.get('id','')).lower()
                if any(token in title for token in ('night','evening','晚','夜')): hdri_role='night_city'
                elif any(token in title for token in ('dusk','sunset','黄昏','日落')): hdri_role='dusk'
                elif any(token in title for token in ('morning','早晨','清晨')): hdri_role='morning'
                elif light.get('type')=='interior': hdri_role='office'
                elif lc.r>lc.b*1.18: hdri_role='warm_afternoon'
                else: hdri_role='day'
            hdri_id=hdri_roles.get(hdri_role,hdri_role); hdri_path=hdri_assets.get(hdri_id)
            if not learning_levels and hdri_path and u.EditorAssetLibrary.does_asset_exist(hdri_path):
                if should_spawn_hdri_dome(room):
                    spawn_hdri_sky(u,spawn,scene,u.load_asset(hdri_path))
                hdr=spawn(u.SkyLight,'HDRI_'+sid,world_cm(scene,[0,0,0]),base+['environment:hdri'])
                hc=hdr.get_component_by_class(u.SkyLightComponent)
                hc.set_editor_property('source_type',u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                hc.set_editor_property('cubemap',u.load_asset(hdri_path))
                hc.set_editor_property('real_time_capture',False)
                hc.set_editor_property('intensity',float(light.get('hdri_intensity',.35)))
                hc.recapture_sky()
            pp=spawn(u.PostProcessVolume,'GRADE_'+sid,world_cm(scene,[0,0,0]),base+['environment:ppv']);pp.set_editor_property('unbound',True);pp.set_editor_property('enabled',scene==article['scenes'][0])
            exposure=scene_exposure_profile(light)
            settings=pp.get_editor_property('settings'); settings.set_editor_property('override_auto_exposure_method',True);settings.set_editor_property('auto_exposure_method',getattr(u.AutoExposureMethod,exposure['method']))
            settings.set_editor_property('override_auto_exposure_apply_physical_camera_exposure',True);settings.set_editor_property('auto_exposure_apply_physical_camera_exposure',exposure['physical_camera'])
            settings.set_editor_property('override_auto_exposure_bias',True);settings.set_editor_property('auto_exposure_bias',exposure['bias'])
            grade=light.get('grade',{})
            for name,value in [('vignette_intensity',grade.get('vignette',.15)),('film_grain_intensity',grade.get('grain',.08)),('scene_fringe_intensity',grade.get('chromatic_aberration',.12))]:
                settings.set_editor_property('override_'+name,True);settings.set_editor_property(name,float(value))
            pp.set_editor_property('settings',settings)
            if room:
                apply_room_lighting(u,scene)
            if sid in TEXT_A_CAST_FILL:
                apply_text_a_cast_fill(u, scene, fill)
            if sid == 'u01a_s1':
                from first_room_finish import apply_first_room_finish
                apply_first_room_finish(u, eas, scene)
            if detail_surfaces is not None:
                apply_surfaces(u, eas, scene, eas.get_all_level_actors(), detail_surfaces)
            for shot in scene['shots']:
                camera_position,camera_look=shot_camera(scene,shot)
                a=spawn(u.CineCameraActor,'CAM_'+sid+'_'+shot['name'],world_cm(scene,camera_position),base+['shot:'+shot['name']])
                a.set_actor_rotation(u.MathLibrary.find_look_at_rotation(a.get_actor_location(),u.Vector(*world_cm(scene,camera_look))),False)
                c=a.get_cine_camera_component(); c.set_editor_property('current_aperture',float(shot.get('aperture',5.6))); c.set_editor_property('current_focal_length',float(shot.get('focal_length',c.get_editor_property('filmback').sensor_width/(2*math.tan(math.radians(shot_fov(scene,shot))*.5)))))
                focus=c.get_editor_property('focus_settings'); focus.set_editor_property('focus_method',u.CameraFocusMethod.MANUAL); focus.set_editor_property('manual_focus_distance',(u.Vector(*world_cm(scene,camera_look))-a.get_actor_location()).length()); c.set_editor_property('focus_settings',focus)
        fog=spawn(u.ExponentialHeightFog,'MEMORY_VOID_FOG',[0,0,-300],[])
        fog.component.set_editor_property('fog_density',.0015); fog.component.set_editor_property('enable_volumetric_fog',True); fog.component.set_editor_property('fog_inscattering_luminance',u.LinearColor(.004,.006,.011,1))
        gs=u.load_class(None,'/Script/WordQuestUE.WordQuestMemoryGameMode'); world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world(); world.get_world_settings().set_editor_property('default_game_mode',gs)
        if not les.save_current_level(): raise RuntimeError('Save failed: '+path)
        u.log('WQ_C7_BUILT '+path)
    report_dir = ROOT / "Saved/QA"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir/f"character-staging-unit{int(os.environ.get('WQ_TEXTBOOK_UNIT','1')):02d}.json").write_text(json.dumps(staging_reports,indent=1,ensure_ascii=False))
    sys.stdout.flush()
    if exit_on_success: os._exit(0)

def cli():
    from ue_character_common import run_locked_editor
    p=argparse.ArgumentParser(); p.add_argument('--unit',type=int,default=1); p.add_argument('--source'); p.add_argument('--section'); p.add_argument('--reuse-cast',action='store_true'); a=p.parse_args()
    from textbook_reference_audit import require_references
    require_references(read_unit(a.unit,a.source),a.section)
    env={'WQ_TEXTBOOK_UNIT':str(a.unit)}
    if a.source: env['WQ_TEXTBOOK_SOURCE']=str(Path(a.source).resolve())
    if a.section: env['WQ_TEXTBOOK_SECTION']=a.section
    if a.reuse_cast: env['WQ_TEXTBOOK_REUSE_CAST']='1'
    result=run_locked_editor(__file__,env,ROOT/f'Saved/Textbook/unit{a.unit:02d}-build.log',total_timeout=3600)
    if result.returncode: raise SystemExit(result.returncode)
    if 'WQ_C7_BUILT' not in (ROOT/f'Saved/Textbook/unit{a.unit:02d}-build.log').read_text(errors='replace'): raise SystemExit('Editor did not execute scene generation')
if __name__=='__main__':
    try: import unreal
    except ImportError: cli()
    else:
        try: editor_main(unreal)
        except Exception:
            import traceback; traceback.print_exc(); sys.stderr.flush(); os._exit(1)
