package dev.settledlands.mixin;

import dev.settledlands.npc.client.DropdownTips471;
import java.util.List;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 471: draws the hover hint of the dropdown row under the cursor, after the stock popup has
 * painted itself. A dropdown nobody gave hints to is untouched. Zero lambdas.
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcUi$NpcDropdown", remap = false)
public abstract class DropdownTipMixin471 {

    @Shadow
    private List<Component> entries;

    @Shadow
    private int scroll;

    @Shadow
    private boolean open;

    @Inject(method = "renderPopup(Lnet/minecraft/client/gui/GuiGraphics;II)V",
            at = @At("RETURN"), remap = false)
    private void settledlands$dropdownRowTip471(GuiGraphics graphics, int mouseX, int mouseY,
            CallbackInfo ci) {
        DropdownTips471.render(this, graphics, mouseX, mouseY, this.open, this.entries, this.scroll);
    }
}
