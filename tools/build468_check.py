#!/usr/bin/env python3
"""Gate (Build 468): travelling square-zone ring + radius-ring height & terrain display.

Reuses the full Build 467 suite (which chains 466/465/464/... and the 449/450 pool checks) against
the Build 468 JAR with the expected version bumped to 468, retargeting the one inherited Probe465
default-budget expectation (0 -> 200, changed by Build 467). Adds:
  * Build 468 bytecode surface: RadiusZone456 carries drawCircleOutline / surfaceY / getHeight /
    setHeight / RadiusHeight468; the node mixin stores+copies the height; the IO mixin persists it;
    the pass mixin calls drawCircleOutline; the UI helper exposes addHeightRow.
  * Probe468: height clamp/default/get/set (headless fallback path), surfaceY null fallback, and the
    sparse 12-point square ring geometry travelling on the circle clock. Mixin-woven behaviour
    (copy/NBT) is covered by the bytecode markers, since headless probes do not apply mixins.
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
import build464_check
import build465_check
import build466_check
import build467_check

VERSION_468 = "0.8.0-build468-radius-height-terrain-travel"

PROBE468_JAVA = r"""
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusZone456;

public class Probe468 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }
    public static void main(String[] args) {
        // Height clamp + default.
        check(RadiusZone456.DEFAULT_HEIGHT == 1, "default height 1");
        check(RadiusZone456.MAX_HEIGHT == 64, "max height 64");
        check(RadiusZone456.clampHeight(0) == 1, "clamp 0 -> 1");
        check(RadiusZone456.clampHeight(-5) == 1, "clamp negative -> 1");
        check(RadiusZone456.clampHeight(100) == 64, "clamp 100 -> 64");
        check(RadiusZone456.clampHeight(7) == 7, "clamp 7 -> 7");

        // Fresh node reads default 1; set/get round-trips (headless fallback path).
        NpcDialogueGraph g = new NpcDialogueGraph();
        NpcDialogueGraph.Node n = g.add(NpcDialogueGraph.CHECK, 0, 0);
        check(RadiusZone456.getHeight(n) == 1, "fresh node height 1");
        check(RadiusZone456.getHeight(null) == 1, "null node height 1");
        RadiusZone456.setHeight(n, 5);
        check(RadiusZone456.getHeight(n) == 5, "set 5 get 5");
        RadiusZone456.setHeight(n, 100);
        check(RadiusZone456.getHeight(n) == 64, "set 100 clamps to 64");
        RadiusZone456.setHeight(n, 1);
        check(RadiusZone456.getHeight(n) == 1, "set 1 get 1");
        check("RadiusHeight468".equals(RadiusZone456.NBT_RADIUS_HEIGHT), "nbt key");

        // surfaceY with a null level falls back to the anchor (ring never disappears over a void).
        check(RadiusZone456.surfaceY(null, 10, 20, 63) == 63, "surfaceY null -> anchor");

        // Sparse 12-point square ring: every point on the boundary, consecutive points distinct.
        double side = 20.0D;
        double prevX = -999, prevZ = -999;
        for (int i = 0; i < 12; i++) {
            double t = i / 12.0D;
            double[] p = RadiusZone456.squareOutlinePoint(0, 0, side, t);
            boolean onBoundary = (p[0] == 0 || p[0] == side || p[1] == 0 || p[1] == side)
                    && p[0] >= 0 && p[0] <= side && p[1] >= 0 && p[1] <= side;
            check(onBoundary, "ring point on boundary i=" + i);
            if (i > 0) check(p[0] != prevX || p[1] != prevZ, "ring points distinct i=" + i);
            prevX = p[0];
            prevZ = p[1];
        }

        // Travel phase advances on the same clock as the circle ring.
        check(RadiusZone456.travelPhase(0) == 0.0D, "phase 0 at time 0");
        double ph2 = RadiusZone456.travelPhase(2);
        check(ph2 > 0.0D && ph2 < 1.0D, "phase advances at time 2");

        System.out.println("BUILD468_OK=true checks=" + checks);
    }
}
"""


def _run_probe468(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    stub_layers = (
        ROOT / "tools" / "api271",
        ROOT / "build303-src" / "stubs",
        ROOT / "build303-src" / "stubs345-src",
        ROOT / "build303-src" / "stubs396-src",
        ROOT / "build303-src" / "stubs420-src",
        ROOT / "build303-src" / "api-src",
        ROOT / "build303-src" / "api3-src",
        ROOT / "build303-src" / "api4-src",
        ROOT / "build303-src" / "api5-src",
        ROOT / "build303-src" / "api416-src",
        ROOT / "build303-src" / "stubs425-src",
        ROOT / "build303-src" / "stubs436-src",
        ROOT / "build303-src" / "stubs438-src",
        ROOT / "build303-src" / "stubs439-src",
        ROOT / "build303-src" / "stubs440-src",
        ROOT / "build303-src" / "stubs443-src",
        ROOT / "build303-src" / "stubs446-src",
        ROOT / "build303-src" / "stubs449-src",
        ROOT / "build303-src" / "stubs461-src",
    )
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
            raise SystemExit("probe468 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe468.java"
        probe_src.write_text(PROBE468_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe468 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe468"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD468_OK=true" not in r3.stdout:
            raise SystemExit("Probe468 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build468_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        zone = zf.read("dev/settledlands/npc/RadiusZone456.class")
        for marker in (b"drawCircleOutline", b"surfaceY", b"getHeight", b"setHeight",
                       b"RadiusHeight468", b"drawSquareOutline"):
            if marker not in zone:
                errors.append(f"RadiusZone456 missing {marker.decode()}")
        if b"dev/settledlands/npc/RadiusZone456$ZoneHeightHost.class" not in zf.namelist():
            errors.append("RadiusZone456$ZoneHeightHost interface missing")
        node_mixin = zf.read("dev/settledlands/mixin/RadiusZoneNodeMixin456.class")
        for marker in (b"settledlands$radiusHeight468", b"settledlands$setRadiusHeight468"):
            if marker not in node_mixin:
                errors.append(f"node mixin missing {marker.decode()}")
        io_mixin = zf.read("dev/settledlands/mixin/VarGraphIoMixin453.class")
        if b"RadiusHeight468" not in io_mixin:
            errors.append("IO mixin does not persist RadiusHeight468")
        pass_mixin = zf.read("dev/settledlands/mixin/RadiusZonePassMixin456.class")
        if b"drawCircleOutline" not in pass_mixin:
            errors.append("pass mixin does not call drawCircleOutline")
        ui = zf.read("dev/settledlands/npc/client/RadiusZoneUi456.class")
        if b"addHeightRow" not in ui:
            errors.append("RadiusZoneUi456 missing addHeightRow")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build468_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # Build 467 changed the default budget 0 -> 200; retarget the inherited Probe465 expectation.
    build465_check.PROBE465_JAVA = build465_check.PROBE465_JAVA.replace(
        'check(legacy.maxWaveWeight == 0, "default budget 0 (legacy)");',
        'check(legacy.maxWaveWeight == 200, "default budget 200 (Build 467)");')

    build464_check.VERSION_464 = VERSION_468
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    build467_check.verify_build467_bytecode(jar_path, errors)
    verify_build468_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = build467_check._run_probe467(jar_path)
    out468 = _run_probe468(jar_path)
    print("build468_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  verified: full Build 464 suite (version 468) + Build 465/466/467 bytecode "
          "+ Probe465/466/467 + Build 468 radius-height/terrain surface + Probe468")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
