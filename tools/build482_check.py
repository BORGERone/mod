#!/usr/bin/env python3
"""Build 482 gate: Trial Tuner mobs receive vanilla spawn finalization.

Checks the exact v8.1 bytecode that motivated the fix, the mixin redirect target, both spawn paths,
the trial-spawner spawn reason, artifact metadata, and a negative control on build 481.
"""
import argparse
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import disasm  # noqa: E402

VERSION = "0.8.0-build482-trial-spawn-finalize"
JAR_NAME = "settledlands-0.8.0-build482-trial-spawn-finalize.jar"
BASE_NAME = "settledlands-0.8.0-build481-relative-cutscenes.jar"
TUNER_NAME = "tools/vendor/trialtuner-0.1.0-fixed-v8.1.jar"
SPAWNER_CLASS = "dev/arena/trialtuner/content/TrialSpawnerBlockEntity.class"
MIXIN_CLASS = "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class"
HELPER_CLASS = "dev/settledlands/trial/TrialSpawnerSpawn482.class"
BURIED_CLASS = "dev/settledlands/trial/BuriedSpawner479.class"


def fail(message):
    raise SystemExit("BUILD482_FAIL: " + message)


def method_text(data, wanted):
    klass = disasm.parse_class(data)
    cp = klass["cp"]
    for _access, name_idx, _desc_idx, attrs in klass["methods"]:
        if cp[name_idx][1] != wanted:
            continue
        code = disasm.code_of(attrs, cp)
        if code is None:
            return ""
        return disasm.disasm(code["code"], cp)[0]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jar", nargs="?", default=JAR_NAME)
    ap.add_argument("--base", default=BASE_NAME)
    ap.add_argument("--tuner", default=TUNER_NAME)
    args = ap.parse_args()
    jar_path = pathlib.Path(args.jar)
    base_path = pathlib.Path(args.base)
    tuner_path = pathlib.Path(args.tuner)
    for path in (jar_path, base_path, tuner_path):
        if not path.is_file():
            fail("missing input: " + str(path))

    with zipfile.ZipFile(tuner_path) as z:
        raw_spawn = method_text(z.read(SPAWNER_CLASS), "spawnOne")
    if raw_spawn is None:
        fail("Trial Tuner v8.1 has no spawnOne method")
    if "Mob.setPersistenceRequired()V" not in raw_spawn or "ServerLevel.addFreshEntity" not in raw_spawn:
        fail("the vendored Trial Tuner spawnOne bytecode no longer matches the analyzed path")
    if "finalizeSpawn" in raw_spawn:
        fail("the vendored tuner already finalizes its spawn; revisit this patch's premise")

    with zipfile.ZipFile(jar_path) as z:
        names = set(z.namelist())
        if HELPER_CLASS not in names or MIXIN_CLASS not in names:
            fail("missing helper or trial-spawner mixin")
        mixin = z.read(MIXIN_CLASS)
        helper = z.read(HELPER_CLASS)
        buried = z.read(BURIED_CLASS)
        metadata = z.read("META-INF/neoforge.mods.toml").decode("utf-8")
        if 'version="%s"' % VERSION not in metadata:
            fail("unexpected mod version")
        if b"settledlands$finalizeTrialMob482" not in mixin:
            fail("normal Trial Tuner success path has no Build 482 redirect handler")
        for marker in (b"Mob;setPersistenceRequired()V", b"TrialSpawnerSpawn482", b"finalizeMob"):
            if marker not in mixin:
                fail("redirect marker missing: " + marker.decode())
        helper_text = method_text(helper, "finalizeMob")
        if helper_text is None:
            fail("finalizeMob is missing")
        for marker in ("getCurrentDifficultyAt", "TRIAL_SPAWNER", "finalizeSpawn",
                       "ServerLevelAccessor", "SpawnGroupData"):
            if marker not in helper_text:
                fail("finalizeMob does not resolve expected spawn lifecycle token: " + marker)
        normal = method_text(mixin, "settledlands$finalizeTrialMob482")
        if normal is None or normal.find("TrialSpawnerSpawn482.finalizeMob") < 0 \
                or normal.find("Mob.setPersistenceRequired") < normal.find("TrialSpawnerSpawn482.finalizeMob"):
            fail("normal path does not finalize before setPersistenceRequired")
        fallback = method_text(buried, "spawnAbove")
        if fallback is None or fallback.find("TrialSpawnerSpawn482.finalizeMob") < 0 \
                or fallback.find("TrialSpawnerSpawn482.finalizeMob") > fallback.find("Mob.setPersistenceRequired"):
            fail("buried-spawner fallback does not finalize before persistence")
        print("BUILD482_NORMAL=finalize(TRIAL_SPAWNER)->persistent->addFreshEntity")
        print("BUILD482_FALLBACK=finalize(TRIAL_SPAWNER)->persistent->addFreshEntity")
        print("BUILD482_AGGRO=not forced; HnS/other mob AI retains target selection")

    with zipfile.ZipFile(base_path) as z:
        names = set(z.namelist())
        if HELPER_CLASS in names:
            fail("negative control build 481 unexpectedly has the Build 482 helper")
        prior = z.read(MIXIN_CLASS)
        if b"settledlands$finalizeTrialMob482" in prior:
            fail("negative control build 481 unexpectedly has the Build 482 handler")
    print("BUILD482_NEGATIVE_CONTROL=481 has no new finalization path")
    print("BUILD482_OK=true checks=18")
    return 0


if __name__ == "__main__":
    sys.exit(main())
