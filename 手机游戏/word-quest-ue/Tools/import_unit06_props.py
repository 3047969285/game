"""Import the authored Unit 06 meshes in the locked UE editor."""
import json
import math
import os
import traceback

from import_unit01_scene_props import MAP, SOURCE, import_mesh

UNIT_KITS = {
    'section_a': ('ping_pong_ball', 'ice_bucket', 'microwave', 'apartment_key',
                  'church_donation_box', 'waiting_list_board', 'food_pack',
                  'motel_bed', 'cash_envelope'),
    'section_b': ('oil_barrel', 'price_board', 'eye_model', 'tulip_bed', 'auction_table',
                  'tulip_crate', 'house_facade', 'for_sale_sign', 'price_thermometer',
                  'trading_rail', 'billboard', 'stock_index_board', 'toy_stall'),
    'section_c': ('bookshop_front', 'survey_chart_board', 'trade_zone_gate'),
}
DESTINATION = '/Game/Memory/Props/Unit06'
FRONT_FACING = {
    'oil_barrel', 'price_board', 'eye_model', 'house_facade', 'for_sale_sign',
    'price_thermometer', 'billboard', 'stock_index_board', 'toy_stall',
}


def import_authored_kits(u, document, kits, destination, front_facing=()):
    editor = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    for kit in kits:
        path = import_mesh(u, kit, tools, editor, destination)
        mesh = u.load_asset(path)
        dimensions = json.loads((SOURCE / f'SM_{kit}.materials.json').read_text())['dims_m']
        bounds = mesh.get_bounding_box()
        measured = max(bounds.max.x - bounds.min.x, bounds.max.y - bounds.min.y,
                       bounds.max.z - bounds.min.z)
        if not math.isfinite(measured) or measured <= 0:
            raise ValueError(f'无效网格包围盒：{kit}')
        scale = 100.0 * max(dimensions) / measured
        if not (.9 <= scale <= 1.1 or 90 <= scale <= 110):
            raise ValueError(f'网格导入比例与 Blender 尺寸不一致：{kit}')
        document['kits'][kit] = {
            **document['kits'].get(kit, {}), 'asset': path, 'source': 'code',
            'scale': scale, 'yaw_offset': 180 if kit in front_facing else 0,
            'materials': {}, 'quality_verified': False,
        }


def main(u, section=None):
    document = json.loads(MAP.read_text())
    kits = UNIT_KITS[section] if section else tuple(kit for group in UNIT_KITS.values() for kit in group)
    import_authored_kits(u, document, kits, DESTINATION, FRONT_FACING)
    if 'price_board' in kits:
        document['kits']['price_board']['fit'] = 'size'
    editor = u.EditorAssetLibrary
    if section in (None, 'section_a'):
        cardboard = document['clutter_imported']['cardboard_box_01']
        if not editor.does_asset_exist(cardboard):
            raise FileNotFoundError(cardboard)
        document['kits']['moving_box'] = {
            'asset': cardboard, 'source': 'polyhaven', 'fit': 'size', 'materials': {},
        }
    pending = MAP.with_suffix('.json.tmp')
    pending.write_text(json.dumps(document, ensure_ascii=False, indent=1) + '\n')
    pending.replace(MAP)


if __name__ == '__main__':
    try:
        import unreal
        main(unreal, os.environ.get("WQ_TEXTBOOK_SECTION"))
        unreal.log_warning('WQ_U06_PROP_IMPORT_DONE')
        os._exit(0)
    except Exception:
        traceback.print_exc()
        os._exit(1)
