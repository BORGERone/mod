"""Build 481: relative cutscenes - a scene starts at the block that triggered it.

A cutscene is a list of keyframes, five doubles each (x, y, z, yaw, pitch), recorded straight off
ServerPlayer.getEyePosition/getYRot/getXRot. They are ABSOLUTE world coordinates, so a scene is welded to
the place it was recorded in: paste the same dungeon room elsewhere, or paste it turned, and the camera
flies through empty air. CutsceneCamera.play hands the list to the client untouched.

The author asked for scenes that start relative to a block, and chose three things:
  * the ANCHOR KEYFRAME - one keyframe marked in the studio - is the point that lands on the block, not
    necessarily the first one (a scene may open with a fly-in);
  * the scene TURNS WITH THE ROOM, positions and yaw together;
  * the offset is stored ON THE SCENE, once, so every node plays it the same way.

CutsceneRelative481.rebase translates the whole track so the anchor keyframe sits at block + offset and
turns every displacement from it by the room's quarter turns, using the same rule the room's blocks are
turned by (NpcGraphAnchorCore420.turn). Yaw turns +90 per quarter, a mirror negates it, pitch never turns.
The stored scene is never edited: the rebase is a copy made at playback.

The turn is known when a room is PLACED, not when a block is clicked. Build 479 already stamps a graph's
relative coordinates at that moment; GraphRotation479 now also stamps the turn onto each «Катсцена» node's
action field, which a cutscene node leaves empty and the graph already saves for every node. So playback
needs no lookup, and a graph that was never in a dungeon reports turn 0.

The seam is the single call CutsceneCamera.play makes to CutsceneStorage.scene(name): redirecting that one
read rebases the keyframes while everything downstream - the size check, the payload, the session's return
position, the camera mode - keeps working unchanged. playChained gets the same treatment. Outside a block
context, and for a scene whose flag is off, the recorded list is returned untouched.

Settings live on CutsceneStorage as a side map (the Scene record in the shipped jar is not widened) and
travel in its own NBT as one Rel481 child per scene, injected at the TAIL of the stock save/load. An old
world reads back as the absolute default - exactly how it played before.

Builds 477-480 payloads are unchanged. The roll engine, the pool editor and the anchor core are untouched.
"""

import sys

import patch_build480  # applies the Build 480 (-> 479 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build481-relative-cutscenes"
patch_build464.OUT_NAME = "settledlands-0.8.0-build481-relative-cutscenes.jar"

NEW_SOURCES = [
    "dev/settledlands/npc/CutsceneRelative481.java",
    "dev/settledlands/npc/CutsceneRelativeWire481.java",
    "dev/settledlands/npc/CutsceneRelativeNet481.java",
    "dev/settledlands/npc/client/CutsceneRelativeScreen481.java",
    "dev/settledlands/mixin/CutsceneStorageRelMixin481.java",
    "dev/settledlands/mixin/CutsceneCameraRelMixin481.java",
    "dev/settledlands/mixin/CutsceneStudioRelMixin481.java",
    # Edited by this build.
    "dev/settledlands/npc/GraphRotation479.java",
    "dev/settledlands/npc/BlockTrigger351.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/CutsceneRelative481.class"] = (
    "rebase", "turnXZ", "turnYaw", "turnOf", "stampTurn", "playFromBlock",
    "rebasedForContext", "settingsOf", "setSettings", "inBlockContext",
    "settledlands:cutscene_turn:", "Rel481", "KEY_LEN",
)
patch_build464.MARKERS["dev/settledlands/npc/CutsceneRelative481$Settings.class"] = (
    "relative", "anchor", "offX", "offY", "offZ", "toTag", "fromTag", "absolute",
)
patch_build464.MARKERS["dev/settledlands/npc/CutsceneRelative481$Host.class"] = (
    "settledlands$rel481", "settledlands$setRel481",
)
patch_build464.MARKERS["dev/settledlands/npc/CutsceneRelativeWire481.class"] = (
    "encode", "decode", "kindOf", "encodeAsk", "encodeSettings", "FIELDS",
)
patch_build464.MARKERS["dev/settledlands/npc/CutsceneRelativeNet481.class"] = (
    "cutscene_relative", "sendTo", "sendSettings", "request", "onRegisterPayloads",
)
patch_build464.MARKERS["dev/settledlands/npc/CutsceneRelativeNet481$Rel.class"] = (
    "cutscene_relative", "wire", "STREAM_CODEC",
)
patch_build464.MARKERS["dev/settledlands/npc/client/CutsceneRelativeScreen481.class"] = (
    "applyServerView", "stepAnchor", "clampAnchor", "cutscene_rel", "sendSettings",
)
patch_build464.MARKERS["dev/settledlands/mixin/CutsceneStorageRelMixin481.class"] = (
    "settledlands$rel481", "settledlands$setRel481", "settledlands$writeRel481",
    "settledlands$readRel481", "settledlands$dropRel481", "settledlands$moveRel481",
    "settledlands$clearRel481", "Rel481", "Scenes",
)
patch_build464.MARKERS["dev/settledlands/mixin/CutsceneCameraRelMixin481.class"] = (
    "settledlands$rebasePlay481", "settledlands$rebaseChained481", "rebasedForContext",
)
patch_build464.MARKERS["dev/settledlands/mixin/CutsceneStudioRelMixin481.class"] = (
    "settledlands$relBtn481", "settledlands$addRelButton481", "settledlands$openRel481",
    "CutsceneRelativeScreen481",
)
patch_build464.MARKERS["dev/settledlands/npc/GraphRotation479.class"] = (
    "rotatedGraph", "rotateInPlace", "rotateBeTag", "rotateAction", "rotateCoords",
    "relativeOffset", "rotateBlockSpec", "rotateProperty", "stampCutsceneTurn",
    "trigger:createblock:", "trigger:spawner:", "Nodes", "Action", "Type",
    "NeoForgeData", "ForgeData", "SettledLandsTrialGraph", "SettledLandsChestGraph",
    "settledlands:cutscene_turn:",
)
patch_build464.MARKERS["dev/settledlands/npc/BlockTrigger351.class"] = (
    "playCutscene", "CutsceneRelative481", "playFromBlock", "turnOf", "afterCutscene",
)

# --- lang --------------------------------------------------------------------------------------------
patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.cutscene_rel.open": "От блока…",
    "gui.settledlands.cutscene_rel.title": "Катсцена относительно блока",
    "gui.settledlands.cutscene_rel.mode_on": "Привязка: ОТ БЛОКА (нажмите, чтобы выключить)",
    "gui.settledlands.cutscene_rel.mode_off": "Привязка: АБСОЛЮТНО (нажмите, чтобы включить)",
    "gui.settledlands.cutscene_rel.anchor": "Якорь: ключ %s из %s",
    "gui.settledlands.cutscene_rel.anchor_at": "Записан в: %s / %s / %s",
    "gui.settledlands.cutscene_rel.no_keys": "В сцене нет ключей — сначала запишите её",
    "gui.settledlands.cutscene_rel.offset": "Смещение",
    "gui.settledlands.cutscene_rel.off_x": "Смещение X",
    "gui.settledlands.cutscene_rel.off_y": "Смещение Y",
    "gui.settledlands.cutscene_rel.off_z": "Смещение Z",
    "gui.settledlands.cutscene_rel.save": "Сохранить",
    "gui.settledlands.cutscene_rel.back": "Назад",
    "gui.settledlands.cutscene_rel.sent": "Отправлено на сервер",
    "gui.settledlands.cutscene_rel.hint_on":
        "Якорный ключ встанет в блок + смещение; вся сцена сдвинется и повернётся вместе с комнатой.",
    "gui.settledlands.cutscene_rel.hint_off":
        "Сцена играется там, где записана — как раньше. Привязка к блоку выключена.",
    "gui.settledlands.tip448.stk.cutscene_rel":
        "Привязывает катсцену к блоку, который её запустил: выбранный якорный ключ встаёт на блок, "
        "а сцена поворачивается вместе с комнатой данжа.",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.cutscene_rel.open": "From block…",
    "gui.settledlands.cutscene_rel.title": "Cutscene relative to a block",
    "gui.settledlands.cutscene_rel.mode_on": "Anchor: FROM BLOCK (click to turn off)",
    "gui.settledlands.cutscene_rel.mode_off": "Anchor: ABSOLUTE (click to turn on)",
    "gui.settledlands.cutscene_rel.anchor": "Anchor: key %s of %s",
    "gui.settledlands.cutscene_rel.anchor_at": "Recorded at: %s / %s / %s",
    "gui.settledlands.cutscene_rel.no_keys": "This scene has no keys - record it first",
    "gui.settledlands.cutscene_rel.offset": "Offset",
    "gui.settledlands.cutscene_rel.off_x": "Offset X",
    "gui.settledlands.cutscene_rel.off_y": "Offset Y",
    "gui.settledlands.cutscene_rel.off_z": "Offset Z",
    "gui.settledlands.cutscene_rel.save": "Save",
    "gui.settledlands.cutscene_rel.back": "Back",
    "gui.settledlands.cutscene_rel.sent": "Sent to the server",
    "gui.settledlands.cutscene_rel.hint_on":
        "The anchor key lands on block + offset; the whole scene shifts and turns with the room.",
    "gui.settledlands.cutscene_rel.hint_off":
        "The scene plays where it was recorded, as before. Block anchoring is off.",
    "gui.settledlands.tip448.stk.cutscene_rel":
        "Anchors the cutscene to the block that triggered it: the chosen anchor key lands on the block "
        "and the scene turns with the dungeon room.",
})

patch_build464.CHANGELOG_EN = (
    "Build 481: relative cutscenes - a scene starts at the block that triggered it.\\n"
    "- A cutscene's keyframes are absolute world coordinates, so a scene was welded to the place it was\\n"
    "  recorded in. A scene can now be anchored to the triggering block: the keyframe the author marks as\\n"
    "  the anchor lands on block + offset, and every other key keeps its recorded displacement from it.\\n"
    "- The scene turns with the dungeon room - positions and yaw together, by the room's own quarter\\n"
    "  turns. The turn is stamped onto the cutscene node when the room is placed, so playback needs no\\n"
    "  lookup. Pitch never turns.\\n"
    "- The anchor, the offset and the on/off flag are stored on the SCENE, in the studio's new\\n"
    "  'From block...' screen, and travel in the cutscene storage's own NBT. Off by default: every\\n"
    "  existing cutscene keeps playing exactly where it was recorded.\\n\\n"
) + patch_build464.CHANGELOG_EN

patch_build464.PATCHINFO = (
    "Build 481: CutsceneRelative481 rebases a cutscene onto the block that triggered it. The anchor\\n"
    "keyframe (chosen per scene in the studio) lands on block + offset; displacements and yaw turn by the\\n"
    "room's quarter turns, stamped onto the cutscene node's action by GraphRotation479 at placement.\\n"
    "CutsceneCameraRelMixin481 redirects the one CutsceneStorage.scene read inside play/playChained, so\\n"
    "the session bookkeeping is untouched; CutsceneStorageRelMixin481 keeps the per-scene settings and\\n"
    "writes them into the stock save/load NBT. Off by default - an unflagged scene is returned byte for\\n"
    "byte. Builds 477-480 unchanged.\\n"
) + patch_build464.PATCHINFO


# --- mixin registration ------------------------------------------------------------------------------
# A mixin that is not listed in settledlands.mixins.json does nothing at all - the build 477 lesson, where
# every gate was green and the shipped command could not run. The two server mixins are appended to the
# common list; the studio one goes into the client list BEFORE its last entry, because GraphHover448Mixin
# must stay last and NpcDropdownFirst333 must stay first (patch_build464 asserts both).
COMMON_MIXINS_481 = [
    "CutsceneStorageRelMixin481",
    "CutsceneCameraRelMixin481",
]
CLIENT_MIXINS_481 = [
    "CutsceneStudioRelMixin481",
]

_base_patch_mixins_json = patch_build464.patch_mixins_json


def patch_mixins_json(raw: bytes) -> bytes:
    import json

    doc = json.loads(_base_patch_mixins_json(raw).decode("utf-8"))

    mixins = list(doc.get("mixins", []))
    for m in COMMON_MIXINS_481:
        while m in mixins:
            mixins.remove(m)
        mixins.append(m)
    doc["mixins"] = mixins

    client = list(doc.get("client", []))
    for m in CLIENT_MIXINS_481:
        while m in client:
            client.remove(m)
    if not client or client[0] != "NpcDropdownFirst333" or client[-1] != "GraphHover448Mixin":
        raise SystemExit("build481: the client mixin order invariants are broken")
    for m in CLIENT_MIXINS_481:
        client.insert(len(client) - 1, m)
    doc["client"] = client

    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


patch_build464.patch_mixins_json = patch_mixins_json


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
