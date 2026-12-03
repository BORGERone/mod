package net.minecraft.world.level;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Compile-time mirror (Build 471) of MC 1.21.1 {@code net.minecraft.world.level.BlockGetter}.
 *
 * <p>Only the member the emitting redstone node needs is declared. {@code BlockBehaviour.BlockStateBase}
 * hands this interface to {@code getSignal(BlockGetter, BlockPos, Direction)} and
 * {@code getDirectSignal(BlockGetter, BlockPos, Direction)}; {@code Level} (and so {@code ServerLevel})
 * implements it through {@code LevelReader -> LevelAccessor -> BlockGetter}.</p>
 */
public interface BlockGetter {

    BlockState getBlockState(BlockPos pos);
}
