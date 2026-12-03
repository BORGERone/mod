package dev.settledlands.trial;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusPass354;
import dev.settledlands.npc.RadiusZone456;
import net.minecraft.server.level.ServerLevel;

/**
 * Build 472: the ring of the Trial Spawner's white activation card, and the two controls the author
 * asked for on it - «Отображение радиуса» and «Круглый / Квадратный».
 *
 * <p>There is one source of truth in both cases:</p>
 * <ul>
 *   <li>a «В радиусе» (or «Цель») wired into the card keeps its own visibility flag and its own shape,
 *       and the ring the pass already draws for that node is the ring these controls edit;</li>
 *   <li>with nothing wired in, the flags live on the card's own payload and this draws the ring
 *       around the spawner at the card's «Радиус спавна».</li>
 * </ul>
 *
 * <p>So the controls are never a second, competing ring: exactly one ring is drawn, and the inspector
 * always edits the node that owns it. No client classes are referenced, so headless probes run.</p>
 */
public final class TrialRadius472 {

    private TrialRadius472() {}

    /** The radius module of this graph, or null when the graph has no spawner card. */
    public static NpcDialogueGraph.Node activationModule(NpcDialogueGraph graph) {
        if (graph == null || graph.nodes == null) return null;
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(graph);
        if (hub == null) return null;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (TrialModule447.slotOf(node) == TrialModule447.SLOT_RADIUS) return node;
        }
        return null;
    }

    /** The node that owns the ring: the wired radius source, else the activation card itself. */
    public static NpcDialogueGraph.Node owner(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        if (module == null || TrialModule447.slotOf(module) != TrialModule447.SLOT_RADIUS) return null;
        NpcDialogueGraph.Node src = TrialModule447.radiusSource(graph, module);
        return src != null ? src : module;
    }

    public static boolean isWired(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        return TrialModule447.radiusSource(graph, module) != null;
    }

    // ---- the two controls ----------------------------------------------------

    public static boolean shown(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        if (module == null) return false;
        NpcDialogueGraph.Node src = TrialModule447.radiusSource(graph, module);
        if (src != null) return RadiusPass354.visible(src);
        return TrialModule447.readRadius(module).showRing;
    }

    public static void setShown(NpcDialogueGraph graph, NpcDialogueGraph.Node module, boolean on) {
        if (module == null) return;
        NpcDialogueGraph.Node src = TrialModule447.radiusSource(graph, module);
        if (src != null) {
            RadiusPass354.setVisible(src, on);
            return;
        }
        TrialModule447.setRingShown(module, on);
    }

    public static boolean square(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        if (module == null) return false;
        NpcDialogueGraph.Node src = TrialModule447.radiusSource(graph, module);
        if (src != null) return RadiusZone456.isSquare(src);
        return TrialModule447.readRadius(module).square;
    }

    public static void setSquare(NpcDialogueGraph graph, NpcDialogueGraph.Node module, boolean sq) {
        if (module == null) return;
        NpcDialogueGraph.Node src = TrialModule447.radiusSource(graph, module);
        if (src != null) {
            RadiusZone456.setSquare(src, sq);
            return;
        }
        TrialModule447.setRingSquare(module, sq);
    }

    /** The radius the card's own ring is drawn at, clamped the way every ring is. */
    public static int ringRadius(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        if (module == null) return 1;
        NpcDialogueGraph.Node src = TrialModule447.radiusSource(graph, module);
        int value = src != null
                ? RadiusPass354.radius(src)
                : TrialModule447.readRadius(module).spawnRange;
        return Math.max(1, Math.min(64, value));
    }

    /** True when the card itself must draw a ring - it is switched on and nothing is wired into it. */
    public static boolean drawsOwnRing(NpcDialogueGraph graph, NpcDialogueGraph.Node module) {
        return module != null
                && TrialModule447.slotOf(module) == TrialModule447.SLOT_RADIUS
                && !isWired(graph, module)
                && TrialModule447.readRadius(module).showRing;
    }

    /** Used by the tick pass to decide whether this spawner has anything to draw at all. */
    public static boolean hasVisibleActivationRing(NpcDialogueGraph graph) {
        return drawsOwnRing(graph, activationModule(graph));
    }

    /**
     * Draws the card's own ring around the spawner. When a «В радиусе» is wired in this does nothing:
     * the pass has already drawn that node's ring, with its own shape and height.
     */
    public static void drawActivationRing(ServerLevel level, double centerX, double centerY,
            double centerZ, NpcDialogueGraph graph, long now) {
        if (level == null || graph == null) return;
        NpcDialogueGraph.Node module = activationModule(graph);
        if (!drawsOwnRing(graph, module)) return;
        int r = ringRadius(graph, module);
        int height = RadiusZone456.getHeight(module);
        if (TrialModule447.readRadius(module).square) {
            RadiusZone456.drawSquareOutline(level, centerX, centerY, centerZ, r, now, height);
        } else {
            RadiusZone456.drawCircleOutline(level, centerX, centerY, centerZ, r, now, height);
        }
    }
}
