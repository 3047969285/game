"""Build an open, quarter-bound book for Paul. Run in background Blender."""
import math
from pathlib import Path

import bpy

OUTPUT = Path(__file__).resolve().parents[2] / 'SourceArt/Props/OfflineDay/SM_offline_day_reading_book.fbx'


def object_mesh(name, vertices, faces, material_ids, materials, textured=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for mat in materials:
        mesh.materials.append(mat)
    for poly, index in zip(mesh.polygons, material_ids, strict=True):
        poly.material_index = index
        poly.use_smooth = index == 1
    if textured:
        uv = mesh.uv_layers.new(name='Print')
        for loop in mesh.loops:
            x, y, _ = vertices[loop.vertex_index]
            uv.data[loop.index].uv = (.5-x/.278, .5+y/.202)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def page_block(side, materials):
    nx, ny = 30, 24
    points = []
    edges = []
    for depth in (0., .015):
        for j in range(ny+1):
            v = j/ny
            y = (v-.5)*.202
            for i in range(nx+1):
                t = i/nx
                x = side*(.001+t*.138)
                curl = .011*math.sin(math.pi*t)**.9 + .009*t**3
                curl += .003*(2*v-1)**2*t + .002*math.sin(8.*t-2.*v)*t
                points.append((x,y,curl-depth))

    stride = nx+1
    layer = (nx+1)*(ny+1)
    faces, ids = [], []
    def add(face, material):
        faces.append(tuple(face if side>0 else reversed(face)))
        ids.append(material)
    for j in range(ny):
        for i in range(nx):
            p = j*stride+i
            corners = (p,p+1,p+stride+1,p+stride)
            add(corners, 1)
            add(tuple(p+layer for p in reversed(corners)), 0)
    edges.extend(range(stride))
    edges.extend(j*stride+nx for j in range(1,ny+1))
    edges.extend(ny*stride+i for i in range(nx-1,-1,-1))
    edges.extend(j*stride for j in range(ny-1,0,-1))
    for p,q in zip(edges, edges[1:]+edges[:1]):
        add((q,p,p+layer,q+layer), 2)
    return object_mesh(f'PageBlock{side}',points,faces,ids,materials,textured=True)


def cover(side, materials):
    bpy.ops.mesh.primitive_cube_add(size=1., location=(.0715*side,0,-.016))
    obj=bpy.context.object
    obj.name=f'Cover{side}'
    obj.dimensions=(.145,.21,.0052)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(materials[0])
    bevel=obj.modifiers.new('Rounded board corners','BEVEL')
    bevel.width=.0023
    bevel.segments=3
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    return obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='METRIC'
    materials=[bpy.data.materials.new(n) for n in ('Binding','Print','PaperEdges')]
    parts=[p for side in (-1,1) for p in (page_block(side,materials),cover(side,materials))]
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]
    bpy.ops.object.join()
    final=bpy.context.object
    bpy.context.scene.cursor.location=(0,0,0)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    final.name='SM_offline_day_reading_book'
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(OUTPUT),use_selection=True,object_types={'MESH'},
                             apply_unit_scale=True,mesh_smooth_type='FACE',
                             add_leaf_bones=False,axis_forward='-Y',axis_up='Z')
    print('WQ_OPEN_BOOK_FBX',OUTPUT,flush=True)


if __name__=='__main__':
    main()
