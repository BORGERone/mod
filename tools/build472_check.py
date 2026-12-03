#!/usr/bin/env python3
"""Gate (Build 472): the activation card is named, carries the ring controls, and takes redstone.

Reuses the full Build 471 suite (which chains 470/469/468/467/466/465/464/... and the 449/450 pool
checks), keeping the inherited Probe452 / Probe462 / Probe465 retargets, and adds Probe472:

- the activation card's title key: «Активация» unwired, «Радиус спавна» with a radius wired in;
- the ring flags on the card's own payload, their round-trip, and legacy 471 saves reading as off;
- «Отображение радиуса» and «Круглый / Квадратный» editing the wired radius node when there is one
  and the card itself otherwise, so exactly one ring is ever drawn;
- a config sync (writeRadius) never clearing the author's ring flags;
- the redstone node wired into the hub being found by the card, the pin and the wire painter.

Mixin behaviour cannot be replayed headlessly, so the widened drop, the white-pin wire painting and
the two inspector rows are verified in the bytecode and in settledlands.mixins.json.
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
import disasm

VERSION_472 = "0.8.0-build472-activation-card-name-ring-and-redstone-wire"

PROBE472_JAVA = r"""
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusPass354;
import dev.settledlands.npc.RadiusZone456;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.client.TrialCard446;
import dev.settledlands.trial.TrialActivation471;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import dev.settledlands.trial.TrialRadius472;

public class Probe472 {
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
        // ---- the card always has a name -------------------------------------------------
        NpcDialogueGraph g = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(g);
        check(hub != null, "trial hub exists");
        NpcDialogueGraph.Node mod = TrialRadius472.activationModule(g);
        check(mod != null, "the activation module is found");
        check(TrialModule447.slotOf(mod) == TrialModule447.SLOT_RADIUS, "it is the radius slot");
        check(TrialRadius472.activationModule(null) == null, "no graph, no module");
        check(TrialRadius472.activationModule(new NpcDialogueGraph()) == null, "no hub, no module");

        String unwired = TrialModule447.radiusTitleKey(g, mod);
        check(unwired.equals("gui.settledlands.trial.mod.activation"),
                "unwired the card is named Activation, not blank: " + unwired);
        check(!unwired.isEmpty(), "the title key is never empty");
        check(!TrialModule447.isSpawnRadius(g, mod), "nothing wired yet");

        // A «В радиусе» wired in renames it, and the ring controls follow that node.
        NpcDialogueGraph.Node zone = g.add(NpcDialogueGraph.RADIUS, 0, 0);
        zone.radius = 7;
        RadiusPass354.setVisible(zone, false);
        RadiusZone456.setSquare(zone, false);
        zone.next = mod.id;
        check(TrialModule447.isSpawnRadius(g, mod), "the radius node is wired in");
        check(TrialModule447.radiusTitleKey(g, mod).equals("gui.settledlands.trial.mod.spawn_radius"),
                "wired it is named Spawn radius");
        check(TrialRadius472.isWired(g, mod), "the helper sees the wire");
        check(TrialRadius472.owner(g, mod) == zone, "the wired node owns the ring");
        check(TrialRadius472.ringRadius(g, mod) == 7, "the ring uses the wired node's radius");

        check(!TrialRadius472.shown(g, mod), "the ring starts off");
        TrialRadius472.setShown(g, mod, true);
        check(TrialRadius472.shown(g, mod), "the toggle switches it on");
        check(RadiusPass354.visible(zone), "it wrote the WIRED node's flag");
        check(!TrialModule447.readRadius(mod).showRing, "the card's own flag stayed off");
        check(!TrialRadius472.drawsOwnRing(g, mod), "so the card draws no second ring");
        check(!TrialRadius472.hasVisibleActivationRing(g), "and the pass adds nothing");

        check(!TrialRadius472.square(g, mod), "the shape starts circular");
        TrialRadius472.setSquare(g, mod, true);
        check(TrialRadius472.square(g, mod), "the shape button switches to square");
        check(RadiusZone456.isSquare(zone), "it wrote the WIRED node's shape");
        check(!TrialModule447.readRadius(mod).square, "the card's own shape stayed circular");
        TrialRadius472.setSquare(g, mod, false);
        check(!RadiusZone456.isSquare(zone), "and back to circle");
        TrialRadius472.setShown(g, mod, false);
        check(!RadiusPass354.visible(zone), "the toggle switches the wired node back off");

        // ---- with nothing wired the card owns its ring ----------------------------------
        zone.next = -1;
        check(!TrialRadius472.isWired(g, mod), "unwired again");
        check(TrialRadius472.owner(g, mod) == mod, "now the card owns the ring");
        check(TrialModule447.radiusTitleKey(g, mod).equals("gui.settledlands.trial.mod.activation"),
                "and it is named Activation again");
        check(!TrialRadius472.shown(g, mod), "its own ring is off");
        check(!TrialRadius472.drawsOwnRing(g, mod), "nothing to draw");
        check(!TrialRadius472.hasVisibleActivationRing(g), "the pass sees nothing");

        TrialRadius472.setShown(g, mod, true);
        check(TrialRadius472.shown(g, mod), "the card's own ring switches on");
        check(TrialModule447.readRadius(mod).showRing, "the flag is on the payload");
        check(TrialRadius472.drawsOwnRing(g, mod), "the card draws its own ring");
        check(TrialRadius472.hasVisibleActivationRing(g), "the pass keeps ticking for it");
        check(!RadiusPass354.visible(zone), "the unwired node was not touched");

        TrialRadius472.setSquare(g, mod, true);
        check(TrialRadius472.square(g, mod), "the card's own shape is square");
        check(TrialModule447.readRadius(mod).square, "the shape is on the payload");
        check(!RadiusZone456.isSquare(zone), "the unwired node kept its circle");

        // The payload carries both flags after the two ranges, and reads back.
        String payload = mod.action;
        check(payload.startsWith("trial_mod:radius:"), "still the radius payload: " + payload);
        String[] parts = payload.substring("trial_mod:radius:".length()).split("\\|", -1);
        check(parts.length == 4, "two ranges plus two flags: " + payload);
        check(parts[2].equals("1") && parts[3].equals("1"), "both flags written as 1");
        TrialModule447.RadiusData d = TrialModule447.readRadius(mod);
        check(d.showRing && d.square, "both flags read back");
        check(d.activationRange >= 1 && d.activationRange <= 64, "activation range intact");
        check(d.spawnRange >= 1 && d.spawnRange <= 16, "spawn range intact");
        check(TrialRadius472.ringRadius(g, mod) == d.spawnRange, "the own ring uses the spawn range");

        // A config sync rebuilds the ranges but must not clear the ring.
        TrialModule447.RadiusData edited = TrialModule447.readRadius(mod);
        edited.activationRange = 9;
        edited.spawnRange = 3;
        TrialModule447.writeRadius(mod, edited);
        TrialModule447.RadiusData after = TrialModule447.readRadius(mod);
        check(after.activationRange == 9 && after.spawnRange == 3, "the ranges were written");
        check(after.showRing, "the sync kept the ring on");
        check(after.square, "the sync kept the square shape");
        check(TrialRadius472.ringRadius(g, mod) == 3, "the ring follows the new spawn range");

        // Legacy 471 saves: two tokens only, so the ring reads as off and circular.
        NpcDialogueGraph.Node old = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        old.action = "trial_mod:radius:5|4";
        TrialModule447.RadiusData legacy = TrialModule447.readRadius(old);
        check(legacy.activationRange == 5 && legacy.spawnRange == 4, "legacy ranges read");
        check(!legacy.showRing, "a 471 save has no ring");
        check(!legacy.square, "a 471 save is circular");
        old.action = "trial_mod:radius:5|4|1";
        check(TrialModule447.readRadius(old).showRing, "a third token switches the ring on");
        check(!TrialModule447.readRadius(old).square, "a missing fourth token stays circular");
        old.action = "trial_mod:radius:5|4|nonsense|1";
        check(!TrialModule447.readRadius(old).showRing, "an unknown flag reads as off");
        check(TrialModule447.readRadius(old).square, "the fourth token still reads");

        // Setters refuse a node that is not the activation card.
        NpcDialogueGraph.Node mode =
                TrialModule447.connectedModule(g, hub, TrialModule447.SLOT_MODE);
        check(mode != null, "the mode module exists");
        String modeBefore = mode.action;
        TrialModule447.setRingShown(mode, true);
        TrialModule447.setRingSquare(mode, true);
        check(mode.action.equals(modeBefore), "the mode payload was not touched");
        check(!TrialRadius472.shown(g, mode), "a non-radius node shows no ring");
        check(!TrialRadius472.square(g, mode), "and has no shape");
        check(TrialRadius472.owner(g, mode) == null, "and owns nothing");
        check(!TrialRadius472.drawsOwnRing(g, mode), "and draws nothing");
        TrialRadius472.setShown(null, null, true);
        TrialRadius472.setSquare(null, null, true);
        check(!TrialRadius472.shown(g, null), "null is safe");
        check(TrialRadius472.ringRadius(g, null) == 1, "null radius falls back to 1");
        TrialRadius472.drawActivationRing(null, 0, 0, 0, g, 0L);
        TrialRadius472.drawActivationRing(null, 0, 0, 0, null, 0L);

        // ---- redstone into the WHITE input ----------------------------------------------
        NpcDialogueGraph.Node rs = redstone(g);
        check(TrialActivation471.redstoneIntoHub(g, hub) == null, "no redstone yet");
        check(!TrialActivation471.hasRedstoneActivation(g, hub), "so the pin stays dim");
        rs.next = hub.id;
        check(TrialActivation471.redstoneIntoHub(g, hub) == rs, "the redstone wire is found");
        check(TrialActivation471.hasRedstoneActivation(g, hub), "the white pin lights up");
        check(TrialActivation471.redstoneIntoHub(g, mod) == null, "a module is not the hub");
        check(TrialActivation471.redstoneIntoHub(null, hub) == null, "no graph, no wire");
        check(TrialActivation471.redstoneIntoHub(g, null) == null, "no hub, no wire");
        check(!TrialModule447.isSpawnRadius(g, mod), "redstone carries no radius, the name stays Activation");
        check(TrialModule447.radiusTitleKey(g, mod).equals("gui.settledlands.trial.mod.activation"),
                "redstone does not rename the card");
        rs.next = -1;
        check(!TrialActivation471.hasRedstoneActivation(g, hub), "unwired, the pin dims again");

        // The white pin is still the first row, above the green mode pin.
        check(TrialCard446.rowOf(TrialModule447.SLOT_RADIUS) == 0, "white activation is the first row");
        check(TrialCard446.inputPinY(TrialModule447.SLOT_RADIUS)
                < TrialCard446.inputPinY(TrialModule447.SLOT_MODE), "white is above green");

        System.out.println("BUILD472_OK=true checks=" + checks);
    }
}
"""


def stub_layers_472():
    import patch_build472  # noqa: F401  (applies the 472 layer on top of 471 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe472(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_472())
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
            raise SystemExit("probe472 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe472.java"
        probe_src.write_text(PROBE472_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe472 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe472"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD472_OK=true" not in r3.stdout:
            raise SystemExit("Probe472 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def apply_inherited_retargets_472() -> None:
    """Retarget the two Build 469 title expectations that Build 472 deliberately moved.

    Build 469 asked each card to carry the literal ``gui.settledlands.trial.mod.spawn_radius``. Build
    472 makes the card, the hub pin and the inspector all read one helper -
    ``TrialModule447.radiusTitleKey`` - so the card is never nameless. The literal now lives in that
    helper, and the cards reference the helper instead. The older gate file is not edited; its check
    is wrapped here, and it still fails if either the helper reference or the key itself goes missing.
    """
    original = build469_check.verify_build469_bytecode

    def wrapped(jar_path, errors):
        local: list = []
        original(jar_path, local)
        with zipfile.ZipFile(jar_path) as zf:
            logic = zf.read("dev/settledlands/trial/TrialModule447.class")
            card = zf.read("dev/settledlands/npc/client/TrialModuleCard447.class")
            hub = zf.read("dev/settledlands/npc/client/TrialCard446.class")
        key_present = b"gui.settledlands.trial.mod.spawn_radius" in logic
        for message, blob in (("module card does not name the spawn radius", card),
                              ("hub card does not name the spawn radius", hub)):
            if message in local and key_present and b"radiusTitleKey" in blob:
                continue
            errors.extend([e for e in local if e == message])
        errors.extend([e for e in local
                       if e not in ("module card does not name the spawn radius",
                                    "hub card does not name the spawn radius")])

    build469_check.verify_build469_bytecode = wrapped


def verify_build472_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/trial/TrialRadius472.class": (
                b"activationModule", b"owner", b"shown", b"setShown", b"square", b"setSquare",
                b"drawsOwnRing", b"hasVisibleActivationRing", b"drawActivationRing",
                b"drawSquareOutline", b"drawCircleOutline"),
            "dev/settledlands/trial/TrialModule447.class": (
                b"radiusTitleKey", b"setRingShown", b"setRingSquare", b"showRing", b"square"),
            "dev/settledlands/trial/TrialActivation471.class": (
                b"redstoneIntoHub", b"hasRedstoneActivation"),
            "dev/settledlands/npc/RadiusPass354.class": (
                b"hasVisibleActivationRing", b"drawActivationRing"),
            "dev/settledlands/npc/client/TrialModuleCard447.class": (b"radiusTitleKey",),
            "dev/settledlands/npc/client/TrialCard446.class": (
                b"radiusTitleKey", b"hasRedstoneActivation"),
            "dev/settledlands/npc/client/TrialModuleClient447.class": (
                b"toggleRingShownAction", b"toggleRingShapeAction",
                b"ringShownText", b"ringShapeText"),
            "dev/settledlands/npc/client/WireHover453.class": (
                b"isRedstoneNode", b"inputPinScreenY"),
            "dev/settledlands/mixin/TrialModuleInspector447Mixin.class": (
                b"settledlands$buildRadiusRows447", b"toggleRingShownAction",
                b"toggleRingShapeAction", b"radiusTitleKey"),
            "dev/settledlands/mixin/TrialModuleSocket447Mixin.class": (
                b"isRedstoneNode", b"inputPinScreenY", b"portScreenY"),
            "dev/settledlands/mixin/RedstoneActivationSocketMixin471.class": (
                b"hubSlotAt", b"linkFrom", b"hit"),
        }
        for rel, markers in expectations.items():
            data = body(rel)
            for marker in markers:
                if marker not in data:
                    errors.append(f"{rel} is missing {marker!r}")

        # The card must no longer be able to draw a blank title: the empty-string branch is gone.
        card = disasm.parse_class(body("dev/settledlands/npc/client/TrialModuleCard447.class"))
        cp = card["cp"]
        consts = set()
        for entry in cp:
            if isinstance(entry, tuple) and entry and entry[0] == "Utf8":
                consts.add(entry[1])
        if "gui.settledlands.trial.mod.spawn_radius" in consts:
            errors.append("TrialModuleCard447 still hardcodes the spawn-radius key instead of "
                          "asking radiusTitleKey")

        # The two new inspector buttons must not introduce a lambda into the mixin.
        cf = disasm.parse_class(body("dev/settledlands/mixin/TrialModuleInspector447Mixin.class"))
        for _acc, n, _d, _attrs in cf["methods"]:
            name = cp_name(cf, n)
            if name.startswith("lambda$settledlands$buildRadiusRows447"):
                errors.append("TrialModuleInspector447Mixin grew a lambda in the radius rows")

        # Lang: the card name and the two-state ring button.
        for lang, keys in (
            ("ru_ru", {
                "gui.settledlands.trial.mod.activation": "Активация",
                "gui.settledlands.trial.mod.ring_show_on": "Отображение радиуса: Вкл",
                "gui.settledlands.trial.mod.ring_show_off": "Отображение радиуса: Выкл",
            }),
            ("en_us", {
                "gui.settledlands.trial.mod.activation": "Activation",
                "gui.settledlands.trial.mod.ring_show_on": "Show radius: On",
                "gui.settledlands.trial.mod.ring_show_off": "Show radius: Off",
            }),
        ):
            table = json.loads(zf.read(f"assets/settledlands/lang/{lang}.json").decode("utf-8"))
            for key, want in keys.items():
                if table.get(key) != want:
                    errors.append(f"{lang}: {key} is {table.get(key)!r}, expected {want!r}")
            for key in ("gui.settledlands.radius_shape_square",
                        "gui.settledlands.radius_shape_circle",
                        "gui.settledlands.trial.mod.spawn_radius"):
                if key not in table:
                    errors.append(f"{lang}: missing {key}")


def cp_name(cf, idx):
    try:
        return cf["cp"][idx][1]
    except Exception:
        return ""


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build472_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # The same inherited retargets Build 469/470/471 needed, plus the moved title key of 472.
    build469_check.apply_inherited_retargets()
    apply_inherited_retargets_472()

    build464_check.VERSION_464 = VERSION_472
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
    verify_build472_bytecode(jar_path, errors)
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
    out472 = _run_probe472(jar_path)
    print("build472_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  " + out470)
    print("  " + out471)
    print("  " + out472)
    print("  verified: full Build 464 suite (version 472) + Build 465-471 bytecode "
          "+ Probe465-471 + Probe472 (card name, ring toggles, redstone into the white pin)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
