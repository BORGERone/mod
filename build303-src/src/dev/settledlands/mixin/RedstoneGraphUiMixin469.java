package dev.settledlands.mixin;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.RedstoneCard469;
import net.minecraft.client.gui.GuiGraphics;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 469: paints the «Редстоун сигнал» card in every graph editor that can hold one (block, door,
 * chest, trial spawner). The palette row itself is created by the four palette hooks, which already
 * own the click for their editor; this hook only draws. Zero synthetic lambdas.
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class RedstoneGraphUiMixin469 {

    @Inject(method = "drawNode(Lnet/minecraft/client/gui/GuiGraphics;Ldev/settledlands/npc/NpcDialogueGraph$Node;)V",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$drawRedstoneCard469(GuiGraphics graphics,
            NpcDialogueGraph.Node node, CallbackInfo ci) {
        if (!RedstoneNode469.isRedstoneNode(node)) return;
        RedstoneCard469.draw((NpcDialogueGraphScreen) (Object) this, graphics, node);
        ci.cancel();
    }
}
