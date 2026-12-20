"""Blender -b --factory-startup --python-exit-code 1 -P Tools/props/unit025/build.py -- OUTPUT/sets/Props

The output is intentionally separate from Content. rw3_art.import_props imports these
meshes and resolves WQ_* material names using textbook_missing_sets.materials_for_mesh.
"""
import json
import os
from pathlib import Path
import runpy
import sys


def generate(output):
    root = Path(__file__).resolve().parent
    if output == root or root in output.parents:
        raise ValueError("请将输出目录设在脚本文件夹之外")
    expected = json.loads((root / "material_slots.json").read_text())
    if any((output / ("SM_" + name + suffix)).exists() for name in expected for suffix in (".json", ".fbx")):
        raise FileExistsError("所选目录已有同名文件，请指定一个新的模型输出目录")
    os.environ["RW3_PROP_OUTPUT"] = str(output)
    sys.path.insert(0, str(root))
    sys.dont_write_bytecode = True
    from set_meshes import RNG, main_space
    main_space()
    for recipe in ("voyage.py", "lab.py", "stage.py", "details.py"):
        RNG.seed(205)
        runpy.run_path(str(root / recipe), run_name="__main__")
    generated = {}
    for name in expected:
        path = output / ("SM_" + name)
        if not path.with_suffix(".fbx").is_file():
            raise FileNotFoundError(name)
        generated[name] = json.loads(path.with_suffix(".json").read_text())["slots"]
    if generated != expected:
        raise RuntimeError("材质槽与清单不符")
    print(f"RW3_GENERATED {len(generated)}", flush=True)


if __name__ == "__main__":
    generate(Path(sys.argv[sys.argv.index("--") + 1]).expanduser().resolve())
