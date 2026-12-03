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
 * <p>Build 472: the pin sits on the card's left edge, half of it outside the card rectangle, and the
 * stock input port of a card is somewhere else entirely, so the stock hit test alone lost the drop.
 * This reads the stock link drag and ends the wire on the white activation input when the cursor is
 * on that pin <b>or anywhere on the spawner card</b>. The wire itself is painted to the same white pin
 * by {@code TrialModuleSocket447Mixin}. Zero lambdas.</p>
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

            // Build 472: the white pin, or anywhere on the spawner card, ends the wire on the white
            // activation input. The pin sits half outside the card rectangle and the stock port is
            // somewhere else entirely, so relying on the stock hit test alone lost the drop.
            Node hub = null;
            int[] slotHit = TrialModuleCard447.hubSlotAt(graph, canvas, mouseX, mouseY);
            if (slotHit != null && slotHit[1] == TrialModule447.SLOT_RADIUS) {
                hub = graph.get(slotHit[0]);
            }
            if (hub == null) {
                int overId = canvas.hit(graph, mouseX, mouseY);
                Node over = overId >= 0 ? graph.get(overId) : null;
                if (TrialGraph446.isTrialNode(over)) hub = over;
            }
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
