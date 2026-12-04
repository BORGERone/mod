package dev.settledlands.npc.client;

import dev.settledlands.npc.CutsceneRelative481;
import dev.settledlands.npc.CutsceneRelativeNet481;
import dev.settledlands.npc.CutsceneRelativeWire481;
import java.util.Locale;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;

/**
 * Build 481: where the author says a cutscene is anchored to the block that triggers it.
 *
 * <p>Its own screen rather than more widgets on the studio: the studio's panel has a compact and a wide
 * layout with different row heights, and squeezing four fields and a toggle into it would mean guessing
 * at another screen's geometry. The studio only gains one button, placed beside its own «Готово».</p>
 *
 * <p>Three things are set here, all of them stored on the <b>scene</b>, so every node that plays it plays
 * it the same way:</p>
 * <ul>
 *   <li><b>От блока / Абсолютно</b> - off by default, so an existing scene keeps playing where it was
 *       recorded until the author says otherwise;</li>
 *   <li><b>Якорь</b> - which recorded keyframe lands on the block. The studio does not receive the track,
 *       only the count and the anchor's own recorded position, which is enough to step through the
 *       keyframes and see where each one was;</li>
 *   <li><b>Смещение X/Y/Z</b> - where that keyframe sits relative to the block's corner. The default is the
 *       middle of the block at eye height, so the camera opens where a player standing there would be,
 *       not inside the block.</li>
 * </ul>
 */
public final class CutsceneRelativeScreen481 extends Screen {

    private static final int FIELD_H = 18;
    private static final int ROW_GAP = 6;
    private static final int MAX_NAME = 32;

    /** Set while this screen is the one showing, so a server answer lands on the right instance. */
    static volatile CutsceneRelativeScreen481 active;

    private final Screen parent;
    private final String sceneName;

    private boolean relative;
    private int anchor;
    private double offX;
    private double offY;
    private double offZ;
    private int keyCount;
    private double anchorX;
    private double anchorY;
    private double anchorZ;

    private int offXAt;
    private int offYAt;
    private int offZAt;

    private EditBox offXBox;
    private EditBox offYBox;
    private EditBox offZBox;
    private Button modeBtn;
    private Button prevBtn;
    private Button nextBtn;
    private Button saveBtn;
    private Button backBtn;

    private String status = "";
    private int statusColor = 0xFF9AA5B8;

    public CutsceneRelativeScreen481(Screen parent, String sceneName) {
        super(Component.translatable("gui.settledlands.cutscene_rel.title"));
        this.parent = parent;
        this.sceneName = sceneName == null ? "" : sceneName;
        CutsceneRelative481.Settings defaults = CutsceneRelative481.Settings.absolute();
        this.relative = defaults.relative;
        this.anchor = defaults.anchor;
        this.offX = defaults.offX;
        this.offY = defaults.offY;
        this.offZ = defaults.offZ;
    }

    /** The server's answer. Ignored when this screen is not the one on top. */
    public static void applyServerView(CutsceneRelativeWire481.View view) {
        CutsceneRelativeScreen481 screen = active;
        if (screen == null || view == null) return;
        Minecraft mc = Minecraft.getInstance();
        if (mc == null || mc.screen != screen) return;
        if (!screen.sceneName.equals(view.name)) return;
        screen.relative = view.settings.relative;
        screen.keyCount = view.keyCount;
        screen.anchor = screen.clampAnchor(view.settings.anchor);
        screen.anchorX = view.anchorX;
        screen.anchorY = view.anchorY;
        screen.anchorZ = view.anchorZ;
        screen.offX = view.settings.offX;
        screen.offY = view.settings.offY;
        screen.offZ = view.settings.offZ;
        screen.pushFields();
        screen.status = "";
        screen.refreshLabels();
    }

    private int clampAnchor(int index) {
        if (keyCount <= 0) return 0;
        return Math.max(0, Math.min(keyCount - 1, index));
    }

    @Override
    protected void init() {
        active = this;
        int panelW = Math.min(360, Math.max(240, width - 40));
        int x = (width - panelW) / 2;
        int y = Math.max(24, height / 2 - 92);

        modeBtn = Button.builder(modeLabel(), b -> {
            relative = !relative;
            refreshLabels();
        }).bounds(x, y, panelW, FIELD_H).build();
        addRenderableWidget(modeBtn);
        y += FIELD_H + ROW_GAP + 10;

        int stepW = 28;
        prevBtn = Button.builder(Component.literal("<"), b -> stepAnchor(-1))
                .bounds(x, y, stepW, FIELD_H).build();
        addRenderableWidget(prevBtn);
        nextBtn = Button.builder(Component.literal(">"), b -> stepAnchor(1))
                .bounds(x + panelW - stepW, y, stepW, FIELD_H).build();
        addRenderableWidget(nextBtn);
        y += FIELD_H + ROW_GAP + 12;

        int boxW = Math.max(48, (panelW - 2 * ROW_GAP) / 3);
        offXAt = x;
        offYAt = x + boxW + ROW_GAP;
        offZAt = x + 2 * (boxW + ROW_GAP);
        offXBox = numberBox(offXAt, y, boxW, offX);
        offYBox = numberBox(offYAt, y, boxW, offY);
        offZBox = numberBox(offZAt, y, boxW, offZ);
        addRenderableWidget(offXBox);
        addRenderableWidget(offYBox);
        addRenderableWidget(offZBox);
        y += FIELD_H + ROW_GAP + 18;

        int halfW = (panelW - ROW_GAP) / 2;
        saveBtn = Button.builder(Component.translatable("gui.settledlands.cutscene_rel.save"), b -> save())
                .bounds(x, y, halfW, FIELD_H).build();
        addRenderableWidget(saveBtn);
        backBtn = Button.builder(Component.translatable("gui.settledlands.cutscene_rel.back"), b -> back())
                .bounds(x + halfW + ROW_GAP, y, panelW - halfW - ROW_GAP, FIELD_H).build();
        addRenderableWidget(backBtn);

        pushFields();
        refreshLabels();
        if (!sceneName.isEmpty()) CutsceneRelativeNet481.request(sceneName);
    }

    private EditBox numberBox(int x, int y, int w, double value) {
        EditBox box = new EditBox(font, x, y, w, FIELD_H,
                Component.translatable("gui.settledlands.cutscene_rel.offset"));
        box.setMaxLength(12);
        box.setFilter(CutsceneRelativeScreen481::isNumber);
        box.setValue(format(value));
        return box;
    }

    /** Digits, one leading minus, one dot - the same shape a coordinate field takes elsewhere in the mod. */
    static boolean isNumber(String s) {
        if (s == null || s.isEmpty()) return true;
        boolean dot = false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '-' && i == 0) continue;
            if (c == '.' && !dot) {
                dot = true;
                continue;
            }
            if (c < '0' || c > '9') return false;
        }
        return true;
    }

    private void pushFields() {
        if (offXBox != null) offXBox.setValue(format(offX));
        if (offYBox != null) offYBox.setValue(format(offY));
        if (offZBox != null) offZBox.setValue(format(offZ));
    }

    private void stepAnchor(int delta) {
        anchor = clampAnchor(anchor + delta);
        status = "";
        refreshLabels();
        // The recorded position of the new anchor is the server's to report, so ask for it rather than
        // guess: the studio never holds the track.
        save();
    }

    private void refreshLabels() {
        if (modeBtn != null) modeBtn.setMessage(modeLabel());
        boolean many = keyCount > 1;
        if (prevBtn != null) prevBtn.active = many && anchor > 0;
        if (nextBtn != null) nextBtn.active = many && anchor < keyCount - 1;
    }

    private Component modeLabel() {
        return Component.translatable(relative
                ? "gui.settledlands.cutscene_rel.mode_on"
                : "gui.settledlands.cutscene_rel.mode_off");
    }

    private void save() {
        double x = read(offXBox, offX);
        double y = read(offYBox, offY);
        double z = read(offZBox, offZ);
        offX = x;
        offY = y;
        offZ = z;
        CutsceneRelative481.Settings settings =
                new CutsceneRelative481.Settings(relative, anchor, x, y, z);
        CutsceneRelativeNet481.sendSettings(sceneName, settings);
        statusColor = 0xFF7FD8A0;
        status = Component.translatable("gui.settledlands.cutscene_rel.sent").getString();
    }

    private static double read(EditBox box, double fallback) {
        if (box == null) return fallback;
        String raw = box.getValue();
        if (raw == null || raw.trim().isEmpty()) return 0.0D;
        try {
            return Double.parseDouble(raw.trim());
        } catch (NumberFormatException ignored) {
            return fallback;
        }
    }

    private void back() {
        active = null;
        Minecraft.getInstance().setScreen(parent);
    }

    @Override
    public void onClose() {
        back();
    }

    @Override
    public void removed() {
        if (active == this) active = null;
    }

    @Override
    public boolean isPauseScreen() {
        return false;
    }

    private static String format(double v) {
        if (v == Math.rint(v) && Math.abs(v) < 1.0E7D) return Long.toString((long) v);
        return String.format(Locale.ROOT, "%.2f", Double.valueOf(v));
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        renderBackground(graphics, mouseX, mouseY, partialTick);
        int panelW = Math.min(360, Math.max(240, width - 40));
        int x = (width - panelW) / 2;
        int y = Math.max(24, height / 2 - 92);

        graphics.drawCenteredString(font, title, width / 2, y - 20, 0xFFFFFFFF);
        graphics.drawString(font, clip(sceneName, panelW), x, y - 10, 0xFFF5B841, false);

        // The anchor row: which keyframe, out of how many, and where it was recorded.
        String anchorLine = keyCount <= 0
                ? Component.translatable("gui.settledlands.cutscene_rel.no_keys").getString()
                : Component.translatable("gui.settledlands.cutscene_rel.anchor",
                        Integer.valueOf(anchor + 1), Integer.valueOf(keyCount)).getString();
        int rowY = y + FIELD_H + ROW_GAP + 10;
        graphics.drawString(font, clip(anchorLine, panelW - 64), x + 34, rowY + 5, 0xFF9AA5B8, false);
        if (keyCount > 0) {
            String at = Component.translatable("gui.settledlands.cutscene_rel.anchor_at",
                    format(anchorX), format(anchorY), format(anchorZ)).getString();
            graphics.drawString(font, clip(at, panelW), x, rowY + FIELD_H + 2, 0xFF6F7B90, false);
        }

        int boxY = rowY + FIELD_H + ROW_GAP + 12;
        graphics.drawString(font, Component.translatable("gui.settledlands.cutscene_rel.off_x"),
                offXAt, boxY - 10, 0xFF9AA5B8, false);
        graphics.drawString(font, Component.translatable("gui.settledlands.cutscene_rel.off_y"),
                offYAt, boxY - 10, 0xFF9AA5B8, false);
        graphics.drawString(font, Component.translatable("gui.settledlands.cutscene_rel.off_z"),
                offZAt, boxY - 10, 0xFF9AA5B8, false);

        int noteY = boxY + FIELD_H + ROW_GAP;
        String note = Component.translatable(relative
                ? "gui.settledlands.cutscene_rel.hint_on"
                : "gui.settledlands.cutscene_rel.hint_off").getString();
        graphics.drawString(font, clip(note, panelW), x, noteY + 20, 0xFF6F7B90, false);

        if (!status.isEmpty()) {
            graphics.drawString(font, clip(status, panelW), x, noteY + 32, statusColor, false);
        }
        super.render(graphics, mouseX, mouseY, partialTick);
    }

    private String clip(String text, int maxWidth) {
        if (text == null) return "";
        if (font.width(text) <= maxWidth) return text;
        return font.plainSubstrByWidth(text, Math.max(0, maxWidth - font.width("..."))) + "...";
    }
}
