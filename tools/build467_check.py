#!/usr/bin/env python3
"""Gate (Build 467): default wave-weight budget + travelling square-zone particles.

Reuses the full Build 466 suite (which chains 465/464/... and the 449/450 pool checks) against the
Build 467 JAR with the expected version bumped to 467. The inherited Probe465 asserted the old
default budget of 0; Build 467 changes the default to 200 by design, so that one expectation is
retargeted here (build465_check.py itself is left intact for the 465 JAR). Adds:
  * Build 467 bytecode surface: RadiusZone456 carries the new squareOutlinePoint / travelPhase
    travel helpers alongside drawSquareOutline.
  * Probe467: new defaults (config + WaveData = 200/100), sanitize keeps them, effectiveBudget
    scaling, wave-module round-trip of the default, legacy 5-token payload preserved as count mode
    (0), explicit 0 preserved, and the square outline geometry travels around the perimeter on the
    same clock as the circle.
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

VERSION_467 = "0.8.0-build467-trial-default-budget-square-travel"

PROBE467_JAVA = r"""
import dev.settledlands.trial.TrialConfig446;
import dev.settledlands.trial.TrialModule447;
import dev.settledlands.trial.TrialWaveBudget465;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusZone456;

public class Probe467 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }
    public static void main(String[] args) {
        // 1. New defaults: budget 200, +100 per extra player.
        TrialConfig446 cfg = TrialConfig446.defaults();
        check(cfg.maxWaveWeight == 200, "default maxWaveWeight 200");
        check(cfg.maxWaveWeightAddedPerPlayer == 100, "default added 100");
        TrialModule447.WaveData wd = new TrialModule447.WaveData();
        check(wd.maxWaveWeight == 200, "WaveData default 200");
        check(wd.maxWaveWeightAddedPerPlayer == 100, "WaveData added default 100");
        TrialConfig446 san = TrialConfig446.sanitize(cfg.copy());
        check(san.maxWaveWeight == 200 && san.maxWaveWeightAddedPerPlayer == 100, "sanitize keeps defaults");
        check(TrialWaveBudget465.effectiveBudget(200, 100, 1, true, false, 1.0f) == 200, "budget base 200");
        check(TrialWaveBudget465.effectiveBudget(200, 100, 3, true, false, 1.0f) == 400, "budget +2 players x100 = 400");

        // 2. New wave module round-trips the default through writeWave/readWave.
        NpcDialogueGraph g = new NpcDialogueGraph();
        NpcDialogueGraph.Node waveMod = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        TrialModule447.writeWave(waveMod, wd);
        TrialModule447.WaveData rd = TrialModule447.readWave(waveMod);
        check(rd.maxWaveWeight == 200, "wave module roundtrip 200");
        check(rd.maxWaveWeightAddedPerPlayer == 100, "wave module roundtrip added 100");

        // 3. Legacy 5-token payload (pre-465, no budget tokens) preserves count mode (0).
        NpcDialogueGraph.Node legacy = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        legacy.action = "trial_mod:wave:6|2|2|1|1";
        TrialModule447.WaveData ld = TrialModule447.readWave(legacy);
        check(ld.maxWaveWeight == 0, "legacy 5-token keeps budget 0");
        check(ld.maxWaveWeightAddedPerPlayer == 0, "legacy 5-token keeps added 0");
        check(ld.totalMobs == 6, "legacy totalMobs intact");
        // An explicit stored 0 is preserved (not bumped to the new default).
        NpcDialogueGraph.Node zero = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        TrialModule447.WaveData z = new TrialModule447.WaveData();
        z.maxWaveWeight = 0;
        z.maxWaveWeightAddedPerPlayer = 0;
        TrialModule447.writeWave(zero, z);
        check(TrialModule447.readWave(zero).maxWaveWeight == 0, "explicit 0 preserved");

        // 4. Square outline geometry travels around the perimeter (clockwise from the min corner).
        double side = 20.0D;
        double[] p0 = RadiusZone456.squareOutlinePoint(0, 0, side, 0.0D);
        check(p0[0] == 0 && p0[1] == 0, "t=0 at start corner");
        double[] p25 = RadiusZone456.squareOutlinePoint(0, 0, side, 0.25D);
        check(p25[0] == side && p25[1] == 0, "t=0.25 at second corner");
        double[] p50 = RadiusZone456.squareOutlinePoint(0, 0, side, 0.5D);
        check(p50[0] == side && p50[1] == side, "t=0.5 at third corner");
        double[] p75 = RadiusZone456.squareOutlinePoint(0, 0, side, 0.75D);
        check(p75[0] == 0 && p75[1] == side, "t=0.75 at fourth corner");
        double[] p1 = RadiusZone456.squareOutlinePoint(0, 0, side, 1.0D);
        check(p1[0] == 0 && p1[1] == 0, "t=1 wraps to start");
        double[] a = RadiusZone456.squareOutlinePoint(0, 0, side, 0.1D);
        double[] b = RadiusZone456.squareOutlinePoint(0, 0, side, 0.2D);
        check(a[0] != b[0] || a[1] != b[1], "different t gives a different point (motion)");
        for (int i = 0; i < 100; i++) {
            double t = i / 100.0D;
            double[] p = RadiusZone456.squareOutlinePoint(0, 0, side, t);
            boolean onBoundary = (p[0] == 0 || p[0] == side || p[1] == 0 || p[1] == side)
                    && p[0] >= 0 && p[0] <= side && p[1] >= 0 && p[1] <= side;
            check(onBoundary, "point stays on the square boundary t=" + t);
        }

        // 5. Travel phase advances on the same clock as the circle ring and wraps to [0,1).
        check(RadiusZone456.travelPhase(0) == 0.0D, "phase 0 at time 0");
        double ph2 = RadiusZone456.travelPhase(2);
        check(ph2 > 0.0D && ph2 < 1.0D, "phase advances at time 2");
        double phBig = RadiusZone456.travelPhase(1000000L);
        check(phBig >= 0.0D && phBig < 1.0D, "phase wraps into [0,1)");
        double expected = (((100L / 2L) * (Math.PI / 20.0D)) % (Math.PI * 2.0D)) / (Math.PI * 2.0D);
        check(Math.abs(RadiusZone456.travelPhase(100) - expected) < 1e-9D, "phase matches the circle clock");

        System.out.println("BUILD467_OK=true checks=" + checks);
    }
}
"""


def _run_probe467(jar_path: pathlib.Path) -> str:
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
            raise SystemExit("probe467 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe467.java"
        probe_src.write_text(PROBE467_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe467 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe467"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD467_OK=true" not in r3.stdout:
            raise SystemExit("Probe467 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build467_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        zone = zf.read("dev/settledlands/npc/RadiusZone456.class")
        for marker in (b"drawSquareOutline", b"squareOutlinePoint", b"travelPhase"):
            if marker not in zone:
                errors.append(f"RadiusZone456 missing {marker.decode()}")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build467_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # Build 467 changes the default budget 0 -> 200 by design; retarget the one inherited Probe465
    # expectation that encoded the old default (build465_check.py itself stays intact for 465).
    build465_check.PROBE465_JAVA = build465_check.PROBE465_JAVA.replace(
        'check(legacy.maxWaveWeight == 0, "default budget 0 (legacy)");',
        'check(legacy.maxWaveWeight == 200, "default budget 200 (Build 467)");')

    build464_check.VERSION_464 = VERSION_467
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    verify_build467_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = _run_probe467(jar_path)
    print("build467_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  verified: full Build 464 suite (version 467) + Build 465/466 bytecode + Probe465/466 "
          "+ Build 467 default-budget + square-travel surface + Probe467")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
