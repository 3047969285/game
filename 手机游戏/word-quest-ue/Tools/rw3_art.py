"""Import local, UV-mapped models into a separate playable book. No source images in the game."""
import json
import math

HERO_ROOT = "/Game/Memory/Portraits"
PROP_ROOT = "/Game/Memory/Props/Unit025"
HEROES = {"male": "Me2026", "female": "Lin"}
HAIR_SUFFIXES = ("_Hair", "_Burgundy", "_Garnet", "_Merlot")
BURGUNDY_SURFACES = ("Lin_Burgundy", "Lin_Garnet", "Lin_Merlot")
EYE_SURFACES = ("Lin_Iris_L", "Lin_Iris_R", "M_Me2026_Iris", "M_Me2026_Pupil", "M_Me2026_Sclera")
LIN_SKIN = ("Lin_Skin", "Lin_Face", "Lin_Lips")
SKIN_SURFACES = (*LIN_SKIN, "M_Me2026_Skin")
ATLAS_INPUT = {
    **dict.fromkeys(SKIN_SURFACES, "SkinUV"),
    **dict.fromkeys(EYE_SURFACES, "EyeUV"),
    **dict.fromkeys(BURGUNDY_SURFACES, "HairUV"),
}
PORTRAIT_MAPS = ("_Skin.png", "_Face.png", "_Eye_L.png", "_Eye_R.png", "_Iris.png", "_Hair.png", "_Silk.png")


def fix_scanned_furniture(u):
    """Keep each scan's PBR maps. A project-local GLTF parent can compile the Nanite permutation."""
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    base = "/Game/Memory/Materials/Scans/"
    master = base + "M_RW3_Scan"
    if not eal.does_asset_exist(master):
        mat = eal.duplicate_asset("/InterchangeAssets/gltf/M_Default", master)
        if not mat:
            raise RuntimeError("无法为扫描件创建独立母材质")
        mat.set_editor_property("used_with_nanite", True)
        if not eal.save_loaded_asset(mat, False):
            raise RuntimeError(master)
    mat = u.load_asset(master)
    if not mat.get_editor_property("used_with_nanite"):
        raise RuntimeError("扫描件母材质缺少 Nanite 着色器")
    instances = {}
    for mode in ("Opaque", "Mask"):
        name = "MI_Default_" + mode + "_DS"
        original = "/InterchangeAssets/gltf/MaterialInstances/" + name
        path = base + name
        local = u.load_asset(path) if eal.does_asset_exist(path) else eal.duplicate_asset(original, path)
        mel.set_material_instance_parent(local, mat)
        if not eal.save_loaded_asset(local, False):
            raise RuntimeError(path)
        instances[original] = local
    repaired = []
    for path in eal.list_assets("/Game/PolyHaven/Models", recursive=True):
        if "/Materials/" not in path:
            continue
        surface = u.load_asset(path)
        if not isinstance(surface, u.MaterialInstanceConstant):
            continue
        parent = surface.get_editor_property("parent")
        if not parent or parent.get_path_name().split(".")[0] not in instances:
            continue
        mel.set_material_instance_parent(surface, instances[parent.get_path_name().split(".")[0]])
        if not eal.save_loaded_asset(surface, False):
            raise RuntimeError(path)
        repaired.append(path)
    return repaired


def hero_spec(folder):
    entries = json.loads((folder / "materials.json").read_text(encoding="utf-8"))
    if not entries:
        raise ValueError(f"没有材质定义 {folder.name}")
    # Older exports use their first colour layer for makeup. All three skin slots meet on the face.
    layers = {name: item["contact_layer"] for name, item in entries.items() if "contact_layer" in item}
    if layers and layers != dict.fromkeys(LIN_SKIN, "LinContact"):
        raise ValueError("女主面部、唇和身体须共用 LinContact 遮蔽层")
    for name, item in entries.items():
        rgb = item["base_color"]
        values = [*rgb, item["metallic"], item["roughness"], item.get("specular", .5)]
        if len(rgb) != 3 or not all(math.isfinite(v) and 0 <= v <= 1 for v in values):
            raise ValueError("非法材质参数 " + name)
        texture = item.get("base_texture")
        if texture:
            source = folder / texture
            if source.resolve().parent != folder.resolve() or source.suffix.lower() != ".png":
                raise ValueError("贴图必须位于角色目录内")
            if not source.is_file():
                raise FileNotFoundError(texture)
    return entries


def import_file(u, source, destination, skeletal=False):
    if not source.is_file():
        raise FileNotFoundError(source)
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = destination
    task.destination_name = source.stem
    task.automated = True
    task.replace_existing = True
    task.save = True
    if source.suffix.lower() == ".fbx":
        options = u.FbxImportUI()
        options.automated_import_should_detect_type = False
        options.import_mesh = True
        options.import_materials = False
        options.import_textures = False
        options.import_as_skeletal = skeletal
        options.import_animations = skeletal
        if skeletal:
            options.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
            options.create_physics_asset = False
            settings = options.skeletal_mesh_import_data
            settings.set_editor_property("import_meshes_in_bone_hierarchy", True)
        else:
            options.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            settings = options.static_mesh_import_data
            settings.combine_meshes = True
            settings.generate_lightmap_u_vs = False
            settings.auto_generate_collision = False
        settings.set_editor_property("convert_scene", True)
        settings.set_editor_property("convert_scene_unit", True)
        settings.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        task.options = options
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    files = list(task.imported_object_paths)
    key = destination + "/" + source.stem
    if not files or not u.EditorAssetLibrary.does_asset_exist(key):
        raise RuntimeError("资源未导入 " + key)
    return u.load_asset(key), files


def portrait_response(name, spec):
    """Diffuse gain, exposure-compensated fill, specular strength and colour exponent."""
    part = "Iris" if "Iris" in name else name.rsplit("_", 1)[-1]
    # Lin's face and neck meet across two UV charts. Different tone curves expose that seam.
    if name in LIN_SKIN:
        return .063, 1.288, .042, .76
    if name == "M_Me2026_Skin":
        return .061, 1.281, .034, .646
    if part == "Skin":
        return .065, 1.28, .036, .652
    if part == "Hair":
        return .071, 1.23, .043, .561
    if name in BURGUNDY_SURFACES:
        return .049, 1.052, .018, .633
    if part in ("Burgundy", "Garnet", "Merlot"):
        return .048, 1.21, .022, .639
    if part in ("UpperCrowns", "LowerCrowns", "Tongue"):
        # A closed mouth shields the teeth from the room lights.
        return .026, .105, .024, 1.
    if name == "Lin_Lid":
        return .062, 1.42, .035, .72
    if name == "M_Me2026_Lid":
        return .051, 1.015, .039, .768
    if part in ("Lips", "Lid", "LipShadow"):
        return .065, .92, .048, .85
    # Eye parts that share an atlas must retain the same shading across the limbus.
    if name.startswith("Lin_Iris_"):
        return .04, .744, .036, .510
    if part in ("Iris", "Sclera", "Pupil"):
        return .078, .82, .047, .528
    if name == "M_Me2026_Cotton":
        return .176, 1.57, .066, .93
    if name == "Lin_Mist":
        return .155, 2.503, .078, .855
    if name == "M_Me2026_Wool":
        return .165, 1.32, .075, .576
    if name == "Lin_Shoe_Pearl":
        return .162, 2.59, .17, .84
    if name == "M_Me2026_Pearl":
        return .155, 1.21, .12, .97
    if name in ("Lin_Shoe_Seam", "Lin_Shoe_Lining", "Lin_Shoe_Edge"):
        return .17, .95, .085, .92
    if name == "M_Me2026_Leather":
        return .21, 1.08, .13, .64
    if name == "Lin_Pendant":
        return .26, .88, .18, .77
    if part in ("Mist", "Cotton", "Wool"):
        return .157, .84, .085, .82 if part == "Wool" else 1.
    if name == "Lin_Brows":
        return .053, 1.237, .025, .632
    if name == "Lin_Lashes":
        return .052, 1.39, .023, .542
    if part == "Lashes":
        return .085, 1.08, .035, .8
    if name == "M_Me2026_Brow":
        return .063, 1.23, .022, .707
    if part in ("Brow", "Brows"):
        return .105, .88, .04, 1.
    return .62, .17, float(spec.get("specular", .34)), .9 if part == "Leather" else 1.


def eye_fill_code(lin):
    # The two iris maps have different UV centres and stretches, shared by adjacent eye surfaces.
    if lin:
        iris = "(EyeUV - float2(.25, .5)) * float2(9.08, 4.18)"
        white = "smoothstep(0.19, 0.37, C.b)"
        spark = "5.7 * smoothstep(0.445, 0.63, C.b)"
        tint = "float3(1.977, 2.07, 2.083)"
        sclera = "float3(1.52, 1.58, 1.73)"
        rim = "float3(.058, .024, .023)"
    else:
        iris = "(EyeUV - .5) * 5.96"
        white = "smoothstep(0.074, 0.171, C.b)"
        spark = "1.25 * smoothstep(0.14, 0.33, C.b) * (1.0 - smoothstep(0.012, 0.038, C.r - C.b))"
        tint = "float3(1.59, 1.62, 1.81)"
        sclera = "float3(.87, .865, .903)"
        rim = "float3(.021, .011, .011)"
    fibres = """
// The filaments share the pupil's UV origin. Fade them when an iris is only a few pixels wide.
float radiusAA = max(fwidth(radial.x), fwidth(radial.y));
float rings = smoothstep(.22, .49, radius) * (1. - smoothstep(.78, .97, radius));
float azimuth = atan2(radial.y, radial.x + .0001);
float rays = sin(azimuth * 37. + sin(azimuth * 17.) + radius * 1.7);
iris *= 1. + .21 * rays * rings * (1. - smoothstep(.028, .082, radiusAA));
iris *= .59 + .41 * smoothstep(-.44, .18, radial.y);
""" if lin else ""
    return f"""
float2 radial = {iris};
float radius = length(radial);
float white = smoothstep(.81, 1.10, radius) * (.92 + .08 * {white});
float catchlight = pow(saturate(dot(N, normalize(V + left * .16 + up * .11))), 1050.0);
float window = pow(saturate(dot(N, normalize(V + left * .19 + up * .27))), 52.0);
float lid = smoothstep(-.24, .53, dot(N, up));
float falloff = smoothstep(.25, .99, dot(N, V));
float3 iris = C * {tint};
{fibres}
// Warmth at the lower iris, then a soft dark ring at its junction with the sclera.
float lower = smoothstep(-.25, .8, radial.y) * smoothstep(.33, .75, radius);
iris += {rim} * lower;
iris = lerp(iris, {rim} * 1.12, smoothstep(.85, 1.08, radius));
float3 sclera = C * {sclera} * (.40 + .74 * falloff);
float red = 1.0 - smoothstep(.43, .91, dot(N, V));
sclera *= float3(1., 1. - .23 * red, 1. - .21 * red);
float3 eye = lerp(iris, sclera, white) * (1.0 - (.36 + .27 * white) * lid);
float gloss = max({.63 if lin else .24} * catchlight, {spark} * (1. - smoothstep(.59, .87, radius)));
return eye + gloss + {.018 if lin else .029} * window;
"""


def burgundy_fill_code():
    """Follow Lin's locks. UE V begins at .015 and ends earlier on short bangs than on long hair."""
    return """
float3 strand = Parameters.TangentToWorld[1];
strand *= rsqrt(max(dot(strand, strand), .00001));
// Component centimetres keep the highlight over the temples of both the standing and seated rig.
float drop = GetPrimitiveData(Parameters).PreSkinnedLocalBoundsMax.z - LockPosition.z;
float3 radial = mul(float3(LockPosition.xy, 0.), GetLocalToWorld3x3(Parameters));
float across = dot(radial, left);
float cap = 1. - smoothstep(3.6, 10.2, drop);
float fringe = smoothstep(4., 7.3, drop) * (1. - smoothstep(7.6, 10.4, drop));
float fall = smoothstep(19., 34., drop);
float root = smoothstep(.037, .294, HairUV.y);
float crown = 1. - smoothstep(3., 7.1, abs(across));
float side = smoothstep(4., 9.5, across);
float glancing = smoothstep(.04, .94, dot(N, left));
float edge = 1. - saturate(dot(N, V));
float3 halfView = normalize(V + .39 * left + .34 * up);
float along = dot(strand, halfView);
float arc = 1. - smoothstep(.72, .99, abs(dot(strand, up)));
float coverage = 1. - smoothstep(.066, .48, fwidth(along));
// Follow each lock across its width. Remove the narrow band before it aliases at distance.
float phase = HairUV.x * 151. + 1.8 * sin(HairUV.y * 13. + HairUV.x * 27.);
float fibres = cos(phase) * (1. - smoothstep(.65, 2.85, fwidth(phase)));
float streak = (C.r - C.g) * .36 + .042 * fibres;
float primary = along + .075 - streak;
float secondary = along - .21 + streak;
float cone = pow(saturate(1. - primary * primary), 70.) * coverage;
float glow = pow(saturate(1. - secondary * secondary), 12.);
float3 sheen = float3(.073, .047, .056) * cone + float3(.048, .023, .028) * glow;
float3 light = sheen * (.32 + .68 * arc) * (.44 + .56 * root) * (1. + .26 * fibres);
light *= 1. - .79 * cap * crown;
float silk = (.49 + .73 * glow + .32 * cone) * (.9 + .17 * fibres);
light += float3(.063, .044, .047) * fringe * crown * silk;
float halo = (.31 + .69 * glancing) * (.31 + .69 * edge) * side;
float warm = .135 + .912 * smoothstep(.1, 5., drop) * (1. - smoothstep(8., 16., drop));
light += float3(1.08, .282, .241) * halo * warm * (.85 - .63 * fall);
float density = smoothstep(.012, .235, C.r);
float base = 1.10 - .435 * cap * crown - .36 * fall;
float3 dye = C * float3(.916, 1.603, 1.339) * (1. + .055 * fibres);
// The long rear curtain faces away from the key and has no fringe transmission.
float rear = (1. - smoothstep(-7.5, -.8, LockPosition.y)) * smoothstep(8., 29., drop);
base += (.695 - .136 * fall) * rear;
base -= .098 * fall * smoothstep(4., 12., LockPosition.y);
light += float3(.039, .017, .020) * rear;
float temple = smoothstep(4.7, 9.8, -across) * (1. - fall);
light += float3(.139, .068, .059) * temple * (.18 + .82 * edge);
light += float3(.073, .038, .036) * temple * glow;
float tips = smoothstep(53., 74., drop) * rear;
light += float3(.086, .036, .028) * tips * edge * (.42 + .58 * glow);
return dye * base + light * density;
"""


def short_hair_fill_code():
    """Separate dark locks at their crests and retain the black roots in the short cut."""
    return """
float3 strand = Parameters.TangentToWorld[1];
strand *= rsqrt(max(dot(strand, strand), .00001));
float3 halfView = normalize(V + .49 * left + .39 * up);
float along = dot(strand, halfView);
float coverage = 1. - smoothstep(.08, .52, fwidth(along));
float arc = along + .10 * dot(N, halfView);
float crest = pow(saturate(1. - arc * arc), 67.) * coverage;
float broad = pow(saturate(1. - along * along), 12.);
float rim = 1. - saturate(dot(N, V));
float side = smoothstep(-.28, .94, dot(N, left));
float sheen = .20 * broad + .57 * crest;
float key = smoothstep(-.46, .90, dot(N, halfView));
float exposed = saturate(C.r * 27.);
float edge = rim * rim * (.17 + .83 * side) * (.21 + .79 * coverage);
float3 reflection = float3(.26, .268, .286) * (sheen * (.39 + .61 * key) + 2.16 * edge);
return C * float3(1.08, 1.04, 1.01) * (.64 + .42 * key) + reflection * exposed;
"""


def hair_fill_code(dark):
    tint = "float3(1.08, 1.04, 1.01)" if dark else "float3(.818, 1.113, 1.064)"
    glimmer = "float3(.294, .293, .30)" if dark else "float3(.272, .144, .142)"
    return f"""
// Lobe separation follows the fibre instead of the faceted card normals.
float3 strand = normalize(Parameters.TangentToWorld[1]);
float3 halfView = normalize(V + left * .52 + up * .41);
float along = dot(strand, halfView);
float tilt = along + .15 * dot(N, halfView);
float fine = pow(saturate(1.0 - tilt * tilt), 98.);
float broad = pow(saturate(1.0 - along * along), 14.);
float facing = saturate(dot(N, V));
float edge = (1. - facing) * (1. - facing);
float rim = edge * smoothstep(-.35, .89, dot(N, left));
float coverage = 1.0 - smoothstep(.049, .37, fwidth(along));
float sheen = (.25 * broad + .41 * fine * coverage) * (.58 + .42 * facing);
float3 spec = {glimmer} * (sheen + 3.37 * rim * (.32 + .68 * coverage));
float weight = saturate(.31 + .81 * dot(N, halfView)) * saturate(24.0 * C.r);
float key = smoothstep(-.65, .88, dot(N, halfView));
return C * {tint} * (.72 + .31 * key) + spec * weight;
"""


def lin_contour_code():
    """Fade the makeup and the fringe's shadow inside the face chart, before it meets the ear."""
    return """
float3 baseDiffuse = diffuse;
float3 baseGloss = gloss;
float2 face = SkinUV * float2(800.,400.) - float2(600.,180.);
float mask = 1. - smoothstep(74., 129., length(face - float2(0., 23.)));
diffuse *= 1. - float3(.13, .198, .196) * mask;
float temple = smoothstep(51., 92., abs(face.x));
float contactShade = max(temple, 1. - smoothstep(-25., 11., face.y)) * mask;
diffuse *= 1. - float3(.42, .51, .50) * contactShade;
gloss *= 1. - .84 * contactShade;
float2 orbit = float2((abs(face.x) - 54.) / 50., face.y / 36.);
float eyes = 1. - smoothstep(.42, 1., length(orbit));
float flush = eyes * smoothstep(.25,.72, (C.r - C.g) / max(.01,C.r));
diffuse = lerp(diffuse, diffuse * float3(.79,1.04,1.11) + float3(.041,.017,.017), flush);
float lowerLid = eyes * smoothstep(0., .32, orbit.y) * (1. - smoothstep(.40, .89, orbit.y));
diffuse += lowerLid * float3(.119, .071, .057);
float tip = 1. - smoothstep(.16, 1., length((face - float2(0., 50.)) / float2(8.,11.)));
gloss += float3(.47,.251,.209) * tip * (.45 + .55 * wrap);
float2 mouth = (face - float2(2., 89.)) / float2(49.,21.);
float vermilion = 1. - smoothstep(.52, 1., length(mouth));
diffuse *= 1. + float3(.011,-.012,-.034) * vermilion;
float cleft = 1. - smoothstep(.08, .43, C.r);
diffuse += float3(.052,.014,.015) * vermilion * cleft;
float wings = 1. - smoothstep(.20, 1., length((face-float2(0.,60.))/float2(31.,14.)));
diffuse += wings * max(float3(1.06, .519, .304) - diffuse, 0.) * .311;
diffuse *= 1. - float3(.164,.224,.217) * wings;
float jaw = smoothstep(107., 158., face.y);
diffuse *= 1. - float3(.11,.19,.22) * jaw * mask;
float cheek = length((abs(face) - float2(65., 42.)) / float2(59., 43.));
diffuse *= 1. + float3(.052, -.176, -.173) * (1. - smoothstep(.13, 1., cheek));
// In this half-height chart the cheek boundary curves inward below the nose.
float reach = 96. - 38. * smoothstep(30., 76., face.y);
float interior = (1. - smoothstep(reach - 29., reach, abs(face.x))) * smoothstep(-41., -29., face.y);
diffuse = lerp(baseDiffuse, diffuse, interior);
gloss = lerp(baseGloss, gloss, interior);
"""


def facial_light_code(name):
    """Local scatter in the two facial UV charts, independent of viewpoint and pose."""
    if name == "M_Me2026_Skin":
        center, extent, depth = "float2(155., 425.0)", "float2(16., 8.3)", .34
        contours = """
float2 face = SkinUV * 800. - float2(200., 132.);
float2 ala = float2(abs(face.x) - 23.3, face.y - 110.);
float nostril = 1. - smoothstep(.23, 1.41, length(ala / float2(11.4, 7.1)));
float base = 1. - smoothstep(.52, 1., length((face - float2(0.,110.)) / float2(54., 25.)));
float septum = 1. - smoothstep(.0, 21., abs(face.x));
// Separate the two nasal cavities. Preserve the dark roof of each nostril.
float transmission = base * (1. - nostril) * (.38 + .161 * septum);
float3 warm = float3(.82, .424, .383);
diffuse += max(warm - diffuse, 0.) * transmission;
diffuse *= 1. - .32 * nostril;
float philtrum = length((face - float2(0., 137.)) / float2(29., 25.));
diffuse *= .838 + .162 * smoothstep(0., 1., philtrum);
float2 mouth = (face - float2(0., 181.)) / float2(80., 32.);
float vermilion = 1. - smoothstep(.44, 1., length(mouth));
diffuse *= 1. - float3(.196,.148,.15) * vermilion;
gloss *= 1. - .80 * vermilion;
float eyes = 1. - smoothstep(.30, 1., length(float2((abs(face.x) - 98.) / 90., face.y / 63.)));
diffuse *= 1. - float3(.19,.16,.14) * eyes;
"""
    elif name in ("Lin_Face", "Lin_Lips"):
        center, extent, depth = "float2(601., 697.)", "float2(99., 75.)", .60
        contours = lin_contour_code()
    else:
        return ""
    return contours + f"""
// These are the two neck islands beneath the mandible in the 800-unit UV layout.
float2 throat = (SkinUV * 800. - {center}) / {extent};
float contact = 1. - smoothstep(.08, 1., length(throat));
diffuse *= 1. - {depth} * contact;
gloss *= 1. - .65 * contact;
"""


def lin_contact_code():
    """LinContact holds the visible hemisphere of skin and hair, and the helix mask in blue."""
    return """
// Older meshes have no contact layer. A fixed alpha distinguishes this bake from their painted data.
float validBake = 1. - step(.014, abs(ContactTag - .625));
float3 shadow = (1. - saturate(SkinContact)) * validBake;
float cavity = shadow.r;
float overhang = shadow.g;
float ear = shadow.b;
float3 warmth = float3(.79, 1.06, 1.12);
float3 occlusion = exp2(-warmth * (2.75 * cavity + 1.35 * overhang));
float earLight = lerp(1., .61 + .64 * wrap + .12 * sky, ear);
diffuse *= earLight * occlusion;
gloss *= occlusion * (1. - .32 * ear);
bounce *= occlusion;
"""


def skin_fill_code(name, contact_layer=None):
    """Keep small variations in the face atlas while softening the large light sources."""
    lin = name.startswith("Lin_")
    tint = "float3(2.40, 1.562, 1.337)" if lin else "float3(1.64, 1.259, 1.219)"
    lips = "float3(1.0, 1.32, 1.32)" if lin else "float3(1.025, 1.19, 1.18)"
    diffuse = ".56 + .52 * wrap + .112 * facing" if lin else ".305 + .793 * wrap + .076 * facing"
    shade = "float3(.128, .14, .161)" if lin else "float3(.046, .059, .081)"
    frequency = "float2(895.0, 447.5)" if lin else "float2(875.0, 875.0)"
    skylight = """
// Bring out the diffuse warm light on the shoulders without raising the cheek highlights.
skin += float3(.379, .264, .236) * smoothstep(.14, .47, C.g) * (1. - smoothstep(.52, .88, C.g));
// Bounce from the pale dress reaches the arms and the shadow below the hem.
float below = GetPrimitiveData(Parameters).PreSkinnedLocalBoundsMax.z - SkinPosition.z;
float dress = smoothstep(29., 58., below);
float hem = 1. - smoothstep(18., 37., SkinPosition.z);
bounce += float3(.461, .44, .435) * dress * (.82 + .35 * hem) * (1. - smoothstep(.44, .81, C.g));
""" if lin else """
// Gently lift the warm occlusion at the inner eye without tinting the mouth or lashes.
float transition = smoothstep(.024, .14, C.g) * (1.0 - smoothstep(.14, .39, C.g));
bounce += float3(.055, .061, .074) * transition * (1.0 - .61 * blush);
"""
    return f"""
float facing = saturate(dot(N, V));
float key = dot(N, normalize(V * .58 + left * .77 + up * .46));
float wrap = saturate((key + .39) / 1.39);
float sky = smoothstep(-.76, .28, dot(N, up));
float lobe = pow(saturate(dot(N, normalize(V + left * .36 + up * .34))), 23.0);
float spec = pow(saturate(dot(N, normalize(V + left * .14 + up * .24))), 217.0);
float edge = pow(1.0 - facing, 2.5);
float cool = smoothstep(.06, .92, -dot(N, left));
float scatter = smoothstep(-.44, .91, -dot(N, left)) * smoothstep(.04, .23, C.g);
float blush = smoothstep(.39, .76, (C.r - C.g) / max(C.r, .01));
float ambient = {diffuse};
float3 light = lerp(float3(.92, .88, .91), float3(1.05, 1.04, 1.05), sky);
float3 skin = C * {tint} * ambient * light;
float3 makeup = C * {lips} * (.83 + .17 * wrap);
float3 reflection = float3(1.0, .95, .92) * (.08 * lobe + .184 * spec);
reflection += edge * sky * lerp(float3(.57, .51, .45), float3(.20, .23, .30), cool);
float3 bounce = float3(.034, .024, .026) * (1.0 - smoothstep(.025, .32, C.g));
bounce += {shade} * scatter * (1.0 - .72 * blush);
{skylight}
// Microrelief stays with the animated mesh. Fade before a pore spans less than a pixel.
float2 p = SkinUV * {frequency};
float2 footprint = fwidth(p);
float coverage = 1.0 - smoothstep(.53, 1.35, max(footprint.x, footprint.y));
float3 cell = frac(floor(p).xyx * float3(.1031, .1030, .0973));
cell += dot(cell, cell.yzx + 33.33);
float relief = frac((cell.x + cell.y) * cell.z) - .5;
coverage *= smoothstep(.20, .52, min(footprint.x, footprint.y));
float3 diffuse = lerp(skin, makeup, blush);
float3 gloss = reflection * smoothstep(.075, .52, C.g);
{facial_light_code(name)}
{lin_contact_code() if lin and contact_layer == "LinContact" else ""}return (diffuse + gloss) * (1.0 + relief * coverage * .105) + bounce;
"""


def portrait_fill_code(name, contact_layer=None):
    """Directional fill on the two supplied portraits, before UE compensates exposure."""
    if name in EYE_SURFACES:
        return eye_fill_code(name.startswith("Lin_"))
    if name in BURGUNDY_SURFACES:
        return burgundy_fill_code()
    if name == "M_Me2026_Hair":
        return short_hair_fill_code()
    if name.endswith(HAIR_SUFFIXES):
        return hair_fill_code(name.endswith("_Hair"))
    if name in ("M_Me2026_Leather", "Lin_Shoe_Pearl"):
        # A soft reflection from above preserves the shape of the toe in shade.
        return """
float sky = smoothstep(-.12, .88, dot(N, up));
float edge = pow(1.0 - saturate(dot(N, V)), 2.0);
float softbox = pow(saturate(dot(N, normalize(V + left * .34 + up * .72))), 48.0);
float3 reflection = float3(.93, .95, 1.0) * (.12 * edge + .18 * softbox);
return C * (.55 + .69 * sky) + reflection * sky;
"""
    if name in ("M_Me2026_Cotton", "Lin_Mist"):
        # Cool skylight in the folds, warm reflected light on the turned edges.
        cotton = name.endswith("_Cotton")
        return f"""
float sky = smoothstep(-0.75, 0.48, dot(N, up));
float wrap = saturate(dot(N, normalize(V * 0.68 + left * 0.63 + up * 0.55)) * 0.65 + 0.35);
float fold = pow(saturate(dot(N, normalize(V + left * 0.54 + up * 0.44))), {22.0 if cotton else 12.0});
float rim = pow(1.0 - saturate(dot(N, V)), 2.0) * sky;
float3 tint = lerp(float3(.76, .80, .94), float3(1.06, 1.04, 1.07), sky);
float3 sheen = float3(1.0, .98, .96) * ({.26 if cotton else .17} * fold + .46 * rim);
return C * (tint * (.53 + .67 * wrap) + sheen);
"""
    if name in SKIN_SURFACES:
        return skin_fill_code(name, contact_layer)
    return None


def portrait_fill(u, material, name, strength, contact_layer=None):
    code = portrait_fill_code(name, contact_layer)
    if not code:
        return strength
    mel = u.MaterialEditingLibrary
    custom = mel.create_material_expression(material, u.MaterialExpressionCustom, -320, 160)
    custom.set_editor_property("description", name + " soft fill")
    custom.set_editor_property("code", """
float3 up = float3(0.0, 0.0, 1.0);
float3 left = cross(up, V);
""" + code)
    normal = mel.create_material_expression(material, u.MaterialExpressionPixelNormalWS, -570, 710)
    view = mel.create_material_expression(material, u.MaterialExpressionCameraVectorWS, -570, 880)
    entries = (("C", strength, ""), ("N", normal, ""), ("V", view, ""))
    if name in ATLAS_INPUT:
        uv = mel.create_material_expression(material, u.MaterialExpressionTextureCoordinate, -570, 1030)
        entries += ((ATLAS_INPUT[name], uv, ""),)
    if name in BURGUNDY_SURFACES or name in LIN_SKIN:
        local = mel.create_material_expression(material, u.MaterialExpressionLocalPosition, -570, 1190)
        pin = "LockPosition" if name in BURGUNDY_SURFACES else "SkinPosition"
        entries += ((pin, local, ""),)
    if name in LIN_SKIN and contact_layer == "LinContact":
        colors = mel.create_material_expression(material, u.MaterialExpressionVertexColor, -570, 1340)
        entries += (("SkinContact", colors, ""), ("ContactTag", colors, "A"))
    inputs = []
    for key, _, _ in entries:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", key)
        inputs.append(pin)
    custom.set_editor_property("inputs", inputs)
    for key, node, output in entries:
        if not mel.connect_material_expressions(node, output, custom, key):
            raise RuntimeError("角色补光输入未接入 " + name + " " + key)
    return custom


def portrait_color(u, material, name, spec, textures):
    mel = u.MaterialEditingLibrary
    direct, fill, specular, exponent = portrait_response(name, spec)
    if spec.get("base_texture"):
        node = mel.create_material_expression(material, u.MaterialExpressionTextureSample, -1100, 10)
        node.set_editor_property("texture", textures[spec["base_texture"]])
        output = "RGB"
        # The film curve can crush dark hair to black. Lift the low values before shading.
        if exponent != 1.:
            lift = mel.create_material_expression(material, u.MaterialExpressionPower, -800, 10)
            lift.set_editor_property("const_exponent", exponent)
            if not mel.connect_material_expressions(node, output, lift, "Base"):
                raise RuntimeError("人物暗部层次未接入 " + name)
            node, output = lift, ""
    else:
        node = mel.create_material_expression(material, u.MaterialExpressionConstant3Vector, -890, 10)
        color = [value ** exponent for value in spec["base_color"]]
        node.set_editor_property("constant", u.LinearColor(*color, 1.))
        output = ""
    diffuse = mel.create_material_expression(material, u.MaterialExpressionMultiply, -550, 0)
    diffuse.set_editor_property("const_b", direct)
    if not mel.connect_material_expressions(node, output, diffuse, "A"):
        raise RuntimeError("人物底色未接入 " + name)
    if not mel.connect_material_property(diffuse, "", u.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("人物漫反射未接入 " + name)
    # Compensate only the broad fill. Direct light and cast shadows still track each room.
    strength = mel.create_material_expression(material, u.MaterialExpressionMultiply, -550, 160)
    # Keep the woven outline legible even where the trousers meet a dark background.
    if name.endswith(HAIR_SUFFIXES) or name == "M_Me2026_Wool":
        wool = name == "M_Me2026_Wool"
        edge = mel.create_material_expression(material, u.MaterialExpressionFresnel, -1070, 410)
        edge.set_editor_property("exponent", 1.85 if wool else 2.65)
        edge.set_editor_property("base_reflect_fraction", 0.0)
        glint = mel.create_material_expression(material, u.MaterialExpressionMultiply, -800, 410)
        rim = 1.39 if name.endswith("_Hair") else 1.44
        # Avoid a second bright edge where the directional transmission already catches the light.
        if name in BURGUNDY_SURFACES:
            rim = .37
        glint.set_editor_property("const_b", 1.13 if wool else rim)
        gain = mel.create_material_expression(material, u.MaterialExpressionAdd, -655, 335)
        gain.set_editor_property("const_b", fill)
        for start, end, pin in [(edge, glint, "A"), (glint, gain, "A"), (gain, strength, "B")]:
            if not mel.connect_material_expressions(start, "", end, pin):
                raise RuntimeError(("织物反光未接入 " if wool else "发丝反光未接入 ") + name)
    else:
        strength.set_editor_property("const_b", fill)
    bounce = mel.create_material_expression(material, u.MaterialExpressionEyeAdaptationInverse, -120, 160)
    inputs = mel.get_material_expression_input_names(bounce)
    if not mel.connect_material_expressions(node, output, strength, "A"):
        raise RuntimeError("人物补光缺少底色 " + name)
    adjusted = portrait_fill(u, material, name, strength, spec.get("contact_layer"))
    if not mel.connect_material_expressions(adjusted, "", bounce, str(inputs[0])):
        raise RuntimeError("人物补光未接入 " + name)
    if not mel.connect_material_property(bounce, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("人物补光未输出 " + name)
    return specular


def surface(u, folder, name, spec, textures):
    tools = u.AssetToolsHelpers.get_asset_tools()
    mel = u.MaterialEditingLibrary
    prop = u.MaterialProperty
    color = u.LinearColor(*spec["base_color"], 1.0)
    # The old plain fabrics were material instances, so use distinct packages for painted fabric.
    fabric = name.endswith(("_Cotton", "_Wool", "_Ivory"))
    asset_name = name + "_Painted" if fabric and spec.get("base_texture") else name
    path = folder + "/" + asset_name
    material = u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if fabric and not spec.get("base_texture"):
        parent = u.load_asset("/Game/Memory/Materials/Characters/M_CharacterCloth")
        if not material:
            material = tools.create_asset(name, folder, u.MaterialInstanceConstant,
                                          u.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(material, parent)
        if name.endswith(("_Cotton", "_Ivory")):
            neutral = u.load_asset("/Engine/EngineResources/WhiteSquareTexture")
            if not neutral or not mel.set_material_instance_texture_parameter_value(material, "BaseColor", neutral):
                raise RuntimeError("白色织物底色未设置 " + name)
        mel.set_material_instance_vector_parameter_value(material, "Tint", color)
        mel.set_material_instance_scalar_parameter_value(material, "FabricTile", 6.0)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            mel.update_material_instance(material)
    else:
        if not material:
            material = tools.create_asset(asset_name, folder, u.Material, u.MaterialFactoryNew())
        mel.delete_all_material_expressions(material)
        specular = portrait_color(u, material, name, spec, textures)
        for index, key in enumerate(("roughness", "metallic", "specular")):
            node = mel.create_material_expression(material, u.MaterialExpressionConstant, -310, 360 + index * 95)
            node.set_editor_property("r", specular if key == "specular" else float(spec[key]))
            if not mel.connect_material_property(node, "", getattr(prop, "MP_" + key.upper())):
                raise RuntimeError(path + " " + key)
        # The rolled collar and two narrow folds at the corners of the mouth expose their reverse side.
        if name in ("M_Me2026_Cotton", "M_Me2026_Skin") or name.endswith(HAIR_SUFFIXES + ("_Lashes", "_Brow", "_Brows")):
            material.set_editor_property("two_sided", True)
        mel.set_material_usage(material, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            mel.recompile_material(material)
    if not u.EditorAssetLibrary.save_loaded_asset(material, False):
        raise RuntimeError("材质保存失败 " + name)
    return material


def import_surfaces(u, directory, destination, specs):
    textures = {}
    for item in specs.values():
        source = item.get("base_texture")
        if not source or source in textures:
            continue
        texture, _ = import_file(u, directory / source, destination + "/Textures")
        if not isinstance(texture, u.Texture2D):
            raise TypeError(source)
        # Keep the collar and shoulder seams at the same mip level as the neck on a camera cut.
        portrait = source.endswith(PORTRAIT_MAPS) or source in ("T_Me2026_Cotton.png", "T_Lin_Mist.png")
        if portrait or not texture.get_editor_property("srgb"):
            compression = u.TextureCompressionSettings
            texture.set_editor_property("compression_settings", compression.TC_BC7 if portrait else compression.TC_DEFAULT)
            texture.set_editor_property("srgb", True)
            texture.set_editor_property("never_stream", portrait)
            if not u.EditorAssetLibrary.save_loaded_asset(texture, False):
                raise RuntimeError("无法保存人物颜色贴图 " + source)
        textures[source] = texture
    return {name: surface(u, destination + "/Materials", name, spec, textures)
            for name, spec in specs.items()}


def import_hero(u, directory, identity):
    destination = HERO_ROOT + "/" + identity
    materials = import_surfaces(u, directory, destination, hero_spec(directory))
    compression = None
    result = {}
    for suffix in ("", "_Seat"):
        model = directory / f"SK_RW3_{identity}{suffix}.fbx"
        animated = model.is_file()
        if not animated:
            if suffix:
                continue
            model = directory / f"SM_RW3_{identity}.fbx"
        mesh, files = import_file(u, model, destination, animated)
        if animated:
            paths = u.EditorAssetLibrary.list_assets(destination, recursive=False)
            files = [p for p in paths if p.split("/")[-1].startswith(model.stem + "_")
                     and ("_Seat" in p) == bool(suffix)]
        clips = [u.load_asset(path) for path in files if u.EditorAssetLibrary.does_asset_exist(path)]
        loops = [asset for asset in clips if isinstance(asset, u.AnimSequence) and asset.get_play_length() > .5]
        if animated and not loops:
            raise ValueError(f"没有可播放动作 {model.stem} {files}")
        if animated:
            skeleton = mesh.get_editor_property("skeleton")
            if not skeleton or not u.EditorAssetLibrary.save_loaded_asset(skeleton, False):
                raise RuntimeError("无法保存骨架 " + model.stem)
            # The brief lid movements lose their closed pose with the default compressor.
            if identity in ("Lin", "Me2026") and compression is None:
                compression = u.load_asset("/Engine/Animation/DefaultRecorderBoneCompression")
                if not compression:
                    raise RuntimeError("缺少角色眼睑动作压缩设置 " + model.stem)
            for clip in loops:
                # These loops are in place. Keep the centimetre scale of the bind pose on the root.
                clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
                clip.set_editor_property("force_root_lock", True)
                if compression is not None:
                    clip.set_editor_property("allow_frame_stripping", False)
                    clip.set_editor_property("bone_compression_settings", compression)
                if not u.EditorAssetLibrary.save_loaded_asset(clip, False):
                    raise RuntimeError("无法保存角色动作 " + clip.get_name())
        slots = list(mesh.get_editor_property("materials" if animated else "static_materials"))
        if not slots:
            raise ValueError("空材质槽 " + model.stem)
        for index, slot in enumerate(slots):
            key = str(slot.material_slot_name).split(".")[0]
            if key not in materials:
                key = str(slot.imported_material_slot_name).split(".")[0]
            if animated:
                slot.set_editor_property("material_interface", materials[key])
            else:
                mesh.set_material(index, materials[key])
        if animated:
            mesh.set_editor_property("materials", slots)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
            raise RuntimeError("人物保存失败 " + model.stem)
        bounds = mesh.get_bounds()
        u.log(f"RW3_MESH {model.stem} {bounds} {files}")
        result[identity + suffix] = {"path": mesh.get_path_name(), "slots": len(slots),
                                     "loop": loops[0].get_path_name() if loops else None}
    return result


def import_props(u, folder):
    from textbook_missing_sets import materials_for_mesh
    imported = []
    for source in sorted(folder.glob("SM_*.fbx")):
        mesh, _ = import_file(u, source, PROP_ROOT)
        slots = list(mesh.get_editor_property("static_materials"))
        for slot, path in materials_for_mesh(mesh).items():
            material = u.load_asset(path)
            if not material:
                raise FileNotFoundError(path)
            slots[slot].set_editor_property("material_interface", material)
        # Rebuilding the complete distance field after every single hull or sail slot is very costly.
        mesh.set_editor_property("static_materials", slots)
        body = mesh.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh, False):
            raise RuntimeError("道具保存失败 " + source.stem)
        imported.append(source.stem)
    if len(imported) != 105:
        raise FileNotFoundError(f"补充场景道具缺失，实际 {len(imported)} 件")
    return imported
