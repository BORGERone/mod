package dev.settledlands.mixin;

import dev.settledlands.npc.CreateBlockNode461;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 461: exposes row 20 ({@link CreateBlockNode461#MENU_ROW}) in the NPC/common graph context
 * menu on top of {@link VarDataMenuMixin453}. Zero synthetic lambdas.
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcGraphContextMenu", remap = false)
public abstract class CreateBlockMenuMixin461 {

    @Shadow
    public boolean open;

    @Shadow
    public int top;

    @Shadow
    public int targetNodeId;

    @Shadow
    public int scrollRow;

    @Shadow
    public boolean contains(double x, double y) {
        throw new AssertionError();
    }

    @Shadow
    public boolean isScrollbar(double x, double y) {
        throw new AssertionError();
    }

    @Inject(method = "rowAt(DD)I", at = @At("RETURN"), cancellable = true, remap = false)
    private void settledlands$createBlockRowAt461(double mouseX, double mouseY,
            CallbackInfoReturnable<Integer> cir) {
        Integer ret = cir.getReturnValue();
        if (ret != null && ret.intValue() >= 0) return;
        if (!open || targetNodeId >= 0) return;
        if (!contains(mouseX, mouseY) || isScrollbar(mouseX, mouseY)) return;
        int local = (int) ((mouseY - top - 20.0D) / 22.0D);
        if (local < 0 || local >= CreateBlockNode461.NPC_VISIBLE_ROWS) return;
        int row = scrollRow + local;
        if (row == CreateBlockNode461.MENU_ROW) {
            cir.setReturnValue(Integer.valueOf(CreateBlockNode461.MENU_ROW));
        }
    }
}
