"""Build playable learning maps for Units 02 and 05 with the available prop kits."""
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_character_common import ROOT, run_locked_editor

UNITS = (2, 5)


def build(unreal):
    from build_textbook_scene import editor_main

    for unit in UNITS:
        os.environ['WQ_TEXTBOOK_UNIT'] = str(unit)
        editor_main(unreal, exit_on_success=False, learning_levels=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == '__main__':
    try:
        import unreal
    except ImportError:
        log = ROOT / 'Saved/Textbook/learning-levels-build.log'
        result = run_locked_editor(__file__, {}, log, total_timeout=720)
        if result.returncode:
            raise SystemExit(result.returncode)
        contents = log.read_text(errors='replace')
        for unit in UNITS:
            for article in 'ABC':
                level = f'/Game/Memory/Scenes/U{unit:02}/L_U{unit:02}_{article}'
                if f'WQ_C7_BUILT {level}' not in contents:
                    raise SystemExit(f'编辑器未确认保存地图 {level}')
    else:
        try:
            build(unreal)
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)
