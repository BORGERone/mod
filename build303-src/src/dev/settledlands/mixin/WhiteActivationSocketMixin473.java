package dev.settledlands.mixin;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.NpcGraphCanvas;
import dev.settledlands.npc.client.TrialModuleCard447;
import dev.settledlands.npc.client.WireHover453;
import dev.settledlands.trial.TrialActivation473;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 473: any white wire may be dropped on the spawner's white activation input.
 *
 * <p>{@code RedstoneActivationSocketMixin471} does this for the «Редстоун сигнал» node. This is the
 * same drop for every other white source - a «Триггер», an If, a timer, a «В радиусе» - so a node put
 * between the signal and the spawner reaches the same pin. The pin sits half outside the card
 * rectangle and is not a stock port, so the stock hit test alone loses the drop; the pin and the whole
 * spawner card are both accepted here. Zero lambdas.</p>
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class WhiteActivationSocketMixin473 {

    @Shadow
    private int linkFrom;

    @Shadow
    private int linkFromPort;

    @Inject(method = "mouseReleased(DDI)Z", at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$dropWhiteOnActivation473(double mouseX, double mouseY, int button,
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
            if (!TrialActivation473.isWhiteSource(from)) return;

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
            if (!TrialActivation473.accepts(from, hub)) return;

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
