package dev.settledlands.trial;

import java.util.List;
import java.util.Random;

/**
 * Build 465: pure wave-weight budget rules for the Trial Spawner mob pools.
 *
 * <p>The author's model: a mob's {@code weight} is the <b>cost</b> of spawning it, drawn from a
 * per-wave weight budget configured on the spawner ({@code maxWaveWeight}); a mob's
 * {@code chancePercent} is the <b>manual</b> probability of picking it on a spawn step. The wave is
 * limited by the summed cost of its mobs, not their count. Example: zombie weight 5, skeleton
 * weight 8, budget 16 -> 2 skeletons (16), or 3 zombies (15), or 1 skeleton + 1 zombie (13).</p>
 *
 * <p>Chance is <b>absolute per step</b>: every affordable mob (cost &le; remaining budget, chance
 * &gt; 0) rolls its own percent; if several hit, one is chosen uniformly; if none hit, the step
 * spawns nothing and is retried later. Equal chances therefore still give variety, and a 100%
 * chance always hits. This keeps zero client/render dependencies so headless JVM probes can
 * exercise every rule.</p>
 */
public final class TrialWaveBudget465 {

    /** Upper safety bound mirroring the Trial Tuner's count cap. */
    public static final int MAX_MOBS = 512;
    public static final int MAX_BUDGET = 1_000_000;

    private TrialWaveBudget465() {}

    /** Per-wave budget state held on the spawner block entity by the compat mixin. */
    public static final class Plan {
        public final boolean budgetMode;
        public final List<TrialConfig446.SpawnEntry> mobs;
        public int remaining;
        public int lastPickWeight;

        public Plan(boolean budgetMode, List<TrialConfig446.SpawnEntry> mobs, int remaining) {
            this.budgetMode = budgetMode;
            this.mobs = mobs;
            this.remaining = remaining;
        }
    }

    /**
     * Mirrors the Trial Tuner's {@code effectiveTotalMobs} scaling, applied to the weight budget:
     * base + (participants-1)*addedPerPlayer when scaling, then the ominous multiplier, rounded up.
     * Returns 0 when no budget is configured (legacy count mode).
     */
    public static int effectiveBudget(int maxWaveWeight, int addedPerPlayer, int participants,
            boolean scaleWithPlayers, boolean ominous, float multiplier) {
        if (maxWaveWeight <= 0) return 0;
        int p = Math.max(1, participants);
        double b = maxWaveWeight;
        if (scaleWithPlayers) b += (long) (p - 1) * Math.max(0, addedPerPlayer);
        if (ominous) b *= Double.isFinite(multiplier) ? Math.max(1.0F, multiplier) : 1.0F;
        long v = (long) Math.ceil(b);
        return (int) Math.max(0L, Math.min((long) MAX_BUDGET, v));
    }

    /** Is there any mob that fits the remaining budget and has a positive chance? */
    public static boolean hasCandidate(List<TrialConfig446.SpawnEntry> mobs, int remaining) {
        if (mobs == null || remaining <= 0) return false;
        for (int i = 0; i < mobs.size(); i++) {
            TrialConfig446.SpawnEntry e = mobs.get(i);
            if (e != null && e.chancePercent > 0 && e.weight > 0 && e.weight <= remaining) return true;
        }
        return false;
    }

    /**
     * Absolute-chance pick: roll each affordable mob, collect the hits, choose uniformly among them.
     * Returns the chosen index, or -1 when nothing hit this step (a miss, not an exhaustion).
     */
    public static int pickIndex(List<TrialConfig446.SpawnEntry> mobs, int remaining, Random rnd) {
        if (mobs == null || remaining <= 0 || rnd == null) return -1;
        int[] hits = new int[mobs.size()];
        int n = 0;
        for (int i = 0; i < mobs.size(); i++) {
            TrialConfig446.SpawnEntry e = mobs.get(i);
            if (e == null || e.chancePercent <= 0 || e.weight <= 0 || e.weight > remaining) continue;
            int ch = Math.min(100, e.chancePercent);
            if (ch >= 100 || rnd.nextInt(100) < ch) hits[n++] = i;
        }
        if (n == 0) return -1;
        return hits[rnd.nextInt(n)];
    }

    /**
     * Upper bound on the number of mobs a budget can produce (budget / cheapest spawnable cost).
     * Used as the tuner's count quota so its count gate never stops a budget wave early; the real
     * stop is the weight budget running out. Clamped to {@link #MAX_MOBS}.
     */
    public static int maxMobCount(int budget, List<TrialConfig446.SpawnEntry> mobs) {
        if (budget <= 0 || mobs == null) return 0;
        int minW = Integer.MAX_VALUE;
        for (int i = 0; i < mobs.size(); i++) {
            TrialConfig446.SpawnEntry e = mobs.get(i);
            if (e != null && e.chancePercent > 0 && e.weight > 0) minW = Math.min(minW, e.weight);
        }
        if (minW == Integer.MAX_VALUE || minW <= 0) return 0;
        return (int) Math.max(0, Math.min(MAX_MOBS, budget / minW));
    }
}
