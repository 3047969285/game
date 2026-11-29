"""Offline Day sofa assembly and photographed wall prints."""
from pathlib import Path

from first_room_surfaces import ASSET_DIR
from textbook_scene_contract import ROOT, world_cm

PRINTS = ROOT / 'SourceArt/Props/OfflineDay'
SOFA = '/Game/PolyHaven/Models/sofa_02/sofa_02_2k'
PILLOWS = '/Game/PolyHaven/Models/throw_pillows_01/throw_pillows_01_2k/Textures/throw_pillows_01'
PRINT_UV = (.164503455, .002118230, .835496545, .997881711)
PHOTO_NAMES = ('T_OfflineDayPrint_Ridge', 'T_OfflineDayPrint_Water')


def write_prints(paths):
    """Crop the licensed photographs to the scanned 513 × 762 mm print opening."""
    from PIL import Image, ImageEnhance, ImageOps

    PRINTS.mkdir(parents=True, exist_ok=True)
    dimension = 2048
    left, top, right, bottom = tuple(round(edge*dimension) for edge in PRINT_UV)
    size = right-left, bottom-top
    for source, name, center in zip(paths, PHOTO_NAMES, ((.80, .64), (.61, .48)), strict=True):
        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original).convert('RGB')
            photo = ImageOps.fit(image, size, Image.Resampling.LANCZOS, centering=center)
            photo = ImageEnhance.Color(photo).enhance(.82)
            canvas = Image.new('RGB', (dimension,dimension), (215,209,194))
            canvas.paste(photo, (left,top))
            canvas.save(PRINTS / (name + '.jpg'), quality=94, subsampling=0)


def _require(u, path, expected):
    asset = u.load_asset(path)
    if not isinstance(asset, expected):
        raise RuntimeError(f'客厅陈设缺少有效资产：{path}')
    return asset


def _photo(u, stem):
    library = u.EditorAssetLibrary
    path = f'{ASSET_DIR}/{stem}'
    texture = library.load_asset(path) if library.does_asset_exist(path) else None
    if texture is None or (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()) != (2048, 2048):
        source = PRINTS / (stem + '.jpg')
        if not source.is_file():
            raise FileNotFoundError(source)
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = ASSET_DIR
        task.destination_name = stem
        task.automated = True
        task.replace_existing = True
        task.save = True
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    result = _require(u, path, u.Texture2D)
    if (result.blueprint_get_size_x(), result.blueprint_get_size_y()) != (2048, 2048):
        raise RuntimeError(f'相框冲印贴图未按 UV 画幅导入：{stem}')
    return result


def _finish(u, name, diffuse, roughness, specular, normal=None, tint=None, cloth=False):
    library = u.EditorAssetLibrary
    path = f'{ASSET_DIR}/{name}'
    if library.does_asset_exist(path):
        return _require(u, path, u.MaterialInterface)
    material = u.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ASSET_DIR, u.Material, u.MaterialFactoryNew())
    material.set_editor_property('used_with_nanite', True)
    mel = u.MaterialEditingLibrary

    def node(kind, x, y, **values):
        expression = mel.create_material_expression(material, kind, x, y)
        for property_name, value in values.items():
            expression.set_editor_property(property_name, value)
        return expression

    sample = node(u.MaterialExpressionTextureSample, -660, -320, texture=diffuse,
                  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    color, output = sample, 'RGB'
    links = []
    if tint is not None:
        rgb, influence = tint
        target = node(u.MaterialExpressionConstant3Vector, -650, -140, constant=u.LinearColor(*rgb, 1.))
        color = node(u.MaterialExpressionLinearInterpolate, -340, -270, const_alpha=influence)
        links.extend((
            mel.connect_material_expressions(sample, 'RGB', color, 'A'),
            mel.connect_material_expressions(target, '', color, 'B'),
        ))
        output = ''
    rough = node(u.MaterialExpressionConstant, -350, 65, r=roughness)
    spec = node(u.MaterialExpressionConstant, -350, 166, r=specular)
    links.extend((
        mel.connect_material_property(color, output, u.MaterialProperty.MP_BASE_COLOR),
        mel.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS),
        mel.connect_material_property(spec, '', u.MaterialProperty.MP_SPECULAR),
    ))
    if normal is not None:
        grain = node(u.MaterialExpressionTextureSample, -520, 280, texture=normal,
                     sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        links.append(mel.connect_material_property(grain, 'RGB', u.MaterialProperty.MP_NORMAL))
    if cloth:
        fuzz = node(u.MaterialExpressionConstant3Vector, -350, 420,
                    constant=u.LinearColor(.038, .033, .027, 1.))
        links.append(mel.connect_material_property(fuzz, '', u.MaterialProperty.MP_SUBSURFACE_COLOR))
        material.set_editor_property('shading_model', u.MaterialShadingModel.MSM_CLOTH)
    if not all(links):
        raise RuntimeError(f'客厅陈设材质连接失败：{name}')
    mel.recompile_material(material)
    if not library.save_loaded_asset(material):
        raise RuntimeError(f'客厅陈设材质保存失败：{name}')
    return material


def assemble_sofa(u, eas, base, scene_id):
    """The scan's seat and frame use exactly the same pivot and pose."""
    source = f'{SOFA}/Textures/sofa_02'
    color = _require(u, source + '_diff', u.Texture2D)
    relief = _require(u, source + '_nor_gl', u.Texture2D)
    leather = _finish(u, 'M_OfflineDaySofaLeather', color, .59, .27, relief, ((.17,.086,.046), .43))
    body = base.static_mesh_component
    if not body.get_editor_property('static_mesh').get_name().endswith('_Base'):
        raise RuntimeError('客厅沙发底座没有使用原扫描网格')
    mesh = _require(u, f'{SOFA}/StaticMeshes/sofa_02_Seat', u.StaticMesh)
    seat = eas.spawn_actor_from_class(u.StaticMeshActor, base.get_actor_location(), base.get_actor_rotation())
    seat.set_actor_label('FINISH_' + scene_id + '_sofa_seat')
    seat.set_actor_scale3d(base.get_actor_scale3d())
    seat.set_editor_property('tags', list(map(u.Name, ('textbook_generated', 'set:'+scene_id,
                            'layer:always', 'clutter', 'first_room_finish', 'source:polyhaven_cc0'))))
    component = seat.static_mesh_component
    component.set_mobility(u.ComponentMobility.MOVABLE)
    component.set_static_mesh(mesh)
    component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    body.set_material(0, leather)
    component.set_material(0, leather)
    center, extent = seat.get_actor_bounds(False)
    base_center, base_extent = base.get_actor_bounds(False)
    if (abs(center.x-base_center.x)+extent.x > base_extent.x + 1.
            or not base_center.z-base_extent.z < center.z < base_center.z+base_extent.z):
        raise RuntimeError('扫描坐垫与沙发底座没有正确对齐')
    return seat


def cushion_fabric(u, index):
    rgb = ((.18,.19,.14), (.22,.14,.078))[index]
    name = ('M_OfflineDayCushionSage', 'M_OfflineDayCushionOchre')[index]
    color = _require(u, PILLOWS + '_diff', u.Texture2D)
    relief = _require(u, PILLOWS + '_nor_gl', u.Texture2D)
    return _finish(u, name, color, .87, .14, relief, (rgb,.84), cloth=True)


def finish_armchairs(u, chairs):
    texture = '/Game/PolyHaven/Models/modern_arm_chair_01/modern_arm_chair_01_2k/Textures/modern_arm_chair_01_pillow'
    color = _require(u, texture+'_diff', u.Texture2D)
    normal = _require(u, texture+'_nor_gl', u.Texture2D)
    leather = _finish(u, 'M_OfflineDayArmchairLeather', color, .57, .24, normal, ((.10,.065,.043), .30))
    for chair in chairs:
        component = chair.static_mesh_component
        slot = component.get_material_index('modern_arm_chair_01_pillow')
        if slot < 0:
            slots = component.get_material_slot_names()
            raise RuntimeError(f'扶手椅缺少独立座面材质槽：{list(slots)}')
        component.set_material(slot, leather)


def assign_print(u, component, index):
    slots = component.get_material_slot_names()
    artwork = [i for i, slot in enumerate(slots) if str(slot).endswith('_artwork')]
    if len(artwork) != 1:
        raise RuntimeError(f'挂画照片槽不唯一：{list(slots)}')
    stem = PHOTO_NAMES[index]
    texture = _photo(u, stem)
    matte = _finish(u, stem.replace('T_', 'M_',1), texture, .72, .18)
    component.set_material(artwork[0], matte)


def finish_wall_frames(u, scene, actors, console_x):
    """Face the scanned artwork into the room and replace its occluding glass."""
    labels = {actor.get_actor_label(): actor for actor in actors}
    clear_glass = _require(u, '/Game/Memory/Materials/M_TextbookWindowGlass_ClearV2', u.MaterialInterface)
    frames = (('picture_sofa_0', 180, -1.00, 0), ('family_frame_0', 0, console_x + .16, 1),
              ('family_frame_small_0', 180, -.27, None), ('picture_east_0', 90, None, None))
    authored_prints = 0
    for name, yaw, x, photo in frames:
        frame = labels[f"ROOM_{scene['id']}_{name}"]
        frame.set_actor_rotation(u.Rotator(yaw=yaw), False)
        origin = frame.get_actor_location()
        if x is not None:
            origin.x = world_cm(scene, [x, 0, 0])[0]
            frame.set_actor_location(origin, False, True)
        if name == 'family_frame_0':
            center, extent = frame.get_actor_bounds(False)
            wall_y = world_cm(scene, [0, scene['room']['y'][0], 0])[1]
            base = world_cm(scene, [0, 0, 1.28])[2]
            origin += u.Vector(origin.x - center.x, wall_y + extent.y + .35 - center.y,
                               base - center.z + extent.z)
            frame.set_actor_location(origin, False, True)
        component = frame.static_mesh_component
        slots = component.get_material_slot_names()
        glass = [i for i, slot in enumerate(slots) if str(slot).endswith('_glass')]
        if len(glass) != 1:
            raise RuntimeError(f'挂画玻璃槽不唯一：{name} {list(slots)}')
        component.set_material(glass[0], clear_glass)
        if photo is not None:
            stem = PHOTO_NAMES[photo]
            if u.EditorAssetLibrary.does_asset_exist(f'{ASSET_DIR}/{stem}') or (PRINTS / (stem + '.jpg')).is_file():
                assign_print(u, component, photo)
                authored_prints += 1
    return {'wall_frames': len(frames), 'mounted_photographs': authored_prints}


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='裁切两幅客厅竖版摄影冲印')
    parser.add_argument('photos', nargs=2, type=Path)
    write_prints(parser.parse_args().photos)
