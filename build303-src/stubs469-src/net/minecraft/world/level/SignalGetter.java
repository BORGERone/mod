package net.minecraft.world.level;

import net.minecraft.core.BlockPos;

/**
 * Compile-time mirror (Build 469) of MC 1.21.1 {@code net.minecraft.world.level.SignalGetter}.
 *
 * <p>Only the one member the redstone event node needs is declared. In 1.21.1 this is the interface
 * that carries the redstone reads ({@code Level} and {@code ServerLevel} both implement it, see the
 * NeoForge 1.21.1 javadoc for Level: "Methods inherited from interface
 * net.minecraft.world.level.SignalGetter: getBestNeighborSignal, ..."), so the call is compiled as
 * an {@code invokeinterface} on this exact interface rather than an {@code invokevirtual} on a class
 * that only inherits the default method.</p>
 */
public interface SignalGetter {

    /** The strongest redstone signal reaching this position from any of its six neighbours, 0..15. */
    int getBestNeighborSignal(BlockPos pos);
}
