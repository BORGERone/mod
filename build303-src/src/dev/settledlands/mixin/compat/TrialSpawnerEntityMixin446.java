package dev.settledlands.mixin.compat;

import dev.settledlands.trial.BuriedSpawner479;
import dev.settledlands.trial.TrialSpawnerBridge446;
import dev.settledlands.trial.TrialSpawnerEvents446;
import dev.settledlands.trial.TrialSpawnerSpawn482;
import dev.settledlands.trial.TrialWaveBudget465;
import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Mob;
import net.minecraft.util.RandomSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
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

    /**
     * Build 479: the mob the tuner picked for the spawn it is attempting. Remembered so the buried-spawner
     * fallback places the SAME mob the pool, the weights and the budget chose - it must not roll again.
     */
    @Unique
    private Object settledlands$lastPick479;

    /**
     * Build 479: set when the fallback already drew this spawn's cost from the budget. Two RETURN
     * injectors sit on the same method and Mixin does not promise their order, so the commit injector
     * stands down when this is set: the cost is drawn exactly once whichever of them runs first.
     */
    @Unique
    private boolean settledlands$fallback479;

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
            Object pick = TrialSpawnerBridge446.pickBudgetMob(plan, rnd);
            settledlands$lastPick479 = pick;
            cir.setReturnValue(pick);
        }
    }

    /**
     * Build 479: remembers the tuner's own pick too (the injector above cancels at HEAD in budget mode, so
     * a RETURN injector never sees that case - both roads are covered, each once).
     */
    @Inject(method = "chooseMob(Lnet/minecraft/util/RandomSource;)Ldev/arena/trialtuner/config/SpawnerConfig$SpawnEntry;",
            at = @At("RETURN"), require = 0, remap = false)
    private void settledlands$rememberPick479(RandomSource rnd, CallbackInfoReturnable<Object> cir) {
        settledlands$lastPick479 = cir.getReturnValue();
    }

    /**
     * Build 482: Trial Tuner v8.1 skips Mob#finalizeSpawn on its normal success path. Run the vanilla
     * spawn lifecycle before marking the mob persistent and before applying ominous traits, so mods
     * that initialize mob AI/targeting through normal spawn finalization see Trial Spawner mobs too.
     */
    @Redirect(method = "spawnOne(Lnet/minecraft/server/level/ServerLevel;)Z",
            at = @At(value = "INVOKE",
                    target = "Lnet/minecraft/world/entity/Mob;setPersistenceRequired()V"),
            require = 0, remap = false)
    private void settledlands$finalizeTrialMob482(Mob mob) {
        TrialSpawnerSpawn482.finalizeMob(mob);
        mob.setPersistenceRequired();
    }

    /**
     * Build 465: before a spawn, end the wave once the budget can no longer afford any mob (setting
     * the count quota to the number already spawned lets the tuner's own completion path fire). Also
     * rebuilds the plan after a world reload mid-wave. No-op outside budget mode.
     */
    @Inject(method = "spawnOne(Lnet/minecraft/server/level/ServerLevel;)Z",
            at = @At("HEAD"), cancellable = true, require = 0, remap = false)
    private void settledlands$budgetSpawnGate465(ServerLevel serverLevel, CallbackInfoReturnable<Boolean> cir) {
        settledlands$fallback479 = false;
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
        // Build 479: the fallback below already drew this spawn's cost. Whichever injector Mixin puts
        // first, the cost is drawn once.
        if (settledlands$fallback479) return;
        TrialWaveBudget465.Plan plan = settledlands$budgetPlan465;
        if (plan != null && plan.budgetMode && cir.getReturnValue() != null
                && cir.getReturnValue().booleanValue()) {
            TrialSpawnerBridge446.commitBudgetSpawn(plan);
        }
    }

    /**
     * Build 479: the tuner could not place its mob - twelve random cells within one block of the spawner
     * all collided, which is every attempt a walled-in spawner ever gets. Put the same mob on the nearest
     * free cell above it with two blocks of headroom, and report the spawn as the success it now is.
     *
     * <p>Only the failure path is touched: a spawner with room never reaches this code. The tuner jar is
     * not modified - this is the same optional {@code require = 0} mixin the wave budget already uses.</p>
     */
    @Inject(method = "spawnOne(Lnet/minecraft/server/level/ServerLevel;)Z",
            at = @At("RETURN"), cancellable = true, require = 0, remap = false)
    private void settledlands$buriedSpawn479(ServerLevel serverLevel, CallbackInfoReturnable<Boolean> cir) {
        Boolean answer = cir.getReturnValue();
        if (answer == null || answer.booleanValue()) return;
        Object pick = settledlands$lastPick479;
        if (pick == null) return;
        Mob mob = BuriedSpawner479.spawnAbove(this, serverLevel, pick);
        if (mob == null) return;
        settledlands$fallback479 = true;
        TrialWaveBudget465.Plan plan = settledlands$budgetPlan465;
        if (plan != null && plan.budgetMode) {
            TrialSpawnerBridge446.commitBudgetSpawn(plan);
        }
        cir.setReturnValue(Boolean.TRUE);
    }
}
