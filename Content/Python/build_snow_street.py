# -*- coding: utf-8 -*-
"""
Coming Santa - qorli ko'cha va bitta 2 qavatli uyni avtomatik quradi.

Ishga tushirish (Unreal Editor ichida):
    Tools -> Execute Python Script... -> shu faylni tanlang
yoki Output Log pastidagi "Cmd" ni "Python" ga o'zgartirib:
    import build_snow_street; build_snow_street.build()

Skriptni qayta ishga tushirsangiz, avval o'zi yasagan narsalarni o'chirib,
keyin hammasini yangidan quradi (siz qo'lda qo'shgan narsalarga tegmaydi).
"""

import math
import random

import unreal

# ---------------------------------------------------------------------------
# SOZLAMALAR - shu raqamlarni o'zgartirib, sahnani moslashingiz mumkin
# ---------------------------------------------------------------------------
MAP_PATH = "/Game/ComingSanta/Maps/L_SnowStreet"
MAT_DIR = "/Game/ComingSanta/Materials"
GEN_TAG = "CS_Generated"          # skript yasagan har bir aktorda shu teg bor

EXPOSURE_EV100 = -1.0             # kattaroq = qorong'iroq, kichikroq = yorug'roq
MOON_LUX = 1.5                    # oy yorug'ligi kuchi
MOON_PITCH, MOON_YAW = -35.0, 140.0
SKY_LIGHT_INTENSITY = 1.0
LAMP_CANDELA = 60.0               # ko'cha chiroqlari kuchi
WINDOW_GLOW = 1.5                 # deraza nurining yorqinligi
FOG_DENSITY = 0.02

# Uy o'lchamlari (sm). X - ko'cha bo'ylab, Y - ko'chadan uzoqlashish.
HOUSE_X, HOUSE_Y = 0.0, 1300.0
HOUSE_W, HOUSE_D = 1000.0, 800.0  # eni (X), chuqurligi (Y)
FOUND_H = 40.0                    # poydevor
FLOOR_H = 300.0                   # bitta qavat balandligi
FLOORS = 2

# ---------------------------------------------------------------------------
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
asset_lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

CUBE = "/Engine/BasicShapes/Cube.Cube"
SPHERE = "/Engine/BasicShapes/Sphere.Sphere"
CYL = "/Engine/BasicShapes/Cylinder.Cylinder"
CONE = "/Engine/BasicShapes/Cone.Cone"

_meshes = {}
_mats = {}


def log(msg):
    unreal.log("[ComingSanta] " + msg)


def safe_set(obj, prop, value):
    """UE versiyalari orasida nomi o'zgargan xossalar uchun - xato bo'lsa, ogohlantiradi."""
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning("[ComingSanta] '{}' o'rnatilmadi: {}".format(prop, exc))
        return False


def safe_call(fn, *args):
    try:
        fn(*args)
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning("[ComingSanta] {} chaqirilmadi: {}".format(getattr(fn, "__name__", fn), exc))


def mesh(path):
    if path not in _meshes:
        _meshes[path] = unreal.load_asset(path)
    return _meshes[path]


def rot(roll=0.0, pitch=0.0, yaw=0.0):
    return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)


# ---------------------------------------------------------------------------
# MATERIALLAR: 1 ta ota material (rang / g'adir-budurlik / nur) + instansiyalar
# ---------------------------------------------------------------------------
def make_master_material():
    path = MAT_DIR + "/M_CS_Master"
    if asset_lib.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = asset_tools.create_asset("M_CS_Master", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())

    color = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -600, -200)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(0.8, 0.8, 0.8, 1.0))
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -600, 0)
    rough.set_editor_property("parameter_name", "Roughness")
    rough.set_editor_property("default_value", 0.7)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    metal = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -600, 100)
    metal.set_editor_property("parameter_name", "Metallic")
    metal.set_editor_property("default_value", 0.0)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)

    ecol = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -800, 250)
    ecol.set_editor_property("parameter_name", "GlowColor")
    ecol.set_editor_property("default_value", unreal.LinearColor(1.0, 0.55, 0.2, 1.0))
    eint = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -800, 450)
    eint.set_editor_property("parameter_name", "Glow")
    eint.set_editor_property("default_value", 0.0)
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -400, 300)
    mel.connect_material_expressions(ecol, "", mul, "A")
    mel.connect_material_expressions(eint, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    asset_lib.save_loaded_asset(mat)
    return mat


def make_mi(name, parent, color, rough=0.7, glow=0.0, glow_color=None, metallic=0.0):
    path = "{}/{}".format(MAT_DIR, name)
    if asset_lib.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = asset_tools.create_asset(name, MAT_DIR, unreal.MaterialInstanceConstant,
                                      unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*color, 1.0))
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    mel.set_material_instance_scalar_parameter_value(mi, "Metallic", metallic)
    mel.set_material_instance_scalar_parameter_value(mi, "Glow", glow)
    if glow_color:
        mel.set_material_instance_vector_parameter_value(mi, "GlowColor", unreal.LinearColor(*glow_color, 1.0))
    asset_lib.save_loaded_asset(mi)
    return mi


def build_materials():
    asset_lib.make_directory(MAT_DIR)
    m = make_master_material()
    _mats["snow"] = make_mi("MI_Snow", m, (0.85, 0.9, 1.0), rough=0.55)
    _mats["road"] = make_mi("MI_Road", m, (0.035, 0.037, 0.045), rough=0.35)
    _mats["sidewalk"] = make_mi("MI_Sidewalk", m, (0.25, 0.25, 0.27), rough=0.8)
    _mats["wall"] = make_mi("MI_HouseWall", m, (0.45, 0.12, 0.08), rough=0.85)     # g'isht qizil
    _mats["trim"] = make_mi("MI_HouseTrim", m, (0.8, 0.75, 0.65), rough=0.6)       # oq-krem ramka
    _mats["roof"] = make_mi("MI_Roof", m, (0.08, 0.1, 0.16), rough=0.6)            # to'q ko'k tom
    _mats["found"] = make_mi("MI_Foundation", m, (0.18, 0.18, 0.19), rough=0.9)
    _mats["door"] = make_mi("MI_Door", m, (0.05, 0.16, 0.08), rough=0.5)           # yashil eshik
    _mats["window"] = make_mi("MI_WindowGlow", m, (0.1, 0.08, 0.05), rough=0.1, glow=WINDOW_GLOW)
    _mats["lamp"] = make_mi("MI_LampGlow", m, (0.1, 0.1, 0.1), rough=0.2, glow=WINDOW_GLOW * 3)
    _mats["metal"] = make_mi("MI_DarkMetal", m, (0.03, 0.03, 0.035), rough=0.4, metallic=1.0)
    _mats["wood"] = make_mi("MI_Wood", m, (0.22, 0.12, 0.06), rough=0.8)
    _mats["pine"] = make_mi("MI_Pine", m, (0.02, 0.09, 0.05), rough=0.9)
    _mats["red"] = make_mi("MI_RedBerry", m, (0.6, 0.02, 0.02), rough=0.4)
    _mats["gold"] = make_mi("MI_Gold", m, (1.0, 0.75, 0.3), rough=0.3, metallic=1.0)
    _mats["hole"] = make_mi("MI_ChimneyHole", m, (0.005, 0.005, 0.005), rough=1.0)
    _mats["moon"] = make_mi("MI_Moon", m, (0.9, 0.9, 0.85), rough=1.0, glow=40.0, glow_color=(0.85, 0.9, 1.0))
    log("Materiallar tayyor: " + MAT_DIR)


# ---------------------------------------------------------------------------
# AKTOR YARATISH
# ---------------------------------------------------------------------------
def tag_actor(actor, folder, extra_tags=()):
    tags = [unreal.Name(GEN_TAG)] + [unreal.Name(t) for t in extra_tags]
    actor.set_editor_property("tags", tags)
    if folder:
        actor.set_folder_path(folder)


def shape(label, mesh_path, loc, size_cm, mat, r=None, folder="", tags=()):
    """size_cm: o'lcham santimetrda (BasicShapes 100 sm bo'lgani uchun /100 qilinadi)."""
    actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), r or rot())
    smc = actor.static_mesh_component
    smc.set_static_mesh(mesh(mesh_path))
    smc.set_material(0, _mats[mat])
    actor.set_actor_scale3d(unreal.Vector(size_cm[0] / 100.0, size_cm[1] / 100.0, size_cm[2] / 100.0))
    actor.set_actor_label(label)
    tag_actor(actor, folder, tags)
    return actor


def box(label, loc, size, mat, **kw):
    return shape(label, CUBE, loc, size, mat, **kw)


def spawn_simple(cls, label, loc, r=None, folder="", tags=()):
    actor = eas.spawn_actor_from_class(cls, unreal.Vector(*loc), r or rot())
    actor.set_actor_label(label)
    tag_actor(actor, folder, tags)
    return actor


def point_light(label, loc, candela, color, radius=1500.0, folder="Lights", shadows=True):
    a = spawn_simple(unreal.PointLight, label, loc, folder=folder)
    c = a.get_component_by_class(unreal.PointLightComponent)
    safe_call(c.set_mobility, unreal.ComponentMobility.MOVABLE)
    safe_set(c, "intensity_units", unreal.LightUnits.CANDELAS)
    c.set_intensity(candela)
    c.set_light_color(unreal.LinearColor(*color, 1.0), True)
    safe_call(c.set_attenuation_radius, radius)
    safe_set(c, "source_radius", 8.0)
    safe_set(c, "volumetric_scattering_intensity", 3.0)
    if not shadows:
        safe_call(c.set_cast_shadows, False)
    return a


# ---------------------------------------------------------------------------
# SAHNA QISMLARI
# ---------------------------------------------------------------------------
def build_environment():
    f = "Environment"
    # Oy (asosiy yorug'lik)
    sun_rot = rot(pitch=MOON_PITCH, yaw=MOON_YAW)
    moon = spawn_simple(unreal.DirectionalLight, "Moonlight", (0, 0, 2000), r=sun_rot, folder=f)
    mc = moon.get_component_by_class(unreal.DirectionalLightComponent)
    safe_call(mc.set_mobility, unreal.ComponentMobility.MOVABLE)
    mc.set_intensity(MOON_LUX)
    mc.set_light_color(unreal.LinearColor(0.62, 0.72, 1.0, 1.0), True)
    safe_set(mc, "atmosphere_sun_light", True)
    safe_set(mc, "light_source_angle", 1.5)

    # Osmonda ko'rinadigan oy - yorug'lik yo'nalishiga qarama-qarshi tomonda
    fwd = sun_rot.get_forward_vector()
    dist = 60000.0
    shape("MoonDisc", SPHERE, (-fwd.x * dist, -fwd.y * dist, -fwd.z * dist), (2500, 2500, 2500), "moon", folder=f)

    spawn_simple(unreal.SkyAtmosphere, "SkyAtmosphere", (0, 0, 0), folder=f)

    sky = spawn_simple(unreal.SkyLight, "SkyLight", (0, 0, 500), folder=f)
    sc = sky.get_component_by_class(unreal.SkyLightComponent)
    safe_call(sc.set_mobility, unreal.ComponentMobility.MOVABLE)
    safe_set(sc, "real_time_capture", True)
    safe_set(sc, "lower_hemisphere_is_black", False)
    safe_set(sc, "lower_hemisphere_color", unreal.LinearColor(0.02, 0.025, 0.04, 1.0))
    sc.set_intensity(SKY_LIGHT_INTENSITY)

    fog = spawn_simple(unreal.ExponentialHeightFog, "NightFog", (0, 0, 0), folder=f)
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    safe_call(fc.set_fog_density, FOG_DENSITY)
    safe_call(fc.set_fog_height_falloff, 0.25)
    safe_call(fc.set_fog_inscattering_color, unreal.LinearColor(0.03, 0.045, 0.09, 1.0))
    safe_call(fc.set_fog_max_opacity, 0.85)
    safe_call(fc.set_volumetric_fog, True)
    safe_set(fc, "volumetric_fog_scattering_distribution", 0.3)

    ppv = spawn_simple(unreal.PostProcessVolume, "PostProcess_Night", (0, 0, 0), folder=f)
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    for prop, val in (
        ("override_auto_exposure_min_brightness", True), ("auto_exposure_min_brightness", EXPOSURE_EV100),
        ("override_auto_exposure_max_brightness", True), ("auto_exposure_max_brightness", EXPOSURE_EV100),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.9),
        ("override_vignette_intensity", True), ("vignette_intensity", 0.45),
        ("override_white_temp", True), ("white_temp", 7200.0),
    ):
        safe_set(s, prop, val)
    ppv.set_editor_property("settings", s)

    # Yer (qor qatlami): yuqori yuzasi z=0
    box("Ground_Snow", (0, 0, -25), (20000, 20000, 50), "snow", folder=f)
    log("Osmon, oy, tuman va yer tayyor")


def build_street(rng):
    f = "Street"
    length = 7000.0
    box("Road", (0, 0, -24), (length, 800, 50), "road", folder=f)        # top z=1
    for side in (1, -1):
        y = side * 525
        box("Sidewalk_{}".format("N" if side > 0 else "S"), (0, y, -10), (length, 250, 50), "sidewalk", folder=f)
        box("Curb_{}".format("N" if side > 0 else "S"), (0, side * 405, -12), (length, 12, 50), "trim", folder=f)
        # Yo'l chetidagi qor uyumlari
        x = -length / 2 + 150
        while x < length / 2 - 150:
            if abs(x) > 140 or side < 0:  # uy darvozasi oldini ochiq qoldiramiz
                sx = rng.uniform(250, 480)
                shape("SnowBank", SPHERE, (x, side * 385, rng.uniform(-8, 4)),
                      (sx, rng.uniform(70, 110), rng.uniform(45, 75)), "snow",
                      r=rot(yaw=rng.uniform(-6, 6)), folder=f + "/SnowBanks")
            x += rng.uniform(260, 420)

    # Ko'cha chiroqlari
    for side in (1, -1):
        for i, x in enumerate(range(-3000, 3001, 1200)):
            xx = x + (600 if side < 0 else 0)
            if xx > 3300:
                continue
            y = side * 600
            lf = f + "/Lamps"
            shape("LampPost", CYL, (xx, y, 225), (16, 16, 450), "metal", folder=lf)
            box("LampHead", (xx, y - side * 30, 440), (40, 90, 14), "metal", folder=lf)
            box("LampGlass", (xx, y - side * 50, 428), (26, 26, 12), "lamp", folder=lf)
            box("LampSnowCap", (xx, y - side * 30, 451), (38, 85, 8), "snow", folder=lf)
            # GTX 1660 uchun: faqat uyga yaqin chiroqlar soya tashlaydi
            point_light("StreetLight", (xx, y - side * 50, 410), LAMP_CANDELA, (1.0, 0.72, 0.42),
                        shadows=abs(xx) <= 1300)
    log("Ko'cha, qor uyumlari va chiroqlar tayyor")


def pine_tree(label, x, y, h_scale, folder):
    s = h_scale
    shape(label + "_Trunk", CYL, (x, y, 50 * s), (30 * s, 30 * s, 100 * s), "wood", folder=folder)
    layers = ((260, 180, 160), (200, 150, 280), (130, 120, 390))
    for i, (w, h, z) in enumerate(layers):
        shape("{}_Leaves{}".format(label, i), CONE, (x, y, z * s), (w * s, w * s, h * s), "pine", folder=folder)
        shape("{}_Snow{}".format(label, i), CONE, (x, y, (z + h * 0.28) * s),
              (w * 0.72 * s, w * 0.72 * s, h * 0.6 * s), "snow", folder=folder)


def window(name, cx, cy, cz, facing, folder):
    """facing: 'front' (-Y tomonga qaraydi), 'left' (-X), 'right' (+X)."""
    w, h = 120.0, 140.0
    if facing == "front":
        def at(off):
            return (cx, cy - off, cz)

        def sz(a, d, c):
            return (a, d, c)
    else:
        sign = -1 if facing == "left" else 1

        def at(off):
            return (cx + sign * off, cy, cz)

        def sz(a, d, c):
            return (d, a, c)
    box(name + "_Frame", at(3), sz(w + 24, 10, h + 24), "trim", folder=folder)
    box(name + "_Glass", at(7), sz(w, 4, h), "window", folder=folder)
    box(name + "_MullionV", at(10), sz(6, 4, h), "trim", folder=folder)
    mz = at(10)
    box(name + "_MullionH", (mz[0], mz[1], cz + 15), sz(w, 4, 6), "trim", folder=folder)
    sill = at(15)
    box(name + "_Sill", (sill[0], sill[1], cz - h / 2 - 14), sz(w + 40, 30, 8), "trim", folder=folder)
    box(name + "_SillSnow", (sill[0], sill[1], cz - h / 2 - 5), sz(w + 30, 26, 10), "snow", folder=folder)


def build_house(rng):
    f = "House_01"
    hx, hy, w, d = HOUSE_X, HOUSE_Y, HOUSE_W, HOUSE_D
    wall_h = FLOOR_H * FLOORS
    eave_z = FOUND_H + wall_h
    ridge_z = eave_z + d / 2.0
    front_y = hy - d / 2.0
    house_tags = ("SantaHouse", "BigHouse", "LandOnRoof")

    box("Foundation", (hx, hy, FOUND_H / 2), (w + 40, d + 40, FOUND_H), "found", folder=f, tags=house_tags)
    box("Walls", (hx, hy, FOUND_H + wall_h / 2), (w, d, wall_h), "wall", folder=f, tags=house_tags)
    # Qavatlar orasidagi bezak chiziq
    box("FloorTrim", (hx, hy, FOUND_H + FLOOR_H), (w + 8, d + 8, 14), "trim", folder=f)

    # Tom uchburchagi (gable): 45 gradga burilgan kub, pastki yarmi devor ichida qoladi
    side = d / math.sqrt(2.0)
    box("Gable", (hx, hy, eave_z), (w, side, side), "wall", r=rot(roll=45.0), folder=f)

    # Tom qiyaliklari (45 gradus)
    t, overhang, snow_t = 22.0, 70.0, 16.0
    slope_len = (d / 2.0) * math.sqrt(2.0) + overhang + 20
    c45 = math.sqrt(0.5)
    for s_ in (1, -1):
        # to'g'ri burchakni UE'ning o'zidan so'rab tanlaymiz
        roll = 45.0
        rv = rot(roll=roll).get_right_vector()
        if rv.y * rv.z * s_ >= 0:
            roll = -45.0
        r = rot(roll=roll)
        my, mz = hy + s_ * d / 4.0, eave_z + d / 4.0          # qiyalik o'rtasi
        ny, nz = s_ * c45, c45                                   # tashqi normal
        dy, dz = s_ * c45, -c45                                  # pastga qarab yo'nalish
        shift = (overhang - 20) / 2.0
        cy = my + ny * (t / 2) + dy * shift
        cz = mz + nz * (t / 2) + dz * shift
        name = "Front" if s_ < 0 else "Back"
        box("Roof_" + name, (hx, cy, cz), (w + 100, slope_len, t), "roof", r=r, folder=f)
        box("RoofSnow_" + name, (hx, cy + ny * (t / 2 + snow_t / 2), cz + nz * (t / 2 + snow_t / 2)),
            (w + 90, slope_len - 30, snow_t), "snow", r=r, folder=f)
    shape("RidgeSnow", CYL, (hx, hy, ridge_z + 24), (40, 40, w + 90), "snow", r=rot(pitch=90.0), folder=f)

    # Mo'ri (old qiyalikda, ko'chadan ko'rinadi)
    chx, chy = hx + 260, hy - 180
    roof_z_here = ridge_z - 180
    ch_bottom, ch_top = roof_z_here - 60, ridge_z + 160
    ch_h = ch_top - ch_bottom
    chimney_tags = ("Chimney",)
    box("Chimney", (chx, chy, ch_bottom + ch_h / 2), (100, 100, ch_h), "wall", folder=f, tags=chimney_tags)
    box("ChimneyCap", (chx, chy, ch_top + 6), (120, 120, 14), "trim", folder=f)
    box("ChimneyHole", (chx, chy, ch_top + 13.5), (70, 70, 2), "hole", folder=f)
    for i, (ox, oy, sx, sy) in enumerate(((0, 52, 120, 16), (0, -52, 120, 16), (52, 0, 16, 90), (-52, 0, 16, 90))):
        box("ChimneySnow{}".format(i), (chx + ox, chy + oy, ch_top + 19), (sx, sy, 12), "snow", folder=f)

    # Derazalar
    z1, z2 = FOUND_H + 160, FOUND_H + FLOOR_H + 150
    for x in (-300, 300):
        window("Win_G_{}".format(x), hx + x, front_y, z1, "front", f + "/Windows")
    for x in (-300, 0, 300):
        window("Win_1_{}".format(x), hx + x, front_y, z2, "front", f + "/Windows")
    for fc, sx in (("left", -1), ("right", 1)):
        for z in (z1, z2):
            window("Win_{}_{}".format(fc, int(z)), hx + sx * w / 2, hy, z, fc, f + "/Windows")

    # Eshik, zinapoya, gulchambar
    door_z = FOUND_H + 110
    box("DoorFrame", (hx, front_y - 3, door_z + 5), (130, 10, 235), "trim", folder=f)
    box("Door", (hx, front_y - 7, door_z), (106, 8, 220), "door", folder=f, tags=("FrontDoor",))
    shape("DoorKnob", SPHERE, (hx + 38, front_y - 14, door_z - 5), (8, 8, 8), "gold", folder=f)
    shape("Wreath", SPHERE, (hx, front_y - 14, door_z + 55), (46, 10, 46), "pine", folder=f)
    for i in range(6):
        a = i * math.pi / 3
        shape("WreathBerry{}".format(i), SPHERE, (hx + math.cos(a) * 18, front_y - 20, door_z + 55 + math.sin(a) * 18),
              (7, 7, 7), "red", folder=f)
    box("Step", (hx, front_y - 45, FOUND_H / 2), (180, 90, FOUND_H), "found", folder=f)
    box("PorchRoof", (hx, front_y - 50, door_z + 150), (200, 110, 12), "roof", folder=f)
    box("PorchRoofSnow", (hx, front_y - 50, door_z + 162), (190, 100, 12), "snow", folder=f)
    point_light("PorchLight", (hx, front_y - 50, door_z + 130), 25.0, (1.0, 0.7, 0.4), radius=600, folder=f)

    # Hovli: yo'lak, panjara, archalar
    box("Path", (hx, (650 + front_y - 90) / 2, 1.5), (150, front_y - 90 - 650, 3), "sidewalk", folder=f + "/Yard")
    fence_y, back_y, half = 690.0, 2050.0, 820.0
    ff = f + "/Yard/Fence"

    def fence_line(p0, p1, gap=None):
        (x0, y0), (x1, y1) = p0, p1
        length = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(round(length / 200.0)))
        along_x = abs(x1 - x0) > abs(y1 - y0)
        for i in range(n + 1):
            px, py = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            if gap and gap[0] < px < gap[1]:
                continue
            box("FencePost", (px, py, 55), (12, 12, 110), "wood", folder=ff)
            box("FencePostSnow", (px, py, 114), (14, 14, 8), "snow", folder=ff)
        for i in range(n):
            ax, ay = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            bx, by = x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n
            mx, my = (ax + bx) / 2, (ay + by) / 2
            if gap and gap[0] - 100 < mx < gap[1] + 100:
                continue
            seg = length / n
            size = (seg, 6, 8) if along_x else (6, seg, 8)
            box("FenceRail", (mx, my, 40), size, "wood", folder=ff)
            box("FenceRail", (mx, my, 90), size, "wood", folder=ff)
            ssize = (seg, 8, 5) if along_x else (8, seg, 5)
            box("FenceRailSnow", (mx, my, 96), ssize, "snow", folder=ff)

    fence_line((-half, fence_y), (half, fence_y), gap=(-110, 110))
    fence_line((-half, fence_y), (-half, back_y))
    fence_line((half, fence_y), (half, back_y))
    fence_line((-half, back_y), (half, back_y))

    pine_tree("YardPine_A", hx - 620, 950, 1.3, f + "/Yard/Trees")
    pine_tree("YardPine_B", hx + 640, 1850, 1.0, f + "/Yard/Trees")
    pine_tree("StreetPine_A", -2300, 1100, 1.5, "Street/Trees")
    pine_tree("StreetPine_B", 2100, -1200, 1.2, "Street/Trees")
    pine_tree("StreetPine_C", -1500, -1500, 1.6, "Street/Trees")

    for _ in range(10):  # hovlidagi qor do'ngliklari
        x, y = rng.uniform(-750, 750), rng.uniform(720, 2000)
        if abs(x) < 560 and 850 < y < 1750:
            continue  # uy ichiga tushmasin
        shape("YardSnowMound", SPHERE, (x, y, -10), (rng.uniform(150, 300), rng.uniform(120, 250), rng.uniform(30, 55)),
              "snow", folder=f + "/Yard")

    # O'yin uchun belgilar (keyinroq Blueprint'lar shu nuqtalardan foydalanadi)
    spawn_simple(unreal.TargetPoint, "SledLanding_Roof", (hx - 150, hy, ridge_z + 60), folder=f + "/Gameplay",
                 tags=("SledLanding", "Roof"))
    spawn_simple(unreal.TargetPoint, "ChimneyEntry", (chx, chy, ch_top + 40), folder=f + "/Gameplay",
                 tags=("ChimneyEntry",))
    spawn_simple(unreal.TargetPoint, "ChildBed_1", (hx - 300, hy + 150, FOUND_H + FLOOR_H + 60), folder=f + "/Gameplay",
                 tags=("ChildBed",))
    log("Uy tayyor (2 qavat, tom, mo'ri, hovli)")


def build_player():
    spawn_simple(unreal.PlayerStart, "PlayerStart", (-700, -350, 120), r=rot(yaw=55.0), folder="Gameplay")
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    safe_call(ues.set_level_viewport_camera_info, unreal.Vector(-1100, -900, 450), rot(pitch=-12.0, yaw=50.0))


# ---------------------------------------------------------------------------
def open_or_create_level():
    asset_lib.make_directory("/Game/ComingSanta/Maps")
    if asset_lib.does_asset_exist(MAP_PATH):
        les.load_level(MAP_PATH)
        removed = 0
        for a in eas.get_all_level_actors():
            if a.actor_has_tag(GEN_TAG):
                eas.destroy_actor(a)
                removed += 1
        log("Mavjud xarita ochildi, eski {} ta aktor o'chirildi".format(removed))
    else:
        if not les.new_level(MAP_PATH):
            raise RuntimeError("Yangi xarita yaratilmadi: " + MAP_PATH)
        log("Yangi xarita yaratildi: " + MAP_PATH)


def build():
    rng = random.Random(2026)
    with unreal.ScopedSlowTask(7, "Coming Santa: qorli ko'cha qurilmoqda...") as task:
        task.make_dialog(True)
        task.enter_progress_frame(1, "Xarita")
        open_or_create_level()
        task.enter_progress_frame(1, "Materiallar")
        build_materials()
        task.enter_progress_frame(1, "Osmon va yorug'lik")
        build_environment()
        task.enter_progress_frame(1, "Ko'cha")
        build_street(rng)
        task.enter_progress_frame(1, "Uy")
        build_house(rng)
        build_player()
        task.enter_progress_frame(1, "Yog'ayotgan qor")
        try:
            import importlib
            import build_snowfall
            importlib.reload(build_snowfall)
            build_snowfall.build_snowfall()
        except Exception as exc:  # noqa: BLE001 - qor ishlamasa ham ko'cha saqlansin
            unreal.log_error("[ComingSanta] Qor yaratilmadi: {}".format(exc))
        task.enter_progress_frame(1, "Saqlash")
        les.save_current_level()
    log("TAYYOR! Xarita saqlandi: " + MAP_PATH)


if __name__ == "__main__":
    build()
