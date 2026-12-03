"""Build 475: the spawner card's ports are where its pins are painted, at every zoom.

The author reported that in the spawner graph clicks, drags and wires answer with an offset, and that
the zoom makes it worse. Measured on build 474: the stock NpcGraphCanvas#portScreenY answers y+50 for
every card except «Условие» and «Случайность», while the spawner hub paints its white activation input
on y+28 and its «Старт волны» output on y+32. Every stock reader of the port geometry therefore aimed
at a phantom port 22 / 18 graph units below the visible pins - 11/9 screen px at zoom 0.5, 22/18 at
zoom 1, 44/36 at zoom 2. A press on the painted output pin was not a port press at all, a press on
empty card body below it started a wire out of nowhere, and a wire had to be dropped well below the
white pin to land.

The layout is now declared in portScreenY, the same place the stock canvas declares it for its own
custom cards, so the hit test, the wire endpoints, the bend handles and the hover/cut path all read the
table the card paints from. The card's own pin helpers additionally pick the NEAREST pin instead of the
first in range, which is what the stock port test does and what matters once the reach floor is wider
than the row spacing zoomed out.
"""

import sys

import patch_build474  # applies the Build 474 (-> 473 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build475-spawner-pins-and-ports-agree-at-every-zoom"
patch_build464.OUT_NAME = "settledlands-0.8.0-build475-spawner-pins-and-ports-agree-at-every-zoom.jar"

NEW_SOURCES = [
    "dev/settledlands/mixin/TrialPortGeometry475Mixin.java",
    "dev/settledlands/npc/client/TrialCard446.java",
    "dev/settledlands/npc/client/TrialModuleCard447.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/mixin/TrialPortGeometry475Mixin.class"] = (
    # START_PIN_Y is an inlined int constant and never reaches the constant pool; name the calls.
    "settledlands$trialHubPortY475", "inputPinY", "slotOnRow", "screenY", "isTrialNode",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialCard446.class"] = (
    "inputPinY", "rowOf", "slotOnRow", "hasWhiteActivation",
)
patch_build464.MARKERS["dev/settledlands/npc/client/TrialModuleCard447.class"] = (
    "hubSlotAt", "moduleAtPin", "moduleAtInputPin", "inputPinScreenY",
)

# The port geometry must be in place before anything reads it; it sits with the other canvas mixins.
_stock_mixins_json = patch_build464.patch_mixins_json


def _mixins_json_with_475(raw):
    import json

    out = _stock_mixins_json(raw)
    doc = json.loads(out.decode("utf-8"))
    client = list(doc.get("client", []))
    name = "TrialPortGeometry475Mixin"
    while name in client:
        client.remove(name)
    after = "TrialGraphCanvas447Mixin"
    idx = client.index(after) + 1 if after in client else len(client) - 1
    client.insert(idx, name)
    if client[0] != "NpcDropdownFirst333" or client[-1] != "GraphHover448Mixin":
        raise SystemExit("build475: client mixin first/last invariant broken")
    doc["client"] = client
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


patch_build464.patch_mixins_json = _mixins_json_with_475

patch_build464.CHANGELOG_EN = (
    "Build 475: the spawner card's ports are where its pins are painted, at every zoom.\\n"
    "- The stock port geometry aimed 22/18 graph units below the hub's white input and start pin,\\n"
    "  so clicks, drags and wires answered with an offset that grew with the zoom. The layout is\\n"
    "  now declared in portScreenY, so hit test, wire ends, bend handles and hover agree.\\n"
    "- The card's pin helpers pick the nearest pin instead of the first in range.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 475: spawner hub ports follow the painted pins (white input y+28, start y+32) instead of\\n"
    "the stock y+50, removing the zoom-scaled click/drag/wire offset; pin helpers pick the nearest.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
