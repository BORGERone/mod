package dev.settledlands.mixin;

import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.CreateBlockActions461;
import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 461: ensures {@link CreateBlockNode461} executes inside both player-driven
 * {@link BlockTrigger351#act} and server-only {@link BlockTrigger351#actServerOnly} (autonomous
 * {@code Timer} / {@code Time} / {@code Trial} chains, which otherwise ignore {@code "trigger:"}),
 * while preserving the exact {@link NpcDialogueGraph.Node} for blue wire lookup. Zero lambdas.
 */
@Mixin(value = BlockTrigger351.class, remap = false)
public abstract class CreateBlockServerActMixin461 {

    @Inject(method = "act(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/NpcDialogueGraph$Node;)V",
            at = @At("HEAD"), cancellable = true, remap = false)
    private static void settledlands$actCreateBlock461(ServerPlayer player,
            NpcDialogueGraph.Node node, CallbackInfo ci) {
        if (node != null && CreateBlockNode461.isCreateBlockNode(node)) {
            CreateBlockActions461.executeNode(player, null, null, node);
            ci.cancel();
        }
    }

    @Inject(method = "actServerOnly(Lnet/minecraft/server/MinecraftServer;Ldev/settledlands/npc/NpcDialogueGraph$Node;)V",
            at = @At("HEAD"), cancellable = true, remap = false)
    private static void settledlands$actServerOnlyCreateBlock461(MinecraftServer server,
            NpcDialogueGraph.Node node, CallbackInfo ci) {
        if (node != null && CreateBlockNode461.isCreateBlockNode(node)) {
            CreateBlockActions461.executeServerOnlyNode(server, node);
            ci.cancel();
        }
    }
}
