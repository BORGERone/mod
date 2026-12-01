package dev.settledlands.npc.client;

import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.npc.TeleportNode424;
import dev.settledlands.npc.VarDataNode453;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.network.chat.Component;

/**
 * Build 461: Inspector sidebar builder + callback factories for «Создать блок»
 * ({@link CreateBlockNode461}). Keeping lambdas here keeps {@code CreateBlockInspectorMixin461}
 * free of synthetic lambda methods (clean against {@code check_mixin_class.py}).
 */
public final class CreateBlockInspector461 {

    public interface Host {
        void settledlands$remember461();
        void settledlands$changed461();
        void settledlands$widgets461();
        void settledlands$propertyChange461(Runnable action);
        void settledlands$label461(String key, int x, int y);
        EditBox settledlands$textBox461(String value, int maxLen, int x, int y,
                int width, int height, Consumer<String> onChange);
        Button settledlands$button461(String key, int x, int y, int width, int height,
                Runnable action);
        void settledlands$addDropdown461(NpcUi.NpcDropdown dropdown);
        int settledlands$incomingIfSection461(Node node, int x, int y, int width);
        NpcDialogueGraphScreen settledlands$screen461();
        void settledlands$setBuildingInspector461(boolean building);
        void settledlands$deleteNode461(int nodeId);
    }

    private CreateBlockInspector461() {}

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

        CreateBlockNode461.Parsed parsed = CreateBlockNode461.parsedOrDefault(node);
        NpcDialogueGraphScreen screen = host.settledlands$screen461();

        host.settledlands$setBuildingInspector461(true);
        try {
            host.settledlands$label461(CreateBlockNode461.TITLE_KEY, x, y);
            y += 14;

            // Block ID / state spec + catalog picker button
            host.settledlands$label461("gui.settledlands.createblock.block_id", x, y);
            y += 11;

            int pickBtnW = Math.min(72, Math.max(46, width * 36 / 100));
            int blockBoxW = Math.max(40, width - pickBtnW - 4);
            EditBox blockBox = host.settledlands$textBox461(
                    CreateBlockNode461.rawBlockSpec(node),
                    CreateBlockNode461.MAX_BLOCK_LEN,
                    x, y, blockBoxW, 20,
                    val -> CreateBlockNode461.setBlockSpec(node, val));
            blockBox.setHint(Component.literal("minecraft:stone"));
            blockBox.setFilter(CreateBlockNode461::isBlockInputValid);

            host.settledlands$button461("gui.settledlands.createblock.btn_pick",
                    x + blockBoxW + 4, y, pickBtnW, 20,
                    () -> {
                        Minecraft mc = Minecraft.getInstance();
                        if (mc == null) return;
                        mc.setScreen(new CreateBlockPickerScreen461(
                                screen, node, CreateBlockNode461.rawBlockSpec(node),
                                pickedId -> {
                                    host.settledlands$remember461();
                                    CreateBlockNode461.setBlockSpec(node, pickedId);
                                    host.settledlands$changed461();
                                }));
                    });
            y += 24;

            // Placement mode dropdown
            host.settledlands$label461("gui.settledlands.createblock.mode_label", x, y);
            y += 11;
            NpcUi.NpcDropdown modeDrop = NpcUi.dropdown(
                    x, y, width,
                    modeDropdownEntries(),
                    CreateBlockNode461.modeIndex(parsed.mode),
                    picked -> host.settledlands$propertyChange461(
                            () -> CreateBlockNode461.setMode(
                                    node, CreateBlockNode461.modeByIndex(picked))));
            host.settledlands$addDropdown461(modeDrop);
            y += 24;

            // World / dimension dropdown
            host.settledlands$label461("gui.settledlands.createblock.world", x, y);
            y += 11;
            String currentDim = parsed.dimension;
            String customDim = TeleportNode424.worldIndexForId(currentDim) < 0 ? currentDim : null;
            NpcUi.NpcDropdown dimDrop = NpcUi.dropdown(
                    x, y, width,
                    TrialControlCard446.worldDropdownEntries(currentDim),
                    CreateBlockNode461.dimensionIndex(currentDim),
                    picked -> {
                        if (picked == 0) {
                            host.settledlands$propertyChange461(
                                    () -> CreateBlockNode461.setDimension(node, ""));
                        } else if (picked > 0 && picked <= TeleportNode424.worldCount()) {
                            host.settledlands$propertyChange461(
                                    () -> CreateBlockNode461.setDimension(
                                            node, TeleportNode424.worldId(picked - 1)));
                        } else if (customDim != null && !customDim.isBlank()) {
                            host.settledlands$propertyChange461(
                                    () -> CreateBlockNode461.setDimension(node, customDim));
                        }
                    });
            host.settledlands$addDropdown461(dimDrop);
            y += 24;

            // Coordinates X / Y / Z (~ = relative, numbers = absolute, %var% = dynamic)
            host.settledlands$label461("gui.settledlands.createblock.coords_hint", x, y);
            y += 12;

            int labelW = 16;
            int boxX = x + labelW;
            int boxW = Math.max(30, width - labelW);

            host.settledlands$label461("gui.settledlands.teleport.x", x, y + 6);
            EditBox xBox = host.settledlands$textBox461(CreateBlockNode461.rawX(node),
                    CreateBlockNode461.MAX_COORD_LEN, boxX, y, boxW, 20,
                    val -> CreateBlockNode461.setX(node, val));
            xBox.setHint(Component.literal("~"));
            xBox.setFilter(CreateBlockNode461::isCoordInputValid);
            y += 24;

            host.settledlands$label461("gui.settledlands.teleport.y", x, y + 6);
            EditBox yBox = host.settledlands$textBox461(CreateBlockNode461.rawY(node),
                    CreateBlockNode461.MAX_COORD_LEN, boxX, y, boxW, 20,
                    val -> CreateBlockNode461.setY(node, val));
            yBox.setHint(Component.literal("~1"));
            yBox.setFilter(CreateBlockNode461::isCoordInputValid);
            y += 24;

            host.settledlands$label461("gui.settledlands.teleport.z", x, y + 6);
            EditBox zBox = host.settledlands$textBox461(CreateBlockNode461.rawZ(node),
                    CreateBlockNode461.MAX_COORD_LEN, boxX, y, boxW, 20,
                    val -> CreateBlockNode461.setZ(node, val));
            zBox.setHint(Component.literal("~"));
            zBox.setFilter(CreateBlockNode461::isCoordInputValid);
            y += 24;

            host.settledlands$button461("gui.settledlands.createblock.btn_here",
                    x, y, width, 16,
                    () -> {
                        host.settledlands$propertyChange461(() -> CreateBlockNode461.resetCoords(node));
                        host.settledlands$widgets461();
                    });
            y += 22;

            // Blue input status (VarData %var% or entity anchor from Check/Damage/Door/Chest/Trial)
            int blueId = graph != null ? VarDataNode453.entityInput(graph, node) : -1;
            Node blueSrc = (graph != null && blueId >= 0) ? graph.get(blueId) : null;
            if (blueSrc != null) {
                if (VarDataNode453.isVarDataNode(blueSrc)) {
                    String vn = (blueSrc.pointsName != null && !blueSrc.pointsName.isBlank())
                            ? blueSrc.pointsName : String.valueOf(blueSrc.varValue);
                    String txt = Component.translatable("gui.settledlands.var453.blue_text_linked",
                            blueSrc.id, vn).getString();
                    host.settledlands$label461(txt, x, y);
                    y += 11;
                    String tokenHint = (blueSrc.pointsName != null
                            && !blueSrc.pointsName.isBlank()
                            && !"var".equals(blueSrc.pointsName))
                            ? ("%" + blueSrc.pointsName + "%, %var%")
                            : "%var%";
                    host.settledlands$label461(tokenHint, x, y);
                    y += 11;
                } else {
                    String txt = Component.translatable("gui.settledlands.createblock.blue_entity",
                            blueSrc.id).getString();
                    host.settledlands$label461(txt, x, y);
                    y += 12;
                }
                host.settledlands$button461("gui.settledlands.var453.btn_unlink_blue",
                        x, y, width, 16, () -> {
                            host.settledlands$remember461();
                            VarDataNode453.setEntityInput(node, -1);
                            WireHover453.invalidateCache();
                            host.settledlands$changed461();
                            host.settledlands$widgets461();
                        });
                y += 20;
            }

            y = host.settledlands$incomingIfSection461(node, x, y, width);
            y += 4;

            int half = (width - 4) / 2;
            host.settledlands$button461("gui.settledlands.graph.unlink", x, y, half, 16,
                    TeleportCard424.unlinkAction(screen, graph, node.id));
            host.settledlands$button461("gui.settledlands.graph.delete",
                    x + half + 4, y, width - half - 4, 16,
                    () -> host.settledlands$deleteNode461(node.id));
            y += 22;
        } finally {
            host.settledlands$setBuildingInspector461(false);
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
        List<Component> out = new ArrayList<>(CreateBlockNode461.MODES.length);
        for (String m : CreateBlockNode461.MODES) {
            out.add(Component.translatable(CreateBlockNode461.modeKey(m)));
        }
        return out;
    }
}
