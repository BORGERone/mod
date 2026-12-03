"""Build 466: Trial Spawner pool-editor test wave uses the wave-weight budget.

Build 465 added the wave-weight budget + manual chance to the live spawner, but the pool editor's
«Тест волны» button still rolled the legacy count-based, weight-as-probability preview. Build 466
makes the test mirror the spawner's actual mode: when the parent spawner has a wave-weight budget it
simulates the budget + absolute-chance wave (weight = spawn cost) via the new
TrialMobPool449.rollBudgetWavePreview; with no budget it keeps the legacy count preview.

Reuses the Build 465 pipeline (which already recompiles TrialMobPool449 and
TrialMobPoolEditorScreen449), bumping the version and adding the rollBudgetWavePreview marker.
"""

import sys

import patch_build465  # applies the Build 465 setup to patch_build464
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build466-trial-test-wave-budget"
patch_build464.OUT_NAME = "settledlands-0.8.0-build466-trial-test-wave-budget.jar"

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/trial/TrialMobPool449.class"] = (
    "parseChanceRangeInput", "clampChance", "chance_or_range", "rollBudgetWavePreview",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialMobPoolEditorScreen449.class"] = (
    "onRowChanceChanged", "chanceText", "parsedChanceRange", "rollBudgetWavePreview",
)

patch_build464.CHANGELOG_EN = (
    "Build 466: the mob-pool editor's test wave now mirrors the spawner's wave-weight budget.\\n"
    "- With a budget set, «Тест волны» simulates the budget + absolute-chance wave (weight = cost)\\n"
    "  via TrialMobPool449.rollBudgetWavePreview instead of the legacy count/weight preview.\\n"
    "- With no budget (0) the legacy count-based preview is kept.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 466: pool-editor test wave respects the wave-weight budget + manual chance.\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
