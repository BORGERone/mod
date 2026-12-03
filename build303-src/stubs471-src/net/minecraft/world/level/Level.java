package net.minecraft.world.level;

import java.util.Collections;
import java.util.List;
import java.util.function.Predicate;
import net.minecraft.core.BlockPos;
import net.minecraft.core.RegistryAccess;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;

/**
 * Compile-time mirror (Build 446): extends Build 425 {@code Level} with 4-arg {@code setBlock}.
 */
public class Level implements LevelAccessor {
    public boolean isClientSide;

    public boolean hasChunkAt(BlockPos pos) { return true; }
    public long getGameTime() { return 0; }
    public Player getNearestPlayer(Entity entity, double distance) { return null; }
    public List<? extends Player> players() { return Collections.emptyList(); }

    public <T extends Entity> List<T> getEntitiesOfClass(Class<T> type, AABB box, Predicate<? super T> test) {
        return null;
    }

    public BlockState getBlockState(BlockPos pos) { return null; }
    public boolean setBlock(BlockPos pos, BlockState state, int flags) { return true; }
    public boolean setBlock(BlockPos pos, BlockState state, int flags, int recursionLeft) { return true; }
    public boolean destroyBlock(BlockPos pos, boolean dropBlock) { return true; }
    public boolean isEmptyBlock(BlockPos pos) { return true; }
    public void sendBlockUpdated(BlockPos pos, BlockState oldState, BlockState newState, int flags) {}
    public ResourceKey<Level> dimension() { return null; }
    public MinecraftServer getServer() { return null; }

    public RegistryAccess registryAccess() { return RegistryAccess.EMPTY; }
    public BlockPos getSharedSpawnPos() { return new BlockPos(0, 64, 0); }
    public BlockEntity getBlockEntity(BlockPos pos) { return null; }

    /**
     * Build 471: real owner of the neighbour notification. Tells the six neighbours of a block that
     * its signal changed, so dust, lamps and repeaters re-read it. The emitting redstone node calls
     * this through a {@code Level}-typed reference, the class that actually declares it.
     */
    public void updateNeighborsAt(BlockPos pos, net.minecraft.world.level.block.Block block) {}
}
