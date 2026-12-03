"""Build 476: a Create schematic carries the anchor, and the schematicannon places it.

The author put two anchors inside his selection, saved the schematic, printed it - and the pasted
build had no anchors at all, so every spawner came back with its stock graph. Two independent holes,
both in the seam between this mod's anchor and Create, both proved in Create's own mc1.21.1 sources:

1. THE EXPORT IS CLIENT-SIDE. SchematicAndQuillHandler.saveSchematic passes
   Minecraft.getInstance().level to SchematicExport.saveSchematic, which does
   `structure.fillFromWorld(level, origin, bounds, true, Blocks.AIR)` - entities included. The marker
   entity is in the file, but its graphs live in IEntityExtension#getPersistentData, which NeoForge
   writes into NeoForgeData on save (Entity.java.patch: "if (persistentData != null)
   p_20241_.put(\"NeoForgeData\", persistentData.copy())") and NEVER syncs. On a client that bag is
   empty, so the exported marker was an empty shell.
   Fix: the server tells the client what the marker carries (on StartTracking, and whenever the list
   actually changes), and the client writes it into that same bag. From there the ordinary vanilla
   export carries it - no Create hook, and a vanilla structure block gets the same gift.

2. THE CANNON SKIPS AN ENTITY IT CANNOT PRICE. ItemRequirement.of(Entity) answers INVALID for every
   entity type outside its own registry / ItemFrame / ArmorStand / SpecialEntityItemRequirement, and
   SchematicannonBlockEntity.tickPrinter drops an INVALID target with statusMsg = "searching".
   Fix: register ItemRequirement.NONE for settledlands:guide_trigger in
   SchematicRequirementRegistries.ENTITIES, by reflection, the way CreateCompat431 reaches Create.
   The marker then prints for free, with the graphs it carries, and the existing paste rule
   (materialiseIfMoved) writes them at the new place.

Also: /settledlands anchor sync - force the copy to this client now, and say how many markers went.
"""

import sys

import patch_build475  # applies the Build 475 (-> 474 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build476-create-schematics-carry-the-anchor"
patch_build464.OUT_NAME = "settledlands-0.8.0-build476-create-schematics-carry-the-anchor.jar"

patch_build464.STUB_LAYERS = list(patch_build464.STUB_LAYERS) + [
    patch_build464.ROOT / "build303-src" / "stubs476-src",
]

NEW_SOURCES = [
    "dev/settledlands/npc/AnchorBlueprint476.java",
    "dev/settledlands/npc/AnchorBlueprintNet476.java",
    "dev/settledlands/npc/client/AnchorBlueprintClient476.java",
    "dev/settledlands/dungeon/CreateAnchorRequirement476.java",
    # Edited by this build; taken from the base JAR until now, so they must be recompiled.
    "dev/settledlands/npc/NpcGraphAnchor420.java",
    "dev/settledlands/npc/NpcGraphAnchorEvents420.java",
    "dev/settledlands/npc/NpcGraphAnchorCommand420.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprint476.class"] = (
    "encode", "decode", "fingerprintOf", "split", "wire", "parse",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprint476$Feed.class"] = (
    "accept", "forget", "openCount",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprint476$Seen.class"] = (
    "changed", "forget", "clear",
)
patch_build464.MARKERS["dev/settledlands/npc/AnchorBlueprintNet476.class"] = (
    "anchor_blueprint", "syncToTrackers", "syncToPlayer", "handleWire",
    "sendToPlayersTrackingEntity", "ensureRegistered",
)
patch_build464.MARKERS["dev/settledlands/npc/client/AnchorBlueprintClient476.class"] = (
    "apply", "getEntity", "applyBlueprintCopy",
)
patch_build464.MARKERS["dev/settledlands/dungeon/CreateAnchorRequirement476.class"] = (
    "SchematicRequirementRegistries", "EntityRequirement", "ItemRequirement", "NONE",
    "registerType", "ensureRegistered",
)
patch_build464.MARKERS["dev/settledlands/dungeon/CreateAnchorRequirement476$FreeRequirement.class"] = (
    "getRequiredItems", "settledlands:anchor_free",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchor420.class"] = (
    "blueprintCopy", "applyBlueprintCopy", "syncBlueprints", "syncToTrackers", "markerType",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorEvents420.class"] = (
    "onStartTracking", "StartTracking", "getTarget", "syncToPlayer",
)
patch_build464.MARKERS["dev/settledlands/npc/NpcGraphAnchorCommand420.class"] = (
    "sync", "syncBlueprints",
)

patch_build464.CHANGELOG_EN = (
    "Build 476: a Create schematic carries the anchor, and the schematicannon places it.\\n"
    "- The anchor's graphs live in an entity's persistent data, which NeoForge never syncs. Create\\n"
    "  saves a schematic from the CLIENT world, so the exported marker was an empty shell. The server\\n"
    "  now tells the client what each marker carries (on start-tracking and on every real change),\\n"
    "  and the client keeps it in the same bag the vanilla exporter writes.\\n"
    "- Create's ItemRequirement.of(Entity) answers INVALID for an unknown entity, and the cannon\\n"
    "  silently skips such a target (status 'searching'). settledlands:guide_trigger is registered\\n"
    "  with ItemRequirement.NONE, so the anchor prints for free and its graphs are materialised.\\n"
    "- New /settledlands anchor sync: force the copy to your client before saving a blueprint.\\n\\n"
) + patch_build464.CHANGELOG_EN
patch_build464.PATCHINFO = (
    "Build 476: anchor graphs reach a Create schematic (server->client copy of the marker's NBT, which\\n"
    "NeoForge does not sync) and the schematicannon no longer skips the marker (ItemRequirement.NONE\\n"
    "registered for settledlands:guide_trigger). /settledlands anchor sync forces the copy.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
