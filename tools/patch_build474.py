"""Build 474: a chain runs THROUGH a «Триггер», and a plain right click on the spawner opens nothing.

Two things the author asked for after build 473:
- redstone wired straight into the spawner started a wave, but redstone -> «Триггер» -> spawner did
  not. The stock connect stores every wire that ENDS on a Trigger in Node#triggers (the NPC
  attachment rule), never in Node#next. The block walk ran the attached trigger's action and stopped,
  so the chain never reached the spawner. fireTriggers now follows an attached trigger's own next, so
  a node placed in the middle of a chain carries the chain on. A trigger with no output is unchanged;
- a right click without the NPC wand no longer opens any editor on the spawner. The BLOCK use is
  denied on both sides (TrialTuner's screen is reached through it) while the ITEM use is left alone,
  so a torch or a redstone block can still be placed against the spawner. The wand keeps opening the
  graph editor, which is the only way in and must not be lost.
"""

import sys

import patch_build473  # applies the Build 473 (-> 472 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build474-chain-through-trigger-and-no-plain-rmb-editor"
patch_build464.OUT_NAME = "settledlands-0.8.0-build474-chain-through-trigger-and-no-plain-rmb-editor.jar"

# TrialSpawnerEvents446 has not been recompiled since build 446; the right-click gate lives there.
NEW_SOURCES = [
    "dev/settledlands/trial/TrialSpawnerEvents446.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

# TriState and the RightClickBlock use gate, verified against the NeoForge 1.21.1 source.
patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs474-src",
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/BlockTrigger351.class"] = (
    "isHubArrival", "startWaveFromChain", "RedstoneEmit471", "isEmit", "fireTriggers",
)
patch_build464.MARKERS["dev/settledlands/trial/TrialSpawnerEvents446.class"] = (
    "setUseBlock", "TriState", "isWand", "isSpawnerAt",
)

patch_build464.CHANGELOG_EN = (
    "Build 474: a chain runs through a Trigger, and a plain right click opens no editor.\\n"
    "- A wire ending on a Trigger is stored as an attachment by the stock connect. The block walk\\n"
    "  now follows that trigger's own output, so redstone -> Trigger -> spawner starts the wave.\\n"
    "- Right click without the NPC wand no longer opens the spawner editor (block use denied on\\n"
    "  both sides); placing blocks against the spawner still works, and the wand still opens it.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 474: the block walk follows an attached Trigger's output (redstone -> Trigger -> spawner\\n"
    "now spawns); plain right click on the spawner opens no editor, the wand still does.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
