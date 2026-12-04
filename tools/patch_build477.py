"""Build 477: the graph travels inside the block, and Create is told to keep it.

Build 476 sent the marker's NBT to the client and made the cannon place the marker for free. The author
saved and printed again: still no anchors, still no graphs. Two further seams, both proved in Create's
own mc1.21.1-6.0.10 sources and in NeoForge's 1.21.1 patch set:

1. CREATE THROWS A THIRD-PARTY BLOCK ENTITY'S NBT AWAY. BlockHelper.prepareBlockEntityData starts from
   `CompoundTag data = null` and only fills it when the block opts in:

       SafeNbtWriter writer = SafeNbtWriterRegistry.REGISTRY.get(blockEntity.getType());
       if (AllBlockTags.SAFE_NBT.matches(blockState)) data = blockEntity.saveWithFullMetadata(access);
       else if (writer != null) { data = new CompoundTag(); writer.writeSafe(blockEntity, data, access); }
       else if (blockEntity instanceof PartialSafeNBT safe) { ... }
       else if (Mods.FRAMEDBLOCKS.contains(...)) { ... }
       return NBTProcessors.process(blockState, blockEntity, data, true);

   Create's generated data/create/tags/block/safe_nbt.json lists only its own machines plus banners and
   signs. trialtuner:trial_spawner is none of those, so every exported AND every printed spawner carried
   no NBT at all - and a spawner with no NBT has no graph. Both print paths go through that one method
   (SchematicPlacePacket for a creative print, SchematicPrinter.getCurrentRequirement for the cannon).
   Fix, twice over so neither can be undone by the other:
     - data/create/tags/block/safe_nbt.json adds trialtuner:trial_spawner (replace:false, required:false);
     - CreateSafeNbt477 registers one SafeNbtWriter provider by reflection, which answers for the same
       block entity types even when a datapack replaces that tag. It copies the block's own save, and
       only for a block that carries a graph (or the spawner, whose wave config is part of the build) -
       an ordinary chest's inventory is still not copied into every schematic.

2. THE CLIENT'S BLOCK ENTITY DOES NOT HOLD THE GRAPH EITHER. SchematicAndQuillHandler.saveSchematic
   passes Minecraft.getInstance().level to SchematicExport.saveSchematic, which calls
   StructureTemplate.fillFromWorld -> BlockEntity.saveWithId. NeoForge writes getPersistentData() into
   NeoForgeData on save (BlockEntity.java.patch) but NEVER syncs it, and BlockEntity.getUpdateTag()
   answers an empty tag. So the graph was not on that side to begin with.
   Fix: BlueprintBlocks477 sends the two graph keys of every graph-carrying block within two chunks of a
   player (settledlands:blueprint_block, the same part/join/guard rules as the marker's channel), and
   BlueprintBlocksClient477 writes them into that block's own bag. From there the ordinary vanilla
   export carries them, Create keeps them because of (1), and the existing
   TrialGraph446/ChestGraph396.syncEmbeddedGraphsNear put them back into the world stores - after which
   NpcGraphAnchor420.ensureAnchors puts a marker beside the build by itself.

Also: /settledlands anchor inspect <file> reads a saved .nbt and says how many graph-carrying blocks it
holds and how many of them actually carry a graph - the difference between "the export lost it" and
"the print dropped it", which until now could only be guessed at. /settledlands anchor sync now reports
blocks as well as markers.

Known limit, documented in the README: SchematicPrinter.shouldPlaceBlock answers false when the world
already holds that exact state and the block entity is not IMergeableBE, so a print over an identical
existing build skips those positions. Print into air (or break the old blocks first).
"""

import sys

import patch_build476  # applies the Build 476 (-> 475 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build477-blueprint-blocks-keep-their-graphs"
patch_build464.OUT_NAME = "settledlands-0.8.0-build477-blueprint-blocks-keep-their-graphs.jar"

patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs477-src",
]

NEW_SOURCES = [
    "dev/settledlands/npc/BlueprintBlocks477.java",
    "dev/settledlands/npc/client/BlueprintBlocksClient477.java",
    "dev/settledlands/npc/AnchorSchematicInspect477.java",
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
    "report", "reportRoot", "find", "isCarrier", "hasGraph", "hasAnchorList",
    "NeoForgeData", "schematics", "uploaded",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchor420.class"] = (
    "blueprintCopy", "applyBlueprintCopy", "syncBlueprints", "syncToTrackers", "markerType",
    "BlueprintBlocks477", "syncNear",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorCommand420.class"] = (
    "sync", "syncBlueprints", "inspect", "AnchorSchematicInspect477", "getString",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprintNet476.class"] = (
    "anchor_blueprint", "syncToTrackers", "syncToPlayer", "handleWire",
    "sendToPlayersTrackingEntity", "ensureRegistered", "CreateSafeNbt477",
)

patch_build464.CHANGELOG_EN = (
    "Build 477: a blueprint's blocks keep their graphs, and Create is told to keep their NBT.\\n"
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
    "Build 477: blueprint blocks keep their graphs. Create drops a third-party block entity's NBT\n"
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
