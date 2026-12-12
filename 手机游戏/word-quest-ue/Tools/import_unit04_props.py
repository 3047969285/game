"""Import the original props for the Unit 04 cobbler workshop."""
import json

from import_unit01_scene_props import MAP
from import_unit06_props import import_authored_kits

KITS = ('shoe_pair', 'shoe_rack', 'repair_bench', 'repair_counter',
        'cobbler_tools', 'paint_can', 'closed_sign')


def main(unreal):
    document = json.loads(MAP.read_text())
    import_authored_kits(unreal, document, KITS, '/Game/Memory/Props/Unit04', ('closed_sign',))
    pending = MAP.with_suffix('.json.tmp')
    pending.write_text(json.dumps(document, ensure_ascii=False, indent=1) + '\n')
    pending.replace(MAP)
