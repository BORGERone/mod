package dev.settledlands.mixin;

import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.VarScopeStore453;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialGraph446Store;
import dev.settledlands.trial.TrialModule447;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Build 461: captures the resolved player on {@link TrialGraph446} wave start, wave clear, and
 * spawner destruction into any blue-wired {@code VarDataNode453} (Way 1 persistent + Way 2 live
 * execution frame). Zero lambdas.
 */
@Mixin(value = TrialGraph446.class, remap = false)
public abstract class TrialCaptureMixin461 {

    @Shadow
    private static void runChain(ServerLevel level, BlockPos pos, String key,
            NpcDialogueGraph graph, NpcDialogueGraph.Node start, ServerPlayer bestPlayer) {
        throw new AssertionError();
    }

    @Redirect(method = "onStartWave(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;)V",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/trial/TrialModule447;evaluateAutonomousIfGates(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ldev/settledlands/npc/NpcDialogueGraph;Lnet/minecraft/server/level/ServerPlayer;)Z"),
            remap = false)
    private static boolean settledlands461$captureOnStartWaveIf(ServerLevel level, BlockPos pos,
            NpcDialogueGraph graph, ServerPlayer bestPlayer) {
        return settledlands461$evalIfWithCapture(level, pos, graph, bestPlayer);
    }

    @Redirect(method = "onStartWave(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;)V",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/trial/TrialGraph446;runChain(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;Ldev/settledlands/npc/NpcDialogueGraph;Ldev/settledlands/npc/NpcDialogueGraph$Node;Lnet/minecraft/server/level/ServerPlayer;)V"),
            remap = false)
    private static void settledlands461$captureOnStartWaveChain(ServerLevel level, BlockPos pos,
            String key, NpcDialogueGraph graph, NpcDialogueGraph.Node start, ServerPlayer bestPlayer) {
        settledlands461$runChainWithCapture(level, pos, key, graph, start, bestPlayer);
    }

    @Redirect(method = "onWaveCleared(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;)V",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/trial/TrialModule447;evaluateAutonomousIfGates(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ldev/settledlands/npc/NpcDialogueGraph;Lnet/minecraft/server/level/ServerPlayer;)Z"),
            remap = false)
    private static boolean settledlands461$captureOnWaveClearedIf(ServerLevel level, BlockPos pos,
            NpcDialogueGraph graph, ServerPlayer bestPlayer) {
        return settledlands461$evalIfWithCapture(level, pos, graph, bestPlayer);
    }

    @Redirect(method = "onWaveCleared(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;)V",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/trial/TrialGraph446;runChain(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;Ldev/settledlands/npc/NpcDialogueGraph;Ldev/settledlands/npc/NpcDialogueGraph$Node;Lnet/minecraft/server/level/ServerPlayer;)V"),
            remap = false)
    private static void settledlands461$captureOnWaveClearedChain(ServerLevel level, BlockPos pos,
            String key, NpcDialogueGraph graph, NpcDialogueGraph.Node start, ServerPlayer bestPlayer) {
        settledlands461$runChainWithCapture(level, pos, key, graph, start, bestPlayer);
    }

    @Redirect(method = "onSpawnerDestroyed(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;Lnet/minecraft/server/level/ServerPlayer;Z)V",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/trial/TrialGraph446;runChain(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;Ldev/settledlands/npc/NpcDialogueGraph;Ldev/settledlands/npc/NpcDialogueGraph$Node;Lnet/minecraft/server/level/ServerPlayer;)V"),
            remap = false)
    private static void settledlands461$captureOnDestroyChain(ServerLevel level, BlockPos pos,
            String key, NpcDialogueGraph graph, NpcDialogueGraph.Node start, ServerPlayer bestPlayer) {
        settledlands461$runChainWithCapture(level, pos, key, graph, start, bestPlayer);
    }

    @Unique
    private static boolean settledlands461$evalIfWithCapture(ServerLevel level, BlockPos pos,
            NpcDialogueGraph graph, ServerPlayer bestPlayer) {
        NpcDialogueGraph.Node card = graph != null ? TrialGraph446.trialNode(graph) : null;
        if (level != null && pos != null && card != null && bestPlayer != null) {
            String key = TrialGraph446Store.key(level, pos);
            BlockTalk358.Where where = new BlockTalk358.Where(
                    level, key, pos.getX(), pos.getY(), pos.getZ());
            VarScopeStore453.pushCaptureFrame();
            try {
                VarScopeStore453.recordCapturedEntity(card.id, bestPlayer);
                VarScopeStore453.captureFromSourceEvent(
                        level.getServer(), null, where, graph, card.id, bestPlayer);
                return TrialModule447.evaluateAutonomousIfGates(level, pos, graph, bestPlayer);
            } finally {
                VarScopeStore453.popCaptureFrame();
            }
        }
        return TrialModule447.evaluateAutonomousIfGates(level, pos, graph, bestPlayer);
    }

    @Unique
    private static void settledlands461$runChainWithCapture(ServerLevel level, BlockPos pos,
            String key, NpcDialogueGraph graph, NpcDialogueGraph.Node start, ServerPlayer bestPlayer) {
        NpcDialogueGraph.Node card = graph != null ? TrialGraph446.trialNode(graph) : null;
        if (level != null && pos != null && card != null && bestPlayer != null) {
            BlockTalk358.Where where = new BlockTalk358.Where(
                    level, key, pos.getX(), pos.getY(), pos.getZ());
            VarScopeStore453.pushCaptureFrame();
            try {
                VarScopeStore453.recordCapturedEntity(card.id, bestPlayer);
                VarScopeStore453.captureFromSourceEvent(
                        level.getServer(), null, where, graph, card.id, bestPlayer);
                runChain(level, pos, key, graph, start, bestPlayer);
                return;
            } finally {
                VarScopeStore453.popCaptureFrame();
            }
        }
        runChain(level, pos, key, graph, start, bestPlayer);
    }
}
