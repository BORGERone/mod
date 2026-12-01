package dev.settledlands.npc.client;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.npc.VarDataNode453;
import java.util.Locale;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;

/**
 * Build 461: Canvas card renderer + NPC/common context-menu row 20 painter for
 * «Создать блок» ({@link CreateBlockNode461}). Calls {@link PursuitGraphNode272#drawValuePins}
 * directly so the blue variable/entity input pin renders cleanly at {@code (0, 92)}.
 */
public final class CreateBlockCard461 {

    private static final int SELECTED = -1458585;
    private static final int IDLE = -12168601;
    private static final int BODY = -14274756;
    private static final int HEADER = -15658735;
    private static final int LABEL = -3947581;
    private static final int MUTED = -7693400;
    private static final int PORT = -855310;
    private static final int ROW_HOVER = -13416358;
    private static final int ROW_IDLE = -15065049;
    private static final int ICON_BG = 0xFF151B22;
    private static final int ICON_BORDER = 0xFF31443A;

    private CreateBlockCard461() {}

    public static void draw(NpcDialogueGraphScreen screen, GuiGraphics graphics, Node node) {
        if (screen == null || graphics == null || node == null) return;
        NpcGraphCanvas canvas = screen.settledlands$canvas();
        Font font = screen.settledlands$font();
        if (canvas == null || font == null) return;

        int width = NpcGraphCanvas.NODE_W;
        int height = NpcGraphCanvas.NODE_H;
        int accent = CreateBlockNode461.ACCENT_COLOR;
        boolean selected = screen.settledlands$isSelected(node.id);
        int textWidth = width - 16;

        CreateBlockNode461.Parsed parsed = CreateBlockNode461.parsedOrDefault(node);
        ItemStack preview = resolvePreviewStack(parsed.baseBlockId());
        boolean hasIcon = !preview.isEmpty();
        int blockTextX = hasIcon ? 28 : 8;
        int blockMaxW = Math.max(40, width - blockTextX - 8);

        String blockLine = CreateBlockNode461.shortBlockDisplay(parsed.blockSpec);
        String coordLine = parsed.rx + "  " + parsed.ry + "  " + parsed.rz;
        String modeWorld = tr(CreateBlockNode461.modeKey(parsed.mode))
                + (parsed.dimension.isEmpty() ? "" : " · " + TeleportCard424.worldDisplayName(parsed.dimension));

        dev.settledlands.npc.NpcDialogueGraph graph = screen.settledlands$graph();
        int blueId = graph != null ? VarDataNode453.entityInput(graph, node) : -1;
        Node blueSrc = (graph != null && blueId >= 0) ? graph.get(blueId) : null;

        PoseStack pose = graphics.pose();
        pose.pushPose();
        pose.translate(canvas.screenX(node.x), canvas.screenY(node.y), 0.0D);
        pose.scale((float) canvas.zoom, (float) canvas.zoom, 1.0F);
        try {
            graphics.fill(-2, -2, width + 2, height + 2, selected ? SELECTED : IDLE);
            graphics.fill(0, 0, width, height, BODY);
            graphics.fill(0, 0, width, 20, HEADER);
            graphics.fill(0, 19, width, 20, accent);

            String idTag = "#" + node.id;
            int idW = font.width(idTag);
            graphics.drawString(font,
                    clip(font, tr(CreateBlockNode461.TITLE_KEY), textWidth - idW - 6),
                    8, 6, accent, false);
            graphics.drawString(font, idTag, width - 8 - idW, 6, MUTED, false);

            if (hasIcon) {
                graphics.fill(7, 25, 25, 43, ICON_BG);
                graphics.renderOutline(7, 25, 18, 18, ICON_BORDER);
                graphics.renderItem(preview, 8, 26);
                graphics.drawString(font, clip(font, blockLine, blockMaxW),
                        blockTextX, 30, -1, false);
            } else {
                graphics.drawString(font, clip(font, blockLine, textWidth),
                        8, 28, -1, false);
            }

            graphics.drawString(font, clip(font, "XYZ: " + coordLine, textWidth),
                    8, 49, LABEL, false);
            graphics.drawString(font, clip(font, modeWorld, textWidth),
                    8, 63, MUTED, false);

            String hint;
            int hintCol = MUTED;
            if (node.next >= 0) {
                hint = "-> #" + node.next;
            } else if (blueSrc != null) {
                hintCol = 0xFF6FB6FF;
                if (VarDataNode453.isVarDataNode(blueSrc)) {
                    String vn = (blueSrc.pointsName != null && !blueSrc.pointsName.isBlank())
                            ? "%" + blueSrc.pointsName + "%"
                            : "#" + blueSrc.id;
                    hint = "var: " + vn;
                } else {
                    hint = "~ #" + blueSrc.id;
                }
            } else {
                hint = tr("gui.settledlands.createblock.card_hint");
            }
            graphics.drawString(font, clip(font, hint, textWidth - 6), 8, 80, hintCol, false);

            int mid = height / 2;
            graphics.fill(-5, mid - 5, 5, mid + 5, PORT);
            graphics.fill(width - 5, mid - 5, width + 5, mid + 5, PORT);
        } finally {
            pose.popPose();
        }

        PursuitGraphNode272.drawValuePins(screen, graphics, node);
    }

    public static void drawMenuRow(NpcGraphContextMenu menu, GuiGraphics graphics, Font font,
            int mouseX, int mouseY) {
        if (menu == null || graphics == null || font == null) return;
        if (!menu.open || menu.targetNodeId >= 0) return;

        int rowX0 = menu.left + 2;
        int rowX1 = menu.left + menu.width - 10;
        int visible = CreateBlockNode461.MENU_ROW - menu.scrollRow;
        boolean rowVisible = visible >= 0 && visible < CreateBlockNode461.NPC_VISIBLE_ROWS;
        int rowY = menu.top + 20 + visible * 22;
        if (rowVisible && rowY + 22 > menu.top + menu.height - 2) rowVisible = false;

        boolean hot = rowVisible
                && mouseX >= rowX0 && mouseX < rowX1 && mouseY >= rowY && mouseY < rowY + 22;
        graphics.pose().pushPose();
        graphics.pose().translate(0.0D, 0.0D, 600.0D);
        try {
            if (rowVisible) {
                graphics.fill(rowX0, rowY, rowX1, rowY + 22, hot ? ROW_HOVER : ROW_IDLE);
                String text = clip(font, tr(CreateBlockNode461.MENU_LABEL_KEY), rowX1 - rowX0 - 10);
                graphics.drawString(font, text, menu.left + 8, rowY + 7,
                        hot ? -1 : CreateBlockNode461.ACCENT_COLOR, false);
            }

            // Repaint right-side scrollbar track/thumb calibrated to 21 total NPC/common items (maxScroll=16)
            int trackX = menu.left + menu.width - 8;
            int trackY = menu.top + 22;
            int trackH = menu.height - 24;
            if (trackH > 0) {
                graphics.fill(trackX, trackY, trackX + 6, trackY + trackH, -14800581);
                int thumbH = Math.max(16, trackH * CreateBlockNode461.NPC_VISIBLE_ROWS
                        / CreateBlockNode461.NPC_MENU_ITEMS);
                int maxScroll = Math.max(1, CreateBlockNode461.NPC_MAX_SCROLL);
                int clampedScroll = Math.max(0, Math.min(maxScroll, menu.scrollRow));
                int thumbY = trackY + (trackH - thumbH) * clampedScroll / maxScroll;
                boolean thumbHot = mouseX >= trackX && mouseX <= trackX + 6
                        && mouseY >= thumbY && mouseY <= thumbY + thumbH;
                graphics.fill(trackX, thumbY, trackX + 6, thumbY + thumbH,
                        thumbHot ? -7035976 : -10193781);
            }
        } finally {
            graphics.pose().popPose();
        }
    }

    public static ItemStack resolvePreviewStack(String baseBlockId) {
        if (baseBlockId == null || baseBlockId.isBlank() || baseBlockId.indexOf('%') >= 0) {
            return ItemStack.EMPTY;
        }
        String clean = CreateBlockNode461.normalizeBlockIdOnly(baseBlockId).toLowerCase(Locale.ROOT);
        ResourceLocation rl = ResourceLocation.tryParse(clean);
        if (rl == null) {
            return ItemStack.EMPTY;
        }
        Block block = BuiltInRegistries.BLOCK.get(rl);
        ResourceLocation actual = block != null ? BuiltInRegistries.BLOCK.getKey(block) : null;
        if (block == null || !rl.equals(actual)) {
            return ItemStack.EMPTY;
        }
        return new ItemStack(block);
    }

    private static String tr(String key) {
        return Component.translatable(key).getString();
    }

    private static String clip(Font font, String text, int width) {
        if (font == null || text == null) return "";
        if (width <= 0 || font.width(text) <= width) return text;
        String ell = "\u2026";
        int ew = font.width(ell);
        String out = font.plainSubstrByWidth(text, Math.max(0, width - ew));
        while (!out.isEmpty() && font.width(out) + ew > width) {
            out = out.substring(0, out.length() - 1);
        }
        return out + ell;
    }
}
