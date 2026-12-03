package dev.settledlands.trial;

import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneNode469;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;

/**
 * Build 471: the white activation input of the Trial Spawner card accepts a «Редстоун сигнал» node.
 *
 * <p>The author's wiring is: redstone reaches the block, the redstone node fires its impulse, the
 * impulse runs into the spawner's white input, and the wave starts. Before this build every wire into
 * the hub card was refused, which is why the connection could not be made at all.</p>
 *
 * <p>Two endpoints are accepted, because both are «the white node» on screen:</p>
 * <ul>
 *   <li>the white input pin on the hub card itself - the chain walks into the hub and this starts the
 *       wave;</li>
 *   <li>the white activation module card - the chain walks into the module, its config is applied as
 *       usual and the wave is started right after.</li>
 * </ul>
 *
 * <p>A «В радиусе» wired into the same input keeps its build-469 meaning (it sets both ranges); the
 * two uses do not collide, because a radius node carries a value and a redstone node carries an
 * event.</p>
 */
public final class TrialActivation471 {

    private TrialActivation471() {}

    /**
     * Build 472: the «Редстоун сигнал» node wired into this spawner's white activation input, or null.
     * The card, the pin and the wire all read this, so the connection is visible where it belongs.
     */
    public static NpcDialogueGraph.Node redstoneIntoHub(NpcDialogueGraph graph,
            NpcDialogueGraph.Node hub) {
        if (graph == null || graph.nodes == null || !isHubArrival(hub)) return null;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (node != null && node.id != hub.id && node.next == hub.id
                    && RedstoneNode469.isRedstoneNode(node)) {
                return node;
            }
        }
        return null;
    }

    public static boolean hasRedstoneActivation(NpcDialogueGraph graph, NpcDialogueGraph.Node hub) {
        return redstoneIntoHub(graph, hub) != null;
    }

    /** True when the chain has walked into the Trial Spawner hub card. */
    public static boolean isHubArrival(NpcDialogueGraph.Node node) {
        return TrialGraph446.isTrialNode(node);
    }

    /**
     * Starts a wave at the block the chain is running for.
     *
     * @return true when the spawner was told to start
     */
    public static boolean startWaveFromChain(ServerPlayer player, NpcDialogueGraph.Node hub,
            BlockTalk358.Where where) {
        if (!isHubArrival(hub) || where == null) return false;
        ServerLevel level = where.level();
        if (level == null || level.isClientSide) return false;
        BlockPos pos = new BlockPos(where.x(), where.y(), where.z());
        try {
            return TrialSpawnerBridge446.startWave(level, pos, player);
        } catch (Throwable failure) {
            TrialGraph446.fail(failure);
            return false;
        }
    }

    /**
     * True when the activation module is fed by a redstone node, so its signal means «spawn now»
     * rather than only «here is the radius».
     */
    public static boolean fedByRedstone(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        if (TrialModule447.slotOf(module) != TrialModule447.SLOT_RADIUS) return false;
        List<TrialModule447.IncomingRef> refs = TrialModule447.incomingSources(graph, module);
        for (int i = 0; i < refs.size(); i++) {
            NpcDialogueGraph.Node src = refs.get(i).source;
            if (src != null && RedstoneNode469.isRedstoneNode(src) && !RedstoneNode469.isEmit(src)) {
                return true;
            }
        }
        return false;
    }

    /** Starts the wave for a redstone-fed activation module, using the origin the chain runs for. */
    public static boolean startWaveForModule(ServerLevel fallbackLevel, NpcDialogueGraph graph,
            NpcDialogueGraph.Node module, ServerPlayer player) {
        if (!fedByRedstone(graph, module)) return false;
        ServerLevel level = TrialControlActions446.currentOriginLevel();
        BlockPos pos = TrialControlActions446.currentOriginPos();
        if (level == null || pos == null) {
            level = fallbackLevel;
            pos = null;
        }
        if (level == null || pos == null || level.isClientSide) return false;
        try {
            return TrialSpawnerBridge446.startWave(level, pos, player);
        } catch (Throwable failure) {
            TrialGraph446.fail(failure);
            return false;
        }
    }
}
