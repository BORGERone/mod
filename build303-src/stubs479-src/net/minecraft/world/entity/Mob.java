package net.minecraft.world.entity;

import net.minecraft.world.entity.ai.control.MoveControl;
import net.minecraft.world.item.ItemStack;

/**
 * Compile-time mirror (Build 416): {@code Mob} with {@link #getTarget()}, already called on
 * {@code GuideNpc} by {@code NpcAutoAiEngine255} and {@code NpcMotionBridge256} in the base jar.
 */
public class Mob extends LivingEntity {
    public void setItemSlot(EquipmentSlot slot, ItemStack stack) {}
    public MoveControl getMoveControl() { return null; }
    public LivingEntity getTarget() { return null; }

    /**
     * Build 479 mirror: {@code Mob.setPersistenceRequired()}. Proved from the tuner's own bytecode -
     * trialtuner-0.1.0-fixed-v8.1.jar, TrialSpawnerBlockEntity.spawnOne:
     *   invokevirtual # net/minecraft/world/entity/Mob.setPersistenceRequired()V
     * A plain public instance method on a CLASS, so invokevirtual.
     */
    public void setPersistenceRequired() {}
}
