package net.minecraft.client.multiplayer;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;

/**
 * Compile-time mirror (Build 476): the client's level, with the entity lookup by network id.
 *
 * <p>{@code ClientLevel#getEntity(int)} is the vanilla lookup the base jar itself makes
 * ({@code NpcMotionBridge256} resolves a proxy through it), so the call and its kind are already proved
 * by the running mod. The anchor's blueprint copy uses it to find the marker a payload names.</p>
 */
public class ClientLevel extends Level {

    public Entity getEntity(int id) {
        return null;
    }
}
