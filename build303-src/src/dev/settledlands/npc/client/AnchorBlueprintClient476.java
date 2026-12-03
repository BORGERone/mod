package dev.settledlands.npc.client;

import dev.settledlands.npc.NpcGraphAnchor420;
import net.minecraft.client.Minecraft;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.entity.Entity;

/**
 * Build 476: the client half of the anchor's blueprint copy.
 *
 * <p>The marker a client sees is a real entity, but NeoForge never syncs an entity's persistent-data
 * bag, so that bag is empty on this side. A schematic saved with Create's Schematic &amp; Quill is
 * written from <b>this</b> world ({@code SchematicAndQuillHandler} passes
 * {@code Minecraft.getInstance().level}), so an empty bag here meant an empty marker in the {@code .nbt}
 * and stock spawner graphs after the paste.</p>
 *
 * <p>This writes what the server sent into that same bag. Nothing else changes: the client still draws
 * nothing, still cannot click the marker, and the server remains the only side that decides what a
 * build's graphs are.</p>
 */
public final class AnchorBlueprintClient476 {

    private AnchorBlueprintClient476() {
    }

    /** True when the marker was found on this client and its copy was written. */
    public static boolean apply(int entityId, CompoundTag tag) {
        if (tag == null) return false;
        try {
            Minecraft mc = Minecraft.getInstance();
            if (mc == null || mc.level == null) return false;
            Entity marker = mc.level.getEntity(entityId);
            if (marker == null || marker.isRemoved()) return false;
            return NpcGraphAnchor420.applyBlueprintCopy(marker, tag);
        } catch (Throwable failure) {
            return false;
        }
    }
}
