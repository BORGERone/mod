package dev.settledlands.npc.client;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.npc.RedstoneNode469;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.network.chat.Component;

/**
 * Build 469/471: inspector sidebar of the «Редстоун сигнал» node - the direction dropdown
 * («принимающий» / «отдающий») and the mode dropdown («импульс» / «непрерывный»), each row
 * carrying its explanation as a hover hint, plus the stock unlink / delete pair.
 *
 * <p>Every callback is made here, so {@code RedstoneInspectorMixin469} carries no synthetic lambda
 * of its own (the rule {@code check_mixin_class.py} enforces).</p>
 */
public final class RedstoneInspector469 {

    public interface Host {
        void settledlands$remember469();
        void settledlands$changed469();
        void settledlands$widgets469();
        void settledlands$propertyChange469(Runnable action);
        void settledlands$label469(String key, int x, int y);
        Button settledlands$button469(String key, int x, int y, int width, int height, Runnable action);
        void settledlands$addDropdown469(NpcUi.NpcDropdown dropdown);
        int settledlands$incomingIfSection469(Node node, int x, int y, int width);
        NpcDialogueGraphScreen settledlands$screen469();
        void settledlands$setBuildingInspector469(boolean building);
        void settledlands$deleteNode469(int nodeId);
    }

    private RedstoneInspector469() {}

    public static int build(
            NpcDialogueGraph graph,
            Node node,
            int inspectorX,
            int inspectorY,
            int inspectorW,
            int inspectorH,
            int sidebarScroll,
            List<AbstractWidget> inspectorWidgets,
            Host host) {
        if (node == null || host == null) return 0;

        int x = inspectorX + 8;
        int width = Math.max(40, inspectorW - 16);
        int y = inspectorY + 24 - sidebarScroll;
        int startIndex = inspectorWidgets.size();

        String mode = RedstoneNode469.mode(node);
        String dir = RedstoneNode469.direction(node);
        NpcDialogueGraphScreen screen = host.settledlands$screen469();

        host.settledlands$setBuildingInspector469(true);
        try {
            host.settledlands$label469(RedstoneNode469.TITLE_KEY, x, y);
            y += 16;

            // Build 471: «принимающий» / «отдающий» - what the node does with redstone.
            host.settledlands$label469(RedstoneNode469.DIRECTION_LABEL_KEY, x, y);
            y += 11;
            NpcUi.NpcDropdown dirDrop = NpcUi.dropdown(
                    x, y, width,
                    directionDropdownEntries(),
                    RedstoneNode469.directionIndex(dir),
                    picked -> host.settledlands$propertyChange469(
                            () -> RedstoneNode469.setDirection(node,
                                    RedstoneNode469.directionByIndex(picked))));
            DropdownTips471.attach(dirDrop, directionDropdownTips());
            host.settledlands$addDropdown469(dirDrop);
            y += 26;

            host.settledlands$label469(RedstoneNode469.MODE_LABEL_KEY, x, y);
            y += 11;
            NpcUi.NpcDropdown modeDrop = NpcUi.dropdown(
                    x, y, width,
                    modeDropdownEntries(),
                    RedstoneNode469.modeIndex(mode),
                    picked -> host.settledlands$propertyChange469(
                            () -> RedstoneNode469.setMode(node, RedstoneNode469.modeByIndex(picked))));
            // Build 471: the «Срабатывает один раз...» text is a hover hint on the row now, not a label.
            DropdownTips471.attach(modeDrop, modeDropdownTips(dir));
            host.settledlands$addDropdown469(modeDrop);
            y += 26;

            int half = (width - 4) / 2;
            host.settledlands$button469("gui.settledlands.graph.unlink", x, y, half, 16,
                    TeleportCard424.unlinkAction(screen, graph, node.id));
            host.settledlands$button469("gui.settledlands.graph.delete",
                    x + half + 4, y, width - half - 4, 16,
                    () -> host.settledlands$deleteNode469(node.id));
            y += 22;
        } finally {
            host.settledlands$setBuildingInspector469(false);
        }

        int topBound = inspectorY + 22;
        int bottomBound = inspectorY + inspectorH - 4;
        for (int i = startIndex; i < inspectorWidgets.size(); i++) {
            AbstractWidget w = inspectorWidgets.get(i);
            w.visible = w.getY() >= topBound && w.getY() + w.getHeight() <= bottomBound;
        }
        return y + sidebarScroll - (inspectorY + 24);
    }

    public static List<Component> modeDropdownEntries() {
        List<Component> out = new ArrayList<>(RedstoneNode469.MODES.length);
        for (String m : RedstoneNode469.MODES) {
            out.add(Component.translatable(RedstoneNode469.modeKey(m)));
        }
        return out;
    }

    /** Build 471: one hover hint per mode, worded for the direction the node is set to. */
    public static List<Component> modeDropdownTips(String direction) {
        boolean emit = RedstoneNode469.DIR_EMIT.equals(RedstoneNode469.normalizeDirection(direction));
        List<Component> out = new ArrayList<>(RedstoneNode469.MODES.length);
        for (String m : RedstoneNode469.MODES) {
            String key = (emit ? "gui.settledlands.redstone.emithint_" : "gui.settledlands.redstone.hint_")
                    + RedstoneNode469.normalizeMode(m);
            out.add(Component.translatable(key));
        }
        return out;
    }

    public static List<Component> directionDropdownEntries() {
        List<Component> out = new ArrayList<>(RedstoneNode469.DIRECTIONS.length);
        for (String d : RedstoneNode469.DIRECTIONS) {
            out.add(Component.translatable(RedstoneNode469.directionKey(d)));
        }
        return out;
    }

    public static List<Component> directionDropdownTips() {
        List<Component> out = new ArrayList<>(RedstoneNode469.DIRECTIONS.length);
        for (String d : RedstoneNode469.DIRECTIONS) {
            out.add(Component.translatable(RedstoneNode469.directionHintKey(d)));
        }
        return out;
    }
}
