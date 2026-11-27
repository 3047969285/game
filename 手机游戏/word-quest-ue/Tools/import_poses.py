"""Import authored poses and idle loops on the MetaHuman body skeleton.

Input : SourceArt/Poses/A_MH_<pose>.fbx (Tools/props/pose_author.py), skeleton from SourceArt/Poses/skeleton.json
Output: /Game/Memory/Characters/Poses/A_MH_<pose> (single-node skeletal animation)

Run through the project lock:
  PROP_QUIT=1 UE_LOCK_WHO=claude Tools/run_ue_serial.sh "$ED" "$PWD/WordQuestUE.uproject" \\
      -ExecutePythonScript="$PWD/Tools/import_poses.py" -unattended -nosplash
"""
import glob
import json
import os

import unreal

ROOT = unreal.Paths.project_dir()
SRC = os.path.join(ROOT, "SourceArt", "Poses")
DEST = "/Game/Memory/Characters/Poses"


def log(m):
    unreal.log_warning(f"[import_poses] {m}")


def main():
    skel_path = json.load(open(os.path.join(SRC, "skeleton.json")))["skeleton"]
    skeleton = unreal.load_asset(skel_path)
    if skeleton is None:
        raise RuntimeError("missing skeleton " + skel_path)
    tasks = []
    names = os.environ.get("WQ_POSE_NAMES")
    selected = {f"A_MH_{name}" for name in names.split(",")} if names else None
    for fbx in sorted(glob.glob(os.path.join(SRC, "A_MH_*.fbx"))):
        name = os.path.splitext(os.path.basename(fbx))[0]
        if selected is not None and name not in selected:
            continue
        if os.path.getsize(fbx) < 1024:
            raise RuntimeError("FBX data is missing: " + name)
        t = unreal.AssetImportTask()
        t.filename = fbx
        t.destination_path = DEST
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = True
        o = unreal.FbxImportUI()
        o.import_mesh = False
        o.import_as_skeletal = True
        o.import_animations = True
        o.import_materials = False
        o.import_textures = False
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        o.skeleton = skeleton
        o.anim_sequence_import_data.set_editor_property("import_bone_tracks", True)
        o.anim_sequence_import_data.set_editor_property("animation_length", unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        t.options = o
        tasks.append(t)
    if not tasks or (selected is not None and {task.destination_name for task in tasks} != selected):
        raise RuntimeError("Requested pose FBX file is missing")
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for task in tasks:
        pose = unreal.load_asset(f"{DEST}/{task.destination_name}")
        if not task.imported_object_paths or not isinstance(pose, unreal.AnimSequence):
            raise RuntimeError("Pose did not import: " + task.destination_name)
    made = [a for a in unreal.EditorAssetLibrary.list_assets(DEST, recursive=False)]
    log(f"skeleton {skel_path}; imported {len(made)}: {[a.split('/')[-1].split('.')[0] for a in made]}")
    log("IMPORT POSES DONE")


if __name__ == "__main__":
    import sys
    import traceback

    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        if os.environ.get("PROP_QUIT") == "1":
            os._exit(1)
        raise
    if os.environ.get("PROP_QUIT") == "1":
        sys.stdout.flush()
        os._exit(0)
