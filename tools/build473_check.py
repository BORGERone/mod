#!/usr/bin/env python3
"""Gate (Build 473): redstone really starts the wave, and the white input takes every white wire.

Reuses the full Build 472 suite (which chains 471/470/469/... and the 449/450 pool checks), keeping the
inherited retargets, and adds Probe473:

- RadiusPass354.hasFiringEvent now counts a receiving redstone node, so a spawner graph whose only
  source is redstone is polled at all (this is the bug that made a torch do nothing);
- an emitting redstone node is still not a source, and a redstone node with nothing to run is not one;
- TrialActivation473.isWhiteSource accepts every palette node the editor offers a white port on, and
  refuses module cards, the hub itself, special nodes and the stats card;
- the whole chain redstone -> Trigger -> hub is walked to the hub, which is where the wave starts.

Mixin behaviour cannot be replayed headlessly, so the widened connect, the new drop hook, the painted
white wire and the lit pin are verified in the bytecode and in settledlands.mixins.json.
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
import build471_check
import build472_check
import disasm

VERSION_473 = "0.8.0-build473-redstone-fires-and-white-input-open"

PROBE473_JAVA = r"""
import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusPass354;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.trial.TrialActivation473;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import net.minecraft.server.level.ServerLevel;

public class Probe473 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    static NpcDialogueGraph.Node redstone(NpcDialogueGraph g) {
        NpcDialogueGraph.Node n = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        RedstoneNode469.applyDefaults(n);
        return n;
    }

    public static void main(String[] args) {
        // ---- 1. a redstone-only spawner graph must be polled at all ----------------------
        NpcDialogueGraph g = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(g);
        check(hub != null, "trial hub exists");
        check(!RadiusPass354.hasFiringEvent(g), "a fresh spawner graph has no firing source");

        NpcDialogueGraph.Node rs = redstone(g);
        rs.next = hub.id;
        check(RedstoneNode469.hasReceivingNode(g), "the graph has a receiving redstone node");
        check(RadiusPass354.hasFiringEvent(g),
                "BUG 473: a redstone-only spawner graph IS a firing graph now");
        check(!RadiusPass354.isEventNode(rs), "the redstone node is still not an event TYPE");
        check(RedstoneNode469.isRedstoneNode(rs), "it is a redstone node");

        // An emitting node is a step, not a source: nothing to poll.
        NpcDialogueGraph g2 = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub2 = TrialGraph446.trialNode(g2);
        NpcDialogueGraph.Node emit = redstone(g2);
        RedstoneNode469.setDirection(emit, RedstoneNode469.DIR_EMIT);
        emit.next = hub2.id;
        check(!RadiusPass354.hasFiringEvent(g2), "an emit-only graph is not polled");
        RedstoneNode469.setDirection(emit, RedstoneNode469.DIR_RECEIVE);
        check(RadiusPass354.hasFiringEvent(g2), "switching it to receiving makes it a source");

        // The rule is the one the four event types already use: an output, a trigger list or a
        // non-blank action. A redstone node carries its config in the action, so it counts even with
        // no wire - the pass itself then skips it, because it has nothing to run.
        NpcDialogueGraph g3 = new NpcDialogueGraph();
        NpcDialogueGraph.Node idle = redstone(g3);
        idle.next = -1;
        idle.triggers.clear();
        check(RadiusPass354.hasFiringEvent(g3), "a configured redstone node counts, like an event node");
        // A plain «Триггер» with nothing to run is still not a firing source.
        NpcDialogueGraph g4 = new NpcDialogueGraph();
        NpcDialogueGraph.Node plain = g4.add(NpcDialogueGraph.TRIGGER, 0, 0);
        plain.action = "";
        check(!RadiusPass354.hasFiringEvent(g4), "a plain trigger is not a firing source");
        plain.action = "trigger:redstone:pulse";
        check(RadiusPass354.hasFiringEvent(g4), "the redstone action makes it one");
        plain.action = "";
        plain.next = g4.add(NpcDialogueGraph.TRIGGER, 0, 0).id;
        check(!RadiusPass354.hasFiringEvent(g4), "an output alone does not make a plain trigger a source");
        check(!RadiusPass354.hasFiringEvent(null), "null graph is safe");
        check(!RadiusPass354.hasFiringEvent(new NpcDialogueGraph()), "empty graph is safe");

        // The four event types still count, exactly as before.
        for (int type : new int[] { NpcDialogueGraph.CHECK, NpcDialogueGraph.RADIUS,
                NpcDialogueGraph.TIME, NpcDialogueGraph.TIMER }) {
            NpcDialogueGraph eg = new NpcDialogueGraph();
            NpcDialogueGraph.Node ev = eg.add(type, 0, 0);
            ev.next = eg.add(NpcDialogueGraph.TRIGGER, 0, 0).id;
            check(RadiusPass354.hasFiringEvent(eg), "event type " + type + " still fires");
        }

        // ---- 2. every white wire is a source for the activation input --------------------
        int[] whiteTypes = {
            NpcDialogueGraph.LINE, NpcDialogueGraph.BUTTON, NpcDialogueGraph.TRIGGER,
            NpcDialogueGraph.IF, NpcDialogueGraph.VARIABLE, NpcDialogueGraph.RANDOM,
            NpcDialogueGraph.CUTSCENE, NpcDialogueGraph.CHECK, NpcDialogueGraph.RADIUS,
            NpcDialogueGraph.TIME, NpcDialogueGraph.TIMER,
        };
        for (int type : whiteTypes) {
            NpcDialogueGraph.Node n = g.add(type, 0, 0);
            check(TrialActivation473.isWhiteSource(n), "white source for type " + type);
            check(TrialActivation473.accepts(n, hub), "type " + type + " may feed the hub");
            check(!TrialActivation473.accepts(n, n), "type " + type + " may not feed itself");
            check(!TrialActivation473.accepts(n, null), "type " + type + " needs a hub");
            check(!TrialActivation473.accepts(n, rs), "type " + type + " into a non-hub is not this rule");
        }
        check(!TrialActivation473.isWhiteSource(null), "null is not a white source");
        check(!TrialActivation473.isWhiteSource(hub), "the hub's own outputs are wave events");
        check(!TrialActivation473.accepts(hub, hub), "the hub does not feed itself");

        NpcDialogueGraph.Node mod =
                TrialModule447.connectedModule(g, hub, TrialModule447.SLOT_MODE);
        check(mod != null, "the mode module exists");
        check(!TrialActivation473.isWhiteSource(mod), "a module keeps its own slot wiring");
        check(!TrialActivation473.accepts(mod, hub), "a module is not a white activation source");
        NpcDialogueGraph.Node radiusMod =
                TrialModule447.connectedModule(g, hub, TrialModule447.SLOT_RADIUS);
        check(!TrialActivation473.isWhiteSource(radiusMod), "the activation card is a module too");

        NpcDialogueGraph.Node special = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        special.special = 1;
        check(!TrialActivation473.isWhiteSource(special), "a special node has no white port");
        NpcDialogueGraph.Node stats = g.add(16, 0, 0);
        check(!TrialActivation473.isWhiteSource(stats), "the stats card has no white port");
        special.special = 0;
        check(TrialActivation473.isWhiteSource(special), "clearing special restores the white port");

        // ---- 3. the pin lights for any white wire, redstone reported first ---------------
        NpcDialogueGraph tg = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node thub = TrialGraph446.trialNode(tg);
        check(!TrialActivation473.hasWhiteActivation(tg, thub), "nothing wired, pin is dim");
        check(TrialActivation473.whiteIntoHub(tg, thub) == null, "no source found");

        NpcDialogueGraph.Node trig = tg.add(NpcDialogueGraph.TRIGGER, 0, 0);
        trig.next = thub.id;
        check(TrialActivation473.hasWhiteActivation(tg, thub), "a Trigger lights the white pin");
        check(TrialActivation473.whiteIntoHub(tg, thub) == trig, "the Trigger is the source");

        NpcDialogueGraph.Node trs = redstone(tg);
        trs.next = thub.id;
        check(TrialActivation473.whiteIntoHub(tg, thub) == trs,
                "with both wired the redstone node is reported first");
        trs.next = -1;
        check(TrialActivation473.whiteIntoHub(tg, thub) == trig, "back to the Trigger");
        trig.next = -1;
        check(!TrialActivation473.hasWhiteActivation(tg, thub), "unwired, the pin dims again");
        check(TrialActivation473.whiteIntoHub(null, thub) == null, "no graph is safe");
        check(TrialActivation473.whiteIntoHub(tg, null) == null, "no hub is safe");
        check(!TrialActivation473.hasWhiteActivation(tg, trig), "a non-hub has no activation pin");

        // ---- 4. the author's chain: redstone -> Trigger -> spawner ----------------------
        NpcDialogueGraph cg = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node chub = TrialGraph446.trialNode(cg);
        NpcDialogueGraph.Node crs = redstone(cg);
        NpcDialogueGraph.Node ctrig = cg.add(NpcDialogueGraph.TRIGGER, 0, 0);
        crs.next = ctrig.id;
        ctrig.next = chub.id;
        check(RadiusPass354.hasFiringEvent(cg), "the author's graph is polled");
        check(TrialActivation473.accepts(ctrig, chub), "the Trigger may feed the white input");
        check(TrialActivation473.hasWhiteActivation(cg, chub), "the white pin is lit");

        // The walk must reach the hub: redstone, Trigger, hub = three nodes stepped over. The fake
        // level has no block entity, so starting the wave itself returns false - what is proven here
        // is that the chain arrives at the spawner card instead of stopping at the Trigger.
        ServerLevel world = new ServerLevel();
        BlockTalk358.Where where = new BlockTalk358.Where(world, "2178,63,-16", 2178, 63, -16);
        int steps = BlockTrigger351.start(null, cg, crs.id, where);
        check(steps == 3, "the chain walks redstone -> Trigger -> hub, got " + steps + " steps");

        // Without the middle node it is two steps, and the hub is still reached.
        crs.next = chub.id;
        int direct = BlockTrigger351.start(null, cg, crs.id, where);
        check(direct == 2, "redstone -> hub is two steps, got " + direct);

        // A longer white chain reaches it too: redstone -> If -> Trigger -> hub.
        NpcDialogueGraph.Node cond = cg.add(NpcDialogueGraph.IF, 0, 0);
        crs.next = cond.id;
        cond.next = ctrig.id;
        cond.falseNext = -1;
        ctrig.next = chub.id;
        int branched = BlockTrigger351.start(null, cg, crs.id, where);
        check(branched == 4, "redstone -> If -> Trigger -> hub is four steps, got " + branched);

        System.out.println("BUILD473_OK=true checks=" + checks);
    }
}
"""


def stub_layers_473():
    import patch_build473  # noqa: F401  (applies the 473 layer on top of 472 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe473(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_473())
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
            raise SystemExit("probe473 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe473.java"
        probe_src.write_text(PROBE473_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe473 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe473"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD473_OK=true" not in r3.stdout:
            raise SystemExit("Probe473 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def apply_inherited_retargets_473() -> None:
    """Retarget the redstone-only guards that Build 473 deliberately generalised.

    Builds 471 and 472 asked four classes to name the redstone predicate - the guard that let ONE kind
    of node feed the hub, light its pin, paint its wire and measure its hover path. Build 473 replaces
    each of those with the general white-source rule (``TrialActivation473.isWhiteSource`` /
    ``accepts`` / ``hasWhiteActivation``), because the author asked for every white wire to be accepted.

    The older gate files are not edited. Their checks are wrapped here, and each suppressed expectation
    is only suppressed when its replacement really is in that same class - so a class that loses the
    guard altogether still fails.
    """
    # (class, stale marker, marker that must be present instead)
    moved = (
        ("dev/settledlands/mixin/TrialControlWiringMixin446.class",
         "isRedstoneNode", "TrialActivation473"),
        ("dev/settledlands/npc/client/TrialCard446.class",
         "hasRedstoneActivation", "hasWhiteActivation"),
        ("dev/settledlands/npc/client/WireHover453.class",
         "isRedstoneNode", "isWhiteSource"),
        ("dev/settledlands/mixin/TrialModuleSocket447Mixin.class",
         "isRedstoneNode", "isWhiteSource"),
    )

    def wrap(original):
        def wrapped(jar_path, errors):
            local: list = []
            original(jar_path, local)
            with zipfile.ZipFile(jar_path) as zf:
                blobs = {rel: zf.read(rel) for rel, _old, _new in moved}
            allowed = set()
            for rel, old, replacement in moved:
                if replacement.encode("utf-8") in blobs[rel]:
                    allowed.add("%s is missing %r" % (rel, old.encode("utf-8")))
            for message in local:
                if message in allowed:
                    continue
                errors.append(message)
        return wrapped

    build471_check.verify_build471_bytecode = wrap(build471_check.verify_build471_bytecode)
    build472_check.verify_build472_bytecode = wrap(build472_check.verify_build472_bytecode)


def verify_build473_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/trial/TrialActivation473.class": (
                b"isWhiteSource", b"accepts", b"whiteIntoHub", b"hasWhiteActivation"),
            "dev/settledlands/npc/RadiusPass354.class": (
                b"hasFiringEvent", b"hasReceivingNode", b"isEmit", b"redstoneEvents"),
            "dev/settledlands/mixin/TrialControlWiringMixin446.class": (
                b"TrialActivation473", b"accepts"),
            "dev/settledlands/mixin/WhiteActivationSocketMixin473.class": (
                b"settledlands$dropWhiteOnActivation473", b"hubSlotAt", b"linkFrom", b"hit"),
            "dev/settledlands/mixin/TrialModuleSocket447Mixin.class": (
                b"isWhiteSource", b"inputPinScreenY", b"portScreenY"),
            "dev/settledlands/npc/client/TrialCard446.class": (
                b"hasWhiteActivation", b"radiusTitleKey"),
            "dev/settledlands/npc/client/WireHover453.class": (
                b"isWhiteSource", b"inputPinScreenY"),
        }
        for rel, markers in expectations.items():
            data = body(rel)
            for marker in markers:
                if marker not in data:
                    errors.append(f"{rel} is missing {marker!r}")

        # The new drop hook must carry no synthetic lambda of its own.
        cf = disasm.parse_class(body("dev/settledlands/mixin/WhiteActivationSocketMixin473.class"))
        cp = cf["cp"]
        for _acc, n, _d, _attrs in cf["methods"]:
            try:
                name = cp[n][1]
            except Exception:
                continue
            if name.startswith("lambda$"):
                errors.append("WhiteActivationSocketMixin473 grew a lambda: " + name)

        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        client = doc.get("client", [])
        if "WhiteActivationSocketMixin473" not in client:
            errors.append("WhiteActivationSocketMixin473 is not registered as a client mixin")
        elif "RedstoneActivationSocketMixin471" in client:
            if client.index("WhiteActivationSocketMixin473") <= client.index(
                    "RedstoneActivationSocketMixin471"):
                errors.append("the white drop hook must run after the redstone one it generalises")
        if client and (client[0] != "NpcDropdownFirst333" or client[-1] != "GraphHover448Mixin"):
            errors.append("client mixin first/last invariant broken")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build473_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    apply_inherited_retargets_473()

    build464_check.VERSION_464 = VERSION_473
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
    build471_check.verify_build471_bytecode(jar_path, errors)
    build472_check.verify_build472_bytecode(jar_path, errors)
    verify_build473_bytecode(jar_path, errors)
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
    out471 = build471_check._run_probe471(jar_path)
    out472 = build472_check._run_probe472(jar_path)
    out473 = _run_probe473(jar_path)
    print("build473_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  " + out470)
    print("  " + out471)
    print("  " + out472)
    print("  " + out473)
    print("  verified: full Build 464 suite (version 473) + Build 465-472 bytecode "
          "+ Probe465-472 + Probe473 (redstone is a firing source, every white wire feeds the hub)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
