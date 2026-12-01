package dev.settledlands.mixin;

import dev.settledlands.door.DoorGraph382;
import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.VarScopeStore453;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Build 461: captures the opening player on {@code DoorSignal398#open} into any blue-wired
 * {@code VarDataNode453} (Way 1 persistent + Way 2 live execution frame). Zero lambdas.
 */
@Mixin(targets = "dev.settledlands.door.DoorSignal398", remap = false)
public abstract class DoorOpenCaptureMixin461 {

    @Redirect(method = "open(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)Z",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/npc/BlockTrigger351;start(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/NpcDialogueGraph;ILdev/settledlands/npc/BlockTalk358$Where;)I"),
            remap = false)
    private static int settledlands461$captureDoorOpen(ServerPlayer player,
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
