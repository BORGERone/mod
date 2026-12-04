package dev.settledlands.mixin;

import dev.settledlands.chest.LootPool436;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.client.LootPoolCard436;
import dev.settledlands.npc.client.LootPoolNodeSave480;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import net.minecraft.client.gui.GuiGraphics;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 436: renders the «Пул предметов» card on the chest graph canvas.
 *
 * <p>Build 480 also lets the pool editor reach the graph screen's own {@code save()}. The node's «Шт»,
 * «Редк.<=» and «Вес ящ.» live in the graph, not in the pool's .txt file, so saving the file alone left
 * them behind - see {@link LootPoolNodeSave480} for the whole story.</p>
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class LootPoolGraphUiMixin436 implements LootPoolNodeSave480.Host {

    @Shadow
    private boolean save() {
        throw new AssertionError();
    }

    /** Build 480: the graph screen's own save, so the pool editor persists the node too. */
    @Override
    public boolean settledlands$saveGraph480() {
        return save();
    }

    @Inject(method = "drawNode(Lnet/minecraft/client/gui/GuiGraphics;Ldev/settledlands/npc/NpcDialogueGraph$Node;)V",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$drawLootPoolCard436(GuiGraphics graphics, NpcDialogueGraph.Node node,
            CallbackInfo ci) {
        if (!LootPool436.isLootPoolNode(node)) return;
        LootPoolCard436.draw((NpcDialogueGraphScreen) (Object) this, graphics, node);
        ci.cancel();
    }
}
