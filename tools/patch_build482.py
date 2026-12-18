#!/usr/bin/env python3
"""Build 482: Trial Spawner mobs run vanilla spawn finalization.

Trial Tuner v8.1 creates mobs and calls addFreshEntity directly, skipping Mob#finalizeSpawn. That
means Trial Spawner mobs do not pass through the same spawn lifecycle as vanilla spawner mobs, which
can leave cross-mod mob AI/targeting initialization incomplete. Build 482 finalizes the picked mob
with MobSpawnType.TRIAL_SPAWNER in both the tuner's normal success path and Build 479's buried-spawner
fallback. The tuner JAR, pool selection, wave budget and participant tracking are unchanged.

Usage: python3 tools/patch_build482.py <base-452.jar> [--classes DIR] [--out DIR]
"""

import sys

import patch_build481  # applies the 481 -> 480 -> ... -> 464 chain
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build482-trial-spawn-finalize"
patch_build464.OUT_NAME = "settledlands-0.8.0-build482-trial-spawn-finalize.jar"

NEW_SOURCES = [
    "dev/settledlands/trial/TrialSpawnerSpawn482.java",
    "dev/settledlands/trial/BuriedSpawner479.java",
    "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/trial/TrialSpawnerSpawn482.class"] = (
    "finalizeMob", "finalizeSpawn", "getCurrentDifficultyAt", "TRIAL_SPAWNER",
    "ServerLevelAccessor", "SpawnGroupData",
)
patch_build464.MARKERS["dev/settledlands/trial/BuriedSpawner479.class"] = (
    "spawnAbove", "findFreeAbove", "TrialSpawnerSpawn482", "finalizeMob",
    "setPersistenceRequired", "noteFallbackSpawn",
)
patch_build464.MARKERS["dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class"] = (
    "settledlands$finalizeTrialMob482", "TrialSpawnerSpawn482", "finalizeMob",
    "setPersistenceRequired", "spawnOne",
)

patch_build464.CHANGELOG_EN = (
    "Build 482 restores vanilla mob-spawn finalization for Trial Tuner's Trial Spawner. Its v8.1 "
    "spawnOne created mobs and inserted them directly, without Mob#finalizeSpawn; that skipped the "
    "normal spawn lifecycle and could leave cross-mod AI/targeting setup incomplete. Both the normal "
    "spawn path and Build 479's above-the-spawner fallback now finalize the selected mob using "
    "MobSpawnType.TRIAL_SPAWNER before persistence and insertion. No forced target is assigned: "
    "Hackers 'n Slashers and other mods still decide aggro through their own AI rules. Pool choice, "
    "wave budget and participant tracking are unchanged. "
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 482: normal Mob#finalizeSpawn lifecycle added to Trial Tuner v8.1 Trial Spawner mobs on "
    "both the standard success path and Build 479's buried-spawner fallback, with spawn reason "
    "TRIAL_SPAWNER. No mob is forcibly targeted; external AI/aggro rules remain in control.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
