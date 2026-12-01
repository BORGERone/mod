package dev.settledlands.mixin;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.chest.ChestGraph396Store;
import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.VarScopeStore453;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 461: captures the player opening/closing/cracking a chest in {@link ChestGraph396}
 * into any blue-wired {@code VarDataNode453} (Way 1 persistent + Way 2 live execution frame).
 * Zero lambdas.
 */
@Mixin(value = ChestGraph396.class, remap = false)
public abstract class ChestCaptureMixin461 {

    @Inject(method = "noteOpened(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;)Ldev/settledlands/npc/NpcDialogueGraph$Node;",
            at = @At("RETURN"), remap = false)
    private static void settledlands461$captureChestOpen(ServerPlayer player, ServerLevel level,
            BlockPos pos, String key, CallbackInfoReturnable<NpcDialogueGraph.Node> cir) {
        if (player == null || level == null || pos == null || key == null || key.isEmpty()) return;
        ChestGraph396Store store = ChestGraph396Store.get(level.getServer());
        NpcDialogueGraph graph = store == null ? null : store.graph(key);
        if (graph == null) return;
        NpcDialogueGraph.Node card = ChestGraph396.chestNode(graph);
        if (card == null) return;
        BlockTalk358.Where where = new BlockTalk358.Where(level, key, pos.getX(), pos.getY(), pos.getZ());
        VarScopeStore453.captureFromSourceEvent(level.getServer(), null, where, graph, card.id, player);
    }

    @Redirect(method = "run(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;Z)Z",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/npc/BlockTrigger351;start(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/NpcDialogueGraph;ILdev/settledlands/npc/BlockTalk358$Where;)I"),
            remap = false)
    private static int settledlands461$captureChestClose(ServerPlayer player,
            NpcDialogueGraph graph, int startId, BlockTalk358.Where where) {
        NpcDialogueGraph.Node card = graph != null ? ChestGraph396.chestNode(graph) : null;
        if (card != null && player != null) {
            MinecraftServer srv = where != null && where.level() != null
                    ? where.level().getServer() : player.getServer();
            VarScopeStore453.pushCaptureFrame();
            try {
                VarScopeStore453.recordCapturedEntity(card.id, player);
                VarScopeStore453.captureFromSourceEvent(
                        srv, null, where, graph, card.id, player);
                return BlockTrigger351.start(player, graph, startId, where);
            } finally {
                VarScopeStore453.popCaptureFrame();
            }
        }
        return BlockTrigger351.start(player, graph, startId, where);
    }

    @Redirect(method = "runCrack(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;[Z)I",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/npc/BlockTrigger351;startReportingWindow(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/NpcDialogueGraph;ILdev/settledlands/npc/BlockTalk358$Where;[Z)I"),
            remap = false)
    private static int settledlands461$captureChestCrack(ServerPlayer player,
            NpcDialogueGraph graph, int startId, BlockTalk358.Where where, boolean[] waitedOut) {
        NpcDialogueGraph.Node card = graph != null ? ChestGraph396.chestNode(graph) : null;
        if (card != null && player != null) {
            MinecraftServer srv = where != null && where.level() != null
                    ? where.level().getServer() : player.getServer();
            VarScopeStore453.pushCaptureFrame();
            try {
                VarScopeStore453.recordCapturedEntity(card.id, player);
                VarScopeStore453.captureFromSourceEvent(
                        srv, null, where, graph, card.id, player);
                return BlockTrigger351.startReportingWindow(player, graph, startId, where, waitedOut);
            } finally {
                VarScopeStore453.popCaptureFrame();
            }
        }
        return BlockTrigger351.startReportingWindow(player, graph, startId, where, waitedOut);
    }
}
