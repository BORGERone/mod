"""Build 465: Trial Spawner wave-weight budget + manual mob chance.

Builds cleanly on the Build 452 base JAR (incorporating Builds 453-464 + the Build 465 feature):
- Mob pools: ``weight`` is now the spawn COST and ``chance`` is a MANUAL per-step probability
  (percent, or a min-max range), editable in the pool editor's chance column. Pool files / wire
  gain a third ``chance`` column; legacy two-column pools still parse (chance defaults to 100).
- Spawner: a new ``maxWaveWeight`` wave-weight budget (+ ``maxWaveWeightAddedPerPlayer``) in the
  Wave module. When > 0 the wave is limited by the summed cost of its mobs instead of their count;
  the budget scales with players and the ominous multiplier exactly like totalMobs. When 0 the
  legacy count-based behaviour is preserved.
- Spawn logic: TrialWaveBudget465 (pure rules) + TrialSpawnerBridge446 + the compat mixin
  TrialSpawnerEntityMixin446 drive the tuner's mob pick by absolute chance within the remaining
  budget (weight = cost), ending the wave once the budget can no longer afford any mob. The Trial
  Tuner jar itself is unchanged; the tuner-facing JSON stays pure (toResolvedJson strips the
  SettledLands-only chance/budget keys).

Reuses the Build 464 compile/replace/lang/mixins pipeline, extending the source list, markers and
localization with the Build 465 surface.
"""

import sys

import patch_build464

# --- extra sources recompiling the Build 465 surface -------------------------
EXTRA_SOURCES = [
    "dev/settledlands/trial/TrialConfig446.java",
    "dev/settledlands/trial/TrialWaveBudget465.java",
    "dev/settledlands/trial/TrialRandomSource465.java",
    "dev/settledlands/trial/TrialMobPool449.java",
    "dev/settledlands/npc/client/TrialModuleClient447.java",
    "dev/settledlands/mixin/TrialModuleInspector447Mixin.java",
    "dev/settledlands/npc/client/TrialMobPoolEditorScreen449.java",
]
# TrialModule447, TrialSpawnerBridge446, TrialSpawnerEntityMixin446 already in the 464 list.
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + EXTRA_SOURCES

# --- markers ------------------------------------------------------------------
patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS.update({
    "dev/settledlands/trial/TrialConfig446.class": (
        "maxWaveWeight", "chancePercent", "buildJson", "maxWaveWeightAddedPerPlayer",
    ),
    "dev/settledlands/trial/TrialWaveBudget465.class": (
        "effectiveBudget", "pickIndex", "maxMobCount", "hasCandidate",
    ),
    "dev/settledlands/trial/TrialRandomSource465.class": ("nextInt",),
    "dev/settledlands/trial/TrialMobPool449.class": (
        "parseChanceRangeInput", "clampChance", "chance_or_range",
    ),
    "dev/settledlands/trial/TrialModule447.class": (
        "compileConfig", "maxWaveWeight", "maxWaveWeightAddedPerPlayer",
    ),
    "dev/settledlands/trial/TrialSpawnerBridge446.class": (
        "buildBudgetPlan", "pickBudgetMob", "budgetExhausted", "commitBudgetSpawn",
    ),
    "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class": (
        "settledlands$chooseBudgetMob465", "settledlands$budgetSpawnGate465",
        "settledlands$budgetSpawnCommit465", "settledlands$budgetPlan465",
    ),
    "dev/settledlands/npc/client/TrialModuleClient447.class": ("maxWaveWeight",),
    "dev/settledlands/mixin/TrialModuleInspector447Mixin.class": (
        "gui.settledlands.trial.cfg.max_wave_weight", "gui.settledlands.trial.cfg.per_player_weight",
    ),
    "dev/settledlands/npc/client/TrialMobPoolEditorScreen449.class": (
        "onRowChanceChanged", "chanceText", "parsedChanceRange",
    ),
})

# --- localization -------------------------------------------------------------
patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.trial.cfg.max_wave_weight": "Макс. вес волны",
    "gui.settledlands.trial.cfg.per_player_weight": "Вес за игрока",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.trial.cfg.max_wave_weight": "Max wave weight",
    "gui.settledlands.trial.cfg.per_player_weight": "Weight per player",
})

# --- version / changelog ------------------------------------------------------
patch_build464.NEW_VERSION = "0.8.0-build465-trial-wave-weight-budget"
patch_build464.OUT_NAME = "settledlands-0.8.0-build465-trial-wave-weight-budget.jar"
patch_build464.CHANGELOG_EN = (
    "Build 465: Trial Spawner wave-weight budget + manual mob chance.\\n"
    "- Mob pool weight is now the spawn COST; chance is a MANUAL per-step percent (editable column,\\n"
    "  ranges supported). Pool files/wire gain a third chance column; legacy pools default to 100.\\n"
    "- New maxWaveWeight budget (+ per-player addition) in the Wave module: when > 0 the wave is\\n"
    "  limited by summed mob cost, scaling with players and the ominous multiplier like totalMobs;\\n"
    "  when 0 the legacy count behaviour is kept. Absolute-chance pick within the remaining budget.\\n"
    "- Trial Tuner jar unchanged; tuner-facing JSON stays pure.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 465: wave-weight budget (weight=cost, manual chance) for Trial Spawner mob pools.\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
