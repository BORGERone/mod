package dev.settledlands.trial;

import java.util.Random;
import net.minecraft.util.RandomSource;

/**
 * Build 465: adapts the server's {@link RandomSource} to {@link Random} so the pure
 * {@link TrialWaveBudget465} rules can roll with the spawner's own RNG without the pure module
 * depending on any Minecraft class. Only {@code nextInt(bound)} is used by the budget rules.
 */
public final class TrialRandomSource465 extends Random {

    private static final long serialVersionUID = 1L;
    private final RandomSource source;

    public TrialRandomSource465(RandomSource source) {
        this.source = source;
    }

    @Override
    public int nextInt(int bound) {
        return source.nextInt(bound);
    }
}
