"""Build 467: default wave-weight budget + travelling square-zone particles.

Two fixes on top of Build 466 (clean Build 452 base, keeping Builds 453-466):
- New Trial Spawners default to budget mode: «Макс. вес волны» = 200 and «Вес за игрока» = 100
  (TrialConfig446 + TrialModule447.WaveData). Existing saves keep their stored value; legacy
  pre-465 wave payloads without budget tokens still read as 0 (count mode) via a readWave guard.
- The square radius-zone particle outline now travels around the perimeter like the circular ring
  (RadiusZone456.drawSquareOutline rewritten on the same visual clock as the circle, with a pure
  squareOutlinePoint / travelPhase geometry helper). Previously the square only had a few slow edge
  sparks that read as static.

Reuses the Build 466 pipeline (TrialConfig446 / TrialModule447 / RadiusZone456 already recompile),
bumping the version and adding the square-travel markers.
"""

import sys

import patch_build466  # applies the Build 466 (-> 465 -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build467-trial-default-budget-square-travel"
patch_build464.OUT_NAME = "settledlands-0.8.0-build467-trial-default-budget-square-travel.jar"

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/RadiusZone456.class"] = (
    "drawSquareOutline", "isInsideBox", "isSquare", "squareOutlinePoint", "travelPhase",
)

patch_build464.CHANGELOG_EN = (
    "Build 467: new Trial Spawners default to wave-weight budget mode (weight 200, +100 per player).\\n"
    "- Existing spawners keep their stored budget; legacy count-mode saves are preserved.\\n"
    "- The square radius-zone particle outline now travels around the perimeter like the circle.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 467: default wave-weight budget 200/+100; square-zone particles travel like the circle.\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
