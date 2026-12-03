package dev.settledlands.mixin;

import dev.settledlands.npc.NpcDialogueGraph;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 471: removes the «Условие If (сзади ноды)» section from every inspector.
 *
 * <p>The section is one stock helper, {@code NpcDialogueGraphScreen#incomingIfSection}, which every
 * card inspector (teleport, loot pool, trial control, create block, redstone, ...) calls through a
 * shadow. Returning the untouched {@code y} at its head makes it draw nothing and take no vertical
 * space, so the rest of each inspector closes up by itself and no caller has to change.</p>
 *
 * <p>The wires it used to list are still there and still work - the incoming If section was a
 * convenience list, not the connection itself. Zero lambdas.</p>
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class IfSectionRemoveMixin471 {

    @Inject(method = "incomingIfSection(Ldev/settledlands/npc/NpcDialogueGraph$Node;III)I",
            at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$dropIncomingIfSection471(NpcDialogueGraph.Node node, int x, int y,
            int width, CallbackInfoReturnable<Integer> cir) {
        cir.setReturnValue(Integer.valueOf(y));
    }
}
