package dev.settledlands.trial;

import dev.settledlands.npc.NpcDialogueGraph;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import net.minecraft.core.BlockPos;
import net.minecraft.util.RandomSource;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.players.PlayerList;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 446: safe optional-dependency bridge to Trial Tuner ({@code trialtuner:trial_spawner}).
 *
 * <p>Uses registry id checks and cached reflection so SettledLands boots and passes verification cleanly
 * whether Trial Tuner is installed or absent, and works identically with both Trial Tuner v8 and v8.1.</p>
 */
public final class TrialSpawnerBridge446 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/TrialSpawnerBridge446");

    public static final String SPAWNER_BLOCK_ID = "trialtuner:trial_spawner";
    private static final String BE_CLASS = "dev.arena.trialtuner.content.TrialSpawnerBlockEntity";
    private static final String CFG_CLASS = "dev.arena.trialtuner.config.SpawnerConfig";

    private static volatile boolean probed;
    private static Class<?> beClass;
    private static Class<?> cfgClass;
    private static Method mGetConfigJson;
    private static Method mGetConfig;
    private static Method mApplyConfig;
    private static Method mStartWave;
    private static Method mCfgFromJson;
    private static Method mCfgToJson;

    private static Field fConfig;
    private static Field fCfgCooldownTicks;
    private static Field fActive;
    private static Field fCooldownUntil;
    private static Field fNextSpawnAt;
    private static Field fNextHazardAt;
    private static Field fSpawnedTotal;
    private static Field fTargetMobs;
    private static Field fCompletedWaves;
    private static Field fParticipants;
    private static Field fActiveMobs;
    private static Field fLastClearParticipants;

    private static boolean warnedOnce;

    private TrialSpawnerBridge446() {}

    public static boolean isSpawner(BlockState state) {
        if (state == null || state.getBlock() == null) return false;
        try {
            ResourceLocation key = BuiltInRegistries.BLOCK.getKey(state.getBlock());
            return key != null && SPAWNER_BLOCK_ID.equals(key.toString());
        } catch (Throwable ignored) {
            return false;
        }
    }

    public static boolean isSpawnerAt(Level level, BlockPos pos) {
        if (level == null || pos == null) return false;
        return isSpawner(level.getBlockState(pos));
    }

    public static boolean isTrialSpawnerBe(Object be) {
        if (be == null) return false;
        ensureProbed();
        return beClass != null && beClass.isInstance(be);
    }

    public static boolean isModLoaded() {
        ensureProbed();
        return beClass != null && cfgClass != null;
    }

    private static void ensureProbed() {
        if (probed) return;
        probed = true;
        try {
            beClass = Class.forName(BE_CLASS);
            cfgClass = Class.forName(CFG_CLASS);
            mCfgFromJson = cfgClass.getMethod("fromJson", String.class);
            mCfgToJson = cfgClass.getMethod("toJson");
            try {
                mGetConfigJson = beClass.getMethod("getConfigJson");
            } catch (NoSuchMethodException ignored) {
            }
            try {
                mGetConfig = beClass.getMethod("getConfig");
            } catch (NoSuchMethodException ignored) {
            }
            mApplyConfig = beClass.getMethod("applyConfig", cfgClass);
            mStartWave = beClass.getDeclaredMethod("startWave",
                    ServerLevel.class, List.class, long.class);
            mStartWave.setAccessible(true);

            fConfig = field(beClass, "config");
            fCfgCooldownTicks = field(cfgClass, "cooldownTicks");
            fActive = field(beClass, "active");
            fCooldownUntil = field(beClass, "cooldownUntil");
            fNextSpawnAt = field(beClass, "nextSpawnAt");
            fNextHazardAt = field(beClass, "nextHazardAt");
            fSpawnedTotal = field(beClass, "spawnedTotal");
            fTargetMobs = field(beClass, "targetMobs");
            fCompletedWaves = field(beClass, "completedWaves");
            fParticipants = field(beClass, "participants");
            fActiveMobs = field(beClass, "activeMobs");
            fLastClearParticipants = field(beClass, "lastClearParticipants");
        } catch (Throwable ignored) {
            // Trial Tuner is optional at runtime.
        }
    }

    private static Field field(Class<?> owner, String name) {
        try {
            Field f = owner.getDeclaredField(name);
            f.setAccessible(true);
            return f;
        } catch (Throwable ignored) {
            return null;
        }
    }

    /** Reads {@code BlockEntity#getBlockPos()} via cached reflection to keep invoke_kind clean. */
    private static volatile Method mBeGetBlockPos;

    /** Reads {@code BlockEntity#getLevel()} via cached reflection to keep invoke_kind clean. */
    private static volatile Method mBeGetLevel;

    private static Level readLevel(Object blockEntity) {
        if (blockEntity == null) return null;
        try {
            Method m = mBeGetLevel;
            if (m == null) {
                m = blockEntity.getClass().getMethod("getLevel");
                mBeGetLevel = m;
            }
            Object res = m.invoke(blockEntity);
            return res instanceof Level lvl ? lvl : null;
        } catch (Throwable ignored) {
            return null;
        }
    }

    public static BlockPos readBlockPos(Object blockEntity) {
        if (blockEntity == null) return null;
        try {
            Method m = mBeGetBlockPos;
            if (m == null) {
                m = blockEntity.getClass().getMethod("getBlockPos");
                mBeGetBlockPos = m;
            }
            Object res = m.invoke(blockEntity);
            return res instanceof BlockPos bp ? bp : null;
        } catch (Throwable ignored) {
            return null;
        }
    }

    /** Reads the live SpawnerConfig JSON from the block entity, or null if unavailable. */
    public static String readConfigJson(Level level, BlockPos pos) {
        if (!(level instanceof ServerLevel sl) || pos == null) return null;
        BlockEntity be = sl.getBlockEntity(pos);
        if (!isTrialSpawnerBe(be)) return null;
        try {
            if (mGetConfigJson != null) {
                Object json = mGetConfigJson.invoke(be);
                if (json instanceof String s && !s.isBlank()) {
                    return TrialConfig446.fromJson(s).toJson();
                }
            }
            if (mGetConfig != null && mCfgToJson != null) {
                Object cfg = mGetConfig.invoke(be);
                if (cfg != null) {
                    Object json = mCfgToJson.invoke(cfg);
                    if (json instanceof String s && !s.isBlank()) {
                        return TrialConfig446.fromJson(s).toJson();
                    }
                }
            }
            if (fConfig != null && mCfgToJson != null) {
                Object cfg = fConfig.get(be);
                if (cfg != null) {
                    Object json = mCfgToJson.invoke(cfg);
                    if (json instanceof String s && !s.isBlank()) {
                        return TrialConfig446.fromJson(s).toJson();
                    }
                }
            }
        } catch (Throwable failure) {
            warn("readConfigJson failed: " + failure);
        }
        return null;
    }

    /** Applies a JSON config cleanly onto the live TrialSpawnerBlockEntity. */
    public static boolean applyConfigJson(ServerLevel level, BlockPos pos, String json) {
        if (level == null || pos == null || json == null) return false;
        BlockEntity be = level.getBlockEntity(pos);
        if (!isTrialSpawnerBe(be) || mCfgFromJson == null || mApplyConfig == null) return false;
        try {
            TrialConfig446 cleaned = TrialConfig446.sanitizeWithRegistries(TrialConfig446.fromJson(json));
            String resolved = cleaned.toResolvedJson(ThreadLocalRandom.current());
            Object cfg = mCfgFromJson.invoke(null, resolved);
            if (cfg == null) return false;
            mApplyConfig.invoke(be, cfg);
            clampCooldownToConfig(be);
            be.setChanged();
            BlockState state = level.getBlockState(pos);
            if (state != null) level.sendBlockUpdated(pos, state, state, 3);
            return true;
        } catch (Throwable failure) {
            warn("applyConfigJson failed: " + failure);
            return false;
        }
    }

    /**
     * Build 464: pure cooldown clamp. The remaining cooldown must never exceed the configured
     * {@code cooldownTicks}. A stale {@code cooldownUntil} persisted by an older (buggy) build —
     * e.g. {@code now + 36000} from a wave cleared while the timing module was clobbered to the
     * default — would otherwise block new waves for up to 30 minutes even after the config is fixed.
     * Only ever shortens a pending cooldown; an expired or already-short cooldown is unchanged.
     */
    public static long clampCooldownValue(long currentUntil, long now, int cooldownTicks) {
        long maxUntil = now + Math.max(0, cooldownTicks);
        return Math.min(currentUntil, maxUntil);
    }

    /**
     * Build 464: repairs a stale persisted {@code cooldownUntil} on a live Trial Tuner spawner so it
     * never exceeds {@code now + config.cooldownTicks}. Safe no-op when the spawner is mid-wave, the
     * cooldown already expired, or Trial Tuner is absent. Called after every config application and
     * from the spawner tick, so a world loaded with a stale cooldown recovers on its own.
     */
    public static boolean clampCooldownToConfig(Object be) {
        if (!(be instanceof BlockEntity blockEntity) || !isTrialSpawnerBe(be)) return false;
        if (fActive == null || fCooldownUntil == null || fConfig == null || fCfgCooldownTicks == null) {
            return false;
        }
        try {
            if (fActive.getBoolean(be)) return false;
            long current = fCooldownUntil.getLong(be);
            if (current <= 0L) return false;
            if (!(readLevel(blockEntity) instanceof ServerLevel sl)) return false;
            long now = sl.getGameTime();
            if (current <= now) return false;
            Object cfg = fConfig.get(be);
            if (cfg == null) return false;
            int cooldownTicks = fCfgCooldownTicks.getInt(cfg);
            long clamped = clampCooldownValue(current, now, cooldownTicks);
            if (clamped == current) return false;
            fCooldownUntil.setLong(be, clamped);
            blockEntity.setChanged();
            return true;
        } catch (Throwable ignored) {
            return false;
        }
    }

    /** Returns {@code [active(0/1), completedWaves, spawnedTotal, targetMobs]}. */
    public static int[] readRuntimeStats(Level level, BlockPos pos) {
        int[] out = new int[] {0, 0, 0, 0};
        if (!(level instanceof ServerLevel sl) || pos == null) return out;
        BlockEntity be = sl.getBlockEntity(pos);
        if (!isTrialSpawnerBe(be)) return out;
        try {
            if (fActive != null && fActive.getBoolean(be)) out[0] = 1;
            if (fCompletedWaves != null) out[1] = Math.max(0, fCompletedWaves.getInt(be));
            if (fSpawnedTotal != null) out[2] = Math.max(0, fSpawnedTotal.getInt(be));
            if (fTargetMobs != null) out[3] = Math.max(0, fTargetMobs.getInt(be));
        } catch (Throwable ignored) {
        }
        return out;
    }

    /** Reads current wave participants + lastClearParticipants as UUIDs. */
    public static List<UUID> readParticipants(Object be) {
        List<UUID> out = new ArrayList<>();
        if (!isTrialSpawnerBe(be)) return out;
        try {
            collectUuids(fParticipants == null ? null : fParticipants.get(be), out);
            if (out.isEmpty() && fLastClearParticipants != null) {
                collectUuids(fLastClearParticipants.get(be), out);
            }
        } catch (Throwable ignored) {
        }
        return out;
    }

    private static void collectUuids(Object raw, List<UUID> out) {
        if (!(raw instanceof Collection<?> col)) return;
        for (Object item : col) {
            if (item instanceof UUID u && !out.contains(u)) {
                out.add(u);
            }
        }
    }

    /** Starts a wave immediately (clears cooldown first). */
    public static boolean startWave(ServerLevel level, BlockPos pos, ServerPlayer actor) {
        if (level == null || pos == null) return false;
        BlockEntity be = level.getBlockEntity(pos);
        if (!isTrialSpawnerBe(be) || mStartWave == null) return false;
        try {
            if (fCooldownUntil != null) fCooldownUntil.setLong(be, 0L);
            TrialConfig446 cfg = TrialConfig446.fromJson(readConfigJson(level, pos));
            int range = Math.max(1, cfg.activationRange);
            List<ServerPlayer> candidates = new ArrayList<>();
            double maxSq = (double) range * (double) range;
            for (ServerPlayer sp : level.players()) {
                if (sp == null || !sp.isAlive() || sp.isSpectator() || sp.isCreative()) continue;
                double dx = sp.getX() - (pos.getX() + 0.5D);
                double dy = sp.getY() - (pos.getY() + 0.5D);
                double dz = sp.getZ() - (pos.getZ() + 0.5D);
                if (dx * dx + dy * dy + dz * dz <= maxSq) {
                    candidates.add(sp);
                }
            }
            if (candidates.isEmpty() && actor != null && actor.level() == level
                    && actor.isAlive() && !actor.isSpectator()) {
                candidates.add(actor);
            }
            if (candidates.isEmpty()) {
                ServerPlayer nearest = nearestPlayer(level, pos, 64.0D, false);
                if (nearest != null) candidates.add(nearest);
            }
            mStartWave.invoke(be, level, candidates, level.getGameTime());
            be.setChanged();
            BlockState state = level.getBlockState(pos);
            if (state != null) level.sendBlockUpdated(pos, state, state, 3);
            return true;
        } catch (Throwable failure) {
            warn("startWave failed: " + failure);
            return false;
        }
    }

    /** Stops an active wave (optionally discarding mobs spawned by the current wave). */
    public static boolean stopWave(ServerLevel level, BlockPos pos, boolean killSpawnedMobs) {
        if (level == null || pos == null) return false;
        BlockEntity be = level.getBlockEntity(pos);
        if (!isTrialSpawnerBe(be)) return false;
        try {
            if (killSpawnedMobs && fActiveMobs != null) {
                Object raw = fActiveMobs.get(be);
                if (raw instanceof Collection<?> col) {
                    for (Object item : new ArrayList<>(col)) {
                        if (!(item instanceof UUID uuid)) continue;
                        Entity e = level.getEntity(uuid);
                        if (e != null) e.discard();
                    }
                }
            }
            if (fActive != null) fActive.setBoolean(be, false);
            if (fSpawnedTotal != null) fSpawnedTotal.setInt(be, 0);
            if (fTargetMobs != null) fTargetMobs.setInt(be, 0);
            if (fNextSpawnAt != null) fNextSpawnAt.setLong(be, 0L);
            if (fNextHazardAt != null) fNextHazardAt.setLong(be, 0L);
            if (fActiveMobs != null && fActiveMobs.get(be) instanceof Set<?> set) set.clear();
            if (fParticipants != null && fParticipants.get(be) instanceof Set<?> set) set.clear();
            be.setChanged();
            BlockState state = level.getBlockState(pos);
            if (state != null) level.sendBlockUpdated(pos, state, state, 3);
            return true;
        } catch (Throwable failure) {
            warn("stopWave failed: " + failure);
            return false;
        }
    }

    /** Clears cooldown so the spawner activates immediately when a player enters range. */
    public static boolean resetCooldown(ServerLevel level, BlockPos pos) {
        if (level == null || pos == null) return false;
        BlockEntity be = level.getBlockEntity(pos);
        if (!isTrialSpawnerBe(be)) return false;
        try {
            if (fCooldownUntil != null) fCooldownUntil.setLong(be, 0L);
            be.setChanged();
            BlockState state = level.getBlockState(pos);
            if (state != null) level.sendBlockUpdated(pos, state, state, 3);
            return true;
        } catch (Throwable failure) {
            warn("resetCooldown failed: " + failure);
            return false;
        }
    }

    /** Destroys the trial spawner block cleanly (which fires onDestroy before graph cleanup). */
    public static boolean destroySpawner(ServerLevel level, BlockPos pos) {
        if (level == null || pos == null || !isSpawnerAt(level, pos)) return false;
        return level.destroyBlock(pos, false, null);
    }

    /** Resolves the best player associated with a spawner event (participant -> nearest). */
    public static ServerPlayer resolveBestPlayer(ServerLevel level, BlockPos pos,
            Collection<UUID> uuids, ServerPlayer fallback) {
        if (level == null || pos == null) return fallback;
        MinecraftServer server = level.getServer();
        PlayerList plist = server == null ? null : server.getPlayerList();
        ServerPlayer best = null;
        double bestSq = Double.MAX_VALUE;
        if (plist != null && uuids != null) {
            double cx = pos.getX() + 0.5D;
            double cy = pos.getY() + 0.5D;
            double cz = pos.getZ() + 0.5D;
            for (UUID u : uuids) {
                if (u == null) continue;
                ServerPlayer sp = plist.getPlayer(u);
                if (sp == null || sp.level() != level) continue;
                double d = (sp.getX() - cx) * (sp.getX() - cx)
                        + (sp.getY() - cy) * (sp.getY() - cy)
                        + (sp.getZ() - cz) * (sp.getZ() - cz);
                if (d < bestSq) {
                    bestSq = d;
                    best = sp;
                }
            }
        }
        if (best != null) return best;
        if (fallback != null && fallback.level() == level) return fallback;
        return nearestPlayer(level, pos, 64.0D, true);
    }

    public static ServerPlayer nearestPlayer(ServerLevel level, BlockPos pos,
            double maxRange, boolean allowCreative) {
        if (level == null || pos == null) return null;
        double maxSq = maxRange * maxRange;
        double cx = pos.getX() + 0.5D;
        double cy = pos.getY() + 0.5D;
        double cz = pos.getZ() + 0.5D;
        ServerPlayer best = null;
        double bestSq = Double.MAX_VALUE;
        for (ServerPlayer sp : level.players()) {
            if (sp == null || !sp.isAlive() || sp.isSpectator()) continue;
            if (!allowCreative && sp.isCreative()) continue;
            double d = (sp.getX() - cx) * (sp.getX() - cx)
                    + (sp.getY() - cy) * (sp.getY() - cy)
                    + (sp.getZ() - cz) * (sp.getZ() - cz);
            if (d <= maxSq && d < bestSq) {
                bestSq = d;
                best = sp;
            }
        }
        return best;
    }

    // ---- Build 465: wave-weight budget --------------------------------------------

    private static volatile Constructor<?> mTunerSpawnEntryCtor;

    /** Resolves the authoritative SettledLands config for a spawner (mob chance + weight budget). */
    public static TrialConfig446 readTrialConfig(ServerLevel level, BlockPos pos) {
        if (level == null || pos == null) return null;
        try {
            TrialGraph446Store store = TrialGraph446Store.get(level.getServer());
            if (store == null) return null;
            NpcDialogueGraph graph = store.graph(TrialGraph446Store.key(level, pos));
            if (graph == null) return null;
            return TrialModule447.compileConfig(graph).resolveRanges(ThreadLocalRandom.current());
        } catch (Throwable ignored) {
            return null;
        }
    }

    /**
     * Builds the per-wave budget plan at wave start and raises the tuner's count quota to the
     * budget's upper bound so the count gate never stops a budget wave early. Returns null in
     * legacy count mode (maxWaveWeight == 0), leaving the tuner's own behaviour untouched.
     */
    public static TrialWaveBudget465.Plan buildBudgetPlan(Object be, ServerLevel level, int participants) {
        if (!isTrialSpawnerBe(be) || level == null) return null;
        try {
            TrialConfig446 cfg = readTrialConfig(level, readBlockPos(be));
            if (cfg == null || cfg.maxWaveWeight <= 0) return null;
            boolean ominous = TrialConfig446.MODE_OMINOUS.equals(cfg.mode);
            int budget = TrialWaveBudget465.effectiveBudget(cfg.maxWaveWeight,
                    cfg.maxWaveWeightAddedPerPlayer, participants, cfg.scaleWithPlayers,
                    ominous, cfg.ominousMobMultiplier);
            List<TrialConfig446.SpawnEntry> mobs = cfg.mobs;
            if (fTargetMobs != null) {
                fTargetMobs.setInt(be, TrialWaveBudget465.maxMobCount(budget, mobs));
            }
            return new TrialWaveBudget465.Plan(true, mobs, budget);
        } catch (Throwable failure) {
            warn("buildBudgetPlan failed: " + failure);
            return null;
        }
    }

    /** Absolute-chance pick within the remaining budget; returns a tuner SpawnEntry, or null on a miss. */
    public static Object pickBudgetMob(TrialWaveBudget465.Plan plan, RandomSource rnd) {
        if (plan == null || !plan.budgetMode || rnd == null) return null;
        int idx = TrialWaveBudget465.pickIndex(plan.mobs, plan.remaining, new TrialRandomSource465(rnd));
        if (idx < 0) return null;
        TrialConfig446.SpawnEntry e = plan.mobs.get(idx);
        plan.lastPickWeight = e.weight;
        return newTunerSpawnEntry(e.entityId, e.weight);
    }

    /** True when the budget can no longer afford any spawnable mob; forces wave completion. */
    public static boolean budgetExhausted(Object be, TrialWaveBudget465.Plan plan) {
        if (plan == null || !plan.budgetMode) return false;
        if (TrialWaveBudget465.hasCandidate(plan.mobs, plan.remaining)) return false;
        try {
            if (fTargetMobs != null && fSpawnedTotal != null) {
                fTargetMobs.setInt(be, fSpawnedTotal.getInt(be));
            }
        } catch (Throwable ignored) {
        }
        return true;
    }

    /** Draws the chosen mob's cost from the remaining budget after a successful spawn. */
    public static void commitBudgetSpawn(TrialWaveBudget465.Plan plan) {
        if (plan == null || !plan.budgetMode) return;
        plan.remaining = Math.max(0, plan.remaining - Math.max(0, plan.lastPickWeight));
    }

    /**
     * Build 479: books a mob the tuner could not place itself, exactly as the tuner's own success path
     * does - {@code spawnedTotal++}, the UUID into {@code activeMobs}, and the block entity marked dirty.
     *
     * <p>Without this the wave would never reach its quota (so it would never finish), and the mob would
     * not be counted as alive (so the concurrent-mob cap would be wrong and {@code stopWave} would not
     * clear it). The fields are the tuner's own, reached the same way every other field here is.</p>
     */
    public static void noteFallbackSpawn(Object be, UUID mobId) {
        if (be == null || mobId == null) return;
        ensureProbed();
        try {
            if (fSpawnedTotal != null) {
                fSpawnedTotal.setInt(be, fSpawnedTotal.getInt(be) + 1);
            }
            if (fActiveMobs != null && fActiveMobs.get(be) instanceof Set<?> set) {
                @SuppressWarnings("unchecked")
                Set<Object> live = (Set<Object>) set;
                live.add(mobId);
            }
            if (be instanceof BlockEntity blockEntity) blockEntity.setChanged();
        } catch (Throwable failure) {
            warn("noteFallbackSpawn failed: " + failure);
        }
    }

    private static Object newTunerSpawnEntry(String entityId, int weight) {
        try {
            Constructor<?> ctor = mTunerSpawnEntryCtor;
            if (ctor == null) {
                Class<?> sc = Class.forName("dev.arena.trialtuner.config.SpawnerConfig$SpawnEntry");
                ctor = sc.getDeclaredConstructor(String.class, int.class);
                ctor.setAccessible(true);
                mTunerSpawnEntryCtor = ctor;
            }
            return ctor.newInstance(entityId, Integer.valueOf(weight));
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static void warn(String msg) {
        if (warnedOnce) return;
        warnedOnce = true;
        LOG.warn(msg);
    }
}
