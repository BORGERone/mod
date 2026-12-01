package dev.settledlands.mixin;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.door.DoorGraph382;
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.client.CreateBlockCard461;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.NpcGraphContextMenu;
import dev.settledlands.npc.client.WireHover453;
import dev.settledlands.trial.TrialGraph446;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 461: renders «Создать блок» ({@link CreateBlockNode461}) cards, paints row 20 in the
 * NPC/common graph context menu, and handles creating {@link CreateBlockNode461} on click.
 * Zero synthetic lambdas.
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class CreateBlockGraphUiMixin461 {

    @Shadow private NpcDialogueGraph graph;
    @Shadow private NpcGraphContextMenu contextMenu;
    @Shadow private String status;

    @Shadow private NpcDialogueGraph.Node addAt(int type, double worldX, double worldY) {
        throw new AssertionError();
    }
    @Shadow private void widgets() { throw new AssertionError(); }
    @Shadow private void changed() { throw new AssertionError(); }

    @Inject(method = "drawContextMenu(Lnet/minecraft/client/gui/GuiGraphics;II)V",
            at = @At("TAIL"), remap = false)
    private void settledlands$drawCreateBlockMenuRow461(GuiGraphics graphics, int mouseX,
            int mouseY, CallbackInfo ci) {
        if (contextMenu == null || !contextMenu.open || contextMenu.targetNodeId >= 0) return;
        NpcDialogueGraphScreen screen = (NpcDialogueGraphScreen) (Object) this;
        int id = screen.entityId();
        if (BlockTrigger351.isBlockEditorId(id)
                || DoorGraph382.isDoorEditorId(id)
                || ChestGraph396.isChestEditorId(id)
                || TrialGraph446.isTrialEditorId(id)) {
            return;
        }
        CreateBlockCard461.drawMenuRow(contextMenu, graphics, screen.settledlands$font(), mouseX, mouseY);
    }

    @Inject(method = "drawNode(Lnet/minecraft/client/gui/GuiGraphics;Ldev/settledlands/npc/NpcDialogueGraph$Node;)V",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$drawCreateBlockCard461(GuiGraphics graphics,
            NpcDialogueGraph.Node node, CallbackInfo ci) {
        if (!CreateBlockNode461.isCreateBlockNode(node)) return;
        CreateBlockCard461.draw((NpcDialogueGraphScreen) (Object) this, graphics, node);
        ci.cancel();
    }

    @Inject(method = "mouseClicked(DDI)Z", at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$createBlockNode461(double mouseX, double mouseY, int button,
            CallbackInfoReturnable<Boolean> cir) {
        if (contextMenu == null || !contextMenu.open || button != 0 || contextMenu.targetNodeId >= 0) {
            return;
        }
        NpcDialogueGraphScreen screen = (NpcDialogueGraphScreen) (Object) this;
        int id = screen.entityId();
        if (BlockTrigger351.isBlockEditorId(id)
                || DoorGraph382.isDoorEditorId(id)
                || ChestGraph396.isChestEditorId(id)
                || TrialGraph446.isTrialEditorId(id)) {
            return;
        }
        if (contextMenu.isScrollbar(mouseX, mouseY)) return;
        int row = contextMenu.rowAt(mouseX, mouseY);
        if (row != CreateBlockNode461.MENU_ROW) return;

        double worldX = contextMenu.worldX;
        double worldY = contextMenu.worldY;
        int wireFrom = contextMenu.pendingWireFrom;
        int wirePort = contextMenu.pendingWirePort;
        contextMenu.close();

        NpcDialogueGraph.Node created = addAt(NpcDialogueGraph.TRIGGER, worldX, worldY);
        if (created != null) {
            CreateBlockNode461.applyDefaults(created);
            if (wireFrom >= 0 && graph != null && graph.connect(wireFrom, created.id, wirePort)) {
                WireHover453.invalidateCache();
                status = Component.translatable("gui.settledlands.graph.connected").getString();
            } else {
                status = Component.translatable("gui.settledlands.createblock.added").getString();
            }
            widgets();
            changed();
        }
        cir.setReturnValue(Boolean.TRUE);
    }
}
