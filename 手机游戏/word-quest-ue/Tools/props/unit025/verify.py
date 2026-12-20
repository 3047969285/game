"""Blender -b --factory-startup --python-exit-code 1 -P Tools/props/unit025/verify.py -- OUTPUT/sets/Props"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np


def geometry_stats(mesh):
    """Check each closed connected component's signed volume in metres, independent of its position."""
    positions = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", positions)
    if not np.isfinite(positions).all():
        raise ValueError("顶点坐标含非有限数值")
    xyz = positions.reshape((-1, 3)).astype(np.float64)
    mesh.calc_loop_triangles()
    triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    triangles = triangles.reshape((-1, 3))
    links = np.empty(len(mesh.edges) * 2, dtype=np.int32)
    mesh.edges.foreach_get("vertices", links)
    start, end = links.reshape((-1, 2)).T
    groups = np.arange(len(xyz), dtype=np.int32)
    while True:
        merged = np.minimum(groups[start], groups[end])
        if np.all(groups[start] == groups[end]):
            break
        np.minimum.at(groups, start, merged)
        np.minimum.at(groups, end, merged)
        groups = groups[groups]
    used = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("edge_index", used)
    counts = np.bincount(used, minlength=len(mesh.edges))
    open_parts = np.unique(groups[start[counts != 2]])
    islands = np.unique(groups)
    closed = np.setdiff1d(islands, open_parts)
    p, q, r = (xyz[triangles[:, i]] for i in range(3))
    projected = np.cross(q - p, r - p)
    tetra = np.einsum("ij,ij->i", p, projected) / 6
    volume = np.bincount(groups[triangles[:, 0]], weights=tetra, minlength=len(xyz))
    return {
        "closed": int(len(closed)), "open": int(len(open_parts)),
        "inverted": int(np.count_nonzero(volume[closed] < -1e-10)),
        "projected_upward_m2": float(projected[:, 2].sum() * .5),
    }


def verify(directory):
    sidecar = Path(__file__).with_name("material_slots.json")
    slots = json.loads(sidecar.read_text())
    report = {}
    issues = []
    for name, names in slots.items():
        path = directory / ("SM_" + name + ".fbx")
        meta = json.loads(path.with_suffix(".json").read_text())
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(path), use_image_search=False)
        mesh, = [a for a in bpy.context.selected_objects if a.type == "MESH"]
        imported = [s.material.name.removeprefix("WQ_") for s in mesh.material_slots]
        if sorted(imported) != sorted(names) or not mesh.data.uv_layers:
            raise ValueError("材质或 UV 缺失 " + name)
        if not np.allclose(list(mesh.dimensions), meta["dims"], atol=.001, rtol=0):
            raise ValueError("尺寸与米制原稿不符 " + name)
        result = geometry_stats(mesh.data)
        result["dims"] = list(mesh.dimensions)
        result["tris"] = len(mesh.data.loop_triangles)
        if name in ("moon_surface", "mars_surface", "sand_beach", "sea_water", "crater_rim"):
            if result["projected_upward_m2"] <= 0:
                issues.append((name, "地形朝下"))
        if result["inverted"]:
            issues.append((name, "法线反转"))
        report[name] = result
        print("RW3_CHECK", name, result, flush=True)
    (directory.parent / "fbx-roundtrip.json").write_text(json.dumps(report, indent=1))
    if issues:
        raise RuntimeError(str(issues))
    print("RW3_VALIDATED", len(report), flush=True)


if __name__ == "__main__":
    verify(Path(sys.argv[sys.argv.index("--") + 1]).expanduser().resolve())
