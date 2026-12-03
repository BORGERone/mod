"""Build 470: the radius ring is visible again (circle and square).

Builds 468-469 drew the ring at the *bottom* face of the topmost block, which is a point inside that
solid block - the block hid every particle, so the radius outline vanished for both shapes. The scan
also started 16 blocks above the anchor, so in a dungeon the ceiling won it and the ring was put in
the roof.

Build 470 draws the ring on the block's top face (the walkable surface) through RadiusZone456.ringY,
scans down from the anchor's own plane, and lifts a point to the first free cell if it would still be
inside a block. The height parameter keeps its meaning: blocks above the surface, default 1.
"""

import sys

import patch_build469  # applies the Build 469 (-> 468 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build470-radius-ring-visible"
patch_build464.OUT_NAME = "settledlands-0.8.0-build470-radius-ring-visible.jar"

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/RadiusZone456.class"] = (
    "drawSquareOutline", "drawCircleOutline", "surfaceY", "ringY", "squareOutlinePoint",
    "travelPhase", "getHeight", "setHeight", "RadiusHeight468",
)

patch_build464.CHANGELOG_EN = (
    "Build 470: the radius ring is visible again, for the circle and the square.\\n"
    "- Builds 468-469 drew it inside the topmost block, so the block hid every particle.\\n"
    "- The ring now sits on the terrain surface; height raises it further (default 1).\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 470: radius ring drawn on the terrain surface, never inside a block (circle + square).\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
