"""Build 478: the anchor command works bare, and the feature can finally be looked inside.

The author ran build 477 and reported two things: nothing works, and `/settledlands anchor inspect`
does not exist. The second is a hard fact, and it was a real bug in this mod:

    .then(Commands.literal("inspect")
            .then(Commands.argument("file", StringArgumentType.string())
                    .executes(...)))

A literal whose ONLY child is a required argument is not a usable command. Brigadier has nothing to
run for the bare form, so `/settledlands anchor inspect` answers "unknown or incomplete command" -
which reads exactly like "the command does not exist". Every other subcommand in this mod (and in
DungeonCommand425) puts `.executes(...)` on the literal itself; inspect was the only one that did not.
Fixed: bare `inspect` now lists the .nbt files it can actually see, and `inspect <name>` reports one.

Two more real defects found while proving that one:

- AnchorSchematicInspect477.find resolved "schematics" against the PROCESS working directory. A
  launcher may start the JVM anywhere and a dedicated server's cwd is not the game folder, so every
  lookup could say "file not found" for a file that is really there. Now resolved through
  FMLPaths.GAMEDIR (already used by the base jar), with the old relative path as a fallback.
- A failed command registration went to BlockTrigger351.fail, which dedupes and caps at 16 messages
  and logs at WARN - so losing the whole command tree could pass unnoticed. It now logs at ERROR with
  the stack trace.

And the thing three builds were missing: /settledlands anchor status. Builds 476 and 477 were both
shipped against a symptom nobody could see the inside of. status prints the loaded mod version,
whether Create and Trial Tuner are present, whether the SafeNbtWriter and ItemRequirement hooks are
actually in place, how many graphs the world stores hold, and how many nearby carrier blocks hold a
graph in their own bag - the bag a schematic exports. Read-only: it deliberately does not backfill,
so the numbers are what the world already holds.

The build 477 payload (safe_nbt tag + SafeNbtWriter + block graph sync + store backfill) is unchanged.
"""

import sys

import patch_build477  # applies the Build 477 (-> 476 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build478-anchor-command-and-diagnostics"
patch_build464.OUT_NAME = "settledlands-0.8.0-build478-anchor-command-and-diagnostics.jar"

patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs478-src",
]

NEW_SOURCES = [
    "dev/settledlands/npc/BlueprintBlocks477.java",
    "dev/settledlands/npc/client/BlueprintBlocksClient477.java",
    "dev/settledlands/npc/AnchorSchematicInspect477.java",
    "dev/settledlands/npc/AnchorDiagnostics478.java",
    "dev/settledlands/dungeon/CreateSafeNbt477.java",
    # Edited by this build. AnchorBlueprint476 gains the slot (x,y,z) form of the part protocol;
    # AnchorBlueprintNet476 also registers the safe-NBT writer; NpcGraphAnchor420 feeds the blocks on
    # every pass and on sync; the command gains inspect and reports blocks.
    "dev/settledlands/npc/AnchorBlueprint476.java",
    "dev/settledlands/npc/AnchorBlueprintNet476.java",
    "dev/settledlands/npc/NpcGraphAnchor420.java",
    "dev/settledlands/npc/NpcGraphAnchorCommand420.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.DATA_FILES = dict(patch_build464.DATA_FILES)
patch_build464.DATA_FILES["data/create/tags/block/safe_nbt.json"] = (
    patch_build464.ROOT / "build303-src" / "data477" / "create" / "tags" / "block" / "safe_nbt.json"
)

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprint476.class"] = (
    "encode", "decode", "fingerprintOf", "split", "wire", "parse",
    "wireSlot", "parseSlot", "isSlot", "coordinatesOf",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprint476$SlotPart.class"] = (
    "slot", "index", "total", "body",
)
patch_build464.MARKERS["dev/settledlands/npc/BlueprintBlocks477.class"] = (
    "blueprint_block", "syncNear", "graphsOf", "handleWire", "forget", "backfill",
    "SettledLandsTrialGraph", "SettledLandsChestGraph",
)
patch_build464.MARKERS["dev/settledlands/npc/BlueprintBlocks477$BlockPart.class"] = (
    "wire", "STREAM_CODEC", "TYPE",
)
patch_build464.MARKERS["dev/settledlands/npc/client/BlueprintBlocksClient477.class"] = (
    "apply", "applyTo", "getBlockEntity", "getPersistentData", "setChanged",
    "SettledLandsTrialGraph", "SettledLandsChestGraph",
)
patch_build464.MARKERS["dev/settledlands/dungeon/CreateSafeNbt477.class"] = (
    "com.simibubi.create.api.schematic.nbt.SafeNbtWriterRegistry",
    "com.simibubi.create.api.registry.SimpleRegistry",
    "registerProvider", "ensureRegistered", "isCarrierId", "trialtuner:trial_spawner",
)
patch_build464.MARKERS["dev/settledlands/dungeon/CreateSafeNbt477$FullCopy.class"] = (
    "writeSafe", "saveWithFullMetadata", "merge", "settledlands:full_copy",
    "NeoForgeData", "carriesGraph", "alwaysCopy",
)
patch_build464.MARKERS["dev/settledlands/dungeon/CreateSafeNbt477$CarrierProvider.class"] = (
    "get", "onRegister", "settledlands:carrier_safe_nbt",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorSchematicInspect477.class"] = (
    "report", "reportRoot", "find", "available", "schematicsDir",
    "isCarrier", "hasGraph", "hasAnchorList",
    "NeoForgeData", "schematics", "uploaded", "GAMEDIR",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchor420.class"] = (
    "blueprintCopy", "applyBlueprintCopy", "syncBlueprints", "syncToTrackers", "markerType",
    "BlueprintBlocks477", "syncNear",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorCommand420.class"] = (
    "sync", "syncBlueprints", "inspect", "inspectList", "status",
    "AnchorSchematicInspect477", "AnchorDiagnostics478", "getString",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorDiagnostics478.class"] = (
    "report", "loadedVersion", "modPresent", "keysOf", "getModContainerById",
    "isRegistered", "answeredCount", "graphsOf", "schematics",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprintNet476.class"] = (
    "anchor_blueprint", "syncToTrackers", "syncToPlayer", "handleWire",
    "sendToPlayersTrackingEntity", "ensureRegistered", "CreateSafeNbt477",
)

patch_build464.CHANGELOG_EN = (
    "Build 478: /settledlands anchor inspect works without an argument, and anchor status shows the\\n"
    "  inside of the feature. A literal whose only child was a required argument is not a usable\\n"
    "  command - Brigadier answered 'unknown or incomplete command' for bare inspect. Bare inspect now\\n"
    "  lists the .nbt files it can see. Schematics are resolved against the game directory, not the\\n"
    "  process working directory. anchor status reports the loaded version, Create/Trial Tuner\\n"
    "  presence, the SafeNbtWriter and ItemRequirement hooks, store graph counts and how many nearby\\n"
    "  blocks carry a graph in their own bag.\\n\\n"
) + (    "Build 477: a blueprint's blocks keep their graphs, and Create is told to keep their NBT.\\n"
    "- Create's BlockHelper.prepareBlockEntityData answers null for a block entity that has not opted\\n"
    "  in, so trialtuner:trial_spawner lost ALL its NBT on export and on print - both the cannon and a\\n"
    "  creative print go through that one method. This build adds the spawner to create:safe_nbt and\\n"
    "  registers a SafeNbtWriter for the same types, so neither path can drop the graph.\\n"
    "- A block entity's persistent-data bag is not synced by NeoForge either, and Create saves a\\n"
    "  schematic from the CLIENT world. The server now tells the client what each graph-carrying block\\n"
    "  holds (spawner, chest, barrel, lectern, bookshelf) and the client keeps it in the same bag the\\n"
    "  vanilla exporter writes.\\n"
    "- New /settledlands anchor inspect <file>: reads a saved .nbt and says how many graph-carrying\\n"
    "  blocks it holds and how many actually carry a graph.\\n"
    "- /settledlands anchor sync now sends blocks as well as markers and reports both counts.\\n"
    "- Note: Create's printer skips a position that already holds the identical block state. Print\\n"
    "  into air, or clear the old build first.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 478: bare /settledlands anchor inspect listed nothing because the literal had no executes\\n"
    "of its own; it now lists the schematics it can read. Schematics resolve via FMLPaths.GAMEDIR.\\n"
    "New /settledlands anchor status prints the loaded version, mod presence, hook state, store counts\\n"
    "and nearby carrier blocks with a graph in their own bag. The 477 payload is unchanged.\\n"
) + (    "Build 477: blueprint blocks keep their graphs. Create drops a third-party block entity's NBT\n"
    "(BlockHelper.prepareBlockEntityData -> null unless the block is in create:safe_nbt or has a\n"
    "SafeNbtWriter), so trialtuner:trial_spawner arrived with no data at all; this build ships the tag\n"
    "AND registers a writer. The client's block entity bag is not synced either, so the server now\n"
    "sends the two graph keys of every graph-carrying block near a player and the client writes them\n"
    "into NeoForgeData, which is what the vanilla exporter reads. /settledlands anchor inspect <file>\n"
    "reads a .nbt and reports what it carries; sync reports blocks as well as markers.\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
