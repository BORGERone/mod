#!/usr/bin/env python3
"""Gate (Build 471): redstone activation of the spawner + a receiving/emitting redstone node.

Reuses the full Build 470 suite (which chains 469/468/467/466/465/464/... and the 449/450 pool
checks), keeping the inherited Probe452 / Probe462 / Probe465 retargets, and adds Probe471:

- the direction model of the redstone node (receive/emit, payload round-trips, legacy saves);
- RedstoneEmit471 against a fake server level: a pulse powers the block for one second and is
  dropped by the tick sweep, the continuous mode is an on/off switch, neighbours are notified;
- the white activation pin is the FIRST input row of the spawner card;
- the activation helpers that turn a redstone arrival into a wave.

Mixin behaviour cannot be replayed headlessly, so the wiring change, the signal hooks, the removed
If section and the dropdown hint hook are verified in the bytecode and in settledlands.mixins.json.
"""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build450_check
import build464_check
import build465_check
import build466_check
import build467_check
import build468_check
import build469_check
import build470_check
import disasm

VERSION_471 = "0.8.0-build471-redstone-activation-and-emitting-node"

NEW_MIXINS_471 = (
    "dev/settledlands/mixin/RedstoneEmitMixin471.class",
    "dev/settledlands/mixin/DropdownTipMixin471.class",
    "dev/settledlands/mixin/IfSectionRemoveMixin471.class",
    "dev/settledlands/mixin/RedstoneActivationSocketMixin471.class",
)

PROBE471_JAVA = r"""
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneEmit471;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.client.DropdownTips471;
import dev.settledlands.npc.client.RedstoneInspector469;
import dev.settledlands.npc.client.TrialCard446;
import dev.settledlands.trial.TrialActivation471;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

public class Probe471 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    /** A block state that names a block, so the neighbour notification has something to pass on. */
    static final class St extends BlockState {
        final Block block = new Block();
        @Override public Block getBlock() { return block; }
        @Override public boolean isAir() { return false; }
    }

    /** A server level with a hand-cranked clock that counts the neighbour notifications. */
    static final class World extends ServerLevel {
        long time = 1000L;
        int notified = 0;
        @Override public long getGameTime() { return time; }
        @Override public BlockState getBlockState(BlockPos p) { return new St(); }
        @Override public void updateNeighborsAt(BlockPos p, Block b) { notified++; }
    }

    static NpcDialogueGraph.Node redstone(NpcDialogueGraph g, String mode, String dir) {
        NpcDialogueGraph.Node n = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        RedstoneNode469.applyDefaults(n);
        RedstoneNode469.setMode(n, mode);
        RedstoneNode469.setDirection(n, dir);
        return n;
    }

    public static void main(String[] args) {
        // ---- direction model -----------------------------------------------------------
        check(RedstoneNode469.DIRECTIONS.length == 2, "two directions");
        check(RedstoneNode469.DEFAULT_DIRECTION.equals(RedstoneNode469.DIR_RECEIVE), "default receive");
        check(RedstoneNode469.EMIT_POWER == 15, "emit power 15");
        check(RedstoneNode469.EMIT_PULSE_TICKS == 20, "emit pulse one second");

        NpcDialogueGraph g = new NpcDialogueGraph();
        NpcDialogueGraph.Node rs = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        RedstoneNode469.applyDefaults(rs);
        check(RedstoneNode469.direction(rs).equals(RedstoneNode469.DIR_RECEIVE), "defaults to receiving");
        check(!RedstoneNode469.isEmit(rs), "not emitting by default");
        check(rs.action.equals("trigger:redstone:pulse"), "default payload unchanged from 469");
        check(RedstoneNode469.hasReceivingNode(g), "graph has a receiving node");

        RedstoneNode469.setDirection(rs, RedstoneNode469.DIR_EMIT);
        check(RedstoneNode469.isEmit(rs), "emitting after set");
        check(rs.action.equals("trigger:redstone:pulse|emit"), "direction rides after a bar");
        check(RedstoneNode469.mode(rs).equals(RedstoneNode469.MODE_PULSE), "mode survives the direction");
        check(!RedstoneNode469.hasReceivingNode(g), "an emit-only graph is not polled");
        check(RedstoneNode469.hasRedstoneNode(g), "but it is still a redstone graph");

        RedstoneNode469.setMode(rs, RedstoneNode469.MODE_CONTINUOUS);
        check(rs.action.equals("trigger:redstone:continuous|emit"), "direction survives the mode");
        check(RedstoneNode469.isContinuous(rs), "continuous read through the bar");
        check(RedstoneNode469.isEmit(rs), "still emitting");

        RedstoneNode469.setDirection(rs, RedstoneNode469.DIR_RECEIVE);
        check(rs.action.equals("trigger:redstone:continuous"), "receiving keeps the bare 469 payload");
        check(RedstoneNode469.isContinuous(rs), "mode survives the direction back");

        // A build-469 save, and the stripped prefix, both read as receiving.
        NpcDialogueGraph.Node legacy = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        legacy.action = "trigger:redstone:continuous";
        check(RedstoneNode469.direction(legacy).equals(RedstoneNode469.DIR_RECEIVE), "legacy save receives");
        legacy.action = "redstone:pulse|emit";
        check(RedstoneNode469.isEmit(legacy), "stripped prefix with a direction");
        check(RedstoneNode469.mode(legacy).equals(RedstoneNode469.MODE_PULSE), "stripped prefix mode");
        legacy.action = "trigger:redstone:pulse|nonsense";
        check(RedstoneNode469.direction(legacy).equals(RedstoneNode469.DIR_RECEIVE), "unknown dir -> receive");

        check(RedstoneNode469.normalizeDirection(null).equals(RedstoneNode469.DIR_RECEIVE), "null dir");
        check(RedstoneNode469.normalizeDirection("  EMIT ").equals(RedstoneNode469.DIR_EMIT), "dir trimmed");
        check(RedstoneNode469.direction(null).equals(RedstoneNode469.DIR_RECEIVE), "null node dir");
        check(!RedstoneNode469.isEmit(null), "null node does not emit");
        for (int i = 0; i < RedstoneNode469.DIRECTIONS.length; i++) {
            String d = RedstoneNode469.directionByIndex(i);
            check(RedstoneNode469.directionIndex(d) == i, "direction index round-trip " + i);
            check(RedstoneNode469.directionKey(d).equals("gui.settledlands.redstone.dir_" + d),
                    "direction lang key " + i);
            check(RedstoneNode469.directionHintKey(d).equals("gui.settledlands.redstone.dirhint_" + d),
                    "direction hint key " + i);
        }
        check(RedstoneNode469.directionByIndex(99).equals(RedstoneNode469.DEFAULT_DIRECTION), "dir clamp");
        check(RedstoneNode469.modeHintKey("continuous").equals("gui.settledlands.redstone.hint_continuous"),
                "mode hint key");

        // ---- the emitter ---------------------------------------------------------------
        RedstoneEmit471.clearAll();
        World w = new World();
        BlockPos pos = new BlockPos(2178, 63, -16);
        check(!RedstoneEmit471.any(), "nothing emits at the start");
        check(RedstoneEmit471.powerAt(w, pos) == 0, "unpowered block reads 0");

        NpcDialogueGraph.Node recv = redstone(g, RedstoneNode469.MODE_PULSE, RedstoneNode469.DIR_RECEIVE);
        check(!RedstoneEmit471.trigger(w, pos, recv), "a receiving node does not power the block");
        check(RedstoneEmit471.powerAt(w, pos) == 0, "still 0 after a receiving node");

        NpcDialogueGraph.Node pulse = redstone(g, RedstoneNode469.MODE_PULSE, RedstoneNode469.DIR_EMIT);
        check(RedstoneEmit471.trigger(w, pos, pulse), "pulse powers the block");
        check(RedstoneEmit471.any(), "registry is not empty");
        check(RedstoneEmit471.powerAt(w, pos) == 15, "pulse is full strength");
        check(w.notified == 1, "neighbours were told once");
        check(!RedstoneEmit471.isHeld(w, pos), "a pulse is not held");
        check(RedstoneEmit471.powerAt(w, new BlockPos(2178, 64, -16)) == 0, "the neighbour is not a source");
        check(RedstoneEmit471.powerAt("not a level", pos) == 0, "a non-level getter reads 0");
        check(RedstoneEmit471.powerAt(w, null) == 0, "null position reads 0");

        w.time += RedstoneNode469.EMIT_PULSE_TICKS - 1;
        check(RedstoneEmit471.powerAt(w, pos) == 15, "still powered one tick before the end");
        w.time += 1;
        check(RedstoneEmit471.powerAt(w, pos) == 0, "the second is over");
        RedstoneEmit471.tickLevel(w);
        check(!RedstoneEmit471.any(), "the tick sweep dropped the expired pulse");
        check(w.notified == 2, "neighbours were told it went off");

        // A new signal restarts the second.
        RedstoneEmit471.trigger(w, pos, pulse);
        w.time += 10;
        RedstoneEmit471.trigger(w, pos, pulse);
        w.time += 15;
        check(RedstoneEmit471.powerAt(w, pos) == 15, "a new signal restarts the second");
        RedstoneEmit471.tickLevel(w);
        check(RedstoneEmit471.any(), "the refreshed pulse is still alive");
        RedstoneEmit471.clearAll();
        check(!RedstoneEmit471.any(), "clearAll empties the registry");

        // «Непрерывный» is a switch: on, stays on, off, on again.
        NpcDialogueGraph.Node flip = redstone(g, RedstoneNode469.MODE_CONTINUOUS, RedstoneNode469.DIR_EMIT);
        check(RedstoneEmit471.trigger(w, pos, flip), "first signal turns it on");
        check(RedstoneEmit471.isHeld(w, pos), "the continuous mode holds");
        check(RedstoneEmit471.powerAt(w, pos) == 15, "held block is powered");
        w.time += 100000L;
        RedstoneEmit471.tickLevel(w);
        check(RedstoneEmit471.powerAt(w, pos) == 15, "a held block never expires");
        check(RedstoneEmit471.any(), "still registered after a long time");
        check(RedstoneEmit471.trigger(w, pos, flip), "second signal is handled");
        check(RedstoneEmit471.powerAt(w, pos) == 0, "second signal turns it off");
        check(!RedstoneEmit471.any(), "off means unregistered");
        RedstoneEmit471.trigger(w, pos, flip);
        check(RedstoneEmit471.powerAt(w, pos) == 15, "third signal turns it on again");
        RedstoneEmit471.clear(w, pos);
        check(RedstoneEmit471.powerAt(w, pos) == 0, "clear forgets the place");
        check(!RedstoneEmit471.any(), "nothing left");
        check(!RedstoneEmit471.trigger(null, pos, flip), "null level is refused");
        check(!RedstoneEmit471.trigger(w, null, flip), "null position is refused");
        check(!RedstoneEmit471.trigger(w, pos, null), "null node is refused");
        RedstoneEmit471.clearAll();

        // ---- the white activation pin comes first ---------------------------------------
        check(TrialCard446.rowOf(TrialModule447.SLOT_RADIUS) == 0, "white activation is the first row");
        check(TrialCard446.rowOf(TrialModule447.SLOT_MODE) == 1, "mode is the second row");
        check(TrialCard446.inputPinY(TrialModule447.SLOT_RADIUS) == TrialCard446.INPUT_PIN_Y0,
                "white pin sits on the top row");
        check(TrialCard446.inputPinY(TrialModule447.SLOT_RADIUS)
                < TrialCard446.inputPinY(TrialModule447.SLOT_MODE), "white pin is above the mode pin");
        boolean[] seen = new boolean[TrialModule447.MODULE_COUNT];
        for (int s = 0; s < TrialModule447.MODULE_COUNT; s++) {
            int row = TrialCard446.rowOf(s);
            check(row >= 0 && row < TrialModule447.MODULE_COUNT, "row in range " + s);
            check(!seen[row], "no two slots share row " + row);
            seen[row] = true;
            int y = TrialCard446.inputPinY(s);
            check(y >= 24 && y <= TrialCard446.CARD_H - 16, "pin inside the card " + s);
            if (s >= 2) check(row == s, "later slots keep their row " + s);
        }

        // ---- redstone into the activation input -----------------------------------------
        NpcDialogueGraph tg = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(tg);
        check(hub != null, "trial hub exists");
        NpcDialogueGraph.Node radiusMod =
                TrialModule447.connectedModule(tg, hub, TrialModule447.SLOT_RADIUS);
        check(radiusMod != null, "activation module is wired to the hub");
        check(TrialActivation471.isHubArrival(hub), "the hub is an arrival point");
        check(!TrialActivation471.isHubArrival(radiusMod), "a module is not the hub");
        check(!TrialActivation471.isHubArrival(null), "null is not the hub");
        check(!TrialActivation471.fedByRedstone(tg, radiusMod), "unwired activation is not redstone-fed");

        NpcDialogueGraph.Node src = redstone(tg, RedstoneNode469.MODE_PULSE, RedstoneNode469.DIR_RECEIVE);
        src.next = radiusMod.id;
        check(TrialActivation471.fedByRedstone(tg, radiusMod), "redstone feeds the activation card");
        check(TrialModule447.hasIncomingControl(tg, radiusMod), "the wire is visible to the module");
        check(!TrialModule447.isSpawnRadius(tg, radiusMod), "redstone carries no radius");
        check(TrialModule447.spawnRadiusValue(tg, radiusMod) == 0, "so the spawn radius stays unset");

        RedstoneNode469.setDirection(src, RedstoneNode469.DIR_EMIT);
        check(!TrialActivation471.fedByRedstone(tg, radiusMod), "an emitting node is not an activation source");
        RedstoneNode469.setDirection(src, RedstoneNode469.DIR_RECEIVE);
        check(TrialActivation471.fedByRedstone(tg, radiusMod), "receiving again activates");

        src.next = hub.id;
        check(!TrialActivation471.fedByRedstone(tg, radiusMod), "wired to the hub, not to the module");
        check(TrialActivation471.startWaveFromChain(null, hub, null) == false, "no origin, no wave");
        check(TrialActivation471.startWaveFromChain(null, radiusMod, null) == false, "a module is not the hub");
        check(TrialActivation471.startWaveForModule(null, tg, radiusMod, null) == false,
                "an unfeedable module starts nothing");

        // ---- dropdown rows and their hover hints ----------------------------------------
        check(RedstoneInspector469.modeDropdownEntries().size() == 2, "two mode rows");
        check(RedstoneInspector469.directionDropdownEntries().size() == 2, "two direction rows");
        check(RedstoneInspector469.modeDropdownTips(RedstoneNode469.DIR_RECEIVE).size() == 2,
                "one hint per mode, receiving");
        check(RedstoneInspector469.modeDropdownTips(RedstoneNode469.DIR_EMIT).size() == 2,
                "one hint per mode, emitting");
        check(RedstoneInspector469.directionDropdownTips().size() == 2, "one hint per direction");
        check(DropdownTips471.ROW_HEIGHT == 14, "row height matches the stock popup");
        check(DropdownTips471.MAX_VISIBLE == 7, "visible rows match the stock popup");
        check(DropdownTips471.MIN_WIDTH == 90, "min width matches the stock popup");
        DropdownTips471.attach(null, null);
        check(!DropdownTips471.hasTips(null), "no hints without a dropdown");
        Object fake = new Object();
        DropdownTips471.attach(fake, RedstoneInspector469.directionDropdownTips());
        check(DropdownTips471.hasTips(fake), "hints attach");
        check(DropdownTips471.tipsOf(fake).size() == 2, "hints read back");
        DropdownTips471.attach(fake, null);
        check(!DropdownTips471.hasTips(fake), "null clears the hints");
        DropdownTips471.render(fake, null, 0, 0, false, null, 0);

        System.out.println("BUILD471_OK=true checks=" + checks);
    }
}
"""


def stub_layers_471():
    import patch_build471  # noqa: F401  (applies the 471 layer on top of 470 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe471(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_471())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        merged.mkdir()
        stubs_out.mkdir()
        probe_out.mkdir()
        for layer in layers:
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
            raise SystemExit("probe471 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe471.java"
        probe_src.write_text(PROBE471_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe471 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe471"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD471_OK=true" not in r3.stdout:
            raise SystemExit("Probe471 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def _method_names(cf):
    cp = cf["cp"]
    out = []
    for _acc, n, _d, _attrs in cf["methods"]:
        try:
            out.append(cp[n][1])
        except Exception:
            pass
    return out


def verify_build471_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/npc/RedstoneNode469.class": (
                b"direction", b"setDirection", b"isEmit", b"hasReceivingNode", b"emit", b"receive"),
            "dev/settledlands/npc/RedstoneEmit471.class": (
                b"powerAt", b"tickLevel", b"isHeld", b"updateNeighborsAt"),
            "dev/settledlands/npc/RadiusPass354.class": (
                b"hasReceivingNode", b"tickLevel", b"isEmit"),
            "dev/settledlands/npc/BlockTrigger351.class": (
                b"isHubArrival", b"startWaveFromChain", b"RedstoneEmit471", b"isEmit"),
            "dev/settledlands/npc/client/TrialCard446.class": (b"rowOf", b"inputPinY"),
            "dev/settledlands/npc/client/DropdownTips471.class": (b"renderTooltip", b"attach"),
            "dev/settledlands/npc/client/RedstoneInspector469.class": (
                b"directionDropdownEntries", b"modeDropdownTips", b"directionDropdownTips"),
            "dev/settledlands/trial/TrialActivation471.class": (
                b"isHubArrival", b"startWaveFromChain", b"fedByRedstone", b"startWaveForModule"),
            "dev/settledlands/trial/TrialModule447.class": (b"startWaveForModule",),
            "dev/settledlands/mixin/TrialControlWiringMixin446.class": (b"isRedstoneNode",),
            "dev/settledlands/mixin/RedstoneEmitMixin471.class": (
                b"getSignal", b"getDirectSignal", b"BlockBehaviour$BlockStateBase"),
            "dev/settledlands/mixin/DropdownTipMixin471.class": (b"renderPopup", b"NpcUi$NpcDropdown"),
            "dev/settledlands/mixin/IfSectionRemoveMixin471.class": (b"incomingIfSection",),
            "dev/settledlands/mixin/RedstoneActivationSocketMixin471.class": (
                b"hubSlotAt", b"linkFrom"),
        }
        for rel, markers in expectations.items():
            data = body(rel)
            for marker in markers:
                if marker not in data:
                    errors.append(f"{rel} is missing {marker!r}")

        # The four new mixins must carry no synthetic lambda of their own.
        for rel in NEW_MIXINS_471:
            cf = disasm.parse_class(body(rel))
            for name in _method_names(cf):
                if name.startswith("lambda$"):
                    errors.append(f"{rel} carries a synthetic lambda {name}")

        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        common = doc.get("mixins", [])
        client = doc.get("client", [])
        if "RedstoneEmitMixin471" not in common:
            errors.append("RedstoneEmitMixin471 is not registered as a common mixin")
        for name in ("DropdownTipMixin471", "IfSectionRemoveMixin471",
                     "RedstoneActivationSocketMixin471"):
            if name not in client:
                errors.append(f"{name} is not registered as a client mixin")
        if client and client[0] != "NpcDropdownFirst333":
            errors.append("NpcDropdownFirst333 must stay first in the client mixins")
        if client and client[-1] != "GraphHover448Mixin":
            errors.append("GraphHover448Mixin must stay last in the client mixins")

        for lang, keys in (
            ("ru_ru", {
                "gui.settledlands.redstone.dir_receive": "Принимающий",
                "gui.settledlands.redstone.dir_emit": "Отдающий",
            }),
            ("en_us", {
                "gui.settledlands.redstone.dir_receive": "Receiving",
                "gui.settledlands.redstone.dir_emit": "Emitting",
            }),
        ):
            table = json.loads(zf.read(f"assets/settledlands/lang/{lang}.json").decode("utf-8"))
            for key, want in keys.items():
                if table.get(key) != want:
                    errors.append(f"{lang}: {key} is {table.get(key)!r}, expected {want!r}")
            for key in ("gui.settledlands.redstone.dir_label",
                        "gui.settledlands.redstone.dirhint_receive",
                        "gui.settledlands.redstone.dirhint_emit",
                        "gui.settledlands.redstone.emithint_pulse",
                        "gui.settledlands.redstone.emithint_continuous"):
                if key not in table:
                    errors.append(f"{lang}: missing {key}")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build471_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # The same inherited retargets Build 469/470 needed.
    build469_check.apply_inherited_retargets()

    build464_check.VERSION_464 = VERSION_471
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    build467_check.verify_build467_bytecode(jar_path, errors)
    build468_check.verify_build468_bytecode(jar_path, errors)
    build469_check.verify_build469_bytecode(jar_path, errors)
    build470_check.verify_build470_bytecode(jar_path, errors)
    verify_build471_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = build467_check._run_probe467(jar_path)
    out468 = build468_check._run_probe468(jar_path)
    out469 = build469_check._run_probe469(jar_path)
    out470 = build470_check._run_probe470(jar_path)
    out471 = _run_probe471(jar_path)
    print("build471_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  " + out470)
    print("  " + out471)
    print("  verified: full Build 464 suite (version 471) + Build 465-470 bytecode "
          "+ Probe465-470 + Probe471 (direction, emitter, first white pin, activation)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
