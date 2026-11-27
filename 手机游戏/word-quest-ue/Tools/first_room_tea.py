"""Import the Unit 1 tea service and bind its local material slots."""
from first_room_surfaces import ASSET_DIR
from textbook_scene_contract import ROOT

MESH_DIR = '/Game/Memory/Props/OfflineDay'
SOURCE_DIR = ROOT / 'SourceArt/Props/OfflineDay'
PORCELAIN = '/Game/PolyHaven/Models/tea_set_01/tea_set_01_2k/Materials/tea_set_01'


def _surface(u, name, rgb, values, absorption=None):
    path = f'{ASSET_DIR}/{name}'
    mel = u.MaterialEditingLibrary
    model = (u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER if absorption is not None
             else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    if u.EditorAssetLibrary.does_asset_exist(path):
        mat = u.load_asset(path)
        if mat.get_editor_property('shading_model') == model:
            return mat
        mel.delete_all_material_expressions(mat)
    else:
        tools = u.AssetToolsHelpers.get_asset_tools()
        mat = tools.create_asset(name, ASSET_DIR, u.Material, u.MaterialFactoryNew())

    def color_node(rgb, y):
        node = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -460, y)
        node.set_editor_property('constant', u.LinearColor(*rgb, 1.))
        return node

    color = color_node(rgb, -180)
    connections = [mel.connect_material_property(color, '', u.MaterialProperty.MP_BASE_COLOR)]
    for index, (value, target) in enumerate(values):
        node = mel.create_material_expression(mat, u.MaterialExpressionConstant, -460, -30 + index*110)
        node.set_editor_property('r', value)
        connections.append(mel.connect_material_property(node, '', target))
    if absorption is not None:
        water = mel.create_material_expression(mat, u.MaterialExpressionSingleLayerWaterMaterialOutput, -100, 380)
        absorb = color_node(absorption, 370)
        scatter = color_node((.016, .009, .003), 510)
        connections.extend((
            mel.connect_material_expressions(absorb, '', water, 'AbsorptionCoefficients'),
            mel.connect_material_expressions(scatter, '', water, 'ScatteringCoefficients'),
        ))
    if not all(connections):
        raise RuntimeError(f'茶桌材质图连接失败：{name}')
    mat.set_editor_property('shading_model', model)
    mel.recompile_material(mat)
    if not u.EditorAssetLibrary.save_loaded_asset(mat):
        raise RuntimeError(f'茶桌材质保存失败：{name}')
    return mat


def _mesh(u, label, width_cm, materials):
    name = 'SM_offline_day_' + label
    path = f'{MESH_DIR}/{name}'
    if u.EditorAssetLibrary.does_asset_exist(path):
        mesh = u.load_asset(path)
    else:
        source = SOURCE_DIR / (name + '.fbx')
        if not source.is_file():
            raise FileNotFoundError(source)
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = MESH_DIR
        task.destination_name = name
        task.automated = True
        task.save = False
        options = u.FbxImportUI()
        options.import_as_skeletal = False
        options.import_materials = False
        options.import_textures = False
        options.static_mesh_import_data.auto_generate_collision = False
        options.static_mesh_import_data.generate_lightmap_u_vs = False
        task.options = options
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        mesh = u.load_asset(path)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f'客厅道具导入失败：{name}')
    box = mesh.get_bounding_box()
    width = max(getattr(box.max, axis)-getattr(box.min, axis) for axis in 'xyz')
    if abs(width-width_cm) > .5:
        raise RuntimeError(f'客厅道具尺寸不符：{name} {width:.2f} cm')
    slots = {str(m.material_slot_name): i for i, m in enumerate(mesh.static_materials)}
    if slots.keys() != materials.keys():
        raise RuntimeError(f'客厅道具材质槽不符：{name} {list(slots)}')
    changed = False
    for key, material in materials.items():
        if not isinstance(material, u.MaterialInterface):
            raise RuntimeError(f'客厅道具缺少材质：{name}/{key}')
        slot = slots[key]
        if mesh.get_material(slot) != material:
            mesh.set_material(slot, material)
            changed = True
    if changed and not u.EditorAssetLibrary.save_loaded_asset(mesh):
        raise RuntimeError(f'客厅道具保存失败：{name}')
    return mesh


def tea_service(u):
    ceramic = u.load_asset(PORCELAIN)
    mp = u.MaterialProperty
    tea = _surface(u, 'M_OfflineDayTea', (.045, .018, .004),
                   ((.075, mp.MP_ROUGHNESS), (.25, mp.MP_SPECULAR), (.06, mp.MP_OPACITY)),
                   absorption=(.09, .32, .81))
    steel = _surface(u, 'M_OfflineDaySteel', (.57, .565, .54),
                     ((.23, mp.MP_ROUGHNESS), (1., mp.MP_METALLIC)))
    cup = _mesh(u, 'teacup', 13.30, {'Ceramic': ceramic, 'Tea': tea})
    spoon = _mesh(u, 'teaspoon', 13.9, {'Steel': steel})
    return cup, spoon
