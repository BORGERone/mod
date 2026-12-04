package net.neoforged.neoforge.event.entity.player;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.neoforged.bus.api.Event;

/**
 * Compile-time mirror (Build 479): the Build 476 mirror plus the two other moments a client's world is
 * rebuilt from nothing - {@code PlayerRespawnEvent} and {@code PlayerChangedDimensionEvent}.
 *
 * <p>NeoForge 1.21.1 declares both as {@code public static class ... extends PlayerEvent} on the game bus
 * (PlayerEvent.java). Both are already fired at by the base jar - {@code NpcBodyStats} and
 * {@code PossessionLoginSync251} subscribe to login, and the base jar calls
 * {@code PlayerEvent$PlayerRespawnEvent.getEntity()} and
 * {@code PlayerEvent$PlayerChangedDimensionEvent.getEntity()} - so these are the game's own shapes, not
 * guesses.</p>
 *
 * <p>The anchor needs all three: each one throws away the client's block entities, and with them every
 * graph the server had told that client about. Without re-sending, Create exports an empty block until
 * someone types {@code /settledlands anchor sync}.</p>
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

    public static class PlayerRespawnEvent extends PlayerEvent {
        private final boolean endConquered;

        public PlayerRespawnEvent(Player player, boolean endConquered) {
            super(player);
            this.endConquered = endConquered;
        }

        public boolean isEndConquered() {
            return endConquered;
        }
    }

    public static class PlayerChangedDimensionEvent extends PlayerEvent {
        public PlayerChangedDimensionEvent(Player player) {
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
