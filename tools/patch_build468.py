"""Build 468: square-zone particles travel + radius-ring height & terrain-following display.

Two things on top of Build 467 (clean Build 452 base, keeping Builds 453-467):
- The square radius-zone ring is a sparse set of 12 travelling points (like the circle), not a dense
  per-block band that read as static. The motion is now clearly visible in square mode.
- Radius nodes get a ring-height parameter (default 1 block, editor stepper −/+). The ring (circle
  AND square) now drapes over the terrain: each point sits on the bottom face of the topmost solid
  block at its column, raised by height-1 blocks. This is a visual parameter; detection is unchanged.

Reuses the Build 467 pipeline (RadiusZone456 + its mixins + RadiusZoneUi456 already recompile),
bumping the version, adding the height lang keys and the new render/persistence markers.
"""

import sys

import patch_build467  # applies the Build 467 (-> 466 -> 465 -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build468-radius-height-terrain-travel"
patch_build464.OUT_NAME = "settledlands-0.8.0-build468-radius-height-terrain-travel.jar"

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/RadiusZone456.class"] = (
    "drawSquareOutline", "drawCircleOutline", "surfaceY", "squareOutlinePoint", "travelPhase",
    "getHeight", "setHeight", "RadiusHeight468",
)
patch_build464.MARKERS["dev/settledlands/npc/client/RadiusZoneUi456.class"] = (
    "addShapeToggleRow", "addHeightRow", "radius_height_value",
)
patch_build464.MARKERS["dev/settledlands/mixin/RadiusZoneNodeMixin456.class"] = (
    "settledlands$radiusHeight468", "settledlands$setRadiusHeight468",
)

patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.radius_height_dec": "-",
    "gui.settledlands.radius_height_inc": "+",
    "gui.settledlands.radius_height_label": "Высота",
    "gui.settledlands.radius_height_value": "Высота: %s",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.radius_height_dec": "-",
    "gui.settledlands.radius_height_inc": "+",
    "gui.settledlands.radius_height_label": "Height",
    "gui.settledlands.radius_height_value": "Height: %s",
})

patch_build464.CHANGELOG_EN = (
    "Build 468: square-zone radius particles travel around the perimeter like the circle.\\n"
    "- Radius nodes get a ring-height parameter (default 1); the ring drapes over the terrain.\\n"
    "- Visual only: the detection zone is unchanged.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 468: travelling square-zone ring; radius-ring height + terrain-following display.\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
