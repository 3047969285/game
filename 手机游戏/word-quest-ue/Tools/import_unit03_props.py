"""Import authored Unit 03 travel props and build the requested articles."""
import argparse
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_unit01_scene_props import MAP
from import_unit06_props import import_authored_kits

A_KITS = (
    'flyer', 'suitcase', 'departure_board', 'globe', 'terminal_hall',
    'bistro_facade', 'dessert_plate', 'yes_no_chart', 'multilingual_sign',
    'world_map', 'luggage_carousel', 'mountain_mural', 'museum_plaque', 'keepsake_box',
)
FRONT_FACING = (
    'departure_board', 'bistro_facade', 'yes_no_chart', 'multilingual_sign',
    'world_map', 'mountain_mural', 'museum_plaque', 'keepsake_box',
)


ARTICLE_KITS = {
    'a': A_KITS,
    'b': ('statue_figure', 'wall_poster', 'speech_bubble', 'reception_desk', 'futon',
          'bill_slip', 'wall_clock', 'hay_bale', 'hay_wagon', 'truck_bed', 'backpack', 'road_sign'),
    'c': ('backpack', 'passport_stack', 'passbook', 'gorge_valley', 'trail_path', 'trail_sign',
          'village_house', 'luggage_trolley', 'base_camp_tent', 'equator_line', 'snow_peak', 'postcard'),
}
FRONT_FACING += ('wall_poster', 'wall_clock', 'road_sign', 'trail_sign', 'gorge_valley', 'snow_peak')


def build(unreal, requested, *, maps_only=False):
    from build_textbook_scene import editor_main

    if not maps_only:
        document = json.loads(MAP.read_text())
        kits = tuple(dict.fromkeys(kit for article in requested for kit in ARTICLE_KITS[article]))
        import_authored_kits(unreal, document, kits, '/Game/Memory/Props/Unit03', FRONT_FACING)
        pending = MAP.with_suffix('.json.tmp')
        pending.write_text(json.dumps(document, ensure_ascii=False, indent=1) + '\n')
        pending.replace(MAP)
    editor_main(unreal, sections=tuple('section_' + article for article in requested))


if __name__ == '__main__':
    try:
        import unreal
    except ImportError:
        from ue_character_common import ROOT, run_locked_editor

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--article', choices=ARTICLE_KITS, nargs='+', default=['a'])
        parser.add_argument('--maps-only', action='store_true', help='使用已经导入的道具重建地图')
        args = parser.parse_args()
        requested = tuple(dict.fromkeys(args.article))
        suffix = ''.join(requested)
        log = ROOT / f'Saved/Textbook/unit03-{suffix}-build.log'
        result = run_locked_editor(Path(__file__), {
            'WQ_TEXTBOOK_UNIT': '3', 'WQ_UNIT03_ARTICLES': suffix,
            'WQ_UNIT03_MAPS_ONLY': '1' if args.maps_only else '0',
        }, log, total_timeout=900)
        if result.returncode:
            raise SystemExit(result.returncode)
        contents = log.read_text(errors='replace')
        for article in requested:
            marker = f'WQ_C7_BUILT /Game/Memory/Scenes/U03/L_U03_{article.upper()}'
            if marker not in contents:
                raise SystemExit(f'编辑器未确认保存第三单元 Text {article.upper()} 地图')
    else:
        try:
            build(unreal, os.environ["WQ_UNIT03_ARTICLES"],
                  maps_only=os.environ.get("WQ_UNIT03_MAPS_ONLY") == "1")
        except Exception:
            traceback.print_exc()
            os._exit(1)
