#!/usr/bin/env python3
"""Gate (Build 466): pool-editor test wave uses the wave-weight budget.

Reuses the full Build 465 suite (which chains 464/463/... and the 449/450 pool checks) against the
Build 466 JAR with the expected version bumped to 466, then adds:
  * Build 466 bytecode surface: TrialMobPool449.rollBudgetWavePreview exists and the pool editor's
    test-wave handler calls it (the legacy rollWavePreview / computeEffectiveChancesPct stay intact
    for the inherited 449/450 gates).
  * Probe466: rollBudgetWavePreview fills by cost (weight) under the budget, gates selection by the
    absolute per-step chance (0% never, 100% always, miss retries), resolves weight/chance ranges
    once, and returns empty for budget 0 / empty pool / unaffordable budget.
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

VERSION_466 = "0.8.0-build466-trial-test-wave-budget"

PROBE466_JAVA = r"""
import dev.settledlands.trial.TrialConfig446;
import dev.settledlands.trial.TrialMobPool449;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class Probe466 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }
    static TrialConfig446.SpawnEntry mob(String id, int w, int ch) {
        return new TrialConfig446.SpawnEntry(id, w, "", ch, "");
    }
    static int count(List<TrialMobPool449.WavePick> picks, String id) {
        for (TrialMobPool449.WavePick p : picks) if (p.entityId.equals(id)) return p.count;
        return 0;
    }
    static List<TrialMobPool449.WavePick> roll(List<TrialConfig446.SpawnEntry> pool, int budget, long seed) {
        return TrialMobPool449.rollBudgetWavePreview(pool, budget, new Random(seed));
    }
    static List<TrialMobPool449.WavePick> roll(List<TrialConfig446.SpawnEntry> pool, int budget, Random rnd) {
        return TrialMobPool449.rollBudgetWavePreview(pool, budget, rnd);
    }
    public static void main(String[] args) {
        // 1. Single-mob deterministic fills: weight is the cost drawn from the budget.
        List<TrialConfig446.SpawnEntry> z5 = new ArrayList<>();
        z5.add(mob("minecraft:zombie", 5, 100));
        check(count(roll(z5, 15, 1), "minecraft:zombie") == 3, "budget 15 / cost 5 = 3 zombies");
        check(count(roll(z5, 16, 2), "minecraft:zombie") == 3, "budget 16 floors to 3 zombies");
        check(count(roll(z5, 5, 3), "minecraft:zombie") == 1, "budget 5 = 1 zombie");
        check(roll(z5, 4, 4).isEmpty(), "budget 4 cannot afford cost 5");
        check(roll(z5, 0, 5).isEmpty(), "budget 0 -> empty (legacy mode handled by caller)");
        List<TrialConfig446.SpawnEntry> s8 = new ArrayList<>();
        s8.add(mob("minecraft:skeleton", 8, 100));
        check(count(roll(s8, 16, 6), "minecraft:skeleton") == 2, "budget 16 / cost 8 = 2 skeletons");
        check(count(roll(s8, 24, 7), "minecraft:skeleton") == 3, "budget 24 / cost 8 = 3 skeletons");

        // 2. Absolute chance gates selection independently of weight (not a weight share).
        List<TrialConfig446.SpawnEntry> mix0 = new ArrayList<>();
        mix0.add(mob("minecraft:zombie", 5, 100));
        mix0.add(mob("minecraft:skeleton", 8, 0));
        List<TrialMobPool449.WavePick> r0 = roll(mix0, 100, 8);
        check(count(r0, "minecraft:zombie") == 20, "100% zombie fills budget 100/5 = 20");
        check(count(r0, "minecraft:skeleton") == 0, "0% skeleton never spawns despite weight 8");
        List<TrialConfig446.SpawnEntry> zero = new ArrayList<>();
        zero.add(mob("minecraft:zombie", 5, 0));
        check(roll(zero, 100, 9).isEmpty(), "all-zero chance -> empty wave");

        // 3. Miss retries: a lone 50% mob still spawns exactly once (the step rolls again).
        List<TrialConfig446.SpawnEntry> half = new ArrayList<>();
        half.add(mob("minecraft:zombie", 5, 50));
        for (int seed = 0; seed < 25; seed++) {
            check(count(roll(half, 5, seed), "minecraft:zombie") == 1, "50% lone mob retries to 1 (seed " + seed + ")");
        }

        // 4. Mixed 100% pool: total cost never exceeds budget and leaves less than the cheapest cost.
        List<TrialConfig446.SpawnEntry> both = new ArrayList<>();
        both.add(mob("minecraft:zombie", 5, 100));
        both.add(mob("minecraft:skeleton", 8, 100));
        boolean saw2skel = false, saw3zombie = false;
        Random shared = new Random(987654321L);
        for (int i = 0; i < 2000; i++) {
            List<TrialMobPool449.WavePick> r = roll(both, 16, shared);
            int zc = count(r, "minecraft:zombie"), sc = count(r, "minecraft:skeleton");
            int cost = 5 * zc + 8 * sc;
            check(cost <= 16 && (16 - cost) < 5, "budget 16 fully spent within cheapest cost (roll " + i + ")");
            if (sc == 2 && zc == 0) saw2skel = true;
            if (zc == 3 && sc == 0) saw3zombie = true;
        }
        check(saw2skel, "2-skeleton outcome reachable (uniform among hits)");
        check(saw3zombie, "3-zombie outcome reachable (uniform among hits)");

        // 5. Ranges resolve once: weight 3-3 + chance 100-100 behave like fixed values.
        List<TrialConfig446.SpawnEntry> ranged = new ArrayList<>();
        ranged.add(new TrialConfig446.SpawnEntry("minecraft:zombie", 3, "3-3", 100, "100-100"));
        check(count(roll(ranged, 9, 10), "minecraft:zombie") == 3, "range 3-3 cost 9/3 = 3");

        // 6. Empty pool -> empty.
        check(roll(new ArrayList<>(), 16, 11).isEmpty(), "empty pool -> empty");

        System.out.println("BUILD466_OK=true checks=" + checks);
    }
}
"""


def _run_probe466(jar_path: pathlib.Path) -> str:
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
            raise SystemExit("probe466 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe466.java"
        probe_src.write_text(PROBE466_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe466 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe466"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD466_OK=true" not in r3.stdout:
            raise SystemExit("Probe466 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build466_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        pool = zf.read("dev/settledlands/trial/TrialMobPool449.class")
        if b"rollBudgetWavePreview" not in pool:
            errors.append("TrialMobPool449 missing rollBudgetWavePreview")
        # Legacy methods must remain for the inherited 449/450 gates.
        for legacy in (b"rollWavePreview", b"computeEffectiveChancesPct"):
            if legacy not in pool:
                errors.append(f"TrialMobPool449 lost legacy {legacy.decode()}")
        editor = zf.read("dev/settledlands/npc/client/TrialMobPoolEditorScreen449.class")
        if b"rollBudgetWavePreview" not in editor:
            errors.append("pool editor test wave does not call rollBudgetWavePreview")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build466_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # Reuse the full Build 464 suite with the expected version bumped to 466.
    build464_check.VERSION_464 = VERSION_466
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    verify_build466_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = _run_probe466(jar_path)
    print("build466_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  verified: full Build 464 suite (version 466) + Build 465 bytecode + Probe465 "
          "+ Build 466 test-wave budget surface + Probe466")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
