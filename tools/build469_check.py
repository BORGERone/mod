#!/usr/bin/env python3
"""Gate (Build 469): white activation input -> spawn radius, and the «Редстоун сигнал» node.

Reuses the full Build 468 suite (which chains 467/466/465/464/... and the 449/450 pool checks) with
the expected version bumped to 469, keeping the inherited Probe465 default-budget retarget. Adds:
  * Build 469 bytecode surface: RedstoneNode469 + its card/inspector/mixins, the pass reads
    SignalGetter#getBestNeighborSignal and fires redstoneEvents, the walk steps over the node,
    BlockMenu363 exposes isRedstoneRow, TrialModule447 carries the spawn-radius bridge.
  * Probe469: redstone mode model (defaults, parse, clamp, index round-trip, graph scan), the menu
    row mapping (appended without moving any earlier row), and the radius input semantics - a wired
    «В радиусе» sets BOTH ranges, an unwired slot keeps its own two numbers.
"""

import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build450_check
import build452_check
import build464_check
import build465_check
import build466_check
import build467_check
import build468_check

VERSION_469 = "0.8.0-build469-trial-activation-redstone-signal"

PROBE469_JAVA = r"""
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.client.BlockMenu363;
import dev.settledlands.trial.TrialConfig446;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;

public class Probe469 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    public static void main(String[] args) {
        // ---- part 3: the redstone node model -------------------------------------------
        check(RedstoneNode469.ACTION_PREFIX.equals("trigger:redstone:"), "action prefix");
        check(RedstoneNode469.MODES.length == 2, "two modes");
        check(RedstoneNode469.DEFAULT_MODE.equals(RedstoneNode469.MODE_PULSE), "default pulse");
        check(RedstoneNode469.CONTINUOUS_PERIOD_TICKS == 20, "continuous period 20t");
        check(RedstoneNode469.ACCENT_COLOR == 0xFFE0393E, "red accent");

        NpcDialogueGraph g = new NpcDialogueGraph();
        NpcDialogueGraph.Node rs = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        RedstoneNode469.applyDefaults(rs);
        check(RedstoneNode469.isRedstoneNode(rs), "is redstone node");
        check(rs.type == NpcDialogueGraph.TRIGGER && rs.special == 0, "stock trigger carrier");
        check(RedstoneNode469.mode(rs).equals(RedstoneNode469.MODE_PULSE), "defaults to pulse");
        check(!RedstoneNode469.isContinuous(rs), "not continuous by default");
        check(RedstoneNode469.hasRedstoneNode(g), "graph scan finds it");

        RedstoneNode469.setMode(rs, RedstoneNode469.MODE_CONTINUOUS);
        check(RedstoneNode469.isContinuous(rs), "continuous after set");
        check(rs.action.equals("trigger:redstone:continuous"), "action carries the mode");
        check(RedstoneNode469.isRedstoneNode(rs), "still a redstone node");
        RedstoneNode469.setMode(rs, "nonsense");
        check(RedstoneNode469.mode(rs).equals(RedstoneNode469.MODE_PULSE), "unknown mode -> pulse");
        check(RedstoneNode469.normalizeMode(null).equals(RedstoneNode469.MODE_PULSE), "null mode");
        check(RedstoneNode469.normalizeMode("  CONTINUOUS ").equals(RedstoneNode469.MODE_CONTINUOUS),
                "mode is trimmed and lower-cased");
        check(RedstoneNode469.isRedstoneAction("redstone:pulse"), "stripped prefix accepted");
        check(!RedstoneNode469.isRedstoneAction("trial_mod:radius:14|4"), "other action is not redstone");
        check(!RedstoneNode469.isRedstoneAction(null), "null action is not redstone");
        for (int i = 0; i < RedstoneNode469.MODES.length; i++) {
            String m = RedstoneNode469.modeByIndex(i);
            check(RedstoneNode469.modeIndex(m) == i, "mode index round-trip " + i);
            check(RedstoneNode469.modeKey(m).equals("gui.settledlands.redstone.mode_" + m),
                    "mode lang key " + i);
        }
        check(RedstoneNode469.modeByIndex(99).equals(RedstoneNode469.DEFAULT_MODE), "index clamp");
        // A plain trigger and a module node are never mistaken for a redstone source.
        NpcDialogueGraph.Node plain = g.add(NpcDialogueGraph.TRIGGER, 40, 0);
        plain.action = "say hello";
        check(!RedstoneNode469.isRedstoneNode(plain), "plain trigger is not redstone");
        check(!RedstoneNode469.isRedstoneNode(null), "null node is not redstone");

        // ---- part 3: the palette row is appended, nothing earlier moves -----------------
        int count = BlockMenu363.count();
        int stock = BlockMenu363.rows().length;
        check(BlockMenu363.isRedstoneRow(count - 1), "redstone row is appended last");
        check(BlockMenu363.isVarDataRow(count - 2), "variable row keeps its place before it");
        check(!BlockMenu363.isRedstoneRow(count - 2), "redstone is not the variable row");
        check(BlockMenu363.isTeleportRow(stock), "teleport row unchanged");
        check(BlockMenu363.isTrialControlRow(stock + 1), "trial control row unchanged");
        check(BlockMenu363.isCreateBlockRow(stock + 2), "create block row unchanged");
        check(!BlockMenu363.isRedstoneRow(stock + 2), "redstone does not steal the create-block row");
        check(count == stock + 5, "one row was appended");
        check(BlockMenu363.isVarDataRow(14), "block/door: variable is still compact row 14");
        check(BlockMenu363.isRedstoneRow(15), "block/door: redstone is compact row 15");
        check(BlockMenu363.stockRow(count - 1) == -1, "redstone row is an extra row, not a stock one");
        check(BlockMenu363.colour(15) == RedstoneNode469.ACCENT_COLOR, "redstone row is painted red");
        check(BlockTrigger351.typeForRow(2) == NpcDialogueGraph.TRIGGER, "stock trigger row intact");

        // ---- part 2: the radius input ----------------------------------------------------
        NpcDialogueGraph tg = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(tg);
        check(hub != null, "trial hub exists");
        NpcDialogueGraph.Node radiusMod = TrialModule447.connectedModule(tg, hub, TrialModule447.SLOT_RADIUS);
        check(radiusMod != null, "radius module is wired to the hub");
        check(TrialModule447.supportsConditionalInput(radiusMod), "radius slot accepts an input");
        check(!TrialModule447.isSpawnRadius(tg, radiusMod), "unwired: plain activation node");
        check(TrialModule447.radiusSource(tg, radiusMod) == null, "unwired: no radius source");
        check(TrialModule447.spawnRadiusValue(tg, radiusMod) == 0, "unwired: no spawn radius");

        // Unwired, the module keeps its own two numbers.
        TrialModule447.RadiusData own = new TrialModule447.RadiusData();
        own.activationRange = 20;
        own.spawnRange = 5;
        TrialModule447.writeRadius(radiusMod, own);
        TrialConfig446 before = TrialConfig446.defaults();
        TrialModule447.applyToConfig(tg, radiusMod, before);
        check(before.activationRange == 20, "unwired keeps activation 20");
        check(before.spawnRange == 5, "unwired keeps spawn 5");

        // Wire a «В радиусе» node into it: one radius drives BOTH ranges.
        NpcDialogueGraph.Node zone = tg.add(NpcDialogueGraph.CHECK, 0, 0);
        zone.checkRadius = 9;
        zone.next = radiusMod.id;
        check(TrialModule447.isSpawnRadius(tg, radiusMod), "wired: becomes spawn radius");
        check(TrialModule447.radiusSource(tg, radiusMod) == zone, "wired: source is the zone node");
        check(TrialModule447.spawnRadiusValue(tg, radiusMod) == 9, "wired: radius 9");
        TrialConfig446 after = TrialConfig446.defaults();
        TrialModule447.applyToConfig(tg, radiusMod, after);
        check(after.activationRange == 9, "wired: activation follows the zone");
        check(after.spawnRange == 9, "wired: spawn follows the zone");

        // The hub config is recompiled from the modules, so the spawner itself sees both ranges.
        TrialModule447.syncCardConfig(tg);
        TrialConfig446 live = TrialConfig446.fromJson(hub.action);
        check(live.activationRange == 9, "hub activation 9");
        check(live.spawnRange == 9, "hub spawn 9");

        // A «Цель» node works the same way, and the radius is clamped like its ring.
        zone.next = -1;
        NpcDialogueGraph.Node target = tg.add(NpcDialogueGraph.RADIUS, 0, 0);
        target.radius = 200;
        target.next = radiusMod.id;
        check(TrialModule447.spawnRadiusValue(tg, radiusMod) == 64, "target radius clamped to 64");

        // Unplugging returns the slot to a plain white activation node.
        target.next = -1;
        check(!TrialModule447.isSpawnRadius(tg, radiusMod), "unplugged: activation node again");
        TrialConfig446 back = TrialConfig446.defaults();
        TrialModule447.applyToConfig(tg, radiusMod, back);
        check(back.activationRange == 20 && back.spawnRange == 5, "unplugged: own numbers return");

        // An IF wire activates the slot but carries no radius of its own.
        NpcDialogueGraph.Node cond = tg.add(NpcDialogueGraph.IF, 0, 0);
        cond.next = radiusMod.id;
        check(TrialModule447.hasIncomingControl(tg, radiusMod), "IF feeds the slot");
        check(!TrialModule447.isSpawnRadius(tg, radiusMod), "IF is not a radius source");

        System.out.println("BUILD469_OK=true checks=" + checks);
    }
}
"""


def _run_probe469(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    stub_layers = list(build464_check_stub_layers())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        merged.mkdir()
        stubs_out.mkdir()
        probe_out.mkdir()
        for layer in stub_layers:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        (merged / "net/minecraft/core/registries/BuiltInRegistries.java").write_text(
            build464_check.TEST_BUILT_IN_REGISTRIES_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/item/ItemStack.java").write_text(
            build464_check.TEST_ITEM_STACK_JAVA, encoding="utf-8")
        (merged / "net/minecraft/client/Minecraft.java").write_text(
            build464_check.TEST_MINECRAFT_JAVA, encoding="utf-8")
        (merged / "com/mojang/blaze3d/vertex/PoseStack.java").write_text(
            build464_check.TEST_POSE_STACK_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/level/saveddata/SavedData.java").write_text(
            build464_check.TEST_SAVED_DATA_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/level/storage/DimensionDataStorage.java").write_text(
            build464_check.TEST_DIMENSION_DATA_STORAGE_JAVA, encoding="utf-8")
        for rel_stub, body_stub in build464_check.TEST_MINECRAFT_EXTRA_STUBS.items():
            dst_stub = merged / rel_stub
            dst_stub.parent.mkdir(parents=True, exist_ok=True)
            dst_stub.write_text(body_stub, encoding="utf-8")
        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(jar_path), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("probe469 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe469.java"
        probe_src.write_text(PROBE469_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe469 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe469"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD469_OK=true" not in r3.stdout:
            raise SystemExit("Probe469 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def build464_check_stub_layers():
    import patch_build464

    return patch_build464.STUB_LAYERS


def verify_build469_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())
        for required in (
            "dev/settledlands/npc/RedstoneNode469.class",
            "dev/settledlands/npc/client/RedstoneCard469.class",
            "dev/settledlands/npc/client/RedstoneInspector469.class",
            "dev/settledlands/npc/client/RedstoneInspector469$Host.class",
            "dev/settledlands/mixin/RedstoneInspectorMixin469.class",
            "dev/settledlands/mixin/RedstoneGraphUiMixin469.class",
        ):
            if required not in names:
                errors.append("missing " + required)
        node = zf.read("dev/settledlands/npc/RedstoneNode469.class")
        for marker in (b"trigger:redstone:", b"isRedstoneNode", b"isContinuous", b"hasRedstoneNode"):
            if marker not in node:
                errors.append("RedstoneNode469 missing " + marker.decode())
        ticker = zf.read("dev/settledlands/npc/RadiusPass354.class")
        for marker in (b"redstoneEvents", b"redstonePower", b"getBestNeighborSignal",
                       b"net/minecraft/world/level/SignalGetter"):
            if marker not in ticker:
                errors.append("RadiusPass354 missing " + marker.decode())
        logic = zf.read("dev/settledlands/npc/BlockTrigger351.class")
        if b"isRedstoneNode" not in logic or b"isRedstoneAction" not in logic:
            errors.append("BlockTrigger351 does not step over / skip the redstone node")
        menu = zf.read("dev/settledlands/npc/client/BlockMenu363.class")
        if b"isRedstoneRow" not in menu:
            errors.append("BlockMenu363 has no redstone row")
        for palette in ("NpcBlockGraph351Mixin", "NpcChestPalette396Mixin",
                        "NpcDoorGraph382Mixin", "NpcTrialPalette446Mixin"):
            blob = zf.read("dev/settledlands/mixin/%s.class" % palette)
            if b"isRedstoneRow" not in blob:
                errors.append(palette + " cannot create the redstone node")
        module = zf.read("dev/settledlands/trial/TrialModule447.class")
        for marker in (b"radiusSource", b"isSpawnRadius", b"spawnRadiusValue"):
            if marker not in module:
                errors.append("TrialModule447 missing " + marker.decode())
        card = zf.read("dev/settledlands/npc/client/TrialModuleCard447.class")
        if b"gui.settledlands.trial.mod.spawn_radius" not in card:
            errors.append("module card does not name the spawn radius")
        hub = zf.read("dev/settledlands/npc/client/TrialCard446.class")
        if b"gui.settledlands.trial.mod.spawn_radius" not in hub:
            errors.append("hub card does not name the spawn radius")
        inspector = zf.read("dev/settledlands/npc/client/RedstoneInspector469.class")
        if b"modeDropdownEntries" not in inspector:
            errors.append("redstone inspector has no mode dropdown")
        import json

        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        client = doc.get("client", [])
        for hook in ("RedstoneGraphUiMixin469", "RedstoneInspectorMixin469"):
            if hook not in client:
                errors.append(hook + " is not registered as a client mixin")
        for lang in ("ru_ru", "en_us"):
            table = json.loads(zf.read("assets/settledlands/lang/%s.json" % lang).decode("utf-8"))
            for key in ("gui.settledlands.redstone.menu", "gui.settledlands.redstone.mode_pulse",
                        "gui.settledlands.redstone.mode_continuous",
                        "gui.settledlands.trial.mod.spawn_radius"):
                if key not in table:
                    errors.append("%s missing %s" % (lang, key))


def apply_inherited_retargets() -> bool:
    """Retarget the inherited expectations that Build 469 deliberately changed.

    The older gate files are never edited: their probe sources are patched in memory, so every later
    build that chains this suite (470+) gets the same three corrections from one place.
    """
    # Build 467 changed the default budget 0 -> 200.
    build465_check.PROBE465_JAVA = build465_check.PROBE465_JAVA.replace(
        'check(legacy.maxWaveWeight == 0, "default budget 0 (legacy)");',
        'check(legacy.maxWaveWeight == 200, "default budget 200 (Build 467)");')

    # Build 469 made the radius slot an activation input, so Probe452's "only pools take an input"
    # expectation is retargeted here.
    old452 = ("            boolean expected = (s == TrialModule447.SLOT_MOBS "
              "|| s == TrialModule447.SLOT_REWARDS);")
    new452 = ("            boolean expected = (s == TrialModule447.SLOT_MOBS "
              "|| s == TrialModule447.SLOT_REWARDS\n"
              "                    || s == TrialModule447.SLOT_RADIUS); // Build 469 activation input")
    if old452 not in build452_check.PROBE452_JAVA:
        print("ERROR: Probe452 conditional-input expectation not found to retarget", file=sys.stderr)
        return False
    build452_check.PROBE452_JAVA = build452_check.PROBE452_JAVA.replace(old452, new452)

    # Build 469 appends one palette row (redstone) after every existing row, so the two inherited
    # row-count expectations grow by one. Every row *index* is unchanged, so nothing else moves.
    for old_count, new_count, where in ((15, 16, "block/door"), (17, 18, "trial-spawner")):
        old_line = 'check(BlockMenu363.count() == %d,' % old_count
        new_line = 'check(BlockMenu363.count() == %d,' % new_count
        if old_line not in build464_check.PROBE462_JAVA:
            print("ERROR: Probe462 %s row-count expectation not found" % where, file=sys.stderr)
            return False
        build464_check.PROBE462_JAVA = build464_check.PROBE462_JAVA.replace(old_line, new_line)
    return True


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build469_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    if not apply_inherited_retargets():
        return 1

    build464_check.VERSION_464 = VERSION_469
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    build467_check.verify_build467_bytecode(jar_path, errors)
    build468_check.verify_build468_bytecode(jar_path, errors)
    verify_build469_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = build467_check._run_probe467(jar_path)
    out468 = build468_check._run_probe468(jar_path)
    out469 = _run_probe469(jar_path)
    print("build469_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  verified: full Build 464 suite (version 469) + Build 465/466/467/468 bytecode "
          "+ Probe465/466/467/468 + Build 469 activation/redstone surface + Probe469")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
