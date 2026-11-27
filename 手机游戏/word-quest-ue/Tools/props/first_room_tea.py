"""Build the Offline Day teacup and teaspoon FBX. Run with Blender --background --python."""
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

ROOT = Path(__file__).resolve().parents[2]
SCAN = ROOT / 'SourceArt/PolyHaven/models/tea_set_01'
OUTPUT = ROOT / 'SourceArt/Props/OfflineDay'
BUFFER_SHA256 = '5ddd90f031a71832842f9030c2f7f0aa07b2c96f3d3cc4aa5cfaa5dbb14aa7b0'


def mesh_object(name, vertices, faces, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def export(name, obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(OUTPUT / (name + '.fbx')), use_selection=True,
                             object_types={'MESH'}, apply_unit_scale=True, add_leaf_bones=False)


def teacup():
    source = Path(os.environ.get('WQ_TEA_SCAN_BUFFER', SCAN / 'tea_set_01.bin'))
    buffer = source.read_bytes()
    if hashlib.sha256(buffer).hexdigest() != BUFFER_SHA256:
        raise ValueError('茶具扫描源文件未检出完整的 LFS 对象或校验不符')
    scan = json.loads((SCAN / 'tea_set_01_2k.gltf').read_text())
    node = next(n for n in scan['nodes'] if n.get('name') == 'tea_set_01_cup_small_02')
    source_mesh = scan['meshes'][node['mesh']]
    primitive, = source_mesh['primitives']
    primitive.pop('material', None)
    # Reuse the original scanned geometry and UVs, centred on the bowl.
    subset = {key: scan[key] for key in ('asset', 'buffers', 'bufferViews', 'accessors')}
    subset.update(meshes=[source_mesh], nodes=[{'mesh': 0, 'name': node['name']}],
                  scenes=[{'nodes': [0]}], scene=0)
    with TemporaryDirectory() as temp:
        files = Path(temp)
        (files / 'tea_set_01.bin').write_bytes(buffer)
        gltf = files / 'cup.gltf'
        gltf.write_text(json.dumps(subset))
        bpy.ops.import_scene.gltf(filepath=str(gltf))
    cup, = bpy.context.selected_objects
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    cup.data.materials.clear()
    cup.data.materials.append(bpy.data.materials.new('Ceramic'))

    # Measured scan cross section: the inner radius at 47 mm is 41.5–41.7 mm.
    # The final ring reaches just inside the ceramic wall, below the rim.
    ring_count = 96
    profile = ((.012, .047), (.033, .047), (.0401, .0471), (.0412, .0475), (.0423, .0481))
    points = [(0., 0., .047)]
    for r, z in profile:
        points.extend((r * math.cos(math.tau*i/ring_count), r * math.sin(math.tau*i/ring_count), z)
                      for i in range(ring_count))
    faces = [(0, 1+i, 1+(i+1)%ring_count) for i in range(ring_count)]
    for row in range(len(profile)-1):
        start = 1+row*ring_count
        for i in range(ring_count):
            current, following = start+i, start+(i+1)%ring_count
            faces.append((current, current+ring_count, following+ring_count, following))
    liquid = mesh_object('Tea', points, faces, bpy.data.materials.new('Tea'))
    liquid.select_set(True)
    bpy.context.view_layer.objects.active = cup
    bpy.ops.object.join()
    export('SM_offline_day_teacup', cup)


def teaspoon():
    # Closed 14 cm model. The spoon bowl narrows to the neck, and the handle
    # flattens to a thin oval cross-section without a hard junction.
    sections = (
        (-.069, .0004, .0039, .0003), (-.066, .005, .0038, .00075),
        (-.059, .010, .0030, .0010), (-.050, .0135, .0028, .0011),
        (-.039, .0145, .0030, .0011), (-.028, .0122, .0041, .0010),
        (-.019, .0065, .0050, .0010), (-.013, .0035, .0057, .00115),
        (.004, .0030, .0052, .0013), (.028, .0042, .0038, .0011),
        (.051, .0051, .0024, .00105), (.064, .0058, .0018, .0010),
        (.068, .0038, .0016, .0008), (.070, .0004, .0016, .0003),
    )
    sides = 24
    vertices = []
    for i, (x, width, z, thickness) in enumerate(sections):
        # In the bowl, both faces curve upwards from the centre to the rim.
        cup_depth = .0038 * max(0., 1-abs(x+.041)/.023) if i < 8 else 0.
        for j in range(sides):
            angle = math.tau*j/sides
            y = math.cos(angle)
            vertices.append((x, width*y, z + cup_depth*y*y + thickness*math.sin(angle)))
    faces = [tuple(reversed(range(sides)))]
    for row in range(len(sections)-1):
        for j in range(sides):
            inner, outer = row*sides, (row+1)*sides
            following = (j+1)%sides
            faces.append((inner+j, inner+following, outer+following, outer+j))
    faces.append(tuple(range(len(vertices)-sides, len(vertices))))
    spoon = mesh_object('Teaspoon', vertices, faces, bpy.data.materials.new('Steel'))
    export('SM_offline_day_teaspoon', spoon)


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    teacup()
    teaspoon()
