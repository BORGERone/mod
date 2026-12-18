package dev.settledlands.trial;

import java.lang.reflect.Method;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Mob;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 482: run the normal mob-spawn finalization for Trial Tuner's Trial Spawner mobs.
 *
 * <p>Trial Tuner v8.1 creates the configured mob and adds it directly to the level, but omits
 * {@code Mob#finalizeSpawn}. Vanilla spawners do call that lifecycle hook with the trial-spawner
 * reason. Other mods (including Hackers 'n Slashers) can rely on the normal finalized spawn state
 * before their AI/targeting behavior is initialized. Resolve the call reflectively so this remains
 * compatible with optional mob implementations and does not add new game-method invocation owners
 * to SettledLands' bytecode.</p>
 */
public final class TrialSpawnerSpawn482 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/TrialSpawnerSpawn482");
    private static volatile boolean warned;

    private TrialSpawnerSpawn482() {}

    /** Finalizes a Trial Tuner mob once, before persistence/ominous traits and level insertion. */
    public static boolean finalizeMob(Mob mob) {
        if (mob == null || !(mob.level() instanceof ServerLevel level)) return false;
        try {
            BlockPos pos = mob.blockPosition();
            Method difficultyLookup = level.getClass().getMethod("getCurrentDifficultyAt", BlockPos.class);
            Object difficulty = difficultyLookup.invoke(level, pos);
            if (difficulty == null) return false;

            Class<?> spawnTypeClass = Class.forName("net.minecraft.world.entity.MobSpawnType");
            @SuppressWarnings({"unchecked", "rawtypes"})
            Object spawnType = Enum.valueOf((Class<? extends Enum>) spawnTypeClass, "TRIAL_SPAWNER");
            Class<?> levelAccessor = Class.forName("net.minecraft.world.level.ServerLevelAccessor");
            Class<?> spawnData = Class.forName("net.minecraft.world.entity.SpawnGroupData");
            Method finalizeSpawn = mob.getClass().getMethod("finalizeSpawn", levelAccessor,
                    difficulty.getClass(), spawnTypeClass, spawnData);
            finalizeSpawn.invoke(mob, level, difficulty, spawnType, null);
            return true;
        } catch (Throwable failure) {
            if (!warned) {
                warned = true;
                LOG.warn("Could not run vanilla spawn finalization for a Trial Tuner mob; "
                        + "it will still be added to the wave", failure);
            }
            return false;
        }
    }
}
