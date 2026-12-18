package dev.settledlands.trial;

import java.lang.reflect.Field;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.block.state.BlockState;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 479: a walled-in trial spawner still spawns its wave.
 *
 * <p><b>What the tuner actually does.</b> Read out of {@code trialtuner-0.1.0-fixed-v8.1.jar},
 * {@code TrialSpawnerBlockEntity.spawnOne(ServerLevel)} tries <b>twelve</b> random positions and gives up:
 * </p>
 *
 * <pre>
 *   for (int attempt = 0; attempt &lt; 12; attempt++) {
 *       double x = pos.getX() + 0.5 + (rnd.nextDouble() * 2 - 1) * config.spawnRange;
 *       double y = pos.getY() + rnd.nextInt(3) - 1;          // -1, 0 or +1 only
 *       double z = pos.getZ() + 0.5 + (rnd.nextDouble() * 2 - 1) * config.spawnRange;
 *       mob.moveTo(x, y, z, rnd.nextFloat() * 360, 0);
 *       if (!level.noCollision(mob)) continue;               // every attempt fails inside a wall
 *       ...
 *   }
 *   return false;
 * </pre>
 *
 * <p>The vertical window is one block either side of the spawner. A spawner built into a wall, a floor or
 * a decorative shell - which is how the author builds his rooms - has no free cell in that window at all,
 * so all twelve attempts collide, {@code spawnOne} answers {@code false}, and the wave never produces a
 * single mob. The spawner looks alive and does nothing.</p>
 *
 * <p><b>The fix, without touching the tuner.</b> The existing {@code spawnOne} mixin already watches the
 * return value. When the tuner reports failure, this class looks for the nearest free cell <b>above</b> the
 * spawner - directly above first, then the closest ring around it, one layer at a time - and requires
 * <b>two full blocks of air</b> plus something to stand on, then asks the game itself
 * ({@code ServerLevel.noCollision}) whether the mob's own hitbox fits. The mob the tuner had already picked
 * is used, so the pool, the weights and the wave budget are unchanged. The tuner jar is not modified.</p>
 *
 * <p>Nothing changes for a spawner that has room: this runs only on the failure path.</p>
 */
public final class BuriedSpawner479 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/BuriedSpawner479");

    /** Two full blocks of air, as the author asked: a mob must be able to stand up. */
    public static final int MIN_HEADROOM = 2;

    /** How far above the spawner a free cell is looked for. */
    public static final int MAX_UP = 24;

    /** How far sideways from the column above the spawner, so "nearest" is really nearest. */
    public static final int MAX_SIDE = 3;

    /** The tuner's public spawn-entry field. Read reflectively: no compile dependency on the tuner. */
    private static volatile Field fEntryEntityId;

    private static boolean warnedOnce;

    private BuriedSpawner479() {
    }

    /**
     * Spawns the mob the tuner picked at the nearest free cell above the spawner.
     *
     * @param be         the tuner's block entity
     * @param level      the world
     * @param tunerEntry the {@code SpawnerConfig$SpawnEntry} the tuner chose, or null
     * @return the spawned mob, or null when there is genuinely nowhere to put it
     */
    public static Mob spawnAbove(Object be, ServerLevel level, Object tunerEntry) {
        if (be == null || level == null || tunerEntry == null) return null;
        try {
            BlockPos origin = TrialSpawnerBridge446.readBlockPos(be);
            if (origin == null) return null;
            String id = entityIdOf(tunerEntry);
            if (id == null || id.isEmpty()) return null;
            ResourceLocation key = ResourceLocation.tryParse(id);
            if (key == null) return null;
            EntityType type = BuiltInRegistries.ENTITY_TYPE.get(key);
            if (type == null) return null;
            Entity made = type.create(level);
            if (!(made instanceof Mob)) {
                if (made != null) made.discard();
                return null;
            }
            // Every Entity-declared call is made on an Entity-typed reference, so this class emits the
            // same owners the base jar already emits (Entity.moveTo, Entity.discard, Entity.getUUID).
            Entity mob = made;
            BlockPos spot = findFreeAbove(level, origin, mob);
            if (spot == null) {
                mob.discard();
                return null;
            }
            TrialSpawnerSpawn482.finalizeMob((Mob) mob);
            ((Mob) mob).setPersistenceRequired();
            if (!level.addFreshEntity(mob)) {
                mob.discard();
                return null;
            }
            TrialSpawnerBridge446.noteFallbackSpawn(be, mob.getUUID());
            return (Mob) mob;
        } catch (Throwable failure) {
            warn("a buried spawner's mob could not be placed: " + failure);
            return null;
        }
    }

    /**
     * The nearest cell above {@code origin} with two blocks of air and a floor, that the mob's own hitbox
     * fits into. Layers are walked bottom-up and each layer centre-out, so the first hit is the closest
     * free place above the spawner. The mob is moved onto each candidate before asking the game, because
     * {@code noCollision} tests the entity's own bounding box at its current position.
     */
    public static BlockPos findFreeAbove(ServerLevel level, BlockPos origin, Entity mob) {
        if (level == null || origin == null || mob == null) return null;
        int ceiling = level.getMaxBuildHeight() - MIN_HEADROOM;
        for (int up = 1; up <= MAX_UP; up++) {
            int y = origin.getY() + up;
            if (y > ceiling) return null;
            for (int ring = 0; ring <= MAX_SIDE; ring++) {
                for (int dx = -ring; dx <= ring; dx++) {
                    for (int dz = -ring; dz <= ring; dz++) {
                        // Only this ring's border: the inside was already tried by a smaller ring.
                        if (Math.abs(dx) != ring && Math.abs(dz) != ring) continue;
                        BlockPos at = origin.offset(dx, up, dz);
                        if (!hasHeadroom(level, at)) continue;
                        mob.moveTo(at.getX() + 0.5D, at.getY(), at.getZ() + 0.5D);
                        if (!level.noCollision(mob)) continue;
                        return at;
                    }
                }
            }
        }
        return null;
    }

    /** Two full blocks of air and something under the feet - a mob must stand up and not fall. */
    private static boolean hasHeadroom(ServerLevel level, BlockPos at) {
        BlockState feet = level.getBlockState(at);
        if (feet == null || !feet.isAir()) return false;
        BlockPos head = at;
        for (int i = 1; i < MIN_HEADROOM; i++) {
            head = head.above();
            BlockState above = level.getBlockState(head);
            if (above == null || !above.isAir()) return false;
        }
        BlockState floor = level.getBlockState(at.offset(0, -1, 0));
        return floor != null && !floor.isAir();
    }

    /** The tuner entry's mob id, or null. The field is public in the tuner; reflection keeps it optional. */
    static String entityIdOf(Object tunerEntry) {
        if (tunerEntry == null) return null;
        try {
            Field field = fEntryEntityId;
            if (field == null) {
                field = tunerEntry.getClass().getField("entityId");
                field.setAccessible(true);
                fEntryEntityId = field;
            }
            Object value = field.get(tunerEntry);
            return value instanceof String text ? text : null;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static void warn(String message) {
        if (warnedOnce) return;
        warnedOnce = true;
        LOG.warn(message);
    }
}
