package net.neoforged.neoforge.event.entity.player;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.Event;

/**
 * Compile-time mirror (Build 476): the login event of Build 376 plus {@code StartTracking}.
 *
 * <p>NeoForge 1.21.1 declares {@code public static class StartTracking extends PlayerEvent} with
 * {@code public Entity getTarget()} (PlayerEvent.java:261-275), fired on the game bus when a player
 * begins to receive an entity. The anchor uses it to tell a client what a marker carries.</p>
 */
public class PlayerEvent extends Event {
    private final Player player;

    protected PlayerEvent(Player player) {
        this.player = player;
    }

    public Player getEntity() {
        return player;
    }

    public static class PlayerLoggedInEvent extends PlayerEvent {
        public PlayerLoggedInEvent(Player player) {
            super(player);
        }
    }

    public static class StartTracking extends PlayerEvent {
        private final Entity target;

        public StartTracking(Player player, Entity target) {
            super(player);
            this.target = target;
        }

        public Entity getTarget() {
            return target;
        }
    }
}
