# -*- coding: utf-8 -*-
"""
Coming Santa - yog'ayotgan qor.

Qanday ishlaydi:
  * Skript ~16 000 ta juda kichik qor parchasidan iborat bitta mesh yasaydi (SM_Snowfall).
  * M_Snowfall materiali har bir parchani kameraga qaratadi (billboard), pastga tushiradi,
    shamolda chayqatadi va doim kamera atrofidagi "qutida" aylantirib turadi.
  * Natija: Niagara'siz, bitta draw call - GTX 1660 uchun juda yengil.
    Qor kamera bilan birga yuradi, shuning uchun chanada uchganda ham ishlaydi.

Ishga tushirish: build_snow_street.py buni avtomatik chaqiradi.
Faqat qorni yangilash uchun: Tools -> Execute Python Script... -> build_snowfall.py

Sozlash (skriptsiz): Content/ComingSanta/Materials/M_Snowfall_Inst ni oching:
  FallSpeed (sm/s), Sway (chayqalish), FlakeSize, Brightness, BoxSize.
"""

import math
import os
import random

import unreal

MAT_DIR = "/Game/ComingSanta/Materials"
MESH_DIR = "/Game/ComingSanta/Meshes"
GEN_TAG = "CS_Generated"
SNOW_TAG = "CS_Snowfall"

FLAKE_COUNT = 16000      # ko'proq = qalinroq qor (GTX 1660 uchun 30 000 gacha bemalol)
BOX_SIZE = 2500.0        # kamera atrofidagi qor qutisi (sm)
FALL_SPEED = 110.0       # sm/s
SWAY = 25.0              # sm
FLAKE_SIZE = 1.0         # ko'paytiruvchi
BRIGHTNESS = 0.35        # EXPOSURE_EV100 = -1 uchun mos

mel = unreal.MaterialEditingLibrary
asset_lib = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty


def log(msg):
    unreal.log("[ComingSanta/Snow] " + msg)


def safe_set(obj, prop, value):
    try:
        obj.set_editor_property(prop, value)
        return True
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning("[ComingSanta/Snow] '{}' o'rnatilmadi: {}".format(prop, exc))
        return False


# ---------------------------------------------------------------------------
# 1) MESH: OBJ faylini yozib, import qilamiz
# ---------------------------------------------------------------------------
def write_flakes_obj(path, count, box, seed=1225):
    """Har bir parcha - juda kichik (0.01 sm) kvadrat. Haqiqiy o'lchamni material beradi.
    UV kodlash: U = o'lcham_sinfi + {0.25|0.75}, V = tezlik_sinfi + {0.25|0.75}.
    """
    rng = random.Random(seed)
    tiny = 0.01
    half = box / 2.0
    with open(path, "w") as f:
        f.write("# Coming Santa snowfall flakes\n")
        for _ in range(count):
            x, y, z = (rng.uniform(-half, half) for _ in range(3))
            f.write("v {:.5f} {:.5f} {:.5f}\n".format(x, y, z))
            f.write("v {:.5f} {:.5f} {:.5f}\n".format(x + tiny, y, z))
            f.write("v {:.5f} {:.5f} {:.5f}\n".format(x + tiny, y + tiny, z))
            f.write("v {:.5f} {:.5f} {:.5f}\n".format(x, y + tiny, z))
        for _ in range(count):
            k, m = rng.randint(0, 7), rng.randint(0, 7)
            for du, dv in ((0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75)):
                f.write("vt {} {}\n".format(k + du, m + dv))
        for i in range(count):
            a = i * 4 + 1
            f.write("f {0}/{0} {1}/{1} {2}/{2}\n".format(a, a + 1, a + 2))
            f.write("f {0}/{0} {1}/{1} {2}/{2}\n".format(a, a + 2, a + 3))


def import_flake_mesh():
    saved = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
    obj_path = os.path.join(saved, "Generated", "SM_Snowfall.obj")
    os.makedirs(os.path.dirname(obj_path), exist_ok=True)
    write_flakes_obj(obj_path, FLAKE_COUNT, BOX_SIZE)

    asset_lib.make_directory(MESH_DIR)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", obj_path)
    task.set_editor_property("destination_path", MESH_DIR)
    task.set_editor_property("destination_name", "SM_Snowfall")
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    asset_tools.import_asset_tasks([task])

    sm = None
    for p in task.get_editor_property("imported_object_paths") or []:
        obj = unreal.load_asset(p)
        if isinstance(obj, unreal.StaticMesh):
            sm = obj
            break
    if sm is None:
        for p in asset_lib.list_assets(MESH_DIR, recursive=True):
            obj = unreal.load_asset(p)
            if isinstance(obj, unreal.StaticMesh) and "snowfall" in obj.get_name().lower():
                sm = obj
                break
    if sm is None:
        raise RuntimeError("SM_Snowfall import qilinmadi (OBJ: {})".format(obj_path))

    # Nanite WPO'li shaffof material bilan ishlamaydi - o'chiramiz
    try:
        ns = sm.get_editor_property("nanite_settings")
        if ns.get_editor_property("enabled"):
            ns.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", ns)
    except Exception as exc:  # noqa: BLE001
        unreal.log_warning("[ComingSanta/Snow] Nanite sozlanmadi: {}".format(exc))
    asset_lib.save_loaded_asset(sm)
    log("Mesh tayyor: {} ({} parcha)".format(sm.get_path_name(), FLAKE_COUNT))
    return sm


# ---------------------------------------------------------------------------
# 2) MATERIAL
# ---------------------------------------------------------------------------
class Graph(object):
    def __init__(self, mat):
        self.mat = mat
        self.x = -2400

    def n(self, cls, y=0, **props):
        node = mel.create_material_expression(self.mat, cls, self.x, y)
        self.x += 40
        for k, v in props.items():
            safe_set(node, k, v)
        return node

    @staticmethod
    def link(a, b, inp="", out=""):
        mel.connect_material_expressions(a, out, b, inp)

    def op(self, cls, a, b=None, const_b=None, y=0):
        node = self.n(cls, y)
        self.link(a, node, "A")
        if b is not None:
            self.link(b, node, "B")
        elif const_b is not None:
            safe_set(node, "const_b", const_b)
        return node

    def one(self, cls, src, y=0, **props):
        node = self.n(cls, y, **props)
        self.link(src, node, "")
        return node

    def scalar(self, name, value, y=0):
        return self.n(unreal.MaterialExpressionScalarParameter, y, parameter_name=name, default_value=value)

    def mask(self, src, comp, y=0):
        flags = {c: (c == comp) for c in "rgba"}
        return self.one(unreal.MaterialExpressionComponentMask, src, y, **flags)

    def vec3(self, x, y_, z, y=0):
        return self.n(unreal.MaterialExpressionConstant3Vector, y, constant=unreal.LinearColor(x, y_, z, 1.0))


def build_material():
    asset_lib.make_directory(MAT_DIR)
    path = MAT_DIR + "/M_Snowfall"
    if asset_lib.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = asset_tools.create_asset("M_Snowfall", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())

    safe_set(mat, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    safe_set(mat, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    safe_set(mat, "two_sided", True)

    g = Graph(mat)
    Add, Sub, Mul, Div = (unreal.MaterialExpressionAdd, unreal.MaterialExpressionSubtract,
                          unreal.MaterialExpressionMultiply, unreal.MaterialExpressionDivide)

    # Parametrlar
    p_speed = g.scalar("FallSpeed", FALL_SPEED, -600)
    p_sway = g.scalar("Sway", SWAY, -500)
    p_size = g.scalar("FlakeSize", FLAKE_SIZE, -400)
    p_box = g.scalar("BoxSize", BOX_SIZE, -300)
    p_bright = g.scalar("Brightness", BRIGHTNESS, 600)
    p_color = g.n(unreal.MaterialExpressionVectorParameter, 700, parameter_name="SnowColor",
                  default_value=unreal.LinearColor(0.85, 0.92, 1.0, 1.0))

    t = g.n(unreal.MaterialExpressionTime, -200)
    cam = g.n(unreal.MaterialExpressionCameraPositionWS, -100)
    pos = g.n(unreal.MaterialExpressionWorldPosition, 0)
    safe_set(pos, "world_position_shader_offset",
             unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    uv = g.n(unreal.MaterialExpressionTextureCoordinate, 100)

    # UV -> burchak (+-1), o'lcham sinfi, tezlik sinfi
    u, v = g.mask(uv, "r", 100), g.mask(uv, "g", 200)
    cu = g.op(Mul, g.op(Sub, g.one(unreal.MaterialExpressionFrac, u), const_b=0.5), const_b=4.0)
    cv = g.op(Mul, g.op(Sub, g.one(unreal.MaterialExpressionFrac, v), const_b=0.5), const_b=4.0)
    size_cls = g.one(unreal.MaterialExpressionAbs, g.one(unreal.MaterialExpressionFloor, u))
    speed_cls = g.one(unreal.MaterialExpressionAbs, g.one(unreal.MaterialExpressionFloor, v))
    size = g.op(Mul, g.op(Add, g.op(Mul, size_cls, const_b=0.3), const_b=0.8), p_size)          # 0.8..2.9 sm
    speed = g.op(Mul, g.op(Add, g.op(Mul, speed_cls, const_b=0.08), const_b=0.7), p_speed)

    # Kameraga qaragan kvadrat (billboard)
    right = g.one(unreal.MaterialExpressionTransform, g.vec3(1, 0, 0), 300,
                  transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_VIEW,
                  transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    up = g.one(unreal.MaterialExpressionTransform, g.vec3(0, 1, 0), 400,
               transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_VIEW,
               transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    corner = g.op(Mul, g.op(Add, g.op(Mul, right, cu), g.op(Mul, up, cv)), size)

    # Tushish + chayqalish
    pz = g.mask(pos, "b")
    px = g.mask(pos, "r")
    sin_x = g.one(unreal.MaterialExpressionSine, g.op(Add, g.op(Mul, pz, const_b=0.004), g.op(Mul, t, const_b=0.9)),
                  period=6.2831853)
    sin_y = g.one(unreal.MaterialExpressionSine, g.op(Add, g.op(Mul, px, const_b=0.0033), g.op(Mul, t, const_b=0.7)),
                  period=6.2831853)
    sway_x, sway_y = g.op(Mul, sin_x, p_sway), g.op(Mul, sin_y, p_sway)
    fall = g.op(Mul, g.op(Mul, t, speed), const_b=-1.0)
    move = g.op(unreal.MaterialExpressionAppendVector, g.op(unreal.MaterialExpressionAppendVector, sway_x, sway_y), fall)

    # Kamera atrofidagi qutida aylantirish: wrapped = (frac(rel/box + 0.5) - 0.5) * box
    rel = g.op(Sub, g.op(Add, pos, move), cam)
    wrapped = g.op(Mul, g.op(Sub, g.one(unreal.MaterialExpressionFrac,
                                        g.op(Add, g.op(Div, rel, p_box), const_b=0.5)), const_b=0.5), p_box)
    wpo = g.op(Add, g.op(Sub, g.op(Add, cam, wrapped), pos), corner)
    mel.connect_material_property(wpo, "", MP.MP_WORLD_POSITION_OFFSET)

    # Rang va shaffoflik: qutining chetida va kameraga juda yaqinda yo'qoladi
    pix_pos = g.n(unreal.MaterialExpressionWorldPosition, 800)
    dist = g.op(unreal.MaterialExpressionDistance, pix_pos, cam, y=800)
    far_fade = g.one(unreal.MaterialExpressionSaturate,
                     g.op(Div, g.op(Sub, g.op(Mul, p_box, const_b=0.5), dist), const_b=400.0), 800)
    near_fade = g.one(unreal.MaterialExpressionSaturate, g.op(Div, g.op(Sub, dist, const_b=25.0), const_b=60.0), 900)
    opacity = g.op(Mul, g.op(Mul, far_fade, near_fade), const_b=0.9, y=850)
    mel.connect_material_property(opacity, "", MP.MP_OPACITY)
    emissive = g.op(Mul, p_color, p_bright, y=650)
    mel.connect_material_property(emissive, "", MP.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    asset_lib.save_loaded_asset(mat)

    inst_path = MAT_DIR + "/M_Snowfall_Inst"
    if asset_lib.does_asset_exist(inst_path):
        mi = unreal.load_asset(inst_path)
    else:
        mi = asset_tools.create_asset("M_Snowfall_Inst", MAT_DIR, unreal.MaterialInstanceConstant,
                                      unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, mat)
    asset_lib.save_loaded_asset(mi)
    log("Material tayyor: " + inst_path)
    return mi


# ---------------------------------------------------------------------------
# 3) SAHNAGA QO'YISH
# ---------------------------------------------------------------------------
def place_in_level(sm, mi):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():
        if a.actor_has_tag(SNOW_TAG):
            eas.destroy_actor(a)
    actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 600), unreal.Rotator(0, 0, 0))
    actor.set_actor_label("Snowfall")
    actor.set_folder_path("Environment")
    actor.set_editor_property("tags", [unreal.Name(GEN_TAG), unreal.Name(SNOW_TAG)])
    smc = actor.static_mesh_component
    try:
        smc.set_mobility(unreal.ComponentMobility.MOVABLE)
    except Exception:  # noqa: BLE001
        pass
    smc.set_static_mesh(sm)
    smc.set_material(0, mi)
    for prop, val in (("cast_shadow", False), ("bounds_scale", 400.0),
                      ("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False),
                      ("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)):
        safe_set(smc, prop, val)
    try:
        smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    except Exception:  # noqa: BLE001
        safe_set(smc, "collision_profile_name", "NoCollision")
    log("Qor sahnaga qo'yildi")
    return actor


def build_snowfall(save_level=False):
    sm = import_flake_mesh()
    mi = build_material()
    place_in_level(sm, mi)
    if save_level:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("TAYYOR! Viewport 'Realtime' rejimida bo'lsa, qor darhol yog'adi.")


if __name__ == "__main__":
    build_snowfall(save_level=True)
