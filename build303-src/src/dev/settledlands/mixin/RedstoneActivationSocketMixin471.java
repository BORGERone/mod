package dev.settledlands.mixin;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.NpcGraphCanvas;
import dev.settledlands.npc.client.TrialModuleCard447;
import dev.settledlands.npc.client.WireHover453;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 471: lets a «Редстоун сигнал» output be dropped straight onto the white activation pin of the
 * Trial Spawner card.
 *
 * <p>The pin sits on the card's left edge, half of it outside the card rectangle, so the stock
 * «drop on a card» path can miss it. This reads the stock link drag, and when the cursor is on the
 * first (white) input pin it makes the connection itself. Dropping anywhere else on the hub card
 * still works through {@code TrialControlWiringMixin446}. Zero lambdas.</p>
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class RedstoneActivationSocketMixin471 {

    @Shadow
    private int linkFrom;

    @Shadow
    private int linkFromPort;

    @Inject(method = "mouseReleased(DDI)Z", at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$dropRedstoneOnActivation471(double mouseX, double mouseY, int button,
            CallbackInfoReturnable<Boolean> cir) {
        if (button != 0) return;
        int fromId = this.linkFrom;
        if (fromId < 0) return;
        try {
            NpcDialogueGraphScreen screen = (NpcDialogueGraphScreen) (Object) this;
            NpcDialogueGraph graph = screen.settledlands$graph();
            NpcGraphCanvas canvas = screen.settledlands$canvas();
            if (graph == null || canvas == null) return;
            Node from = graph.get(fromId);
            if (!RedstoneNode469.isRedstoneNode(from)) return;

            int[] slotHit = TrialModuleCard447.hubSlotAt(graph, canvas, mouseX, mouseY);
            if (slotHit == null || slotHit[1] != TrialModule447.SLOT_RADIUS) return;
            Node hub = graph.get(slotHit[0]);
            if (!TrialGraph446.isTrialNode(hub) || hub.id == fromId) return;

            screen.settledlands$remember();
            from.next = hub.id;
            this.linkFrom = -1;
            this.linkFromPort = -1;
            TrialModule447.syncCardConfig(graph);
            WireHover453.invalidateCache();
            screen.settledlands$changed();
            cir.setReturnValue(Boolean.TRUE);
        } catch (Throwable ignored) {
        }
    }
}
