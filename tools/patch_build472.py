"""Build 472: the spawner's activation card is named, carries the ring controls, and takes redstone.

What the author asked for after looking at build 471 in game:
- the white activation card had no title at all until a «В радиусе» was wired in - it is now always
  named («Активация», or «Радиус спавна» once a radius is wired in), on the card, on the hub pin and
  in the inspector;
- the card was missing the two controls the «В радиусе» node has: «Отображение радиуса» and
  «Круглый / Квадратный». They now sit under the two ranges and edit whichever node owns the ring;
- a «Редстоун сигнал» still could not be dropped on the white input. The drop is now accepted on the
  pin and anywhere on the spawner card, and the wire is painted to that white pin in white instead
  of landing on the card's generic left port next to «Режим».
"""

import sys

import patch_build471  # applies the Build 471 (-> 470 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build472-activation-card-name-ring-and-redstone-wire"
patch_build464.OUT_NAME = "settledlands-0.8.0-build472-activation-card-name-ring-and-redstone-wire.jar"

NEW_SOURCES = [
    "dev/settledlands/trial/TrialRadius472.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/trial/TrialRadius472.class"] = (
    "activationModule", "owner", "shown", "setShown", "square", "setSquare",
    "drawsOwnRing", "drawActivationRing",
)
patch_build464.MARKERS["dev/settledlands/trial/TrialModule447.class"] = (
    "radiusSource", "isSpawnRadius", "spawnRadiusValue",
    "setRingShown", "setRingSquare", "radiusTitleKey",
)
patch_build464.MARKERS["dev/settledlands/trial/TrialActivation471.class"] = (
    "isHubArrival", "startWaveFromChain", "fedByRedstone", "startWaveForModule",
    "redstoneIntoHub", "hasRedstoneActivation",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialCard446.class"] = (
    "inputPinY", "rowOf", "hub_modules", "radiusTitleKey", "hasRedstoneActivation",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialModuleCard447.class"] = (
    "radiusTitleKey", "hubSlotAt", "outputPinScreenY",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialModuleClient447.class"] = (
    "toggleRingShownAction", "toggleRingShapeAction", "ringShownText", "ringShapeText",
)
patch_build464.MARKERS["dev/settledlands/mixin/TrialModuleInspector447Mixin.class"] = (
    "settledlands$buildRadiusRows447", "toggleRingShownAction", "toggleRingShapeAction",
)
patch_build464.MARKERS["dev/settledlands/mixin/TrialModuleSocket447Mixin.class"] = (
    "isRedstoneNode", "inputPinScreenY",
)
patch_build464.MARKERS["dev/settledlands/npc/RadiusPass354.class"] = (
    "redstoneEvents", "redstonePower", "getBestNeighborSignal", "hasVisibleActivationRing",
    "drawActivationRing",
)

patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.trial.mod.activation": "Активация",
    "gui.settledlands.trial.mod.ring_show_on": "Отображение радиуса: Вкл",
    "gui.settledlands.trial.mod.ring_show_off": "Отображение радиуса: Выкл",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.trial.mod.activation": "Activation",
    "gui.settledlands.trial.mod.ring_show_on": "Show radius: On",
    "gui.settledlands.trial.mod.ring_show_off": "Show radius: Off",
})

patch_build464.CHANGELOG_EN = (
    "Build 472: the spawner's activation card is named and carries the ring controls.\\n"
    "- The white card, its hub pin and its inspector always show a name (Activation / Spawn radius).\\n"
    "- 'Show radius' and 'Circle / Square' now sit on that card; they edit the wired radius node\\n"
    "  when there is one, and the card's own ring otherwise.\\n"
    "- A Redstone signal node drops onto the white input (pin or card) and its wire is painted\\n"
    "  to that white pin instead of the card's generic port.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 472: activation card name + show-radius / shape toggles; redstone wire lands on the white\\n"
    "activation pin.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
