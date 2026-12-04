"""Build 479: three things the author had to work around by hand, fixed at the source.

1. NOTHING TO TYPE. The anchor pass has run every 40 ticks since build 420, and since 477 it also sends
   every graph-carrying block near a player to that player's client. What it never did was notice that the
   client had been thrown away. BlueprintBlocks477 keeps a server-side memory of "this player already holds
   this block's graph", keyed player+dimension+block - and the client's copy lives in a block entity, which
   dies when its chunk unloads. Walk away and back, die, change dimension, relog: the client holds an empty
   bag, the server remembers telling it, and nothing is sent again because the content did not change.
   Create saves a schematic from the CLIENT world, so the export carried an empty block. The author's
   workaround was `/settledlands anchor sync` before every export. Two changes: the memory now expires after
   ten seconds, so an unchanged block is re-sent on its own; and login, respawn and dimension change - the
   three moments a client world is rebuilt - forget the memory and run the pass at once. BlueprintBlocks477
   .forget() existed since 477 and was never called by anything; it is now called.

2. A TURNED ROOM TURNS ITS GRAPHS. A dungeon room is placed with 0..3 quarter turns. Every block turns,
   every block entity moves to its turned cell, and an anchor's graph list is materialised at turned
   offsets. The CONTENTS of a graph did not turn. A Create Block node keeps its target as text -
   `trigger:createblock:minecraft:air||~|~1|~-5|replace` - and `~-5` is five blocks north of the carrier.
   Turn the room and the carrier moves while the five blocks still point north: the ladder and the hidden
   doorway are built into the wrong wall. GraphRotation479 turns the offset by the same rule the room is
   turned by, on both roads a graph takes into a dungeon (the anchor's packed list in
   NpcGraphAnchorFiles420.materialize, and the block entity's own bag in DungeonTemplate425). Room rotation
   is unchanged - it is the graph that now follows it. A block's own facing/axis/rotation property turns
   too, so a ladder keeps facing the wall it was built against. The anchor's own list is never edited: the
   next paste may sit at a different turn.

3. A WALLED-IN SPAWNER SPAWNS. Read out of the vendored tuner jar: spawnOne tries TWELVE random cells with
   y in {spawnerY-1, spawnerY, spawnerY+1} and gives up if all twelve collide. A spawner built into a wall
   has no free cell in that window, so the wave never produces a mob. BuriedSpawner479 runs only on that
   failure path: it finds the nearest free cell ABOVE the spawner - directly above first, then the closest
   ring, one layer at a time - requires two full blocks of air and a floor, and asks the game's own
   ServerLevel.noCollision whether the mob's hitbox fits. It places the mob the tuner had already picked, so
   the pool, weights and wave budget are untouched, and books it exactly as the tuner's success path does
   (spawnedTotal, activeMobs, setChanged). The tuner jar is NOT modified.

The build 478 payload (bare anchor inspect, anchor status, GAMEDIR resolution) and the build 477 payload
(safe_nbt tag + SafeNbtWriter + block graph sync + store backfill) are unchanged.
"""

import sys

import patch_build478  # applies the Build 478 (-> 477 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build479-rotation-autosync-buried-spawner"
patch_build464.OUT_NAME = "settledlands-0.8.0-build479-rotation-autosync-buried-spawner.jar"

patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs479-src",
]

NEW_SOURCES = [
    "dev/settledlands/npc/GraphRotation479.java",
    "dev/settledlands/trial/BuriedSpawner479.java",
    # Edited by this build. Files420 turns a graph's relative coordinates at the world-facing sink (the
    # pure rule in Core420 is deliberately left untouched); DungeonTemplate425 turns the graphs inside a
    # room template's block-entity tag; the events class rebuilds a client's copy on the three client-rebuild
    # events.
    "dev/settledlands/npc/NpcGraphAnchorFiles420.java",
    "dev/settledlands/dungeon/DungeonTemplate425.java",
    "dev/settledlands/npc/NpcGraphAnchorEvents420.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/GraphRotation479.class"] = (
    "rotatedGraph", "rotateInPlace", "rotateBeTag", "rotateAction", "rotateCoords",
    "relativeOffset", "rotateBlockSpec", "rotateProperty",
    "trigger:createblock:", "trigger:spawner:", "Nodes", "Action",
    "NeoForgeData", "ForgeData", "SettledLandsTrialGraph", "SettledLandsChestGraph",
)
patch_build464.MARKERS["dev/settledlands/trial/BuriedSpawner479.class"] = (
    "spawnAbove", "findFreeAbove", "hasHeadroom", "entityIdOf",
    "noCollision", "setPersistenceRequired", "noteFallbackSpawn", "entityId",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorFiles420.class"] = (
    "materialize", "TurningSink479",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorFiles420$TurningSink479.class"] = (
    "block", "door", "chest", "trial", "lock", "GraphRotation479", "rotatedGraph",
)
patch_build464.MARKERS["dev/settledlands/dungeon/DungeonTemplate425.class"] = (
    "GraphRotation479", "rotateBeTag", "placeBlockEntitiesAndEntities",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorEvents420.class"] = (
    "onPlayerLoggedIn", "onPlayerRespawn", "onPlayerChangedDimension", "rebuildClientCopy",
    "forget", "ensureForPlayer",
)
patch_build464.MARKERS["dev/settledlands/npc/BlueprintBlocks477.class"] = (
    "blueprint_block", "syncNear", "graphsOf", "handleWire", "forget", "backfill",
    "SettledLandsTrialGraph", "SettledLandsChestGraph", "RESEND_MS", "SENT_AT",
)
patch_build464.MARKERS["dev/settledlands/trial/TrialSpawnerBridge446.class"] = (
    "noteFallbackSpawn", "commitBudgetSpawn", "readBlockPos", "spawnedTotal", "activeMobs",
)
patch_build464.MARKERS["dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class"] = (
    "settledlands$buriedSpawn479", "settledlands$rememberPick479", "settledlands$lastPick479",
    "settledlands$fallback479", "spawnAbove", "spawnOne",
)

patch_build464.CHANGELOG_EN = (
    "Build 479: no commands to type, graphs that turn with the room, and a walled-in spawner that spawns.\\n"
    "- The server remembered telling a client a block's graph, but the client's copy dies with its chunk.\\n"
    "  Relog, respawn, dimension change or just walking away and back left Create exporting an empty\\n"
    "  block until /settledlands anchor sync was typed by hand. The memory now expires after 10 seconds\\n"
    "  and login/respawn/dimension change rebuild it at once. Nothing to type.\\n"
    "- A dungeon room turns, and now its graphs turn with it: a Create Block node's ~ offsets are rotated\\n"
    "  by the room's own quarter turns on both roads into a dungeon (the anchor's list and the room\\n"
    "  template's block entity tag). A ladder built against a wall keeps facing that wall. Room rotation\\n"
    "  itself is unchanged. Absolute coordinates are left alone; the anchor's stored list is never edited.\\n"
    "- Trial Tuner's spawnOne tries 12 random cells within one block of the spawner and gives up, so a\\n"
    "  spawner built into a wall never spawned anything. On that failure path only, the mob the tuner\\n"
    "  already picked is placed on the nearest free cell ABOVE the spawner with 2 full blocks of air and\\n"
    "  a floor, checked with the game's own noCollision, and booked as the tuner would have booked it.\\n"
    "  The tuner jar is not modified.\\n\\n"
) + patch_build464.CHANGELOG_EN

patch_build464.PATCHINFO = (
    "Build 479: three fixes. (1) Block graphs reach the client again after a relog, respawn, dimension\\n"
    "change or chunk reload without any command: the sent-memory expires after 10s and the three\\n"
    "client-rebuild events forget it and run the pass at once. (2) GraphRotation479 turns a Create Block /\\n"
    "Spawner node's relative ~ coordinates (and the block's facing/axis/rotation) by the room's quarter\\n"
    "turns, in NpcGraphAnchorFiles420.materialize and DungeonTemplate425's block-entity path. Room rotation\\n"
    "is preserved. (3) BuriedSpawner479 places the tuner's own picked mob above a walled-in spawner on the\\n"
    "nearest free cell with 2 blocks of headroom, on spawnOne's failure return only; the tuner jar is\\n"
    "untouched. Builds 477 and 478 payloads unchanged.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
