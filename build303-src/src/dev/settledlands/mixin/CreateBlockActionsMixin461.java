package dev.settledlands.mixin;

import dev.settledlands.npc.CreateBlockActions461;
import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.GuideNpc;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 461: executes «Создать блок» ({@link CreateBlockNode461}) actions across
 * {@code NpcActions.runSingle}, {@code runForEntity}, and {@code trigger}. Zero synthetic lambdas.
 */
@Mixin(targets = "dev.settledlands.npc.NpcActions", remap = false)
public abstract class CreateBlockActionsMixin461 {

    @Inject(method = "runSingle(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/GuideNpc;ILjava/lang/String;)Z",
            at = @At("HEAD"), cancellable = true, remap = false)
    private static void settledlands$runCreateBlockSingle461(ServerPlayer player, GuideNpc npc,
            int relation, String action, CallbackInfoReturnable<Boolean> cir) {
        if (CreateBlockNode461.isCreateBlockAction(action)
                || CreateBlockNode461.isStrippedCreateBlockAction(action)) {
            cir.setReturnValue(Boolean.valueOf(CreateBlockActions461.execute(player, npc, action)));
        }
    }

    @Inject(method = "runForEntity(Lnet/minecraft/world/entity/Entity;Ldev/settledlands/npc/GuideNpc;ILjava/lang/String;)Z",
            at = @At("HEAD"), cancellable = true, remap = false)
    private static void settledlands$runCreateBlockForEntity461(Entity entity, GuideNpc npc,
            int relation, String action, CallbackInfoReturnable<Boolean> cir) {
        if (CreateBlockNode461.isCreateBlockAction(action)
                || CreateBlockNode461.isStrippedCreateBlockAction(action)) {
            cir.setReturnValue(Boolean.valueOf(
                    CreateBlockActions461.executeForEntity(entity, npc, action)));
        }
    }

    @Inject(method = "trigger(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/GuideNpc;ILjava/lang/String;)Z",
            at = @At("HEAD"), cancellable = true, remap = false)
    private static void settledlands$runCreateBlockTrigger461(ServerPlayer player, GuideNpc npc,
            int relation, String action, CallbackInfoReturnable<Boolean> cir) {
        if (CreateBlockNode461.isStrippedCreateBlockAction(action)
                || CreateBlockNode461.isCreateBlockAction(action)) {
            cir.setReturnValue(Boolean.valueOf(CreateBlockActions461.execute(player, npc, action)));
        }
    }
}
