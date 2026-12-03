#!/usr/bin/env python3
"""
Gate (Build 465): Trial Spawner wave-weight budget + manual mob chance.

Reuses the full Build 464 verification suite (core JAR gates, mixin clash / invoke kind, lang
parity, zero-lambda, duplicate-@Redirect audit, and the inherited Probe450/452/455/457/459/462/
463/464) against the Build 465 JAR with the expected version bumped to 465, then adds:
  * Build 465 bytecode surface checks (budget handlers in the compat mixin, bridge budget methods,
    the pure TrialWaveBudget465 rules class + Plan, the RandomSource adapter, zero lambda in the
    compat mixin).
  * Probe465: effectiveBudget scaling, absolute-chance pickIndex (budget filter / miss / chance 0),
    hasCandidate / maxMobCount, TrialConfig446 chance+budget JSON round-trip, toResolvedJson purity
    (SettledLands-only keys stripped from the tuner-facing JSON), TrialMobPool449 three-column
    parse/format/wire round-trip + chance ranges, and TrialModule447 wave-module budget round-trip.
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
import check_mixin_class

VERSION_465 = "0.8.0-build465-trial-wave-weight-budget"

PROBE465_JAVA = r"""
import dev.settledlands.trial.TrialConfig446;
import dev.settledlands.trial.TrialWaveBudget465;
import dev.settledlands.trial.TrialMobPool449;
import dev.settledlands.trial.TrialModule447;
import dev.settledlands.npc.NpcDialogueGraph;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

public class Probe465 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }
    static TrialConfig446.SpawnEntry mob(String id, int w, int ch) {
        return new TrialConfig446.SpawnEntry(id, w, "", ch, "");
    }
    public static void main(String[] args) {
        Random rnd = new Random(12345L);

        // 1. effectiveBudget scaling mirrors effectiveTotalMobs.
        check(TrialWaveBudget465.effectiveBudget(0, 5, 3, true, false, 1.5f) == 0, "budget 0 disabled");
        check(TrialWaveBudget465.effectiveBudget(16, 0, 1, true, false, 1.5f) == 16, "budget base 16");
        check(TrialWaveBudget465.effectiveBudget(16, 4, 3, true, false, 1.0f) == 24, "budget +2 players x4");
        check(TrialWaveBudget465.effectiveBudget(16, 0, 1, true, true, 1.5f) == 24, "budget ominous x1.5");
        check(TrialWaveBudget465.effectiveBudget(16, 4, 3, false, false, 1.0f) == 16, "budget no scale");
        check(TrialWaveBudget465.effectiveBudget(10, 0, 1, true, true, 1.5f) == 15, "budget ceil");

        // 2. maxMobCount / hasCandidate: zombie w5, skeleton w8, budget 16 -> floor(16/5)=3.
        List<TrialConfig446.SpawnEntry> mobs = new ArrayList<>();
        mobs.add(mob("minecraft:zombie", 5, 100));
        mobs.add(mob("minecraft:skeleton", 8, 100));
        check(TrialWaveBudget465.maxMobCount(16, mobs) == 3, "maxMobCount 16/5=3");
        check(TrialWaveBudget465.maxMobCount(16, mobs) <= TrialWaveBudget465.MAX_MOBS, "maxMobCount cap");
        check(TrialWaveBudget465.hasCandidate(mobs, 16), "candidate at 16");
        check(TrialWaveBudget465.hasCandidate(mobs, 5), "candidate at 5");
        check(!TrialWaveBudget465.hasCandidate(mobs, 4), "no candidate at 4");
        check(!TrialWaveBudget465.hasCandidate(mobs, 0), "no candidate at 0");

        // 3. pickIndex absolute chance: chance 0 never picked; 100 always hits.
        List<TrialConfig446.SpawnEntry> only = new ArrayList<>();
        only.add(mob("minecraft:zombie", 5, 100));
        only.add(mob("minecraft:skeleton", 8, 0));
        for (int i = 0; i < 60; i++) {
            check(TrialWaveBudget465.pickIndex(only, 16, rnd) == 0, "chance0 skeleton never picked");
        }
        List<TrialConfig446.SpawnEntry> zero = new ArrayList<>();
        zero.add(mob("minecraft:zombie", 5, 0));
        check(TrialWaveBudget465.pickIndex(zero, 16, rnd) == -1, "all zero -> miss");
        check(TrialWaveBudget465.pickIndex(mobs, 4, rnd) == -1, "remaining too small -> miss");
        // budget filter excludes the expensive mob when only the cheap one fits.
        List<TrialConfig446.SpawnEntry> mixed = new ArrayList<>();
        mixed.add(mob("minecraft:zombie", 5, 100));
        mixed.add(mob("minecraft:skeleton", 8, 100));
        for (int i = 0; i < 40; i++) {
            check(TrialWaveBudget465.pickIndex(mixed, 6, rnd) == 0, "only affordable mob picked at 6");
        }
        // equal chances give variety (both indices appear over many rolls).
        boolean saw0 = false, saw1 = false;
        for (int i = 0; i < 400; i++) {
            int idx = TrialWaveBudget465.pickIndex(mobs, 16, rnd);
            if (idx == 0) saw0 = true;
            if (idx == 1) saw1 = true;
        }
        check(saw0 && saw1, "equal chances give variety");

        // 4. Config JSON round-trip: mob chance + wave-weight budget.
        TrialConfig446 cfg = TrialConfig446.defaults();
        cfg.maxWaveWeight = 16;
        cfg.maxWaveWeightAddedPerPlayer = 4;
        cfg.mobs = new ArrayList<>();
        cfg.mobs.add(mob("minecraft:zombie", 5, 70));
        cfg.mobs.add(mob("minecraft:skeleton", 8, 30));
        String json = cfg.toJson();
        check(json.contains("\"maxWaveWeight\":16"), "json maxWaveWeight");
        check(json.contains("\"maxWaveWeightAddedPerPlayer\":4"), "json added per player");
        check(json.contains("\"chancePercent\":70"), "json mob chance 70");
        TrialConfig446 back = TrialConfig446.fromJson(json);
        check(back.maxWaveWeight == 16, "roundtrip maxWaveWeight");
        check(back.maxWaveWeightAddedPerPlayer == 4, "roundtrip added");
        check(back.mobs.get(0).chancePercent == 70, "roundtrip chance 70");
        check(back.mobs.get(1).chancePercent == 30, "roundtrip chance 30");
        check(back.mobs.get(1).weight == 8, "roundtrip weight 8");
        TrialConfig446 copied = cfg.copy();
        check(copied.maxWaveWeight == 16 && copied.mobs.get(0).chancePercent == 70, "copy keeps budget+chance");

        // 5. toResolvedJson purity: SettledLands-only keys stripped from the tuner-facing JSON.
        String resolved = cfg.toResolvedJson(rnd);
        check(!resolved.contains("maxWaveWeight"), "resolved strips maxWaveWeight");
        check(!resolved.contains("\"chancePercent\":70"), "resolved strips mob chance");
        check(!resolved.contains("\"chanceRange\""), "resolved strips chanceRange");
        check(!resolved.contains("\"weightRange\""), "resolved strips weightRange");
        check(!resolved.contains("\"ranges\""), "resolved strips ranges");
        check(resolved.contains("\"totalMobs\""), "resolved keeps tuner totalMobs");
        // legacy count mode preserved when budget 0.
        TrialConfig446 legacy = TrialConfig446.defaults();
        check(legacy.maxWaveWeight == 0, "default budget 0 (legacy)");

        // 6. Pool three-column parse / format / wire round-trip + chance ranges.
        List<TrialConfig446.SpawnEntry> parsed = TrialMobPool449.parseLines(Arrays.asList(
                "minecraft:zombie | 5 | 70",
                "minecraft:skeleton | 8 | 30",
                "minecraft:creeper | 3"));
        check(parsed.size() == 3, "pool parse 3 rows");
        check(parsed.get(0).chancePercent == 70, "pool chance 70");
        check(parsed.get(1).chancePercent == 30, "pool chance 30");
        check(parsed.get(2).chancePercent == 100, "pool legacy 2-col chance 100");
        check(parsed.get(0).weight == 5, "pool weight 5");
        String file = TrialMobPool449.formatPoolFile("test.txt", parsed);
        check(file.contains("minecraft:zombie | 5 | 70"), "pool file format 3-col");
        List<TrialConfig446.SpawnEntry> reparsed =
                TrialMobPool449.parseLines(Arrays.asList(file.split("\n")));
        check(reparsed.get(0).chancePercent == 70, "pool file roundtrip chance");
        String wire = TrialMobPool449.encodeEntriesWire(parsed);
        List<TrialConfig446.SpawnEntry> wireBack =
                TrialMobPool449.decodeEntriesWire(wire.split("\n"), 0);
        check(wireBack.get(0).chancePercent == 70, "wire roundtrip chance 70");
        check(wireBack.get(1).weight == 8, "wire roundtrip weight 8");
        List<TrialConfig446.SpawnEntry> ranged =
                TrialMobPool449.parseLines(Arrays.asList("minecraft:zombie | 5-15 | 40-80"));
        check("40-80".equals(ranged.get(0).chanceRange), "chance range parse");
        check(ranged.get(0).chancePercent == 40, "chance range min 40");
        check("5-15".equals(ranged.get(0).weightRange), "weight range still parsed");
        check(TrialMobPool449.clampChance(150) == 100 && TrialMobPool449.clampChance(-5) == 0, "clampChance");

        // 7. Wave-module budget round-trip (7-field payload).
        NpcDialogueGraph g = new NpcDialogueGraph();
        NpcDialogueGraph.Node waveMod = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        TrialModule447.WaveData wd = new TrialModule447.WaveData();
        wd.maxWaveWeight = 16;
        wd.maxWaveWeightAddedPerPlayer = 4;
        TrialModule447.writeWave(waveMod, wd);
        TrialModule447.WaveData rd = TrialModule447.readWave(waveMod);
        check(rd.maxWaveWeight == 16, "wave module maxWaveWeight roundtrip");
        check(rd.maxWaveWeightAddedPerPlayer == 4, "wave module added roundtrip");
        check(rd.totalMobs == 6, "wave module legacy totalMobs intact");
        // budget range text round-trips through the module.
        wd.maxWaveWeightText = "12-20";
        TrialModule447.writeWave(waveMod, wd);
        TrialModule447.WaveData rd2 = TrialModule447.readWave(waveMod);
        check("12-20".equals(rd2.maxWaveWeightText), "wave module budget range text");

        System.out.println("BUILD465_OK=true checks=" + checks);
    }
}
"""


def run_probe465(jar_path: pathlib.Path) -> str:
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
            raise SystemExit("probe465 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe465.java"
        probe_src.write_text(PROBE465_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe465 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe465"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD465_OK=true" not in r3.stdout:
            raise SystemExit("Probe465 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build465_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())
        for req in (
            "dev/settledlands/trial/TrialWaveBudget465.class",
            "dev/settledlands/trial/TrialWaveBudget465$Plan.class",
            "dev/settledlands/trial/TrialRandomSource465.class",
        ):
            if req not in names:
                errors.append(f"missing class {req}")
        mixin_blob = zf.read("dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class")
        for marker in (
            b"settledlands$chooseBudgetMob465", b"settledlands$budgetSpawnGate465",
            b"settledlands$budgetSpawnCommit465", b"settledlands$budgetPlan465",
            b"chooseMob", b"spawnOne",
        ):
            if marker not in mixin_blob:
                errors.append(f"compat mixin missing {marker.decode()}")
        bridge_blob = zf.read("dev/settledlands/trial/TrialSpawnerBridge446.class")
        for marker in (b"buildBudgetPlan", b"pickBudgetMob", b"budgetExhausted",
                       b"commitBudgetSpawn", b"readTrialConfig"):
            if marker not in bridge_blob:
                errors.append(f"bridge missing {marker.decode()}")
        # The compat mixin must stay lambda-free.
        mcf = check_mixin_class.classfile.parse(
            mixin_blob, "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class")
        lambdas = [m.name for m in mcf.methods if m.name.startswith("lambda$")]
        if lambdas:
            errors.append(f"compat mixin contains synthetic lambda(s): {lambdas}")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build465_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # Reuse the full Build 464 suite with the expected version bumped to 465.
    build464_check.VERSION_464 = VERSION_465
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    verify_build465_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = run_probe465(jar_path)
    print("build465_check: OK ", jar_path)
    print("  " + out465)
    print("  verified: full Build 464 suite (version 465) + Build 465 bytecode surface + Probe465 "
          "(wave-weight budget + manual chance)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
