"""Build 473: redstone really starts the wave, and the white input takes every white wire.

Two bugs the author hit in game after build 472:
- a torch / redstone block on the spawner started no wave. RadiusPass354.hasFiringEvent only counted
  the four event types (CHECK/RADIUS/TIME/TIMER), and a «Редстоун сигнал» is a TRIGGER node - so a graph
  whose only source was redstone reported «nothing to tick» and the pass never read the signal. A
  receiving redstone node with an output is now a firing source, so the place is polled;
- a «Триггер» put between the signal and the spawner could not be wired in. Build 471 opened the white
  activation input for redstone alone. It now accepts every white execution wire, and the drop, the
  painted wire, the lit pin and the hover/cut path all follow the same rule.
"""

import sys

import patch_build472  # applies the Build 472 (-> 471 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build473-redstone-fires-and-white-input-open"
patch_build464.OUT_NAME = "settledlands-0.8.0-build473-redstone-fires-and-white-input-open.jar"

NEW_SOURCES = [
    "dev/settledlands/trial/TrialActivation473.java",
    "dev/settledlands/mixin/WhiteActivationSocketMixin473.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/trial/TrialActivation473.class"] = (
    "isWhiteSource", "accepts", "whiteIntoHub", "hasWhiteActivation",
)
patch_build464.MARKERS["dev/settledlands/mixin/WhiteActivationSocketMixin473.class"] = (
    "settledlands$dropWhiteOnActivation473", "hubSlotAt", "linkFrom",
)
patch_build464.MARKERS["dev/settledlands/mixin/TrialControlWiringMixin446.class"] = (
    "TrialActivation473", "accepts",
)
patch_build464.MARKERS["dev/settledlands/mixin/TrialModuleSocket447Mixin.class"] = (
    "isWhiteSource", "inputPinScreenY", "portScreenY",
)
patch_build464.MARKERS["dev/settledlands/npc/RadiusPass354.class"] = (
    "redstoneEvents", "redstonePower", "getBestNeighborSignal", "hasVisibleActivationRing",
    "drawActivationRing", "hasReceivingNode", "isEmit",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialCard446.class"] = (
    "inputPinY", "rowOf", "hub_modules", "radiusTitleKey", "hasWhiteActivation",
)
patch_build464.MARKERS["dev/settledlands/npc/client/WireHover453.class"] = (
    "isWhiteSource", "inputPinScreenY",
)

# The new client hook sits right after the redstone drop it generalises, so both run before the stock
# link handling and the first/last invariants of the client list are kept.
_stock_mixins_json = patch_build464.patch_mixins_json


def _mixins_json_with_473(raw):
    import json

    out = _stock_mixins_json(raw)
    doc = json.loads(out.decode("utf-8"))
    client = list(doc.get("client", []))
    name = "WhiteActivationSocketMixin473"
    while name in client:
        client.remove(name)
    after = "RedstoneActivationSocketMixin471"
    idx = client.index(after) + 1 if after in client else len(client) - 1
    client.insert(idx, name)
    if client[0] != "NpcDropdownFirst333" or client[-1] != "GraphHover448Mixin":
        raise SystemExit("build473: client mixin first/last invariant broken")
    doc["client"] = client
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


patch_build464.patch_mixins_json = _mixins_json_with_473

patch_build464.CHANGELOG_EN = (
    "Build 473: redstone really starts the wave, and the white input takes every white wire.\\n"
    "- A receiving Redstone signal node is now a firing source, so a spawner graph whose only\\n"
    "  source is redstone is polled every tick (it used to be skipped, so a torch did nothing).\\n"
    "- The white activation input accepts any white execution wire - Trigger, If, Timer, Radius -\\n"
    "  not just redstone. The drop, the painted wire, the lit pin and hover/cut all follow it.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 473: a receiving redstone node counts as a firing source (the wave now starts); the white\\n"
    "activation input accepts every white wire.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
