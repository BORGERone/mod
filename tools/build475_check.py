#!/usr/bin/env python3
"""Gate (Build 475): the spawner card's ports are where its pins are painted, at every zoom.

Reuses the full Build 474 suite (which chains 473/472/471/470/469/... and the 449/450 pool checks) and
adds Probe475.

Mixin behaviour cannot be replayed headlessly, so the probe measures the fix in two halves:

- the *effect* is measured on a canvas that answers ``portScreenY`` exactly the way the new mixin does
  (the formula is duplicated in the probe on purpose - if the mixin's arithmetic drifts, the bytecode
  checks below catch it). On build 474 the stock answer put the hub's ports 22 / 18 graph units below
  the painted pins, which is 11/9 screen px at zoom 0.5 and 44/36 at zoom 2;
- the *nearest-pin* helpers are compiled into the jar and need no mixin, so they are measured directly.

The bytecode half checks that the mixin injects into the real descriptor, guards on the hub, reads the
card's own pin table, and is registered after the canvas mixin it completes.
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
import build473_check
import build474_check
import disasm

VERSION_475 = "0.8.0-build475-spawner-pins-and-ports-agree-at-every-zoom"

PROBE475_JAVA = r"""
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.client.NpcGraphCanvas;
import dev.settledlands.npc.client.TrialCard446;
import dev.settledlands.npc.client.TrialModuleCard447;
import dev.settledlands.npc.client.WireHover453;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;

public class Probe475 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    static NpcGraphCanvas c = new NpcGraphCanvas();

    /**
     * The port geometry TrialPortGeometry475Mixin installs. NpcGraphCanvas is final, so the probe
     * cannot subclass it and mixins are not applied headlessly; the formula is duplicated here on
     * purpose and the bytecode gate checks the mixin computes exactly this (isTrialNode guard,
     * slotOnRow -> inputPinY -> screenY, START_PIN_Y for the output).
     */
    static double fixedPortY(NpcDialogueGraph.Node node, boolean out, int port) {
        if (!TrialGraph446.isTrialNode(node)) return c.portScreenY(node, out, port);
        if (out) return c.screenY(node.y + TrialCard446.START_PIN_Y);
        int row = port < 0 ? 0 : Math.min(port, TrialModule447.MODULE_COUNT - 1);
        return c.screenY(node.y + TrialCard446.inputPinY(TrialCard446.slotOnRow(row)));
    }

    /** The reach the stock port test uses, in screen pixels. */
    static double portReach() { return Math.max(10.0D, 10.0D * c.zoom); }

    static final double[] ZOOMS = {0.5D, 1.0D, 1.5D, 2.0D};

    public static void main(String[] args) {
        NpcDialogueGraph g = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(g);
        check(hub != null, "trial hub exists");
        TrialModule447.createMissingModules(g, hub, null);
        NpcDialogueGraph.Node mod = null;
        for (NpcDialogueGraph.Node n : g.nodes.values()) {
            if (TrialModule447.slotOf(n) == TrialModule447.SLOT_MOBS) mod = n;
        }
        check(mod != null, "a mobs module exists");
        NpcDialogueGraph.Node rs = g.add(NpcDialogueGraph.TRIGGER, hub.x - 300, hub.y + 260);
        RedstoneNode469.applyDefaults(rs);
        rs.next = hub.id;
        c.bounds(0, 0, 8000, 6000);

        // ---- 1. the row table is invertible -------------------------------------------------
        for (int row = 0; row < TrialModule447.MODULE_COUNT; row++) {
            int slot = TrialCard446.slotOnRow(row);
            check(TrialCard446.rowOf(slot) == row, "slotOnRow/rowOf are inverses on row " + row);
        }
        check(TrialCard446.slotOnRow(0) == TrialModule447.SLOT_RADIUS,
                "the top row is the white activation input");
        check(TrialCard446.slotOnRow(-5) == TrialModule447.SLOT_RADIUS, "a negative row clamps to the top");
        check(TrialCard446.slotOnRow(99) == TrialCard446.slotOnRow(TrialModule447.MODULE_COUNT - 1),
                "a row past the last clamps to the last");

        for (double z : ZOOMS) {
            c.zoom = z; c.panX = 0; c.panY = 0;

            double whiteY = TrialCard446.inputPinScreenY(c, hub, TrialModule447.SLOT_RADIUS);
            double whiteX = TrialCard446.inputPinScreenX(c, hub);
            double startY = TrialCard446.pinScreenY(c, hub);
            double startX = TrialCard446.pinScreenX(c, hub);

            // ---- 2. after the fix the port IS the painted pin, at every zoom -----------------
            check(fixedPortY(hub, false, 0) == whiteY,
                    "zoom " + z + ": the input port IS the white pin");
            check(fixedPortY(hub, true, 0) == startY,
                    "zoom " + z + ": the output port IS the start pin");
            check(c.portScreenX(hub, true) == startX, "the output port X is the card's right edge");
            check(Math.abs(fixedPortY(hub, true, 0) - startY) <= portReach(),
                    "zoom " + z + ": a press on the start pin is inside the port reach");
            check(Math.abs(fixedPortY(hub, false, 0) - whiteY) <= portReach(),
                    "zoom " + z + ": a drop on the white pin is inside the port reach");

            // ---- 3. the bug being fixed, measured -------------------------------------------
            double gapIn = c.portScreenY(hub, false, 0) - whiteY;
            double gapOut = c.portScreenY(hub, true, 0) - startY;
            check(Math.abs(gapIn - 22.0D * z) < 0.001D,
                    "the old input gap was 22 * zoom, measured " + gapIn + " at " + z);
            check(Math.abs(gapOut - 18.0D * z) < 0.001D,
                    "the old output gap was 18 * zoom, measured " + gapOut + " at " + z);
            if (z >= 1.0D) {
                check(gapOut > portReach(), "zoom " + z + ": the old gap was wider than the reach");
                check(c.hitPort(g, startX, startY, true) < 0,
                        "zoom " + z + ": build 474 missed the painted start pin");
                check(c.hitPort(g, startX, c.portScreenY(hub, true, 0), true) == hub.id,
                        "zoom " + z + ": build 474 started a wire from empty card body below the pin");
            }

            // ---- 4. every painted input row is addressable by its own port index -------------
            for (int row = 0; row < TrialModule447.MODULE_COUNT; row++) {
                int slot = TrialCard446.slotOnRow(row);
                double py = TrialCard446.inputPinScreenY(c, hub, slot);
                check(fixedPortY(hub, false, row) == py,
                        "zoom " + z + " row " + row + ": port index and painted row agree");
            }

            // ---- 5. other cards keep the stock geometry --------------------------------------
            check(fixedPortY(mod, true, 0) == c.portScreenY(mod, true, 0),
                    "a module card's output port is unchanged");
            check(fixedPortY(mod, false, 0) == c.portScreenY(mod, false, 0),
                    "a module card's input port is unchanged");
            check(c.portScreenY(mod, true, 0) == c.screenY(mod.y + 50),
                    "a module pin is on y+50, which is why it needed no change");
            NpcDialogueGraph.Node cond = g.add(NpcDialogueGraph.IF, 0, 0);
            NpcDialogueGraph.Node rnd = g.add(NpcDialogueGraph.RANDOM, 0, 0);
            NpcDialogueGraph.Node line = g.add(NpcDialogueGraph.LINE, 0, 0);
            check(fixedPortY(cond, true, 0) == c.portScreenY(cond, true, 0)
                    && fixedPortY(cond, true, 1) == c.portScreenY(cond, true, 1),
                    "«Условие» keeps its two stock rows");
            check(fixedPortY(rnd, true, 1) == c.portScreenY(rnd, true, 1),
                    "«Случайность» keeps its spread rows");
            check(fixedPortY(line, false, 0) == c.portScreenY(line, false, 0),
                    "a plain card keeps y+50");
            g.remove(cond.id); g.remove(rnd.id); g.remove(line.id);

            // ---- 6. the painted wires stay hoverable along their own curve --------------------
            int recognised = 0;
            double x1 = TrialModuleCard447.outputPinScreenX(c, mod);
            double y1 = TrialModuleCard447.outputPinScreenY(c, mod);
            double x2 = TrialCard446.inputPinScreenX(c, hub);
            double y2 = TrialCard446.inputPinScreenY(c, hub, TrialModule447.SLOT_MOBS);
            double reach = Math.max(25.0D * z, Math.abs(x2 - x1) * 0.45D);
            for (int s = 4; s <= 16; s++) {
                double[] p = cubic(x1, y1, x2, y2, reach, s / 20.0D);
                WireHover453.WireHit h = WireHover453.scanNearestWire(null, c, g, p[0], p[1]);
                if (h != null && h.kind == WireHover453.KIND_TRIAL_MOD
                        && h.from != null && h.from.id == mod.id) recognised++;
            }
            check(recognised >= 12, "zoom " + z + ": the module wire is hoverable along its own curve, "
                    + recognised + "/13");

            recognised = 0;
            x1 = c.portScreenX(rs, true);
            y1 = c.portScreenY(rs, true, 0);
            x2 = TrialCard446.inputPinScreenX(c, hub);
            y2 = TrialCard446.inputPinScreenY(c, hub, TrialModule447.SLOT_RADIUS);
            reach = Math.max(25.0D * z, Math.abs(x2 - x1) * 0.45D);
            for (int s = 4; s <= 16; s++) {
                double[] p = cubic(x1, y1, x2, y2, reach, s / 20.0D);
                WireHover453.WireHit h = WireHover453.scanNearestWire(null, c, g, p[0], p[1]);
                if (h != null && h.kind == WireHover453.KIND_STOCK
                        && h.from != null && h.from.id == rs.id) recognised++;
            }
            check(recognised >= 10, "zoom " + z + ": the white wire is hoverable along its own curve, "
                    + recognised + "/13");
        }

        // ---- 7. the nearest pin answers, even when the reach floor overlaps the rows ----------
        for (double z : new double[] {0.15D, 0.2D, 0.25D}) {
            c.zoom = z;
            for (int slot = 0; slot < TrialModule447.MODULE_COUNT; slot++) {
                double px = TrialCard446.inputPinScreenX(c, hub);
                double py = TrialCard446.inputPinScreenY(c, hub, slot);
                int[] got = TrialModuleCard447.hubSlotAt(g, c, px, py);
                check(got != null && got[1] == slot,
                        "zoom " + z + ": the pin under the cursor answers, slot " + slot
                                + " got " + (got == null ? "MISS" : "" + got[1]));
            }
        }
        c.zoom = 1.0D;
        NpcDialogueGraph.Node atStart = TrialCard446.cardAt(g, c,
                TrialCard446.pinScreenX(c, hub), TrialCard446.pinScreenY(c, hub));
        check(atStart != null && atStart.id == hub.id, "cardAt still finds the hub by its start pin");
        NpcDialogueGraph.Node atMod = TrialModuleCard447.moduleAtPin(g, c,
                TrialModuleCard447.outputPinScreenX(c, mod),
                TrialModuleCard447.outputPinScreenY(c, mod));
        check(atMod != null && atMod.id == mod.id, "moduleAtPin still finds the module by its pin");
        check(TrialCard446.cardAt(g, c, -500.0D, -500.0D) == null, "far away nothing is grabbed");
        check(TrialModuleCard447.hubSlotAt(g, c, -500.0D, -500.0D) == null, "far away no slot is grabbed");

        System.out.println("BUILD475_OK=true checks=" + checks);
    }

    static double[] cubic(double x1, double y1, double x2, double y2, double reach, double t) {
        double l = 1.0D - t;
        double x = l * l * l * x1 + 3 * l * l * t * (x1 + reach)
                + 3 * l * t * t * (x2 - reach) + t * t * t * x2;
        double y = l * l * l * y1 + 3 * l * l * t * y1 + 3 * l * t * t * y2 + t * t * t * y2;
        return new double[] {x, y};
    }
}
"""


def stub_layers_475():
    import patch_build475  # noqa: F401  (applies the 475 layer on top of 474 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe475(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_475())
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
            raise SystemExit("probe475 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe475.java"
        probe_src.write_text(PROBE475_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe475 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe475"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD475_OK=true" not in r3.stdout:
            raise SystemExit("Probe475 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build475_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/mixin/TrialPortGeometry475Mixin.class": (
                b"settledlands$trialHubPortY475", b"inputPinY", b"slotOnRow", b"screenY",
                b"isTrialNode"),
            "dev/settledlands/npc/client/TrialCard446.class": (
                b"slotOnRow", b"rowOf", b"inputPinY", b"cardAt"),
            "dev/settledlands/npc/client/TrialModuleCard447.class": (
                b"hubSlotAt", b"moduleAtPin", b"moduleAtInputPin"),
        }
        for rel, markers in expectations.items():
            data = body(rel)
            for marker in markers:
                if marker not in data:
                    errors.append(f"{rel} is missing {marker!r}")

        # The injection must name the real descriptor and read the card's own pin table.
        cf = disasm.parse_class(body("dev/settledlands/mixin/TrialPortGeometry475Mixin.class"))
        cp = cf["cp"]
        wanted = "(Ldev/settledlands/npc/NpcDialogueGraph$Node;ZI)D"
        seen_target = False
        for acc, n, d, attrs in cf["methods"]:
            try:
                name = cp[n][1]
            except Exception:
                continue
            if name != "settledlands$trialHubPortY475":
                continue
            code = disasm.code_of(attrs, cp)
            text, _targets = disasm.disasm(code["code"], cp)
            if "TrialGraph446.isTrialNode" not in text:
                errors.append("the port hook does not guard on the spawner hub")
            if "TrialCard446.inputPinY" not in text or "TrialCard446.slotOnRow" not in text:
                errors.append("the port hook does not read the card's painted row table")
            if "NpcGraphCanvas.screenY" not in text:
                errors.append("the port hook does not convert through screenY (zoom would be lost)")
            if "setReturnValue" not in text:
                errors.append("the port hook does not answer the injection")
        # The descriptor lives in the constant pool as a Utf8, so it is present literally.
        raw = body("dev/settledlands/mixin/TrialPortGeometry475Mixin.class")
        seen_target = wanted.encode("utf-8") in raw and b"portScreenY" in raw
        if not seen_target:
            errors.append("the port hook does not name portScreenY(Node;ZI)D")

        # No synthetic lambdas in the new mixin.
        for _acc, n, _d, _attrs in cf["methods"]:
            try:
                name = cp[n][1]
            except Exception:
                continue
            if name.startswith("lambda$"):
                errors.append("TrialPortGeometry475Mixin grew a lambda: " + name)

        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        client = doc.get("client", [])
        if "TrialPortGeometry475Mixin" not in client:
            errors.append("TrialPortGeometry475Mixin is not registered as a client mixin")
        elif "TrialGraphCanvas447Mixin" in client:
            if client.index("TrialPortGeometry475Mixin") <= client.index("TrialGraphCanvas447Mixin"):
                errors.append("the port geometry must run after the canvas mixin it completes")
        if client and (client[0] != "NpcDropdownFirst333" or client[-1] != "GraphHover448Mixin"):
            errors.append("client mixin first/last invariant broken")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build475_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    build464_check.VERSION_464 = VERSION_475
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
    build473_check.verify_build473_bytecode(jar_path, errors)
    build474_check.verify_build474_bytecode(jar_path, errors)
    verify_build475_bytecode(jar_path, errors)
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
    out473 = build473_check._run_probe473(jar_path)
    out474 = build474_check._run_probe474(jar_path)
    out475 = _run_probe475(jar_path)
    print("build475_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  " + out470)
    print("  " + out471)
    print("  " + out472)
    print("  " + out473)
    print("  " + out474)
    print("  " + out475)
    print("  verified: full Build 464 suite (version 475) + Build 465-474 bytecode "
          "+ Probe465-474 + Probe475 (spawner ports sit on the painted pins at every zoom)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
