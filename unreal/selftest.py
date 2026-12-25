"""Run the Knight Kit editor steps against a stubbed 'unreal' module.

This cannot prove the Unreal API exists - nothing can, without an engine. It proves the
scripts are internally consistent: no typos in my own helpers, no bad tuple unpacking,
no attribute that only fails at runtime, and the whole five-step flow executes.
"""
import sys, types, os

PROJ = "/tmp/kgtest"
PYDIR = os.path.join(PROJ, "Content", "Python")
sys.path.insert(0, PYDIR)

LOG = {"log": 0, "warn": 0, "error": 0, "errors": []}

# ---------------------------------------------------------------- stubs ------
u = types.ModuleType("unreal")

def _log(msg): LOG["log"] += 1
def _warn(msg): LOG["warn"] += 1
def _err(msg): LOG["error"] += 1; LOG["errors"].append(str(msg))

u.log, u.log_warning, u.log_error = _log, _warn, _err

class _Paths:
    @staticmethod
    def project_dir(): return PROJ + "/"
    @staticmethod
    def project_content_dir(): return PROJ + "/Content/"
    @staticmethod
    def convert_relative_path_to_full(p): return p
u.Paths = _Paths
u.SystemLibrary = types.SimpleNamespace(get_engine_version=lambda: "5.9.0-stub")

class _Obj:
    """Stands in for a UObject asset."""
    def __init__(self, path): self._path = path; self._props = {}; self.modified = False
    def get_path_name(self): return self._path
    def get_name(self): return self._path.rsplit("/", 1)[-1].split(".")[0]
    def modify(self): self.modified = True
    def set_editor_property(self, name, value):
        if name in ("mesh", "anim_class", "weapon_mesh", "montage") and value is not None:
            assert hasattr(value, "get_path_name"), "soft property must get a loaded object, got %r" % (value,)
        self._props[name] = value
    def get_editor_property(self, name, default=None): return self._props.get(name, default)
    def set_mobility(self, m): self._props["mobility"] = m

class _Struct:
    def __init__(self): self._props = {}
    def set_editor_property(self, n, v): self._props[n] = v
    def get_editor_property(self, n): return self._props.get(n)

u.AttackStep = _Struct

THE_ASSETS = {
    "/Game/Characters/SKM_Knight.SKM_Knight": "SkeletalMesh",
    "/Game/Characters/ABP_Knight.ABP_Knight": "AnimBlueprint",
    "/Game/Anims/AM_Slash1.AM_Slash1": "AnimMontage",
    "/Engine/BasicShapes/Cube.Cube": "StaticMesh",
}
CREATED = {}

class _AssetData:
    def __init__(self, cls): self.asset_class_path = types.SimpleNamespace(asset_name=cls)
    def is_valid(self): return True

def _find_asset_data(path):
    key = path if path in THE_ASSETS or path in CREATED else None
    if key is None:
        tail = path.rsplit("/", 1)[-1]
        name = tail.split(".")[0]
        key = "{}.{}".format(path.rsplit(".", 1)[0], name) if "." in tail else path
    if key in THE_ASSETS: return _AssetData(THE_ASSETS[key])
    if key in CREATED: return _AssetData("KnightConfig")
    return _AssetData("Unknown")

class _EAL:
    @staticmethod
    def does_asset_exist(path):
        obj = path if "." in path.rsplit("/", 1)[-1] else path + "." + path.rsplit("/", 1)[-1]
        return obj in THE_ASSETS or obj in CREATED
    @staticmethod
    def load_asset(path):
        obj = path if "." in path.rsplit("/", 1)[-1] else path + "." + path.rsplit("/", 1)[-1]
        if obj in CREATED: return CREATED[obj]
        if obj in THE_ASSETS: return _Obj(obj)
        return None
    @staticmethod
    def save_loaded_asset(asset, force=False):
        assert force is False, "save must force only_if_is_dirty=False"
        return True
    @staticmethod
    def list_assets(root, recursive=True, include_folder=False): return list(THE_ASSETS)
    @staticmethod
    def find_asset_data(path): return _find_asset_data(path)
u.EditorAssetLibrary = _EAL

class _Tools:
    def create_asset(self, asset_name, package_path, asset_class, factory):
        path = "{}/{}.{}".format(package_path, asset_name, asset_name)
        CREATED[path] = _Obj(path)
        return CREATED[path]
u.AssetToolsHelpers = types.SimpleNamespace(get_asset_tools=lambda: _Tools())
u.DataAssetFactory = lambda: types.SimpleNamespace(set_editor_property=lambda n, v: None)

u.load_asset = _EAL.load_asset
def _load_object(outer, path):
    if path.endswith("_C"):
        base = path[:-2]
        return _Obj(base) if _EAL.does_asset_exist(base) else None
    return _EAL.load_asset(path)
u.load_object = _load_object
u.load_class = _load_object

# --- editor world / actors
class _ActorStub(_Obj):
    def __init__(self):
        super().__init__("/Game/Maps/Courtyard.Level:Actor")
        self.label = None; self.tags = []; self.scale = None
        self.static_mesh_component = _Obj("/Temp/SMC")
    def set_actor_label(self, name): self.label = name
    def set_actor_scale3d(self, v): self.scale = v
    def get_components_by_class(self, cls): return []
    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)

class _World(_Obj):
    def __init__(self, package): super().__init__(package); self.package = package
    def get_outer(self): return types.SimpleNamespace(get_name=lambda: self.package)

class _Actors:
    def __init__(self): self.actors = []; self.world = _World("/Game/Maps/Courtyard")
    def get_all_level_actors(self): return list(self.actors)
    def spawn_actor_from_class(self, cls, location, rotation=None):
        a = cls()
        self.actors.append(a); return a
    def destroy_actor(self, actor):
        if actor in self.actors: self.actors.remove(actor)

ACTORS = _Actors()
u.EditorActorSubsystem = type("EditorActorSubsystem", (), {})
u.UnrealEditorSubsystem = type("UnrealEditorSubsystem", (), {})
u.LevelEditorSubsystem = type("LevelEditorSubsystem", (), {})
u.EditorLevelLibrary = types.SimpleNamespace(get_editor_world=lambda: ACTORS.world)

class _EditorWorld:
    def get_editor_world(self): return ACTORS.world
    def get_game_world(self): return GAME["world"]
class _Saver:
    def save_current_level(self): return True
    def is_in_play_in_editor(self): return PIE["running"]
    def editor_request_begin_play(self): PIE["running"] = True
    def editor_request_end_play(self): PIE["running"] = False

u.get_editor_subsystem = lambda cls: {
    u.EditorActorSubsystem: ACTORS,
    u.UnrealEditorSubsystem: _EditorWorld(),
    u.LevelEditorSubsystem: _Saver(),
}[cls]

class _ClassStub:
    def __init__(self, name): self._name = name
    def get_name(self): return self._name

_Obj.get_class = lambda self: _ClassStub(type(self).__name__)

PIE = {"running": False}
CALLBACKS = {}
GAME = {"world": None, "pawn": None, "actors": [], "hud": None}

def _register(fn):
    handle = len(CALLBACKS) + 1
    CALLBACKS[handle] = fn
    return handle
u.register_slate_post_tick_callback = _register
u.unregister_slate_post_tick_callback = lambda h: CALLBACKS.pop(h, None)

u.GameplayStatics = types.SimpleNamespace(
    get_player_pawn=lambda world, index: GAME["pawn"],
    get_all_actors_of_class=lambda world, cls: GAME["actors"],
    get_player_controller=lambda world, index: types.SimpleNamespace(get_hud=lambda: GAME["hud"]),
)

u.Vector = lambda x=0.0, y=0.0, z=0.0: ("vec", x, y, z)
u.Rotator = lambda p=0.0, y=0.0, r=0.0: ("rot", p, y, r)
u.LinearColor = lambda r=0.0, g=0.0, b=0.0, a=1.0: ("col", r, g, b, a)
u.ComponentMobility = types.SimpleNamespace(STATIC=0, MOVABLE=1, STATIONARY=2)
u.StaticMeshActor = type("StaticMeshActor", (_ActorStub,), {})
u.PlayerStart = type("PlayerStart", (_ActorStub,), {})
u.DirectionalLight = type("DirectionalLight", (_ActorStub,), {})
u.DirectionalLightComponent = type("DirectionalLightComponent", (_ActorStub,), {})
u.SkyLight = type("SkyLight", (_ActorStub,), {})
u.SkyLightComponent = type("SkyLightComponent", (), {})
u.SkyAtmosphere = type("SkyAtmosphere", (_ActorStub,), {})
class _LightCompBase: pass
u.LightComponentBase = _LightCompBase
u.KnightTeam = types.SimpleNamespace(PLAYER="KnightTeam.PLAYER", ENEMY="KnightTeam.ENEMY")
u.KnightConfig = type("KnightConfig", (), {})
u.KnightCharacter = type("KnightCharacter", (_ActorStub,), {})
u.KnightGameMode = type("KnightGameMode", (), {})
u.KnightHUD = type("KnightHUD", (), {})
u.NavMeshBoundsVolume = type("NavMeshBoundsVolume", (_ActorStub,), {})

sys.modules["unreal"] = u
# ----------------------------------------------------------------------------

import json
from knightkit import build, discover, smoke, ue, verify, wire   # noqa: E402

manifest_file = os.path.join(PROJ, "asset_manifest.json")
orig = open(manifest_file).read()

def reset():
    open(manifest_file, "w").write(orig)
    CREATED.clear()
    ACTORS.actors.clear()
    LOG["error"] = 0; LOG["errors"].clear()

def check(label, fn, expect_ok=True):
    before = LOG["error"]
    ok, result = ue.guard(label, fn)
    status = "PASS" if ok and (LOG["error"] == before) else "FAIL"
    print("{:<28} {}  (errors+{}, warnings={})".format(label, status, LOG["error"] - before, LOG["warn"]))
    if status == "FAIL":
        print("   errors:", LOG["errors"][-3:])
    return ok

print("=== pass 1: empty slots (greybox fallback) ===")
reset()
check("check/level_state", lambda: ue.level_state())
check("discover (empty project)", discover.run)
check("config -> DA_*", lambda: build.build_data_assets(ue.load_manifest()))
check("level -> greybox", lambda: build.build_level(ue.load_manifest(), build.build_data_assets(ue.load_manifest())))
check("verify (greybox)", verify.run)
labels = [a.label for a in ACTORS.actors if getattr(a, "label", None)]
kinds = {}
for a in ACTORS.actors:
    kinds[type(a).__name__] = kinds.get(type(a).__name__, 0) + 1
print("   actors spawned: {} {}".format(len(ACTORS.actors), kinds))
assert kinds.get("StaticMeshActor", 0) == 16, "expected 16 greybox pieces, got %s" % kinds.get("StaticMeshActor")
assert kinds.get("PlayerStart", 0) == 1, "PlayerStart missing"
assert kinds.get("DirectionalLight", 0) == 1, "lights missing"
assert kinds.get("SkyLight", 0) == 1, "skylight missing"
def _tags(a): return [str(t) for t in a.get_editor_property("tags", [])]
enemies = [a for a in ACTORS.actors if "KKEnemy" in _tags(a)]
boss = [a for a in ACTORS.actors if "KKBoss" in _tags(a)]
print("   enemies: {}  boss: {}".format(len(enemies), len(boss)))
assert len(enemies) == 8 and len(boss) == 1, "enemy/boss placement wrong"
for e in enemies + boss:
    assert e.get_editor_property("config") is not None, "enemy without a config = friendly guard bug"
print("   every enemy has a config assigned")

print()
print("=== pass 2: resolved slots (fake knight assets) ===")
reset()
m = json.loads(orig)
m["slots"]["player.mesh"]["resolved"] = "/Game/Characters/SKM_Knight.SKM_Knight"
m["slots"]["player.anim_class"]["resolved"] = "/Game/Characters/ABP_Knight.ABP_Knight"
m["slots"]["anims.attack_1"]["resolved"] = "/Game/Anims/AM_Slash1.AM_Slash1"
open(manifest_file, "w").write(json.dumps(m, indent=2))
check("config with real assets", lambda: build.build_data_assets(ue.load_manifest()))
da = CREATED["/Game/Knight/DA_Player.DA_Player"]
print("   DA_Player.mesh ->", da._props["mesh"].get_path_name())
print("   DA_Player.anim_class ->", da._props["anim_class"].get_path_name())
print("   combo step0 montage ->", da._props["combo"][0].get_property if False else da._props["combo"][0]._props.get("montage"))
check("level (with art)", lambda: build.build_level(ue.load_manifest(), build.build_data_assets(ue.load_manifest())))
check("verify (with art)", verify.run)

print()
print("=== pass 3: bad path must warn, not crash ===")
reset()
m = json.loads(orig)
m["slots"]["player.mesh"]["resolved"] = "/Game/Nope/DoesNotExist.DoesNotExist"
open(manifest_file, "w").write(json.dumps(m, indent=2))
before_err = LOG["error"]
ok = build.build_data_assets(ue.load_manifest())
print("   build survived:", bool(ok), "| recorded as missing:", ue.MISSING)

print()
print("=== pass 4: untitled level must not force a save ===")
reset()
ACTORS.world = _World("/Temp/Untitled_1")
check("level on untitled map", lambda: build.build_level(ue.load_manifest(), build.build_data_assets(ue.load_manifest())))
print("   warnings include 'not saved':", LOG["warn"] > 0)

print()
print("=== pass 5: refused config assignment removes the actor ===")
reset()
real_set = _Obj.set_editor_property
def refusing(self, name, value):
    if name == "config": raise RuntimeError("property is read-only")
    return real_set(self, name, value)
_Obj.set_editor_property = refusing
check("level with refused configs", lambda: build.build_level(ue.load_manifest(), build.build_data_assets(ue.load_manifest())))
left = [a for a in ACTORS.actors if "KKEnemy" in _tags(a)]
orphans = [a for a in ACTORS.actors if isinstance(a, u.KnightCharacter) and a.get_editor_property("config") is None]
print("   enemies left behind:", len(left), " unconfigured knights:", len(orphans), "(both must be 0)")
assert len(left) == 0 and len(orphans) == 0
_Obj.set_editor_property = real_set

# ---------------------------------------------------------------- smoke ----
def _knight(team, possessed=True, hp=120.0, boss=False):
    k = u.KnightCharacter()
    k.set_editor_property("team", "KnightTeam." + team)
    k.set_editor_property("controller", _Ctrl("/Temp/Ctrl") if possessed else None)
    health = types.SimpleNamespace(get_health=lambda: hp, get_max_health=lambda: 120.0)
    k.get_health_component = lambda: health
    k.get_controller = lambda: k.get_editor_property("controller")
    k.get_team = lambda: k.get_editor_property("team")
    if boss:
        cfg = _Obj("/Game/Knight/DA_Boss.DA_Boss")
        cfg.set_editor_property("b_is_boss", True)
        k.get_config = lambda: cfg
    else:
        k.get_config = lambda: None
    return k

class _Ctrl(_Obj):
    pass

def _run_smoke(pawn, enemies, label):
    GAME["world"] = _World("/Game/Maps/UEDPIE_0_Courtyard")
    GAME["pawn"] = pawn
    GAME["actors"] = ([pawn] if pawn else []) + enemies
    GAME["hud"] = _Obj("/Temp/HUD")
    PIE["running"] = False
    CALLBACKS.clear()
    LOG["errors"].clear(); before = LOG["error"]
    ok = smoke.run()
    for _ in range(5):
        for handle, fn in list(CALLBACKS.items()):
            fn(1.0)
    verdict = [e for e in LOG["errors"] if "SMOKE TEST" in e]
    for extra in LOG["errors"]:
        print("      |", extra)
    print("{:<34} started={} stopped={} verdict={}".format(
        label, ok, not PIE["running"], (verdict[0].split(":")[0] if verdict else "PASSED")))
    return ok, verdict

print()
print("=== pass 6: smoke, healthy game ===")
reset()
players = _knight("PLAYER")
enemies = [_knight("ENEMY") for _ in range(8)] + [_knight("ENEMY", boss=True)]
_run_smoke(players, enemies, "healthy (8 guards + boss)")
assert not [e for e in LOG["errors"] if "SMOKE TEST FAILED" in e], "smoke should pass"

print("=== pass 7: smoke, wrong GameMode pawn ===")
reset()
wrong = _Obj("/Temp/DefaultPawn")
_run_smoke(wrong, enemies, "pawn is DefaultPawn")
assert [e for e in LOG["errors"] if "SMOKE TEST FAILED" in e], "smoke must fail on a default pawn"

print("=== pass 8: smoke, enemies without AI ===")
reset()
_run_smoke(_knight("PLAYER"), [_knight("ENEMY", possessed=False) for _ in range(3)], "enemies unpossessed")
assert [e for e in LOG["errors"] if "SMOKE TEST FAILED" in e], "smoke must fail when no AI possessed"

print()
print("=== pass 9: skeleton mismatch detection ===")
reset()
m = json.loads(orig)
m["slots"]["player.mesh"]["resolved"] = "/Game/Characters/SKM_Knight.SKM_Knight"
m["slots"]["player.anim_class"]["resolved"] = "/Game/Characters/ABP_Knight.ABP_Knight"
open(manifest_file, "w").write(json.dumps(m, indent=2))
build.build_level(ue.load_manifest(), build.build_data_assets(ue.load_manifest()))
LOG["errors"].clear()
_orig_load = u.load_asset
def patched_load(path):
    obj = _orig_load(path)
    if obj is None: return None
    if "SKM_Knight" in path: obj.set_editor_property("skeleton", _Obj("/Game/SK_A.SK_A"))
    if "ABP_Knight" in path: obj.set_editor_property("target_skeleton", _Obj("/Game/SK_B.SK_B"))
    return obj
u.load_asset = patched_load
verify.run()
mismatch = [e for e in LOG["errors"] if "different skeletons" in e]
print("   mismatch reported:", bool(mismatch))
assert mismatch, "verify must catch a mesh/anim skeleton mismatch"
u.load_asset = _orig_load

reset()
print()
print("TOTALS: log={} warn={} error={}".format(LOG["log"], LOG["warn"], LOG["error"]))
