"""Build 471: redstone activation of the Trial Spawner + a receiving/emitting redstone node.

What the author asked for:
- the white activation input of the spawner card is the FIRST input, not the second;
- a «Редстоун сигнал» node can be wired into it: redstone reaches the block, the node fires an
  impulse, the wave starts;
- the «Условие If (сзади ноды)» section is gone from every inspector;
- «Срабатывает один раз...» and friends are hover hints on the dropdown rows, not static labels;
- the redstone node has a «принимающий» / «отдающий» switch. Receiving keeps the build-469 logic;
  emitting makes the block itself a redstone source when the chain walks into the node
  («импульс» = one second, «непрерывный» = on/off switch).
"""

import sys

import patch_build470  # applies the Build 470 (-> 469 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build471-redstone-activation-and-emitting-node"
patch_build464.OUT_NAME = "settledlands-0.8.0-build471-redstone-activation-and-emitting-node.jar"

patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs471-src",
]

NEW_SOURCES = [
    "dev/settledlands/npc/RedstoneEmit471.java",
    "dev/settledlands/npc/client/DropdownTips471.java",
    "dev/settledlands/trial/TrialActivation471.java",
    "dev/settledlands/mixin/RedstoneEmitMixin471.java",
    "dev/settledlands/mixin/DropdownTipMixin471.java",
    "dev/settledlands/mixin/IfSectionRemoveMixin471.java",
    "dev/settledlands/mixin/RedstoneActivationSocketMixin471.java",
    # Edited by this build but previously taken from the base JAR, so it must be recompiled now.
    "dev/settledlands/mixin/TrialControlWiringMixin446.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/RedstoneNode469.class"] = (
    "trigger:redstone:", "isRedstoneNode", "isContinuous", "modeByIndex", "hasRedstoneNode",
    "direction", "setDirection", "isEmit", "directionByIndex", "hasReceivingNode",
)
patch_build464.MARKERS["dev/settledlands/npc/RedstoneEmit471.class"] = (
    "trigger", "powerAt", "tickLevel", "isHeld", "updateNeighborsAt",
)
patch_build464.MARKERS["dev/settledlands/npc/client/DropdownTips471.class"] = (
    "attach", "render", "renderTooltip",
)
patch_build464.MARKERS["dev/settledlands/trial/TrialActivation471.class"] = (
    "isHubArrival", "startWaveFromChain", "fedByRedstone", "startWaveForModule",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialCard446.class"] = (
    "inputPinY", "rowOf", "hub_modules",
)
patch_build464.MARKERS["dev/settledlands/npc/client/RedstoneInspector469.class"] = (
    "modeDropdownEntries", "directionDropdownEntries", "modeDropdownTips", "directionDropdownTips",
)
patch_build464.MARKERS["dev/settledlands/mixin/RedstoneEmitMixin471.class"] = (
    "settledlands$emitSignal471", "settledlands$emitDirectSignal471",
)
patch_build464.MARKERS["dev/settledlands/mixin/DropdownTipMixin471.class"] = (
    "settledlands$dropdownRowTip471",
)
patch_build464.MARKERS["dev/settledlands/mixin/IfSectionRemoveMixin471.class"] = (
    "settledlands$dropIncomingIfSection471",
)
patch_build464.MARKERS["dev/settledlands/mixin/RedstoneActivationSocketMixin471.class"] = (
    "settledlands$dropRedstoneOnActivation471",
)

# The new hooks: one common (the vanilla signal read) and three client. The stock list is rebuilt by
# patch_build464 and the 469 wrapper, so wrap the writer once more and keep the required first/last.
_stock_mixins_json = patch_build464.patch_mixins_json


def _mixins_json_with_471(raw):
    import json

    out = _stock_mixins_json(raw)
    doc = json.loads(out.decode("utf-8"))

    common = list(doc.get("mixins", []))
    while "RedstoneEmitMixin471" in common:
        common.remove("RedstoneEmitMixin471")
    anchor = "BlockDestroy446Mixin"
    idx = common.index(anchor) + 1 if anchor in common else len(common)
    common.insert(idx, "RedstoneEmitMixin471")
    doc["mixins"] = common

    client = list(doc.get("client", []))
    for name, after in (
        ("DropdownTipMixin471", "RedstoneGraphUiMixin469"),
        ("IfSectionRemoveMixin471", "RedstoneInspectorMixin469"),
        ("RedstoneActivationSocketMixin471", "IfSectionRemoveMixin471"),
    ):
        while name in client:
            client.remove(name)
        idx = client.index(after) + 1 if after in client else len(client) - 1
        client.insert(idx, name)
    if client[0] != "NpcDropdownFirst333" or client[-1] != "GraphHover448Mixin":
        raise SystemExit("build471: client mixin first/last invariant broken")
    doc["client"] = client
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


patch_build464.patch_mixins_json = _mixins_json_with_471

patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.redstone.dir_label": "Направление",
    "gui.settledlands.redstone.dir_receive": "Принимающий",
    "gui.settledlands.redstone.dir_emit": "Отдающий",
    "gui.settledlands.redstone.dirhint_receive":
        "Блок слушает редстоун: сигнал на блок запускает цепочку.",
    "gui.settledlands.redstone.dirhint_emit":
        "Блок сам излучает редстоун, когда цепочка доходит до этой ноды.",
    "gui.settledlands.redstone.emithint_pulse":
        "Блок излучает сигнал 15 одну секунду, затем гаснет.",
    "gui.settledlands.redstone.emithint_continuous":
        "Первый сигнал включает блок, следующий выключает.",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.redstone.dir_label": "Direction",
    "gui.settledlands.redstone.dir_receive": "Receiving",
    "gui.settledlands.redstone.dir_emit": "Emitting",
    "gui.settledlands.redstone.dirhint_receive":
        "The block listens: redstone reaching it starts the chain.",
    "gui.settledlands.redstone.dirhint_emit":
        "The block emits redstone itself when the chain reaches this node.",
    "gui.settledlands.redstone.emithint_pulse":
        "The block emits power 15 for one second, then lets go.",
    "gui.settledlands.redstone.emithint_continuous":
        "The first signal turns the block on, the next one turns it off.",
})

patch_build464.CHANGELOG_EN = (
    "Build 471: redstone activation + receiving/emitting redstone node.\\n"
    "- The spawner's white activation input is the first input and accepts a Redstone signal node;\\n"
    "  a redstone pulse on the block starts the wave.\\n"
    "- The redstone node has a receiving/emitting switch. Emitting makes the block a redstone\\n"
    "  source: pulse = one second, continuous = on/off switch.\\n"
    "- Mode and direction explanations are hover hints on the dropdown rows.\\n"
    "- The 'If condition (behind the node)' section is removed from every inspector.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 471: white activation input first + redstone into it; receiving/emitting redstone node;\\n"
    "dropdown hover hints; incoming-If section removed.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
