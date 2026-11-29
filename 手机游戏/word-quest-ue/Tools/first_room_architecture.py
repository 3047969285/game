"""Window finish, painted surfaces and daylight for Unit 1's Offline Day interior."""
from first_room_surfaces import ASSET_DIR
from room_shell import FRAME_W, _box
from textbook_scene_contract import world_cm

SCAN = '/Game/PolyHaven/Materials/painted_plaster_wall/MI_painted_plaster_wall'
FUNCTIONS = '/Engine/Functions/Engine_MaterialFunctions01/Texturing/'


def window_finish_plan(room):
    pieces = []
    for index, opening in enumerate(room['openings']):
        if opening['type'] != 'window':
            continue
        wall = opening['wall']
        lo = opening['center'] - opening['width']/2
        hi = lo + opening['width']
        base = opening['sill']
        top = base + opening['height']

        def add(name, start, end, bottom, upper, depth, inset):
            origin, size = _box(wall, room, start, end, bottom, upper, depth, inset)
            pieces.append((f'window_{index}_{name}', origin, size))

        # Catch daylight in the recess between the wall face and the existing frame.
        add('jamb_left', lo-.015, lo+.013, base, top, .092, .011)
        add('jamb_right', hi-.013, hi+.015, base, top, .092, .011)
        add('jamb_head', lo+.013, hi-.013, top-.013, top+.012, .092, .011)
        add('casing_left', lo-.079, lo+.007, base+.020, top+.042, .020, .018)
        add('casing_right', hi-.007, hi+.079, base+.020, top+.042, .020, .018)
        add('casing_head', lo-.079, hi+.079, top+.042, top+.086, .023, .021)
        add('head_bead', lo-.083, hi+.083, top+.079, top+.090, .011, .024)
        add('stool', lo-.105, hi+.105, base+.005, base+.032, .222, .109)
        add('stool_edge', lo-.104, hi+.104, base+.002, base+.014, .027, .112)
        add('apron', lo-.071, hi+.071, base-.066, base+.004, .020, .018)
        add('apron_bead', lo-.067, hi+.067, base-.070, base-.058, .012, .020)
        for mullion in range(1, opening.get('mullions', 0) + 1):
            center = lo + opening['width']*mullion/(opening['mullions'] + 1)
            add(f'mullion_{mullion}', center-FRAME_W*.32, center+FRAME_W*.32,
                base+FRAME_W, top-FRAME_W, .021, -.004)
    return pieces


def _paint(u, name, rgb, roughness, relief):
    path = f'{ASSET_DIR}/{name}'
    library = u.EditorAssetLibrary
    if library.does_asset_exist(path):
        return library.load_asset(path)
    source = u.load_asset(SCAN)
    if not isinstance(source, u.MaterialInstance):
        raise RuntimeError('找不到室内墙漆扫描源材质')
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ASSET_DIR, u.Material, u.MaterialFactoryNew())
    mel = u.MaterialEditingLibrary
    mat.set_editor_property('used_with_nanite', True)

    def expression(kind, x, y, **properties):
        node = mel.create_material_expression(mat, kind, x, y)
        for key, value in properties.items():
            node.set_editor_property(key, value)
        return node

    def vector(value, x, y):
        return expression(u.MaterialExpressionConstant3Vector, x, y, constant=u.LinearColor(*value, 1.))

    def connect(source, output, destination, pin):
        if not mel.connect_material_expressions(source, output, destination, pin):
            raise RuntimeError(f'客厅漆面 {name} 材质图连接失败：{pin}')

    def surface(role, function, sampler, y):
        texture = mel.get_material_instance_texture_parameter_value(source, role)
        if not isinstance(texture, u.Texture2D):
            raise RuntimeError(f'客厅墙漆缺少扫描贴图：{role}')
        obj = expression(u.MaterialExpressionTextureObject, -820, y, texture=texture, sampler_type=sampler)
        call = expression(u.MaterialExpressionMaterialFunctionCall, -570, y)
        mapping = u.load_asset(FUNCTIONS + function)
        if not isinstance(mapping, u.MaterialFunctionInterface):
            raise RuntimeError(f'找不到世界坐标材质函数：{function}')
        call.set_material_function(mapping)
        connect(obj, '', call, 'TextureObject')
        connect(tile, '', call, 'TextureSize')
        return call

    tile = vector((104., 104., 104.), -850, -70)
    paint = vector(rgb, -570, -490)
    diffuse = surface('BaseColor', 'WorldAlignedTexture', u.MaterialSamplerType.SAMPLERTYPE_COLOR, -320)
    texture_mix = expression(u.MaterialExpressionLinearInterpolate, -290, -450, const_alpha=.12)
    connect(paint, '', texture_mix, 'A')
    connect(diffuse, 'XYZ Texture', texture_mix, 'B')

    flat = vector((0., 0., 1.), -500, 85)
    normal = surface('Normal', 'WorldAlignedNormal', u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 230)
    normal_mix = expression(u.MaterialExpressionLinearInterpolate, -295, 135, const_alpha=relief)
    connect(flat, '', normal_mix, 'A')
    connect(normal, 'XYZ Texture', normal_mix, 'B')

    rough = expression(u.MaterialExpressionConstant, -275, 400, r=roughness)
    spec = expression(u.MaterialExpressionConstant, -275, 500, r=.42)
    for node, target in (
        (texture_mix, u.MaterialProperty.MP_BASE_COLOR),
        (normal_mix, u.MaterialProperty.MP_NORMAL),
        (rough, u.MaterialProperty.MP_ROUGHNESS),
        (spec, u.MaterialProperty.MP_SPECULAR),
    ):
        if not mel.connect_material_property(node, '', target):
            raise RuntimeError(f'客厅漆面 {name} 无法连接：{target}')
    mel.recompile_material(mat)
    if not library.save_loaded_asset(mat):
        raise RuntimeError(f'客厅漆面保存失败：{name}')
    return mat


def apply_room_architecture(u, eas, actors, scene):
    sid = scene['id']
    by_label = {a.get_actor_label(): a for a in actors}
    wall_paint = _paint(u, 'M_OfflineDayWallPaint', (.61, .578, .514), .79, .15)
    trim_paint = _paint(u, 'M_OfflineDayTrimPaint', (.70, .682, .624), .34, .035)
    wall_mesh = u.load_asset('/Engine/BasicShapes/Cube')
    if not isinstance(wall_mesh, u.StaticMesh):
        raise RuntimeError('找不到用于墙板拼接的直边网格')
    wall_bounds = wall_mesh.get_bounds()
    for actor in actors:
        if not actor.actor_has_tag('room_shell'):
            continue
        if actor.actor_has_tag('arch:wall'):
            component = actor.static_mesh_component
            if component.get_editor_property('static_mesh') != wall_mesh:
                # These panels share edges at the window opening. Rounded box
                # edges carved dark joints into an uninterrupted plaster wall.
                center, extent = actor.get_actor_bounds(False)
                scale = u.Vector(*(getattr(extent, axis)/getattr(wall_bounds.box_extent, axis)
                                   for axis in 'xyz'))
                offset = u.Vector(*(getattr(wall_bounds.origin, axis)*getattr(scale, axis)
                                    for axis in 'xyz'))
                component.set_static_mesh(wall_mesh)
                actor.set_actor_scale3d(scale)
                actor.set_actor_location(center-offset, False, True)
            component.set_material(0, wall_paint)
        elif actor.actor_has_tag('arch:ceiling'):
            actor.static_mesh_component.set_material(0, wall_paint)
        elif (actor.actor_has_tag('arch:skirting') or actor.actor_has_tag('arch:sill')
              or actor.actor_has_tag('arch:architrave')
              or (actor.actor_has_tag('interactive:window') and not actor.actor_has_tag('glass'))):
            actor.static_mesh_component.set_material(0, trim_paint)

    pieces = window_finish_plan(scene['room'])
    tags = [u.Name(key) for key in ('textbook_generated', 'set:' + sid, 'layer:always',
                                    'first_room_finish', 'arch:trim', 'source:authored')]
    for name, local, size in pieces:
        scale = u.Vector(*(100*d/(2*getattr(wall_bounds.box_extent, axis)) for d, axis in zip(size, 'xyz')))
        center = u.Vector(*world_cm(scene, local))
        position = center - u.Vector(*(getattr(wall_bounds.origin, axis)*getattr(scale, axis) for axis in 'xyz'))
        actor = eas.spawn_actor_from_class(u.StaticMeshActor, position)
        actor.set_actor_label(f'FINISH_{sid}_{name}')
        actor.set_editor_property('tags', tags)
        actor.set_actor_scale3d(scale)
        component = actor.static_mesh_component
        component.set_static_mesh(wall_mesh)
        component.set_material(0, trim_paint)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    # The off-window fill remains a weak room bounce. The emitter's central
    # rays cross the real window rather than washing the ceiling or west wall.
    window, = [opening for opening in scene['room']['openings'] if opening['type'] == 'window']
    key_actor = by_label[f'KEY_{sid}']
    emitter = u.Vector(*world_cm(scene, (
        scene['room']['x'][0] - 1.6, window['center'] - .35, window['sill'] + window['height'] + .28)))
    key_actor.set_actor_location(emitter, False, True)
    aim = u.Vector(*world_cm(scene, (.3, .20, .55)))
    key_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(emitter, aim), False)
    key = key_actor.light_component
    key.set_intensity(3250.)
    key.set_cast_shadows(True)
    # The full room is dominated by one light. Use its virtual shadow map
    # so the bright window doesn't become a stochastic checker on Metal.
    key.set_editor_property('allow_mega_lights', False)
    key.set_editor_property('source_width', 168.)
    key.set_editor_property('source_height', 103.)
    key.set_editor_property('volumetric_scattering_intensity', .1)
    key.set_editor_property('specular_scale', .78)
    key.set_light_color(u.LinearColor(1., .97, .91, 1.))
    fill = by_label[f'FILL_{sid}'].light_component
    fill.set_editor_property('allow_mega_lights', False)
    fill.set_intensity(460.)
    fill.set_editor_property('specular_scale', .16)

    overhead = apply_offline_day_bounce(u, by_label[f'CEILING_BOUNCE_{sid}'], scene)
    sky = by_label[f'HDRI_{sid}'].get_component_by_class(u.SkyLightComponent)
    sky.set_editor_property('intensity', 2.05)

    return {'window_trim_pieces': len(pieces), 'ceiling_light_z_cm': overhead.z}


def apply_offline_day_bounce(u, bounce, scene):
    """Reuse the ceiling bounce as a broad, low-specular fill above the seating."""
    overhead = u.Vector(*world_cm(scene, [0, -.48, scene['room']['height'] - .15]))
    target = u.Vector(*world_cm(scene, [0, .55, .30]))
    bounce.set_actor_location(overhead, False, True)
    bounce.set_actor_rotation(u.MathLibrary.find_look_at_rotation(overhead, target), False)
    light = bounce.light_component
    light.set_editor_property('allow_mega_lights', False)
    light.set_editor_property('source_width', 260.)
    light.set_editor_property('source_height', 190.)
    light.set_editor_property('attenuation_radius', 650.)
    light.set_editor_property('specular_scale', .14)
    light.set_intensity(1400.)
    light.set_cast_shadows(False)
    light.set_light_color(u.LinearColor(.94, .97, 1., 1.))
    return overhead
