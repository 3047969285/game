"""Blender 4.5. Unit 2 / 5 self-authored mesh library. Input dimensions in metres."""
import json
import math
import random
import os
from pathlib import Path
from math import cos, sin, pi, tau
import bpy
import bmesh
from mathutils import Vector

OUT = Path(os.environ["RW3_PROP_OUTPUT"]).resolve()
OUT.mkdir(exist_ok=True)
RNG = random.Random(205)
MATERIALS = {
    'oak':'a2744a', 'wood':'573628', 'rope':'ceb078', 'red':'b52827', 'brass':'dba946',
    'iron':'313442', 'steel':'8c9293', 'chrome':'cdd2d4', 'ebony':'1c1d21', 'screen':'5cabc5',
    'ink':'233a52', 'white':'ece8de', 'linen':'cfbea1', 'wine':'742a36', 'glow':'fff2cc',
    'sea':'2a5a72', 'plaster':'bfae8d', 'sand':'c4a67f', 'stone':'706861', 'lunar':'6c6c72',
    'rust':'a4523a', 'brick':'84574b', 'blue':'30618c', 'glass':'79979e', 'green':'4f704e',
    'leather':'633828', 'leaf':'678556', 'amber':'dc9142', 'rubber':'1b1a19', 'teal':'3a6e69',
}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
for key, rgb in MATERIALS.items():
    m = bpy.data.materials.new("WQ_"+key)
    m.diffuse_color = tuple((int(rgb[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    m.metallic = .78 if key in ('iron','brass','steel','chrome') else .03
    m.roughness = .38 if m.metallic>.1 else .64
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = m.diffuse_color
    bsdf.inputs["Metallic"].default_value = m.metallic
    bsdf.inputs["Roughness"].default_value = m.roughness


class Mesh:
    def __init__(self):
        self.xyz = []
        self.faces = []
        self.slots = []
        self.mats = {}
        self.smooth = []
        self.ground_faces = 0
        self.closed_ranges = []

    def patch(self, rows, mat, *, loop=True, close=True, smooth=False):
        """Join cross-sections with quads. Optional caps close a solid."""
        n = len(rows[0])
        start = len(self.xyz)
        before = len(self.faces)
        for row in rows:
            self.xyz.extend(row)
        for i in range(len(rows)-1):
            off = start + i*n
            for j in range(n if loop else n-1):
                k = off+(j+1)%n
                self.faces.append((off+j,k,k+n,off+j+n))
        if not loop and not close:
            self.ground_faces = len(self.faces)
        if smooth:
            self.smooth.extend(range(before,len(self.faces)))
        if close:
            self.faces.append(tuple(reversed(range(start,start+n))))
            self.faces.append(tuple(range(len(self.xyz)-n,len(self.xyz))))
            self.closed_ranges.append((before, len(self.faces)))
        self.slots.extend([self.mats.setdefault(mat,len(self.mats))]*(len(self.faces)-before))

    def box(self, mat, at, dims, angle=0):
        x,y,z = at
        a,b,h = [v*.5 for v in dims]
        corners = [(-a,-b),(a,-b),(a,b),(-a,b)]
        self.patch([[(x+i*cos(angle)-j*sin(angle),y+i*sin(angle)+j*cos(angle),t)
                     for i,j in corners] for t in (z-h,z+h)],mat)

    def tube(self, mat, a, b, r, r2=None, n=16):
        a,b = Vector(a), Vector(b)
        axis = (b-a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        ring = [u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        self.patch([[p+t*d for d in ring] for p,t in [(a,r),(b,r if r2 is None else r2)]],
                   mat,smooth=n>9)

    def lathe(self, mat, center, profile, n=48, axial=(0,0,1), smooth=True):
        axis = Vector(axial).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        ring = [u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        rows = [[Vector(center)+axis*z+r*d for d in ring] for z,r in profile]
        self.patch(rows,mat,smooth=smooth)

    def oval(self, mat, pos, radii, rough=0, n=18):
        x,y,z = pos
        a,b,h = radii
        rows = []
        for j in range(n//2+1):
            p = (j/(n//2)-.5)*(pi-.04)
            row = []
            for i in range(n):
                d = 1+RNG.uniform(-rough,rough)
                row.append((x+a*cos(p)*cos(tau*i/n)*d,y+b*cos(p)*sin(tau*i/n)*d,z+h*sin(p)*d))
            rows.append(row)
        self.patch(rows,mat,smooth=True)

    def ring(self,mat,center,radius,thick,axis=(0,0,1),n=56):
        axis = Vector(axis).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        center = Vector(center)
        rows = []
        for i in range(n+1):
            d = u*cos(tau*i/n)+v*sin(tau*i/n)
            rows.append([center+d*(radius+thick*cos(tau*j/10))+axis*(thick*sin(tau*j/10))
                         for j in range(10)])
        self.patch(rows,mat,close=False,smooth=True)

    def export(self, name, bevel=.003):
        key = "SM_"+name
        data = bpy.data.meshes.new(key)
        data.from_pydata(self.xyz, [], self.faces)
        for mat in self.mats:
            data.materials.append(bpy.data.materials["WQ_"+mat])
        data.polygons.foreach_set('material_index',self.slots)
        for i in self.smooth:
            data.polygons[i].use_smooth = True
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
        # Recalculation cannot infer the outward side of an open heightfield.
        # Keep disconnected rocks closed; orient only the topographic grid.
        bm.normal_update()
        # Disconnected, irregular and very thin closed pieces can individually
        # be flipped by Blender. Test signed volume relative to each piece.
        for start, end in self.closed_ranges:
            faces = bm.faces[start:end]
            origin = faces[0].verts[0].co
            volume = sum(f.calc_area() * f.normal.dot(f.calc_center_median() - origin) for f in faces)
            if volume < 0:
                bmesh.ops.reverse_faces(bm, faces=faces)
        if self.ground_faces:
            for face in bm.faces[:self.ground_faces]:
                if face.normal.z < 0:
                    face.normal_flip()
        bm.to_mesh(data)
        bm.free()
        obj = bpy.data.objects.new(key,data)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        if bevel:
            mod = obj.modifiers.new('machined_edges','BEVEL')
            mod.limit_method = 'ANGLE'
            mod.angle_limit = math.radians(39)
            mod.width = bevel
            mod.segments = 2
            mod.harden_normals = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
        uv = data.uv_layers.new(name="Surface")
        for f in data.polygons:
            i = max(range(3), key=lambda a:abs(f.normal[a]))
            for l in f.loop_indices:
                co = data.vertices[data.loops[l].vertex_index].co
                uv.data[l].uv = (co[(i+1)%3],co[(i+2)%3])
        bpy.context.view_layer.update()
        result = bpy.ops.export_scene.fbx(filepath=str(OUT/(key+'.fbx')),use_selection=True,
                  apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Z',
                  axis_up='Y',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='STRIP')
        assert 'FINISHED' in result
        stats = dict(slots=list(self.mats),dims=list(obj.dimensions),
                     tris=sum(len(p.vertices)-2 for p in data.polygons))
        print("BUILT", key, json.dumps(stats), flush=True)
        (OUT/(key+'.json')).write_text(json.dumps(stats))
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(data)


def solar(g,x,y,z,w,d,n=7,m=4):
    g.box("chrome",(x,y,z),(w,d,.048))
    for i in range(n):
        for j in range(m):
            at = (x+w*((i+.5)/n-.5),y+d*((j+.5)/m-.5),z+.028)
            g.box("ink",at,(w/n*.962,d/m*.932,.012))
    for i in range(1,n,3):
        g.box("steel",(x+w*(i/n-.5),y,z+.038),(.012,d,.008))


def dish(g,center,r,axis=(0,0,1)):
    axis = Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    center = Vector(center)
    g.lathe('white',center,[(r*(.36*(i/15)**2),r*i/15) for i in range(1,16)]+
            [(r*(.36*(i/15)**2-.042),r*i/15) for i in range(15,0,-1)],48,axis)
    focus = center+axis*(r*.82)
    for i in range(12):
        d = u*cos(tau*i/12)+v*sin(tau*i/12)
        g.tube("steel",center-axis*(.07*r),center+d*r+axis*(.325*r),.013*r,n=8)
        if i%3==0:
            g.tube("iron",center+d*r+axis*(.34*r),focus,.013*r,n=8)
    g.tube("brass",focus,focus+axis*(.13*r),r*.09,n=24)
    g.ring("steel",center+axis*(.34*r),r,.014*r,axis)


def rover(name):
    g = Mesh()
    g.box('brass',(0,0,.382),(.72,1.02,.265))
    for i in range(7):
        g.box("chrome",(-.297+.099*i,0,.524),(.094,.985,.033))
    for sx in (-1,1):
        solar(g,.618*sx,0,.53,.516,.98,4,7)
        for z in (.34,.42):
            g.tube('steel',(sx*.354,-.45,z),(sx*.354,.45,z),.014)
        for y in (-.56,0,.56):
            x = .457*sx
            g.tube('chrome',(.28*sx,y*.62,.408),(x,y,.14),.021)
            g.tube('steel',(.32*sx,y*.68,.268),(x,y,.14),.016)
            g.tube('rubber',(x-.072,y,.14),(x+.072,y,.14),.134,n=36)
            for side in (-1,1):
                g.tube('steel',(x+.07*side,y,.14),(x+.08*side,y,.14),.104,n=28)
                g.tube('brass',(x+.08*side,y,.14),(x+.093*side,y,.14),.058)
            for i in range(16):
                v = Vector((0,cos(tau*i/16),sin(tau*i/16)))*.134
                g.tube('chrome',Vector((x-.065,y,.14))+v,Vector((x+.065,y,.14))+v,.006,n=6)
    g.lathe("steel",(0,-.35,.54),[(0,.09),(.07,.09),(.08,.042),(.414,.042)])
    g.box('white',(0,-.35,.99),(.345,.146,.112))
    for x in (-.113,0,.113):
        g.tube("ebony",(x,-.405,.99),(x,-.45,.99),.042,n=24)
        g.tube("blue",(x,-.45,.99),(x,-.455,.99),.027,n=24)
    g.tube("steel",(0,.35,.51),(0,.35,.7),.021)
    dish(g,(0,.35,.7),.16,(.4,.4,.8))
    if name=='mars_rover':
        for sx in (-1,1):
            solar(g,sx*.41,.72,.51,.79,.44)
        g.tube('white',(.3,.29,.5),(.3,.29,1.27),.017)
    g.export(name,.002)


def lander():
    g = Mesh()
    g.tube("brass",(0,0,.43),(0,0,1.22),1,n=8)
    g.tube("iron",(0,0,.4),(0,0,.47),1.02,n=8)
    g.tube("white",(0,0,1.2),(0,0,1.29),1.022,n=8)
    for sx in (-1,1):
        for sy in (-1,1):
            foot = (sx*1.245,sy*1.245,.075)
            g.tube("steel",(sx*.64,sy*.64,1.2),foot,.046)
            g.tube("white",(sx*.64,sy*.64,1.2),(sx*.94,sy*.94,.638),.075)
            for x,y in ((.83,.18),(.18,.83)):
                g.tube("chrome",(sx*x,sy*y,.481),foot,.026)
            g.tube("brass",(foot[0],foot[1],0),foot,.219,.129,32)
            g.oval("steel",(sx*.435,sy*.435,1.33),(.24,.24,.19))
        solar(g,sx*1.4,0,1.14,.945,1.46)
        g.tube('chrome',(sx*.68,0,1.1),(sx*1.65,0,1.1),.042)
        g.box('white',(sx*.419,-.829,.846),(.41,.123,.437),sx*.38)
        g.tube('iron',(sx*.544,-.9,.773),(sx*.544,-1.02,.773),.051)
    for i in range(16):
        a = tau*i/16
        g.tube('chrome',(.876*cos(a),.876*sin(a),.43),(.941*cos(a),.941*sin(a),1.26),.012,n=8)
    g.box("white",(0,-.3,1.543),(.42,.29,.44))
    g.box("ebony",(0,-.45,1.55),(.31,.025,.24))
    g.tube("chrome",(0,.25,1.25),(0,.25,1.81),.046)
    dish(g,(0,.25,1.77),.46,(-.4,-.62,.68))
    g.export("lunar_lander")


def orbital():
    for name in ('chang_e1_orbiter','mars_orbiter','relay_satellite','luna_3_probe','apollo_capsule'):
        g = Mesh()
        if name=='apollo_capsule':
            g.lathe('chrome',(0,0,0),[(0,1.76),(.16,1.92),(.38,1.93),(2.86,.57),(3,.56)])
            g.tube('iron',(0,0,0),(0,0,.16),1.9,n=56)
            for i in range(8):
                x,y=cos(tau*i/8),sin(tau*i/8)
                g.tube('steel',(x*1.927,y*1.927,.4),(x*.57,y*.57,2.86),.026,n=8)
                g.tube('ebony',(x*.91,y*.91,2.2),(x*1.01,y*1.01,2.26),.17,n=24)
            g.ring("steel",(0,0,3.04),.481,.078)
        elif name=='luna_3_probe':
            g.lathe('steel',(0,0,0),[(0,.2),(.18,.49),(.27,.55),(1.16,.55),(1.45,.32),(1.5,.12)])
            for i in range(18):
                x,y=cos(tau*i/18),sin(tau*i/18)
                g.tube('ink',(x*.514,y*.514,.33),(x*.514,y*.514,1.14),.087,n=8)
                if i%3==0:
                    g.tube('chrome',(x*.42,y*.42,1.24),(x*.93,y*.93,1.7),.011,n=8)
            for z in (.29,1.12):
                g.ring('chrome',(0,0,z),.56,.047)
        else:
            g.box('brass',(0,0,.71),(1.38,1.34,1.42))
            g.box('white',(0,0,1.43),(1.4,1.36,.1))
            for sx in (-1,1):
                g.tube('steel',(sx*.585,0,.71),(sx*2.97,0,.71),.069)
                solar(g,sx*2.19,0,.748,2.44,1.495,12,7)
                for z in (.35,.96):
                    g.box('white',(sx*.34,-.683,z),(.57,.09,.48))
            g.tube("chrome",(0,0,1.42),(0,0,1.8),.1)
            dish(g,(0,0,1.8),1.275 if name=='relay_satellite' else .69,(.14,-.73,.96))
        g.export(name)


def rocket(name):
    g = Mesh()
    heavy = name=="heavy_rocket"
    r = 2.5 if heavy else 1.675
    h = 60 if heavy else 58
    nose = [(0,r*.84),(.8,r),(h*.779,r),(h*.807,r*1.09),(h*.862,r*1.09),
            (h*.921,1.0*r),(h*.956,.81*r),(h*.984,.465*r),(h,.06)]
    g.lathe("white",(0,0,0),nose,64)
    for z in (.91,h*.33,h*.548,h*.55,h*.77):
        g.ring('steel',(0,0,z),r,.042)
    for z,color in ((3,'ink'),(h*.334,'red'),(h*.752,'blue'),(h*.84,'red')):
        g.tube(color,(0,0,z),(0,0,z+.39),r*(1.096 if z>h*.78 else 1.005),n=64)
    for i in range(4):
        a = (i+.5)*tau/4
        x,y = cos(a),sin(a)
        b = r*(.62 if heavy else .63)
        axis = ((r+b)*x,(r+b)*y,0)
        g.lathe('white',axis,[(.6,b*.74),(1.1,b),(23,b),(25,b*.87),(27,b*.48),(28,.063)])
        for z,color in ((1.22,'ink'),(2.71,'blue'),(22.4,'red')):
            g.tube(color,(axis[0],axis[1],z),(axis[0],axis[1],z+.46),b*1.004,n=40)
        g.tube("iron",axis,(axis[0],axis[1],.9),b*.66,b*.41,40)
        g.tube("steel",(x*r,y*r,1.0),(x*r,y*r,h*.765),.078)
        g.tube("steel",(axis[0]+x*b,axis[1]+y*b,1.1),(axis[0]+x*b,axis[1]+y*b,21),.045)
        g.tube("ebony",(x*r*.59,y*r*.59,0),(x*r*.59,y*r*.59,.96),.47,.29,24)
    for i in range(10):
        a=i*tau/10
        g.tube("steel",(r*cos(a),r*sin(a),h*.543),(r*cos(a),r*sin(a),h*.552),.052)
    g.export(name,.012)


def tower():
    g = Mesh()
    for x in (-4.6,4.6):
        for y in (-3.5,3.5):
            g.tube("steel",(x,y,0),(x,y,59.2),.28,n=8)
            g.tube("red",(x,y,59.2),(x,y,61.4),.103,.046)
    for level in range(10):
        z = level*5.9
        g.box("steel",(0,0,z+.19),(9.7,7.5,.38))
        g.box("white",(-2,0,z+2.96),(3.94,3.86,5.9))
        for side in (-1,1):
            y = side*3.5
            x = side*4.6
            for k in (-1,1):
                g.tube("red",(4.6*k,y,z),(-4.6*k,y,z+5.9),.093,n=8)
                g.tube("chrome",(x,3.5*k,z),(x,-3.5*k,z+5.9),.112,n=8)
            g.tube("red",(-4.6,y,z+1.4),(4.6,y,z+1.4),.044,n=8)
            for k in range(-4,5):
                g.tube("red",(k,y,z+.28),(k,y,z+1.4),.031,n=6)
        if level%2:
            g.box("white",(6.2,0,z+.32),(3.8,6,.52))
            for j in (-2.8,2.8):
                g.tube("red",(4.5,j,z+3.6),(8,j,z+.43),.128)
    g.box("white",(0,0,59),(10.5,8.5,.6))
    g.tube("red",(-4,0,59),(15,0,59),.22,n=8)
    g.tube("steel",(14.4,0,59),(14.4,0,54.3),.042,n=8)
    g.export("launch_tower",.03)


def main_space():
    rover("lunar_rover")
    rover("mars_rover")
    lander()
    orbital()
    rocket('rocket')
    rocket('heavy_rocket')
    tower()
