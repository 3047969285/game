"""Shared daylight and real-scale architecture finishes for the reading maps."""

from rw3_art import hero_spec, import_file
from rw3_campus import LAKE_NORMAL

DISTRICT = "/Game/Memory/Seaside/"
SCANS = {
    "tree_small_02_branches": ("tree_small_02", "tree_small_02_branch_diff"),
    "tree_small_02_trunk": ("tree_small_02", "tree_small_02_diff"),
    "tree_small_02_leaves": ("tree_small_02", "tree_small_02_leaves_diff-tree_small_02_leaves_alpha"),
    "painted_wooden_bench": ("painted_wooden_bench", "painted_wooden_bench_diff"),
    "round_wooden_table_01": ("round_wooden_table_01", "round_wooden_table_01_diff"),
}
SITES = {
    "Surrounds10": ("Headlands", "Shoreline", "Greenbelt", "Grove", "Bloom"),
    "District10": ("Arcade", "College", "Corner"),
    "Terrain10": ("Cirque",),
    "Trail10": ("Onward", "Gorge", "Tent"),
    "BootSockets10": ("BootL", "BootR"),
}
PAVING = {
    "Walk": (0.51, 0.47, 0.397),
    "Road": (0.155, 0.162, 0.168),
    "Stone": (0.45, 0.45, 0.424),
    "Loam": (0.092, 0.077, 0.036),
    "Meadow": (0.194, 0.273, 0.125),
    "Chalk": (0.96, 0.894, 0.706),
    "Snow": (0.91, 0.95, 0.978),
    "Dune": (0.74, 0.588, 0.384),
}
# Horizontal and vertical size of the repeating unit, in metres.
JOINTS = {
    "Walk": (0.84, 0.42),
    "Stone": (1.2, 0.32),
    "Brick": (0.245, 0.081),
    "Cream": (0.37, 0.14),
    "Honey": (0.32, 0.115),
    "Granite": (1.08, 0.47),
    "Clay": (0.2, 0.29),
}
DISTANT = """
float2 f = frac(T);
float2 padding = max(fwidth(T), float2(.0005,.0005));
float2 mask = 1. - smoothstep(float2(.352,.23) - padding, float2(.352,.23) + padding, abs(f-.52));
float randomPane = frac(41.53 * frac(dot(floor(T), float2(.06711,.00584))));
float3 pane = lerp(float3(.076,.134,.175),float3(.183,.293,.381),randomPane);
float3 facade = lerp(C, pane, mask.x * mask.y);
float air = smoothstep(6000.,96000.,D);
return lerp(facade*(.68+.16*N.x+.12*N.z),float3(.38,.50,.58),.15+.7*air);
"""
GLAZING = """
float horizon = smoothstep(-.15,.35, -V.z + .035*sin(T.x*1.3+T.y*.36));
float curtain = .90+.08*cos(T.x*19.1)+.05*sin(T.y*6.);
float3 refraction = C*curtain*(.41+.84*horizon);
float edge = pow(1.-abs(dot(V,N)),3.);
return 1.34*refraction+(.07+.28*edge)*float3(.63,.8,.93);
"""
MASONRY = """
float2 tile = T / float2(WIDTH,HEIGHT);
tile.x += .5 * fmod(floor(tile.y),2.);
float2 seam = min(frac(tile), 1.-frac(tile));
float2 footprint = clamp(fwidth(T)/float2(WIDTH,HEIGHT), .0001, 1.);
float2 gap = float2(.006,.005) / float2(WIDTH,HEIGHT);
float2 solid = smoothstep(gap*.5-footprint, gap*.5+footprint, seam);
float weight = 1.-smoothstep(.08,.6,max(footprint.x,footprint.y));
float mixed = frac(dot(floor(tile),float2(.06711,.00584)));
float grain = .5+frac(52.982 * mixed);
float bevel = (.65+.35*solid.x*solid.y) * (.87+.13*grain);
base *= lerp(.976,bevel,weight);
"""


def surface_code(name):
    key = name.split("_", 1)[1]
    if name.startswith("Terrain_"):
        snow = "1." if key == "Alpine" else "0."
        return """
float side = abs(N.z);
float3 key = normalize(float3(-.81,-.34,.64));
float sun = saturate(dot(N,key));
float stone = saturate(pow(max(.001,rockTexture.r),.54)*1.27);
float3 rock = lerp(float3(.076,.115,.158),float3(.38,.391,.4),stone);
float slope = smoothstep(.817,.949,side+.19*(stone-.5));
float3 cap = lerp(rock,C*(.73+.30*stone),slope);
float3 face = cap*(.42+.92*sun)+float3(.019,.038,.086);
float3 pine = lerp(rock,float3(.128,.215,.117)*(.76+.48*stone),slope);
float3 base = lerp(pine*(.52+.81*sun),face,SNOW);
return lerp(base,float3(.493,.618,.765),smoothstep(2100.,51000.,D)*.69);
""".replace("SNOW", snow)
    if key.startswith("Far"):
        return DISTANT
    if key.startswith(("RidgeB", "RidgeP", "RidgeC", "Haze")) or key == "Needles":
        return "return C*(.89+.11*N.z+.085*N.x+.04*N.y+.02*sin(T.x*8.+T.y*14.));"
    if key in ("Sky", "Mist", "Depth", "Clear"):
        return GLAZING
    if key == "Opal":
        return "return C*1.98;"
    if key.startswith("Canopy") or key in ("Stem", "Lily", "Rose", "Cloud", "Bark"):
        return """
float lit = saturate(dot(N,float3(-.46,-.54,.7)));
float scatter = .79 + .37*lit + .25*abs(N.z);
float air = smoothstep(2400.,17200.,D);
return lerp((C+float3(.016,.024,.011))*scatter, float3(.25,.38,.45),air*.63);
"""
    texture = "float3 base = C;\n"
    if key in JOINTS:
        w, h = JOINTS[key]
        texture += MASONRY.replace("WIDTH", str(w)).replace("HEIGHT", str(h))
    if key in ("Oak", "Walnut"):
        texture += "base *= .93+.08*cos(147.*T.y+2.*cos(T.x*4.+6.*T.y));\n"
    if key in PAVING:
        texture += """
float mottle = .5+.25*sin(T.x*1.82+3.*sin(T.y*1.62))+.25*cos(T.y*.71+T.x*1.3);
base *= (.86+.24*mottle)*(.31+1.32*pow(saturate(albedo),.56));
"""
        if key == "Meadow":
            texture += "base *= float3(1.25,1.08,1.34) * (1.+.19*sin(T.x*.74+sin(T.y*1.2)));\n"
        if key == "Road":
            texture += "base *= 1.53;\n"
    else:
        texture += "base *= 1.52;\n"
    return (
        texture
        + """
float light = saturate(dot(N,float3(-.46,-.54,.7)));
float air = smoothstep(2200.,34000.,D);
return lerp(base * (.43+.26*light+.115*max(N.z,0.)),float3(.42,.52,.59),air*.64);
"""
    )


class Graph:
    def __init__(self, u, key):
        self.u, self.name, self.mel = u, key, u.MaterialEditingLibrary
        ref = DISTRICT + key
        if u.EditorAssetLibrary.does_asset_exist(ref):
            self.mat = u.load_asset(ref)
            self.mel.delete_all_material_expressions(self.mat)
        else:
            tools = u.AssetToolsHelpers.get_asset_tools()
            self.mat = tools.create_asset(key, DISTRICT.rstrip("/"), u.Material, u.MaterialFactoryNew())
        if not self.mat:
            raise RuntimeError(ref)

    def node(self, cls, x, y, **properties):
        result = self.mel.create_material_expression(self.mat, getattr(self.u, "MaterialExpression" + cls), x, y)
        for key, value in properties.items():
            result.set_editor_property(key, value)
        return result

    def link(self, src, dest, socket="", output=""):
        if isinstance(dest, str):
            prop = getattr(self.u.MaterialProperty, "MP_" + dest)
            connected = self.mel.connect_material_property(src, output, prop)
        else:
            connected = self.mel.connect_material_expressions(src, output, dest, socket)
        if not connected:
            raise RuntimeError(f"街景材质未接入 {self.name} {dest} {socket}")

    def save(self, fill):
        exposure = self.node("EyeAdaptationInverse", -240, 330)
        self.link(fill, exposure, str(self.mel.get_material_expression_input_names(exposure)[0]))
        self.link(exposure, "EMISSIVE_COLOR")
        if "-nullrhi" not in self.u.SystemLibrary.get_command_line().lower():
            self.mel.recompile_material(self.mat)
        if not self.u.EditorAssetLibrary.save_loaded_asset(self.mat, False):
            raise RuntimeError("无法保存 " + self.name)
        return self.mat

    def sky(self):
        u = self.u
        self.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        self.mat.set_editor_property("two_sided", True)
        self.mat.set_editor_property("is_sky", True)
        tex = u.load_asset("/Game/PolyHaven/HDRI/kloofendal_overcast_4k")
        cube = self.node("TextureSampleParameterCube", -1140, 290, parameter_name="Air", texture=tex)
        view = self.node("CameraVectorWS", -1780, 400)
        offset = self.node("Constant3Vector", -1780, 150, constant=u.LinearColor(0.0, 0.0, 0.24, 1.0))
        sub = self.node("Subtract", -1460, 270)
        self.link(offset, sub, "A")
        self.link(view, sub, "B")
        self.link(sub, cube, "UVs")
        code = """
float height = max(0.,-V.z);
float2 pos = V.xy * 3.4 / (.08+height);
float result = 0.;
float amp = .55;
for (int octave=0; octave<5; ++octave) {
    float2 cell = floor(pos);
    float2 f = frac(pos);
    f = f*f*(3.-2.*f);
    float4 n = dot(cell,float2(1.,113.)) + float4(0.,1.,113.,114.);
    float4 r = frac(sin(n)*43458.544);
    result += amp * lerp(lerp(r.x,r.y,f.x),lerp(r.z,r.w,f.x),f.y);
    pos = float2(pos.x*1.76-pos.y, pos.x+pos.y*1.76);
    amp *= .5;
}
float cloud = smoothstep(.38,.71,result+.036*log2(clamp(C.g,.25,4.)));
float3 tint = lerp(float3(.88,1.,1.16),float3(.105,.378,.864),pow(saturate(height*1.98),.64));
return lerp(tint, float3(1.19,1.25,1.35),cloud*smoothstep(.045,.2,height));
"""
        fill = self.expression(code, {"V": view, "C": cube})
        return self.save(fill)

    def scanned(self, model, texture):
        # Preserve the capture's UVs and leaf silhouette. Lift the indirect light in open shade.
        u = self.u
        sample = u.load_asset(f"/Game/PolyHaven/Models/{model}/{model}_2k/Textures/{texture}")
        if not sample:
            raise FileNotFoundError(texture)
        leaf = "_alpha" in texture
        self.mat.set_editor_property("used_with_nanite", True)
        self.mat.set_editor_property("two_sided", True)
        diffuse = self.node("TextureSample", -1310, 140, texture=sample)
        if leaf:
            self.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
            self.link(diffuse, "OPACITY_MASK", output="A")
        self.link(diffuse, "BASE_COLOR", output="RGB")
        self.link(self.node("Constant", -445, -133, r=0.78), "ROUGHNESS")
        code = """
float indirect = .42+.25*max(0.,N.z)+.17*max(0.,-N.y);
float3 bounce = pow(saturate(C.rgb),float3(.8,.8,.8))*indirect;
"""
        if leaf:
            code += "return bounce*float3(.86,1.18,.75)+float3(.013,.029,.008);"
        else:
            code += "return bounce*float3(1.,.986,.94)+float3(.008,.005,.004);"
        return self.save(self.expression(code, {"C": diffuse, "N": self.node("PixelNormalWS", -1280, 570)}))

    def water(self):
        # Use the lake's original wind-driven surface normal as the reflection direction.
        u = self.u
        position = self.node("WorldPosition", -1830, 60)
        time = self.node("Time", -1750, 300)
        wave = self.expression(LAKE_NORMAL, {"LocationCm": position, "PhaseTime": time})
        self.mat.set_editor_property("tangent_space_normal", False)
        self.link(wave, "NORMAL")
        self.link(
            self.node("Constant3Vector", -710, -280, constant=u.LinearColor(0.023, 0.084, 0.091, 1.0)), "BASE_COLOR"
        )
        self.link(self.node("Constant", -434, -120, r=0.29), "ROUGHNESS")
        code = """
float grazing = saturate(1.-abs(dot(N,V)));
float3 horizon = float3(.348,.564,.715);
float3 green = float3(.025,.145,.151);
float ripple = 1. + 2.5*N.y + 2.2*N.x;
return lerp(green,horizon,.87*pow(grazing,8.))*ripple;
"""
        return self.save(self.expression(code, {"V": self.node("CameraVectorWS", -1210, 740), "N": wave}))

    def expression(self, code, sources):
        inputs = []
        for key in sources:
            pin = self.u.CustomInput()
            pin.set_editor_property("input_name", key)
            inputs.append(pin)
        custom = self.node("Custom", -488, 440, inputs=inputs, code=code, description=self.name)
        for key, node in sources.items():
            self.link(node, custom, key, "RGB" if node.get_class().get_name().endswith("Cube") else "")
        return custom

    def pavement(self, key):
        name = {"Meadow": "leafy_grass", "Loam": "forest_ground_04", "Road": "asphalt_02", "Snow": "snow_02"}.get(
            key, "concrete_floor_02"
        )
        diffuse = self.u.load_asset(f"/Game/PolyHaven/Textures/{name}/{name}_diffuse_2k")
        if not diffuse:
            raise FileNotFoundError(name)
        pos = self.node("WorldPosition", -2310, 930)
        xy = self.node("ComponentMask", -2060, 930, r=True, g=True, b=False, a=False)
        meters = self.node("Multiply", -1810, 930, const_b=0.01)
        tiled = self.node("Multiply", -1560, 930, const_b=0.26)
        sample = self.node("TextureSample", -1280, 1000, texture=diffuse)
        self.link(pos, xy)
        self.link(xy, meters, "A")
        self.link(meters, tiled, "A")
        self.link(tiled, sample, "UVs")
        return meters, sample

    def finish(self, spec):
        u = self.u
        key = self.name.split("_", 1)[1]
        if self.name.startswith("Thermal_"):
            self.mat.set_editor_property("used_with_skeletal_mesh", True)
            self.mat.set_editor_property("two_sided", True)
        if key == "Clear":
            self.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
            self.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
            self.link(self.node("Constant", -320, 40, r=0.14), "OPACITY")
        if key in ("Clear", "Lily", "Rose", "Cloud", "Stem") or key.startswith(("Canopy", "Ridge")):
            self.mat.set_editor_property("two_sided", True)
        color = self.node("Constant3Vector", -1460, 0, constant=u.LinearColor(*spec["base_color"], 1.0))
        sources = {
            "C": color,
            "V": self.node("CameraVectorWS", -1340, 270),
            "N": self.node("PixelNormalWS", -1270, 460),
            "D": self.node("PixelDepth", -1370, 670),
        }
        if key in PAVING:
            sources["T"], sources["albedo"] = self.pavement(key)
        else:
            sources["T"] = self.node("TextureCoordinate", -980, 890)
        if self.name.startswith("Terrain_"):
            rock = u.load_asset("/Game/PolyHaven/Textures/rocky_terrain_02/rocky_terrain_02_diffuse_2k")
            if not rock:
                raise FileNotFoundError("rocky_terrain_02")
            sources["rockTexture"] = self.node("TextureSample", -1460, 1160, texture=rock)
        surface = self.expression(surface_code(self.name), sources)
        if key != "Clear":
            weight = 0.32 if not key.startswith(("Far", "Ridge", "Haze")) else 0.055
            base = self.node("Multiply", -540, -185, const_b=weight)
            self.link(color, base, "A")
            self.link(base, "BASE_COLOR")
            for i, field in enumerate(("metallic", "roughness")):
                self.link(self.node("Constant", -450, -38 + 109 * i, r=float(spec[field])), field.upper())
        return self.save(surface)


def import_collection(u, base, group):
    folder = base / group
    specs = hero_spec(folder)
    if group == "Surrounds10":
        Graph(u, "M_BaySky").sky()
        Graph(u, "M_BayWater").water()
        for name, (model, texture) in SCANS.items():
            Graph(u, "Bay_" + name).scanned(model, texture)
        specs.update({"Bay_" + k: {"base_color": v, "roughness": 0.79, "metallic": 0.0} for k, v in PAVING.items()})
    if group == "BootSockets10":
        layers = {"Ink": (0.038, 0.068, 0.106), "Copper": (0.643, 0.173, 0.051), "Glacier": (0.091, 0.264, 0.354)}
        for name, color in layers.items():
            specs["Thermal_" + name] = {"base_color": color, "roughness": 0.86, "metallic": 0.0}
    materials = {k: Graph(u, k).finish(v) for k, v in specs.items()}
    for stem in SITES[group]:
        source = folder / f"SM_RW3_{stem}.fbx"
        mesh, _ = import_file(u, source, DISTRICT.rstrip("/"))
        slots = list(mesh.get_editor_property("static_materials"))
        names = [str(s.material_slot_name).split(".")[0] for s in slots]
        if not names or set(names) - materials.keys() or len(names) != len(set(names)):
            raise ValueError(f"外景材质未全部映射 {stem} {names}")
        for slot, name in zip(slots, names):
            slot.set_editor_property("material_interface", materials[name])
        mesh.set_editor_property("static_materials", slots)
        if group in ("District10", "Trail10"):
            body = mesh.get_editor_property("body_setup")
            if not body:
                raise ValueError("建筑没有碰撞体 " + stem)
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
            raise RuntimeError("外景导入失败 " + stem)
        u.log(f"RW3_COAST_ASSET {stem} {mesh.get_bounds()} {len(slots)} slots")
