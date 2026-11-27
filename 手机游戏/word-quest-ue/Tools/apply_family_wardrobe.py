"""Apply the authored family wardrobe to existing actors in the Unit 1 living-room level.

This modifies only actor material overrides in L_U01_A. It does not rebuild or
save any MetaHuman source, blueprint, mesh, face, hair, or clothing asset.
"""
import json
import os
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[1]
LEVEL = "/Game/Memory/Scenes/U01/L_U01_A"
ROLES = ("paul", "maria", "jason", "jack")
MATERIALS = {
    role: {
        "shirt": f"/Game/Memory/Materials/Characters/MI_CharacterCloth_{role}_shirt",
        "lower": f"/Game/Memory/Materials/Characters/MI_CharacterCloth_{role}_lower",
    }
    for role in ROLES
}


def main():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not levels.load_level(LEVEL):
        raise RuntimeError("无法打开第一单元客厅关卡：" + LEVEL)

    report = {}
    for actor in actors.get_all_level_actors():
        role = next((value for value in ROLES if actor.actor_has_tag("actor:" + value)), None)
        if not role or not actor.actor_has_tag("set:u01a_s1"):
            continue
        applied = {}
        for component in actor.get_components_by_class(unreal.SkeletalMeshComponent):
            for slot, current in enumerate(component.get_materials()):
                path = str(current.get_path_name()) if current else ""
                if "DefaultGarment" not in path:
                    continue
                part = "shirt" if "_Shirt" in path else "lower" if "_Short" in path else None
                if not part:
                    raise RuntimeError("无法识别家庭角色的衣料部位：" + path)
                material_path = MATERIALS[role][part]
                material = unreal.load_asset(material_path)
                if material is None:
                    raise FileNotFoundError("缺少已编译的角色衣料：" + material_path)
                component.set_material(slot, material)
                applied[part] = material_path
        if set(applied) != {"shirt", "lower"}:
            raise RuntimeError(f"角色衣料未完整替换：{role}，已替换={sorted(applied)}")
        report[role] = applied

    if set(report) != set(ROLES):
        raise RuntimeError("客厅家庭角色不齐全：" + ",".join(sorted(report)))
    if not levels.save_current_level():
        raise RuntimeError("第一单元客厅关卡保存失败")
    output = ROOT / "Saved/Opening2090/family-wardrobe.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"level": LEVEL, "roles": report}, indent=2), encoding="utf-8")
    unreal.log_warning("客厅家庭服装材质已接入并保存：" + str(output))


exit_code = 0
try:
    main()
except Exception as exc:  # noqa: BLE001
    unreal.log_error("客厅家庭服装接入失败：" + str(exc))
    exit_code = 1
finally:
    if os.environ.get("WQ_QUIT") == "1":
        unreal.SystemLibrary.execute_console_command(None, "log flush")
        os._exit(exit_code)
