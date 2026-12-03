package dev.settledlands.mixin.compat;

import dev.settledlands.trial.TrialSpawnerBridge446;
import dev.settledlands.trial.TrialSpawnerEvents446;
import dev.settledlands.trial.TrialWaveBudget465;
import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 446: optional Trial Tuner compatibility mixin that notifies SettledLands whenever a
 * {@code trialtuner:trial_spawner} starts or finishes a wave.
 *
 * <p>Build 465 adds the wave-weight budget: when the spawner's SettledLands config sets
 * {@code maxWaveWeight > 0}, the mob pick is driven by manual chance within the remaining weight
 * budget (weight = spawn cost) instead of the tuner's weight-as-probability roll, and the wave ends
 * once the budget can no longer afford any mob. With no budget the tuner behaves exactly as before.</p>
 */
@Pseudo
@Mixin(targets = "dev.arena.trialtuner.content.TrialSpawnerBlockEntity", remap = false)
public abstract class TrialSpawnerEntityMixin446 {

    @Unique
    private TrialWaveBudget465.Plan settledlands$budgetPlan465;

    @Inject(method = "startWave(Lnet/minecraft/server/level/ServerLevel;Ljava/util/List;J)V",
            at = @At("RETURN"), require = 0, remap = false)
    private void settledlands$onWaveStart446(ServerLevel serverLevel, List<?> players, long now,
            CallbackInfo ci) {
        TrialSpawnerEvents446.handleWaveStart(this, serverLevel);
        settledlands$budgetPlan465 = TrialSpawnerBridge446.buildBudgetPlan(
                this, serverLevel, players == null ? 1 : players.size());
    }

    @Inject(method = "finishWave(Lnet/minecraft/server/level/ServerLevel;J)V",
            at = @At("HEAD"), require = 0, remap = false)
    private void settledlands$onWaveClear446(ServerLevel serverLevel, long now, CallbackInfo ci) {
        settledlands$budgetPlan465 = null;
        TrialSpawnerEvents446.handleWaveClear(this, serverLevel);
    }

    /**
     * Build 464: repair a stale persisted cooldown so a short configured cooldown (e.g. 4 ticks) is
     * not blocked by an old {@code cooldownUntil = now + 36000} written by a pre-fix build. The clamp
     * is a no-op mid-wave / when no cooldown is pending, so this stays cheap on the spawner tick.
     */
    @Inject(method = "tickServer(Lnet/minecraft/server/level/ServerLevel;)V",
            at = @At("HEAD"), require = 0, remap = false)
    private void settledlands$repairStaleCooldown464(ServerLevel serverLevel, CallbackInfo ci) {
        TrialSpawnerBridge446.clampCooldownToConfig(this);
    }

    /**
     * Build 465: in budget mode, pick the mob by manual absolute chance among those that still fit
     * the remaining weight budget. A null return is a step miss (the tuner retries after its delay).
     */
    @Inject(method = "chooseMob(Lnet/minecraft/util/RandomSource;)Ldev/arena/trialtuner/config/SpawnerConfig$SpawnEntry;",
            at = @At("HEAD"), cancellable = true, require = 0, remap = false)
    private void settledlands$chooseBudgetMob465(RandomSource rnd, CallbackInfoReturnable<Object> cir) {
        TrialWaveBudget465.Plan plan = settledlands$budgetPlan465;
        if (plan != null && plan.budgetMode) {
            cir.setReturnValue(TrialSpawnerBridge446.pickBudgetMob(plan, rnd));
        }
    }

    /**
     * Build 465: before a spawn, end the wave once the budget can no longer afford any mob (setting
     * the count quota to the number already spawned lets the tuner's own completion path fire). Also
     * rebuilds the plan after a world reload mid-wave. No-op outside budget mode.
     */
    @Inject(method = "spawnOne(Lnet/minecraft/server/level/ServerLevel;)Z",
            at = @At("HEAD"), cancellable = true, require = 0, remap = false)
    private void settledlands$budgetSpawnGate465(ServerLevel serverLevel, CallbackInfoReturnable<Boolean> cir) {
        if (settledlands$budgetPlan465 == null) {
            settledlands$budgetPlan465 = TrialSpawnerBridge446.buildBudgetPlan(
                    this, serverLevel, TrialSpawnerBridge446.readParticipants(this).size());
        }
        TrialWaveBudget465.Plan plan = settledlands$budgetPlan465;
        if (plan != null && plan.budgetMode
                && TrialSpawnerBridge446.budgetExhausted(this, plan)) {
            cir.setReturnValue(Boolean.FALSE);
        }
    }

    /** Build 465: draw the spawned mob's cost from the remaining budget after a successful spawn. */
    @Inject(method = "spawnOne(Lnet/minecraft/server/level/ServerLevel;)Z",
            at = @At("RETURN"), require = 0, remap = false)
    private void settledlands$budgetSpawnCommit465(ServerLevel serverLevel, CallbackInfoReturnable<Boolean> cir) {
        TrialWaveBudget465.Plan plan = settledlands$budgetPlan465;
        if (plan != null && plan.budgetMode && cir.getReturnValue() != null
                && cir.getReturnValue().booleanValue()) {
            TrialSpawnerBridge446.commitBudgetSpawn(plan);
        }
    }
}
