package dev.settledlands.trial;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneNode469;

/**
 * Build 473: the white activation input of the Trial Spawner accepts <b>every white wire</b>, not just
 * the «Редстоун сигнал» node.
 *
 * <p>Build 471 opened that input for redstone alone. The author then tried to put a «Триггер» between
 * the redstone node and the spawner and the wire was refused - so the input is now open to any node
 * the editor lets a white wire start from. A white wire is the stock execution wire ({@code next}),
 * the one the stock port hit test offers for every non-special node; the coloured wires (blue value,
 * orange variable, amber second chain, green start-wave and the module colours) keep their own rules
 * and their own endpoints.</p>
 *
 * <p>Three kinds of node are still not a white source for this input:</p>
 * <ul>
 *   <li>a module card - it belongs to one of the eight slots and is wired by its own colour;</li>
 *   <li>the spawner card itself - its outputs are wave events, not the next step of a chain;</li>
 *   <li>a stats node or any special node - the editor does not offer a white port on them at all.</li>
 * </ul>
 *
 * <p>Whatever the source, the chain still walks into the hub and {@code BlockTrigger351} starts the
 * wave there, so a trigger, an If, a timer or a redstone node all reach the spawner the same way.</p>
 */
public final class TrialActivation473 {

    /** The stats card type, which carries no white ports. */
    private static final int STATS_TYPE = 16;

    private TrialActivation473() {}

    /** True when this node's output is a white execution wire the activation input accepts. */
    public static boolean isWhiteSource(NpcDialogueGraph.Node node) {
        if (node == null || node.special != 0) return false;
        if (node.type == STATS_TYPE) return false;
        if (TrialGraph446.isTrialNode(node)) return false;
        if (TrialModule447.isModuleNode(node)) return false;
        return true;
    }

    /** True when a white wire may run from {@code from} into the spawner card {@code to}. */
    public static boolean accepts(NpcDialogueGraph.Node from, NpcDialogueGraph.Node to) {
        return from != null && to != null && from.id != to.id
                && isWhiteSource(from) && TrialGraph446.isTrialNode(to);
    }

    /**
     * The node wired into this spawner's white activation input, or null. When several white wires
     * reach it, the redstone one is reported first so the card keeps naming the signal the author
     * built it around; otherwise the first white source in graph order is used.
     */
    public static NpcDialogueGraph.Node whiteIntoHub(NpcDialogueGraph graph,
            NpcDialogueGraph.Node hub) {
        if (graph == null || graph.nodes == null || !TrialGraph446.isTrialNode(hub)) return null;
        NpcDialogueGraph.Node first = null;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (node == null || node.id == hub.id || node.next != hub.id) continue;
            if (!isWhiteSource(node)) continue;
            if (RedstoneNode469.isRedstoneNode(node)) return node;
            if (first == null) first = node;
        }
        return first;
    }

    /** True when any white wire reaches the activation input, so the white pin is lit. */
    public static boolean hasWhiteActivation(NpcDialogueGraph graph, NpcDialogueGraph.Node hub) {
        return whiteIntoHub(graph, hub) != null;
    }
}
