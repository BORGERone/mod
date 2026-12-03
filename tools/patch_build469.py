"""Build 469: the trial spawner's white activation input + the «Редстоун сигнал» node.

Two features on top of Build 468 (clean Build 452 base, keeping Builds 453-468):

Part 2 - the second input of the Trial Spawner graph (the radius slot) loses its name and its colour:
it is a plain white activation node. Wiring a «В радиусе» (or «Цель») node into it turns it into
«радиус спавна», and that node's radius then sets BOTH spawnRange and activationRange.

Part 3 - a new «Редстоун сигнал» event node in every block graph (block, door, chest, trial spawner):
a red card with a white output port and a mode dropdown, «импульс» (fires once on the rising edge) or
«непрерывный» (keeps firing while the block is powered). The tick pass reads the redstone power
through SignalGetter and fires the chain through the same BlockTrigger351.fire the clocks use.
"""

import sys

import patch_build468  # applies the Build 468 (-> 467 -> 466 -> 465 -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build469-trial-activation-redstone-signal"
patch_build464.OUT_NAME = "settledlands-0.8.0-build469-trial-activation-redstone-signal.jar"

# The redstone read lives on SignalGetter in 1.21.1; its compile-time mirror is a new stub layer.
patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs469-src",
]

NEW_SOURCES = [
    "dev/settledlands/npc/RedstoneNode469.java",
    "dev/settledlands/npc/RadiusPass354.java",
    "dev/settledlands/npc/BlockTrigger351.java",
    "dev/settledlands/npc/client/RedstoneCard469.java",
    "dev/settledlands/npc/client/RedstoneInspector469.java",
    "dev/settledlands/npc/client/TrialCard446.java",
    "dev/settledlands/npc/client/TrialModuleCard447.java",
    "dev/settledlands/mixin/RedstoneInspectorMixin469.java",
    "dev/settledlands/mixin/RedstoneGraphUiMixin469.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/RedstoneNode469.class"] = (
    "trigger:redstone:", "isRedstoneNode", "isContinuous", "modeByIndex", "hasRedstoneNode",
)
patch_build464.MARKERS["dev/settledlands/npc/RadiusPass354.class"] = (
    "redstoneEvents", "redstonePower", "getBestNeighborSignal",
)
patch_build464.MARKERS["dev/settledlands/npc/BlockTrigger351.class"] = ("isRedstoneNode",)
patch_build464.MARKERS["dev/settledlands/npc/client/BlockMenu363.class"] = (
    "isCreateBlockRow", "isRedstoneRow",
)
patch_build464.MARKERS["dev/settledlands/npc/client/RedstoneCard469.class"] = (
    "draw", "gui.settledlands.redstone.card_unlinked",
)
patch_build464.MARKERS["dev/settledlands/npc/client/RedstoneInspector469.class"] = (
    "modeDropdownEntries",
)
patch_build464.MARKERS["dev/settledlands/trial/TrialModule447.class"] = (
    "radiusSource", "isSpawnRadius", "spawnRadiusValue",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialModuleCard447.class"] = (
    "gui.settledlands.trial.mod.spawn_radius",
)
patch_build464.MARKERS["dev/settledlands/mixin/RedstoneInspectorMixin469.class"] = (
    "settledlands$buildRedstoneInspector469",
)
patch_build464.MARKERS["dev/settledlands/mixin/RedstoneGraphUiMixin469.class"] = (
    "settledlands$drawRedstoneCard469",
)

# The two new hooks are client mixins; the stock list is rebuilt by patch_build464, so wrap its
# writer and place them next to the build-461 pair they mirror.
_stock_mixins_json = patch_build464.patch_mixins_json


def _mixins_json_with_redstone(raw):
    import json

    out = _stock_mixins_json(raw)
    doc = json.loads(out.decode("utf-8"))
    client = list(doc.get("client", []))
    for name, after in (
        ("RedstoneGraphUiMixin469", "CreateBlockGraphUiMixin461"),
        ("RedstoneInspectorMixin469", "CreateBlockInspectorMixin461"),
    ):
        while name in client:
            client.remove(name)
        idx = client.index(after) + 1 if after in client else len(client)
        client.insert(idx, name)
    doc["client"] = client
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


patch_build464.patch_mixins_json = _mixins_json_with_redstone

patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.redstone.menu": "Редстоун сигнал",
    "gui.settledlands.redstone.title": "Редстоун сигнал",
    "gui.settledlands.redstone.mode_label": "Режим",
    "gui.settledlands.redstone.mode_pulse": "Импульс",
    "gui.settledlands.redstone.mode_continuous": "Непрерывный",
    "gui.settledlands.redstone.added": "Узел «Редстоун сигнал» добавлен",
    "gui.settledlands.redstone.card_edge": "По фронту сигнала",
    "gui.settledlands.redstone.card_repeat": "Повтор каждые %s с",
    "gui.settledlands.redstone.card_unlinked": "Выход не подключён",
    "gui.settledlands.redstone.hint_pulse": "Срабатывает один раз, когда сигнал появляется.",
    "gui.settledlands.redstone.hint_continuous": "Срабатывает всё время, пока есть сигнал.",
    "gui.settledlands.trial.mod.spawn_radius": "Радиус спавна",
    "gui.settledlands.trial.mod.card_spawn_radius": "Радиус: %s",
    "gui.settledlands.trial.mod.card_both_ranges": "Спавн + активация",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.redstone.menu": "Redstone signal",
    "gui.settledlands.redstone.title": "Redstone signal",
    "gui.settledlands.redstone.mode_label": "Mode",
    "gui.settledlands.redstone.mode_pulse": "Pulse",
    "gui.settledlands.redstone.mode_continuous": "Continuous",
    "gui.settledlands.redstone.added": "Redstone signal node added",
    "gui.settledlands.redstone.card_edge": "On the rising edge",
    "gui.settledlands.redstone.card_repeat": "Repeats every %s s",
    "gui.settledlands.redstone.card_unlinked": "Output not wired",
    "gui.settledlands.redstone.hint_pulse": "Fires once when the signal appears.",
    "gui.settledlands.redstone.hint_continuous": "Fires for as long as the signal is present.",
    "gui.settledlands.trial.mod.spawn_radius": "Spawn radius",
    "gui.settledlands.trial.mod.card_spawn_radius": "Radius: %s",
    "gui.settledlands.trial.mod.card_both_ranges": "Spawn + activation",
})

patch_build464.CHANGELOG_EN = (
    "Build 469: Trial Spawner activation input + Redstone signal node.\\n"
    "- The spawner's second input is a plain white activation node; wiring a radius node into it\\n"
    "  makes it the spawn radius and sets both the spawn and the activation range.\\n"
    "- New Redstone signal node in every block graph: red card, white output, pulse/continuous.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 469: white activation input -> spawn radius (both ranges); Redstone signal node.\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
