package dev.settledlands.npc.client;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.npc.RedstoneNode469;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.network.chat.Component;

/**
 * Build 469/471: canvas card of the «Редстоун сигнал» node - a <b>red</b> card with a <b>white</b>
 * output port, the colours the author asked for. The card shows the direction («принимающий» /
 * «отдающий»), the mode («импульс» / «непрерывный») and where the white output wire goes. The long
 * explanation of each mode is a hover hint on the inspector dropdown row, not a line on the card.
 *
 * <p>The output square is the stock 10x10 port at {@code (width - 5, mid)}, so the white-port pass of
 * build 302 ({@code NpcWhitePorts302}) paints it white as well; the input square is deliberately 8x8
 * and red, so a source is told apart from a step at a glance.</p>
 */
public final class RedstoneCard469 {

    private static final int SELECTED = -1458585;
    private static final int IDLE = -12168601;
    private static final int BODY = -14274756;
    private static final int HEADER = -15658735;
    private static final int LABEL = -3947581;
    private static final int MUTED = -7693400;
    private static final int WHITE = PursuitGraphNode272.COL_PORT_WHITE;

    private RedstoneCard469() {}

    public static void draw(NpcDialogueGraphScreen screen, GuiGraphics graphics, Node node) {
        if (screen == null || graphics == null || node == null) return;
        NpcGraphCanvas canvas = screen.settledlands$canvas();
        Font font = screen.settledlands$font();
        if (canvas == null || font == null) return;

        int width = NpcGraphCanvas.NODE_W;
        int height = NpcGraphCanvas.NODE_H;
        int accent = RedstoneNode469.ACCENT_COLOR;
        boolean selected = screen.settledlands$isSelected(node.id);
        int textWidth = width - 16;
        String mode = RedstoneNode469.mode(node);

        NpcDialogueGraph graph = screen.settledlands$graph();
        Node target = (graph != null && node.next >= 0) ? graph.get(node.next) : null;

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
                    clip(font, tr(RedstoneNode469.TITLE_KEY), textWidth - idW - 6),
                    8, 6, accent, false);
            graphics.drawString(font, idTag, width - 8 - idW, 6, MUTED, false);

            // Build 471: the direction is the first thing to read - does the block listen or emit?
            String dir = RedstoneNode469.direction(node);
            boolean emit = RedstoneNode469.isEmit(node);
            graphics.drawString(font,
                    clip(font, tr(RedstoneNode469.DIRECTION_LABEL_KEY) + ": "
                            + tr(RedstoneNode469.directionKey(dir)), textWidth),
                    8, 30, emit ? LABEL : MUTED, false);

            graphics.drawString(font,
                    clip(font, tr(RedstoneNode469.MODE_LABEL_KEY) + ": " + tr(RedstoneNode469.modeKey(mode)),
                            textWidth),
                    8, 46, LABEL, false);

            graphics.fill(8, 62, width - 8, 63, 0xFF283444);

            String link;
            int linkCol;
            if (target != null) {
                link = "\u2192 #" + target.id;
                linkCol = WHITE;
            } else {
                link = tr("gui.settledlands.redstone.card_unlinked");
                linkCol = MUTED;
            }
            graphics.drawString(font, clip(font, link, textWidth - 6), 8, 72, linkCol, false);

            int mid = height / 2;
            // Input: an 8x8 red square (not the stock port geometry, so it stays red).
            graphics.fill(-4, mid - 4, 4, mid + 4, accent);
            // Output: the stock 10x10 white port - the white signal the author asked for.
            graphics.fill(width - 5, mid - 5, width + 5, mid + 5, WHITE);
        } finally {
            pose.popPose();
        }

        PursuitGraphNode272.drawValuePins(screen, graphics, node);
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
