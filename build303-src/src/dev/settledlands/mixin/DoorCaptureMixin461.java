package dev.settledlands.mixin;

import dev.settledlands.door.DoorGraph382;
import dev.settledlands.door.DoorGraph382Store;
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
 * Build 461: captures the hacking player on {@code DoorSignal388#hack} into any blue-wired
 * {@code VarDataNode453} (Way 1 persistent + Way 2 live execution frame). Zero lambdas.
 */
@Mixin(targets = "dev.settledlands.door.DoorSignal388", remap = false)
public abstract class DoorCaptureMixin461 {

    @Inject(method = "hack(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)Z",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/door/DoorGraph382;setOpener(Ldev/settledlands/npc/NpcDialogueGraph$Node;Ljava/lang/String;)V"),
            remap = false)
    private static void settledlands461$captureDoorHackOnOpener(ServerPlayer player,
            ServerLevel level, BlockPos pos, CallbackInfoReturnable<Boolean> cir) {
        if (player == null || level == null || pos == null) return;
        DoorGraph382Store store = DoorGraph382Store.get(level.getServer());
        if (store == null) return;
        String key = DoorGraph382Store.lowerKey(level, pos);
        if (key == null || key.isEmpty()) return;
        NpcDialogueGraph graph = store.graph(key);
        if (graph == null) return;
        NpcDialogueGraph.Node doorCard = DoorGraph382.doorNode(graph);
        if (doorCard == null) return;
        BlockTalk358.Where where = new BlockTalk358.Where(level, key, pos.getX(), pos.getY(), pos.getZ());
        VarScopeStore453.captureFromSourceEvent(
                level.getServer(), null, where, graph, doorCard.id, player);
    }

    @Redirect(method = "hack(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)Z",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/npc/BlockTrigger351;start(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/NpcDialogueGraph;ILdev/settledlands/npc/BlockTalk358$Where;)I"),
            remap = false)
    private static int settledlands461$captureDoorHackChain(ServerPlayer player,
            NpcDialogueGraph graph, int startId, BlockTalk358.Where where) {
        NpcDialogueGraph.Node doorCard = graph != null ? DoorGraph382.doorNode(graph) : null;
        if (doorCard != null && player != null) {
            MinecraftServer srv = where != null && where.level() != null
                    ? where.level().getServer() : player.getServer();
            VarScopeStore453.pushCaptureFrame();
            try {
                VarScopeStore453.recordCapturedEntity(doorCard.id, player);
                VarScopeStore453.captureFromSourceEvent(
                        srv, null, where, graph, doorCard.id, player);
                return BlockTrigger351.start(player, graph, startId, where);
            } finally {
                VarScopeStore453.popCaptureFrame();
            }
        }
        return BlockTrigger351.start(player, graph, startId, where);
    }
}
