package dev.settledlands.mixin;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.client.NpcGraphCanvas;
import dev.settledlands.npc.client.TrialCard446;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 475: the spawner card's ports are where its pins are painted.
 *
 * <p>The stock {@code NpcGraphCanvas#portScreenY} knows two custom layouts - «Условие» (35/70) and
 * «Случайность» (spread over the card) - and answers {@code y + 50} for everything else. The spawner
 * hub paints its white activation input on {@code y + 28} and its «Старт волны» output on
 * {@code y + 32}, so every stock reader of the port geometry aimed at a <b>phantom port</b> 22 and 18
 * graph units below the visible pins. In screen pixels that gap is multiplied by the zoom: 11/9 px at
 * zoom 0.5, 22/18 at zoom 1, 44/36 at zoom 2.</p>
 *
 * <p>That is the offset the author reported. A press on the painted output pin was not a port press at
 * all (the stock test missed it), while a press on empty card body 18 * zoom pixels <i>below</i> the
 * pin started a wire out of nowhere; a wire dropped on the white input had to be aimed 22 * zoom
 * pixels below the pin; and {@code hitCable} measured hover and the middle-click cut against a cable
 * ending away from the drawn one. The card's own socket hooks were already correct, which is why the
 * misbehaviour looked random - it depended on which of the two paths answered first.</p>
 *
 * <p>The fix follows the pattern the stock canvas already uses for its own custom cards: declare the
 * layout once, in {@code portScreenY}, so the hit test, the wire endpoints, the bend handles and the
 * hover path all read the same table the card paints from ({@link TrialCard446#inputPinY} and
 * {@link TrialCard446#START_PIN_Y}). Module cards need no change - their pins are on {@code y + 50},
 * which is what the stock answer already says.</p>
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcGraphCanvas", remap = false)
public abstract class TrialPortGeometry475Mixin {

    @Inject(method = "portScreenY(Ldev/settledlands/npc/NpcDialogueGraph$Node;ZI)D",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$trialHubPortY475(NpcDialogueGraph.Node node, boolean out, int port,
            CallbackInfoReturnable<Double> cir) {
        if (!TrialGraph446.isTrialNode(node)) return;
        NpcGraphCanvas canvas = (NpcGraphCanvas) (Object) this;
        if (out) {
            cir.setReturnValue(Double.valueOf(
                    canvas.screenY(node.y + TrialCard446.START_PIN_Y)));
            return;
        }
        int row = port < 0 ? 0 : Math.min(port, TrialModule447.MODULE_COUNT - 1);
        cir.setReturnValue(Double.valueOf(
                canvas.screenY(node.y + TrialCard446.inputPinY(TrialCard446.slotOnRow(row)))));
    }
}
