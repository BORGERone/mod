package dev.settledlands.npc.client;

import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;

/**
 * Build 461: Scrollable block catalog / inventory picker screen for {@link CreateBlockNode461}.
 * Displays every registered {@link Block} (with 3D item icons where available and clean badges for
 * air/fluid/special blocks), lets users toggle between «Все блоки» and «Из инвентаря», filters
 * live by display name or registry ID, and commits the picked block ID cleanly back to the node.
 */
public final class CreateBlockPickerScreen461 extends Screen {

    private static final int COLS = 9;
    private static final int CELL = 22;
    private static final int ICON_OFF = 3;

    private static final class BlockEntry {
        final String id;
        final String lowerId;
        final String name;
        final String lowerName;
        final ItemStack stack;

        BlockEntry(String id, String name, ItemStack stack) {
            this.id = id;
            this.lowerId = id.toLowerCase(Locale.ROOT);
            this.name = name;
            this.lowerName = name.toLowerCase(Locale.ROOT);
            this.stack = stack == null ? ItemStack.EMPTY : stack;
        }
    }

    private final NpcDialogueGraphScreen parentScreen;
    private final NpcDialogueGraph.Node targetNode;
    private final Consumer<String> onPick;

    private final List<BlockEntry> allBlocks = new ArrayList<>();
    private final List<BlockEntry> invBlocks = new ArrayList<>();
    private final List<BlockEntry> shown = new ArrayList<>();

    private boolean inventoryOnly = false;
    private String searchQuery = "";
    private int scrollRow = 0;
    private boolean draggingScroll = false;

    private int panelX, panelY, panelW, panelH;
    private int gridX, gridY, gridW, gridH;
    private int visibleRows = 6;

    private EditBox searchBox;
    private Button modeBtn;

    public CreateBlockPickerScreen461(
            NpcDialogueGraphScreen parentScreen,
            NpcDialogueGraph.Node targetNode,
            String initialBlockSpec,
            Consumer<String> onPick) {
        super(Component.translatable("gui.settledlands.createblock.picker.title"));
        this.parentScreen = parentScreen;
        this.targetNode = targetNode;
        this.onPick = onPick;
        this.searchQuery = "";
        rebuildCatalog();
        rebuildInventory();
    }

    private void rebuildCatalog() {
        allBlocks.clear();
        for (Block block : BuiltInRegistries.BLOCK) {
            if (block == null) continue;
            ResourceLocation key = BuiltInRegistries.BLOCK.getKey(block);
            if (key == null) continue;
            String id = key.toString();
            ItemStack stack = new ItemStack(block);
            String name = !stack.isEmpty() ? stack.getHoverName().getString() : id;
            allBlocks.add(new BlockEntry(id, name, stack));
        }
    }

    private void rebuildInventory() {
        invBlocks.clear();
        Minecraft mc = Minecraft.getInstance();
        if (mc == null || mc.player == null) return;
        Inventory inv = ((Player) mc.player).getInventory();
        if (inv == null) return;
        Set<String> seen = new LinkedHashSet<>();
        int size = inv.getContainerSize();
        for (int i = 0; i < size; i++) {
            ItemStack stack = inv.getItem(i);
            if (stack == null || stack.isEmpty()) continue;
            ResourceLocation itemKey = BuiltInRegistries.ITEM.getKey(stack.getItem());
            if (itemKey == null) continue;
            Block b = BuiltInRegistries.BLOCK.get(itemKey);
            ResourceLocation actual = b != null ? BuiltInRegistries.BLOCK.getKey(b) : null;
            if (b == null || !itemKey.equals(actual)) continue;
            String id = itemKey.toString();
            if (!seen.add(id)) continue;
            ItemStack icon = new ItemStack(b);
            if (icon.isEmpty()) icon = stack.copyWithCount(1);
            invBlocks.add(new BlockEntry(id, icon.getHoverName().getString(), icon));
        }
    }

    @Override
    protected void init() {
        this.clearWidgets();

        int maxColsW = COLS * CELL + 18;
        panelW = Math.max(maxColsW + 20, Math.min(340, this.width - 16));
        panelH = Math.max(200, Math.min(276, this.height - 16));
        panelX = (this.width - panelW) / 2;
        panelY = (this.height - panelH) / 2;

        int pad = 10;
        int innerW = panelW - pad * 2;
        int modeW = Math.min(108, Math.max(76, innerW * 36 / 100));
        int searchW = Math.max(60, innerW - modeW - 4);
        int sy = panelY + 25;

        searchBox = addRenderableWidget(new EditBox(this.font, panelX + pad, sy, searchW, 18,
                Component.translatable("gui.settledlands.createblock.picker.search")));
        searchBox.setHint(Component.translatable("gui.settledlands.createblock.picker.search"));
        searchBox.setMaxLength(80);
        searchBox.setValue(searchQuery);
        searchBox.setResponder(s -> {
            searchQuery = s == null ? "" : s;
            scrollRow = 0;
            refreshShown();
        });

        modeBtn = addRenderableWidget(Button.builder(modeLabel(),
                b -> {
                    inventoryOnly = !inventoryOnly;
                    if (inventoryOnly) rebuildInventory();
                    b.setMessage(modeLabel());
                    scrollRow = 0;
                    refreshShown();
                })
                .bounds(panelX + pad + searchW + 4, sy, modeW, 18)
                .build());

        gridX = panelX + (panelW - (COLS * CELL + 10)) / 2;
        gridY = sy + 24;
        gridW = COLS * CELL;
        int bottomAreaY = panelY + panelH - 28;
        int availGridH = Math.max(CELL * 2, bottomAreaY - gridY);
        visibleRows = Math.max(2, availGridH / CELL);
        gridH = visibleRows * CELL;

        int btnY = panelY + panelH - 24;
        int airW = Math.min(130, (innerW - 6) * 58 / 100);
        int backW = Math.max(54, innerW - airW - 6);
        addRenderableWidget(Button.builder(
                Component.translatable("gui.settledlands.createblock.picker.pick_air"),
                b -> commitPick("minecraft:air"))
                .bounds(panelX + pad, btnY, airW, 18)
                .build());
        addRenderableWidget(Button.builder(
                Component.translatable("gui.settledlands.createblock.picker.back"),
                b -> onClose())
                .bounds(panelX + pad + innerW - backW, btnY, backW, 18)
                .build());

        setInitialFocus(searchBox);
        refreshShown();
    }

    private Component modeLabel() {
        return Component.translatable(inventoryOnly
                ? "gui.settledlands.createblock.picker.mode_inv"
                : "gui.settledlands.createblock.picker.mode_all");
    }

    private void refreshShown() {
        shown.clear();
        List<BlockEntry> source = inventoryOnly ? invBlocks : allBlocks;
        String q = searchQuery == null ? "" : searchQuery.trim().toLowerCase(Locale.ROOT);
        for (int i = 0; i < source.size(); i++) {
            BlockEntry e = source.get(i);
            if (q.isEmpty() || e.lowerId.contains(q) || e.lowerName.contains(q)) {
                shown.add(e);
            }
        }
        int max = maxScrollRow();
        if (scrollRow > max) scrollRow = max;
        if (scrollRow < 0) scrollRow = 0;
    }

    private int totalRows() {
        return (shown.size() + COLS - 1) / COLS;
    }

    private int maxScrollRow() {
        return Math.max(0, totalRows() - visibleRows);
    }

    @Override
    public void renderBackground(GuiGraphics g, int mx, int my, float partialTick) {
    }

    @Override
    public void render(GuiGraphics g, int mx, int my, float partialTick) {
        g.fill(0, 0, this.width, this.height, 0x990A0D13);
        g.fill(panelX - 1, panelY - 1, panelX + panelW + 1, panelY + panelH + 1, 0xFF0A0D13);
        g.fill(panelX, panelY, panelX + panelW, panelY + panelH, 0xF2151A23);
        g.fill(panelX, panelY, panelX + panelW, panelY + 20, 0xFF1F2633);
        g.fill(panelX, panelY + 20, panelX + panelW, panelY + 21, CreateBlockNode461.ACCENT_COLOR);
        g.renderOutline(panelX, panelY, panelW, panelH, 0xFF2D3546);

        String titleText = this.title.getString();
        String countText = "(" + shown.size() + ")";
        g.drawString(this.font, titleText, panelX + 10, panelY + 6, 0xFFF3F6FC, false);
        int cw = this.font.width(countText);
        g.drawString(this.font, countText, panelX + panelW - 10 - cw, panelY + 6, 0xFF9FB0C8, false);

        g.fill(gridX - 1, gridY - 1, gridX + gridW + 1, gridY + gridH + 1, 0xFF0B0E14);
        g.fill(gridX, gridY, gridX + gridW, gridY + gridH, 0xFF10151E);

        String curBase = CreateBlockNode461.normalizeBlockIdOnly(
                CreateBlockNode461.rawBlockSpec(targetNode)).toLowerCase(Locale.ROOT);
        BlockEntry hoveredEntry = null;

        if (shown.isEmpty()) {
            g.drawCenteredString(this.font,
                    Component.translatable("gui.settledlands.createblock.picker.empty"),
                    gridX + gridW / 2, gridY + gridH / 2 - 4, 0xFF7B8598);
        } else {
            for (int r = 0; r < visibleRows; r++) {
                int rowIdx = scrollRow + r;
                if (rowIdx >= totalRows()) break;
                for (int c = 0; c < COLS; c++) {
                    int idx = rowIdx * COLS + c;
                    if (idx >= shown.size()) break;
                    BlockEntry e = shown.get(idx);
                    int cx = gridX + c * CELL;
                    int cy = gridY + r * CELL;
                    boolean hot = mx >= cx && mx < cx + CELL && my >= cy && my < cy + CELL;
                    boolean current = curBase.equals(e.lowerId);
                    int cellBg = hot ? 0xFF283848 : (current ? 0xFF1D3B2A : 0xFF161C26);
                    g.fill(cx + 1, cy + 1, cx + CELL - 1, cy + CELL - 1, cellBg);
                    if (current) {
                        g.renderOutline(cx + 1, cy + 1, CELL - 2, CELL - 2, CreateBlockNode461.ACCENT_COLOR);
                    } else if (hot) {
                        g.renderOutline(cx + 1, cy + 1, CELL - 2, CELL - 2, 0xFFFFFFFF);
                    }
                    if (!e.stack.isEmpty()) {
                        g.renderItem(e.stack, cx + ICON_OFF, cy + ICON_OFF);
                    } else {
                        String badge = badgeForSpecial(e.lowerId);
                        int bw = this.font.width(badge);
                        g.drawString(this.font, badge,
                                cx + Math.max(2, (CELL - bw) / 2), cy + 7, 0xFFA4B3CA, false);
                    }
                    if (hot) hoveredEntry = e;
                }
            }
        }

        // Scrollbar
        int totalR = totalRows();
        if (totalR > visibleRows) {
            int trackX = gridX + gridW + 3;
            g.fill(trackX, gridY, trackX + 5, gridY + gridH, 0xFF1A202B);
            int thumbH = Math.max(16, gridH * visibleRows / totalR);
            int maxR = Math.max(1, maxScrollRow());
            int thumbY = gridY + (gridH - thumbH) * scrollRow / maxR;
            g.fill(trackX, thumbY, trackX + 5, thumbY + thumbH, 0xFF7D8B9E);
        }

        if (hoveredEntry != null) {
            String tipLine = hoveredEntry.name.equalsIgnoreCase(hoveredEntry.id)
                    ? hoveredEntry.id
                    : (hoveredEntry.name + "\n" + hoveredEntry.id);
            this.setTooltipForNextRenderPass(Component.literal(tipLine));
        }

        super.render(g, mx, my, partialTick);
    }

    @Override
    public boolean mouseClicked(double mx, double my, int btn) {
        if (btn == 0) {
            int trackX = gridX + gridW + 3;
            if (totalRows() > visibleRows && mx >= trackX && mx <= trackX + 6
                    && my >= gridY && my <= gridY + gridH) {
                draggingScroll = true;
                updateScrollFromMouse(my);
                return true;
            }
            int idx = indexAt(mx, my);
            if (idx >= 0 && idx < shown.size()) {
                commitPick(shown.get(idx).id);
                return true;
            }
        }
        return super.mouseClicked(mx, my, btn);
    }

    @Override
    public boolean mouseDragged(double mx, double my, int btn, double dx, double dy) {
        if (draggingScroll && btn == 0) {
            updateScrollFromMouse(my);
            return true;
        }
        return super.mouseDragged(mx, my, btn, dx, dy);
    }

    @Override
    public boolean mouseReleased(double mx, double my, int btn) {
        if (btn == 0 && draggingScroll) {
            draggingScroll = false;
            return true;
        }
        return super.mouseReleased(mx, my, btn);
    }

    @Override
    public boolean mouseScrolled(double mx, double my, double scrollX, double scrollY) {
        if (mx >= gridX && mx <= gridX + gridW + 10 && my >= gridY && my <= gridY + gridH) {
            int max = maxScrollRow();
            scrollRow = Math.max(0, Math.min(max, scrollRow - (scrollY > 0 ? 1 : -1)));
            return true;
        }
        return super.mouseScrolled(mx, my, scrollX, scrollY);
    }

    @Override
    public boolean keyPressed(int keyCode, int scanCode, int modifiers) {
        if (keyCode == 256) {
            onClose();
            return true;
        }
        return super.keyPressed(keyCode, scanCode, modifiers);
    }

    private void updateScrollFromMouse(double my) {
        int max = maxScrollRow();
        if (max <= 0 || gridH <= 0) return;
        double rel = (my - gridY) / (double) gridH;
        scrollRow = (int) Math.max(0L, Math.min(max, Math.round(rel * max)));
    }

    private int indexAt(double mx, double my) {
        if (mx < gridX || mx >= gridX + gridW || my < gridY || my >= gridY + gridH) return -1;
        int col = (int) ((mx - gridX) / CELL);
        int row = (int) ((my - gridY) / CELL);
        if (col < 0 || col >= COLS || row < 0 || row >= visibleRows) return -1;
        int idx = (scrollRow + row) * COLS + col;
        return idx < shown.size() ? idx : -1;
    }

    private void commitPick(String blockId) {
        if (onPick != null) {
            onPick.accept(blockId);
        }
        onClose();
    }

    private static String badgeForSpecial(String id) {
        if (id.endsWith("air")) return "AIR";
        if (id.contains("water")) return "H2O";
        if (id.contains("lava")) return "LAV";
        if (id.contains("fire")) return "FIR";
        if (id.contains("portal")) return "PRT";
        int colon = id.indexOf(':');
        String shortName = colon >= 0 ? id.substring(colon + 1) : id;
        return shortName.length() <= 3
                ? shortName.toUpperCase(Locale.ROOT)
                : shortName.substring(0, 3).toUpperCase(Locale.ROOT);
    }

    @Override
    public void onClose() {
        Minecraft mc = Minecraft.getInstance();
        if (mc != null) {
            mc.setScreen(parentScreen);
        }
    }

    @Override
    public boolean isPauseScreen() {
        return false;
    }
}
