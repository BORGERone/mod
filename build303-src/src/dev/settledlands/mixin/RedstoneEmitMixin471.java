package dev.settledlands.mixin;

import dev.settledlands.npc.RedstoneEmit471;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 471: makes a block powered by an «отдающий» redstone node a real redstone source.
 *
 * <p>In MC 1.21.1 the signal reads live on {@code SignalGetter} as default methods, and both of them
 * answer through {@code BlockBehaviour.BlockStateBase#getSignal(BlockGetter, BlockPos, Direction)} /
 * {@code #getDirectSignal(BlockGetter, BlockPos, Direction)} - that is where the position is still
 * known, so that is where this hook sits. {@code getBestNeighborSignal}, {@code hasNeighborSignal},
 * redstone dust, lamps, repeaters ({@code DiodeBlock#getInputSignal} reads {@code Level#getSignal}),
 * pistons and doors all funnel through these two calls.</p>
 *
 * <p>Only a place the registry actually powers is answered; everything else falls through to the
 * stock answer untouched, and an world with no emitters costs one {@code isEmpty} test. Zero lambdas.</p>
 */
@Mixin(targets = "net.minecraft.world.level.block.state.BlockBehaviour$BlockStateBase", remap = false)
public abstract class RedstoneEmitMixin471 {

    @Inject(method = "getSignal(Lnet/minecraft/world/level/BlockGetter;Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/Direction;)I",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$emitSignal471(BlockGetter getter, BlockPos pos, Direction direction,
            CallbackInfoReturnable<Integer> cir) {
        if (!RedstoneEmit471.any()) return;
        int power = RedstoneEmit471.powerAt(getter, pos);
        if (power > 0) cir.setReturnValue(Integer.valueOf(power));
    }

    @Inject(method = "getDirectSignal(Lnet/minecraft/world/level/BlockGetter;Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/Direction;)I",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$emitDirectSignal471(BlockGetter getter, BlockPos pos, Direction direction,
            CallbackInfoReturnable<Integer> cir) {
        if (!RedstoneEmit471.any()) return;
        int power = RedstoneEmit471.powerAt(getter, pos);
        if (power > 0) cir.setReturnValue(Integer.valueOf(power));
    }
}
