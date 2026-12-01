package dev.settledlands.mixin;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.door.DoorGraph382;
import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.VarDataNode453;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 461: wires «Создать блок» ({@link CreateBlockNode461}) nodes sequentially via
 * {@code next} / {@code falseNext} / {@code randomBranches} instead of collapsing them into
 * {@code Node#triggers}. Zero synthetic lambdas.
 */
@Mixin(targets = "dev.settledlands.npc.NpcDialogueGraph", remap = false)
public abstract class CreateBlockWiringMixin461 {

    private static final int STATS_TYPE = 16;

    @Inject(method = "connect(III)Z", at = @At("HEAD"), cancellable = true, remap = false)
    private void settledlands$connectCreateBlock461(int fromId, int toId, int port,
            CallbackInfoReturnable<Boolean> cir) {
        if (fromId == toId) return;
        NpcDialogueGraph graph = (NpcDialogueGraph) (Object) this;
        NpcDialogueGraph.Node from = graph.get(fromId);
        NpcDialogueGraph.Node to = graph.get(toId);
        if (from == null || to == null) return;
        if (from.special != 0 || to.special != 0) return;
        if (from.type == STATS_TYPE || to.type == STATS_TYPE) return;

        boolean toCreateBlock = CreateBlockNode461.isCreateBlockNode(to);
        boolean fromCreateBlock = CreateBlockNode461.isCreateBlockNode(from);
        if (!toCreateBlock && !fromCreateBlock) return;

        // Orange/VarData rules stay under VarGraphIoMixin453
        if (port < 0 || VarDataNode453.isVarDataNode(from) || VarDataNode453.isVarDataNode(to)) {
            return;
        }
        // Only LINE (0) can lead into BUTTON (1)
        if (fromCreateBlock && to.type == NpcDialogueGraph.BUTTON) {
            cir.setReturnValue(Boolean.FALSE);
            return;
        }
        // Cannot execute into hub cards
        if (DoorGraph382.isDoorNode(to) || ChestGraph396.isChestNode(to)) {
            cir.setReturnValue(Boolean.FALSE);
            return;
        }
        // Defer Trial Module / Trial card rules cleanly to TrialControlWiringMixin446
        if (TrialModule447.isModuleNode(from) || TrialGraph446.isTrialNode(to)
                || (TrialModule447.isModuleNode(to) && !TrialModule447.supportsConditionalInput(to))) {
            return;
        }

        if (from.type == NpcDialogueGraph.IF || from.type == 40 || from.type == 50
                || TrialGraph446.isTrialNode(from)) {
            if (port == 1) {
                from.falseNext = toId;
            } else {
                from.next = toId;
            }
            if (TrialModule447.supportsConditionalInput(to)) {
                TrialModule447.syncCardConfig(graph);
            }
            cir.setReturnValue(Boolean.TRUE);
            return;
        }
        if (from.type == NpcDialogueGraph.RANDOM) {
            int branch = Math.max(0, port);
            if (from.randomBranches == null) {
                cir.setReturnValue(Boolean.FALSE);
                return;
            }
            while (from.randomBranches.size() <= branch) {
                from.randomBranches.add(-1);
            }
            from.randomBranches.set(branch, toId);
            cir.setReturnValue(Boolean.TRUE);
            return;
        }
        from.next = toId;
        cir.setReturnValue(Boolean.TRUE);
    }
}
