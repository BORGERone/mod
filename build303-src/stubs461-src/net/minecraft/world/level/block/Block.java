package net.minecraft.world.level.block;

import net.minecraft.world.item.Item;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;

/**
 * Compile-time mirror (Build 461): extends Build 425 {@code Block} with {@link ItemLike}
 * compatibility so {@code new ItemStack(block)} resolves cleanly against the NeoForge/MC runtime.
 */
public class Block implements ItemLike {
    public BlockState defaultBlockState() { return null; }

    public StateDefinition<Block, BlockState> getStateDefinition() { return null; }

    @Override
    public Item asItem() { return null; }
}
