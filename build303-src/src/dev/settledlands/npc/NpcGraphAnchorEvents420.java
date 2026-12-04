package dev.settledlands.npc;

import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/**
 * Build 420: one server tick, one look at the anchors.
 *
 * <p>The pass is paced on the world's own clock - every {@link NpcGraphAnchor420#PERIOD} ticks - and it
 * is the same shape the radius pass of build 354 already uses: a plain {@code ServerTickEvent.Post}, no
 * mixin, nothing that can fail to apply on a different loader version.</p>
 *
 * <p>A world with no players (or a world the author is not standing in) is left alone by the pass itself,
 * so a dedicated server with nobody on it does no work at all.</p>
 */
@EventBusSubscriber(modid = "settledlands")
public final class NpcGraphAnchorEvents420 {

    private NpcGraphAnchorEvents420() {
    }

    /**
     * Build 476: a player who starts seeing a marker is told what it carries, at once.
     *
     * <p>The periodic pass only walks the markers within {@link NpcGraphAnchor420#PLAYER_BLOCKS} of a
     * player, while the game tracks entities much further out - and a Create selection can reach past
     * the pass. This event covers every marker the client can actually see, and it needs no distance of
     * its own: the game already decided that this player sees this entity.</p>
     */
    @SubscribeEvent
    public static void onStartTracking(PlayerEvent.StartTracking event) {
        if (event == null) return;
        try {
            if (!(event.getEntity() instanceof ServerPlayer player)) return;
            Entity target = event.getTarget();
            if (target == null || target.isRemoved()) return;
            if (!NpcGraphAnchorCore420.hasGraphs(NpcGraphAnchor420.data(target))) return;
            AnchorBlueprintNet476.syncToPlayer(player, target);
        } catch (Throwable failure) {
            // A marker that cannot be sent costs the paste its graphs, not the game its tick.
        }
    }

    /**
     * Build 479: a client that was just rebuilt is told everything again, without being asked.
     *
     * <p>Login, respawn and a dimension change all throw the client's world away and build a new one. The
     * server's memory of "this player already holds that block's graph" survived, so nothing was sent
     * again and Create - which saves a schematic from the <b>client</b> world - exported an empty block.
     * The author's workaround was to type {@code /settledlands anchor sync} before every export. These
     * three events are that command, run by the game at the only moments it is needed.</p>
     *
     * <p>The pass itself is also run at once, so a player who arrives by teleport, respawn or portal has
     * his anchors and graphs in the same tick rather than up to two seconds later.</p>
     */
    @SubscribeEvent
    public static void onPlayerLoggedIn(PlayerEvent.PlayerLoggedInEvent event) {
        rebuildClientCopy(event);
    }

    @SubscribeEvent
    public static void onPlayerRespawn(PlayerEvent.PlayerRespawnEvent event) {
        rebuildClientCopy(event);
    }

    @SubscribeEvent
    public static void onPlayerChangedDimension(PlayerEvent.PlayerChangedDimensionEvent event) {
        rebuildClientCopy(event);
    }

    private static void rebuildClientCopy(PlayerEvent event) {
        if (event == null) return;
        try {
            if (!(event.getEntity() instanceof ServerPlayer player)) return;
            // The whole memory goes: it is keyed per player, and a rebuild is rare enough that telling
            // the other players their unchanged blocks again costs less than tracking who rebuilt.
            BlueprintBlocks477.forget();
            NpcGraphAnchor420.ensureForPlayer(player);
        } catch (Throwable failure) {
            // A copy that cannot be sent costs an export its graphs, never the game its tick.
        }
    }

    @SubscribeEvent
    public static void onServerTick(ServerTickEvent.Post event) {
        if (event == null) return;
        MinecraftServer server = event.getServer();
        if (server == null) return;
        if (server.overworld() == null) return;
        if (server.overworld().getGameTime() % NpcGraphAnchor420.PERIOD != 0L) return;
        NpcGraphAnchor420.pass(server);
    }
}
