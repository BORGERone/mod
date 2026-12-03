package dev.settledlands.npc.client;

import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.network.chat.Component;

/**
 * Build 471: per-row hover hints for the stock {@code NpcUi.NpcDropdown} popup.
 *
 * <p>The stock dropdown draws its rows but says nothing about them. This holds one hint per entry
 * beside the dropdown (weakly, so a closed inspector leaves nothing behind) and draws the hint of the
 * row under the cursor as a normal tooltip. The geometry mirrors the stock popup exactly: the list
 * opens directly under the widget, is at least 90px wide, shows at most 7 rows of 14px and is offset
 * by the popup scroll.</p>
 *
 * <p>All the work lives here so {@code DropdownTipMixin471} carries no synthetic lambda of its own.</p>
 */
public final class DropdownTips471 {

    /** Stock popup geometry, read off {@code NpcUi$NpcDropdown#renderPopup}. */
    public static final int ROW_HEIGHT = 14;
    public static final int MAX_VISIBLE = 7;
    public static final int MIN_WIDTH = 90;

    private static final Map<Object, List<Component>> TIPS =
            Collections.synchronizedMap(new WeakHashMap<>());

    private DropdownTips471() {}

    /** Gives a dropdown one hint per entry; a null or empty list clears them. */
    public static void attach(Object dropdown, List<Component> tips) {
        if (dropdown == null) return;
        if (tips == null || tips.isEmpty()) {
            TIPS.remove(dropdown);
            return;
        }
        TIPS.put(dropdown, tips);
    }

    public static List<Component> tipsOf(Object dropdown) {
        return dropdown == null ? null : TIPS.get(dropdown);
    }

    public static boolean hasTips(Object dropdown) {
        return tipsOf(dropdown) != null;
    }

    /**
     * Draws the hint of the hovered row, if this dropdown has hints and its popup is open.
     *
     * @param dropdown the dropdown itself, an {@link AbstractWidget}
     * @param entries  the stock entry list, used only for its size
     * @param scroll   the stock popup scroll offset
     */
    public static void render(Object dropdown, GuiGraphics graphics, int mouseX, int mouseY,
            boolean open, List<Component> entries, int scroll) {
        if (!open || graphics == null || entries == null || entries.isEmpty()) return;
        List<Component> tips = TIPS.get(dropdown);
        if (tips == null || tips.isEmpty()) return;
        if (!(dropdown instanceof AbstractWidget widget)) return;

        int x = widget.getX();
        int y = widget.getY() + widget.getHeight();
        int width = Math.max(widget.getWidth(), MIN_WIDTH);
        int visible = Math.min(MAX_VISIBLE, entries.size());
        if (mouseX < x || mouseX > x + width) return;
        if (mouseY < y) return;
        int row = (mouseY - y) / ROW_HEIGHT;
        if (row < 0 || row >= visible) return;
        int index = scroll + row;
        if (index < 0 || index >= tips.size()) return;
        Component tip = tips.get(index);
        if (tip == null) return;

        Font font = Minecraft.getInstance().font;
        if (font == null) return;
        graphics.renderTooltip(font, tip, mouseX, mouseY);
    }
}
