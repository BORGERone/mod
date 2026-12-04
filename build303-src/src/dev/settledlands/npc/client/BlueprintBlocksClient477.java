package dev.settledlands.npc.client;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.trial.TrialGraph446;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.neoforged.neoforge.common.extensions.IBlockEntityExtension;

/**
 * Build 477: the client half of a block's blueprint copy.
 *
 * <p>A schematic is written from <b>this</b> world, and NeoForge never syncs a block entity's
 * persistent-data bag - {@code BlockEntity.getUpdateTag()} answers an empty tag, and the bag is only
 * written into {@code NeoForgeData} by {@code saveAdditional}. So the graph the server keeps on a
 * spawner or a chest was simply not here when Create's exporter asked for it.</p>
 *
 * <p>This writes what the server sent into that same bag. Nothing else changes: the client still
 * renders nothing extra, and the server remains the only side that decides what a build's graphs
 * are.</p>
 */
public final class BlueprintBlocksClient477 {

    private BlueprintBlocksClient477() {
    }

    /** True when the block was found on this client and its graphs were written. */
    public static boolean apply(int x, int y, int z, CompoundTag tag) {
        if (tag == null || tag.isEmpty()) return false;
        try {
            Minecraft mc = Minecraft.getInstance();
            if (mc == null || mc.level == null) return false;
            return applyTo(mc.level, new BlockPos(x, y, z), tag);
        } catch (Throwable failure) {
            return false;
        }
    }

    /**
     * The write itself, on any level - so the whole rule can be proved against a stand-in world.
     *
     * <p>Only the two graph keys are copied, never the whole tag: a payload must not be able to plant
     * arbitrary NBT in a client block entity.</p>
     */
    public static boolean applyTo(Level level, BlockPos pos, CompoundTag tag) {
        if (level == null || pos == null || tag == null || tag.isEmpty()) return false;
        try {
            BlockEntity be = level.getBlockEntity(pos);
            if (be == null) return false;
            CompoundTag pd = ((IBlockEntityExtension) be).getPersistentData();
            if (pd == null) return false;
            boolean wrote = false;
            wrote |= copyKey(tag, pd, TrialGraph446.BE_GRAPH_TAG);
            wrote |= copyKey(tag, pd, ChestGraph396.BE_GRAPH_TAG);
            if (wrote) be.setChanged();
            return wrote;
        } catch (Throwable failure) {
            return false;
        }
    }

    private static boolean copyKey(CompoundTag from, CompoundTag to, String key) {
        if (!from.contains(key, 10)) return false;
        CompoundTag inner = from.getCompound(key);
        if (inner == null || inner.isEmpty()) return false;
        to.put(key, inner);
        return true;
    }
}
