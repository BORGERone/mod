package dev.settledlands.mixin;

import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.npc.VarDataNode453;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.NpcUi;
import dev.settledlands.npc.client.PursuitGraphNode272;
import dev.settledlands.npc.client.RedstoneInspector469;
import dev.settledlands.npc.client.WireHover453;
import java.util.List;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 469: inspector sidebar bridge for «Редстоун сигнал» ({@link RedstoneNode469}). All callbacks
 * live in {@link RedstoneInspector469}, so this mixin emits no synthetic lambda into the screen.
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class RedstoneInspectorMixin469 implements RedstoneInspector469.Host {

    @Shadow private NpcDialogueGraph graph;
    @Shadow private int selected;
    @Shadow private int inspectorX;
    @Shadow private int inspectorY;
    @Shadow private int inspectorW;
    @Shadow private int inspectorH;
    @Shadow private int sidebarScroll;
    @Shadow private int sidebarHeight;
    @Shadow private boolean buildingInspector;
    @Shadow private List<AbstractWidget> inspectorWidgets;

    @Unique private NpcDialogueGraph.Node settledlands$redstoneNode469;
    @Unique private int settledlands$redstoneSelected469 = -1;

    @Shadow private void remember() { throw new AssertionError(); }
    @Shadow private void changed() { throw new AssertionError(); }
    @Shadow private void widgets() { throw new AssertionError(); }
    @Shadow private void propertyChange(Runnable action) { throw new AssertionError(); }
    @Shadow private void label(String key, int x, int y) { throw new AssertionError(); }
    @Shadow private Button button(String key, int x, int y, int width, int height, Runnable action) {
        throw new AssertionError();
    }
    @Shadow private int incomingIfSection(NpcDialogueGraph.Node node, int x, int y, int width) {
        throw new AssertionError();
    }

    @Override
    public void settledlands$remember469() { remember(); }
    @Override
    public void settledlands$changed469() { changed(); }
    @Override
    public void settledlands$widgets469() { widgets(); }
    @Override
    public void settledlands$propertyChange469(Runnable action) { propertyChange(action); }
    @Override
    public void settledlands$label469(String key, int x, int y) { label(key, x, y); }
    @Override
    public Button settledlands$button469(String key, int x, int y, int width, int height,
            Runnable action) {
        return button(key, x, y, width, height, action);
    }
    @Override
    public void settledlands$addDropdown469(NpcUi.NpcDropdown dropdown) {
        ((NpcDialogueGraphScreen) (Object) this).addRenderableWidget(dropdown);
        inspectorWidgets.add(dropdown);
    }
    @Override
    public int settledlands$incomingIfSection469(NpcDialogueGraph.Node node, int x, int y, int width) {
        return incomingIfSection(node, x, y, width);
    }
    @Override
    public NpcDialogueGraphScreen settledlands$screen469() {
        return (NpcDialogueGraphScreen) (Object) this;
    }
    @Override
    public void settledlands$setBuildingInspector469(boolean building) {
        this.buildingInspector = building;
    }
    @Override
    public void settledlands$deleteNode469(int nodeId) {
        if (graph == null || nodeId < 0) return;
        remember();
        PursuitGraphNode272.unplugFrom(graph, nodeId);
        VarDataNode453.unplugOrangeFrom(graph, nodeId);
        graph.remove(nodeId);
        if (selected == nodeId) selected = -1;
        WireHover453.invalidateCache();
        changed();
        widgets();
    }

    @Inject(method = "widgets()V", at = @At("HEAD"), remap = false)
    private void settledlands$skipStockForRedstone469(CallbackInfo ci) {
        settledlands$redstoneNode469 = null;
        if (graph == null || selected < 0) return;
        NpcDialogueGraph.Node node = graph.get(selected);
        if (!RedstoneNode469.isRedstoneNode(node)) return;
        settledlands$redstoneNode469 = node;
        settledlands$redstoneSelected469 = selected;
        selected = -1;
    }

    @Inject(method = "widgets()V", at = @At("RETURN"), remap = false)
    private void settledlands$buildRedstoneInspector469(CallbackInfo ci) {
        NpcDialogueGraph.Node node = settledlands$redstoneNode469;
        settledlands$redstoneNode469 = null;
        if (node == null) return;

        selected = settledlands$redstoneSelected469;
        sidebarHeight = RedstoneInspector469.build(
                graph, node, inspectorX, inspectorY, inspectorW, inspectorH,
                sidebarScroll, inspectorWidgets, this);
    }
}
