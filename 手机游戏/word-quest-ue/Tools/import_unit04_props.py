"""Import the original props for the Unit 04 cobbler workshop."""
import json

from import_unit01_scene_props import MAP
from import_unit06_props import import_authored_kits

KITS = ('shoe_pair', 'shoe_rack', 'repair_bench', 'repair_counter',
        'cobbler_tools', 'paint_can', 'closed_sign')


AC_KITS = ('assembly_line', 'notice_board', 'time_clock', 'garden_tools', 'potted_plant',
           'turnstile', 'tapestry', 'throne', 'service_robot', 'easel', 'piano', 'job_booth',
           'glass_furnace', 'glass_bench', 'glass_vase', 'display_case', 'exhibition_table', 'award_plaque')

FRONT_FACING = ('notice_board', 'time_clock', 'tapestry', 'throne', 'service_robot', 'easel',
                'piano', 'job_booth', 'glass_furnace', 'display_case', 'award_plaque')


def main(unreal, include_cobbler=True):
    document = json.loads(MAP.read_text())
    if include_cobbler:
        import_authored_kits(unreal, document, KITS, '/Game/Memory/Props/Unit04', ('closed_sign',))
    import_authored_kits(unreal, document, AC_KITS, '/Game/Memory/Props/Unit04', FRONT_FACING)
    bench = document['kits']['repair_bench']
    if not unreal.EditorAssetLibrary.does_asset_exist(bench['asset']):
        raise FileNotFoundError(bench['asset'])
    document['kits']['workbench'] = {**bench, 'fit': 'size'}
    pending = MAP.with_suffix('.json.tmp')
    pending.write_text(json.dumps(document, ensure_ascii=False, indent=1) + '\n')
    pending.replace(MAP)
