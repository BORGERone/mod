package dev.settledlands.mixin;

import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.VarDataNode453;
import dev.settledlands.npc.client.CreateBlockInspector461;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.NpcUi;
import dev.settledlands.npc.client.PursuitGraphNode272;
import dev.settledlands.npc.client.WireHover453;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 461: inspector sidebar bridge for «Создать блок» ({@link CreateBlockNode461}).
 * All callback factories live in {@link CreateBlockInspector461} so zero synthetic lambdas are
 * emitted into {@link NpcDialogueGraphScreen}.
 */
@Mixin(targets = "dev.settledlands.npc.client.NpcDialogueGraphScreen", remap = false)
public abstract class CreateBlockInspectorMixin461 implements CreateBlockInspector461.Host {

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

    @Unique private NpcDialogueGraph.Node settledlands$createBlockNode461;
    @Unique private int settledlands$createBlockSelected461 = -1;

    @Shadow private void remember() { throw new AssertionError(); }
    @Shadow private void changed() { throw new AssertionError(); }
    @Shadow private void widgets() { throw new AssertionError(); }
    @Shadow private void propertyChange(Runnable action) { throw new AssertionError(); }
    @Shadow private void label(String key, int x, int y) { throw new AssertionError(); }
    @Shadow private EditBox textBox(String value, int maxLength, int x, int y,
            int width, int height, Consumer<String> onChange) { throw new AssertionError(); }
    @Shadow private Button button(String key, int x, int y, int width, int height, Runnable action) {
        throw new AssertionError();
    }
    @Shadow private int incomingIfSection(NpcDialogueGraph.Node node, int x, int y, int width) {
        throw new AssertionError();
    }

    @Override
    public void settledlands$remember461() { remember(); }
    @Override
    public void settledlands$changed461() { changed(); }
    @Override
    public void settledlands$widgets461() { widgets(); }
    @Override
    public void settledlands$propertyChange461(Runnable action) { propertyChange(action); }
    @Override
    public void settledlands$label461(String key, int x, int y) { label(key, x, y); }
    @Override
    public EditBox settledlands$textBox461(String value, int maxLen, int x, int y,
            int width, int height, Consumer<String> onChange) {
        return textBox(value, maxLen, x, y, width, height, onChange);
    }
    @Override
    public Button settledlands$button461(String key, int x, int y, int width, int height,
            Runnable action) {
        return button(key, x, y, width, height, action);
    }
    @Override
    public void settledlands$addDropdown461(NpcUi.NpcDropdown dropdown) {
        ((NpcDialogueGraphScreen) (Object) this).addRenderableWidget(dropdown);
        inspectorWidgets.add(dropdown);
    }
    @Override
    public int settledlands$incomingIfSection461(NpcDialogueGraph.Node node, int x, int y,
            int width) {
        return incomingIfSection(node, x, y, width);
    }
    @Override
    public NpcDialogueGraphScreen settledlands$screen461() {
        return (NpcDialogueGraphScreen) (Object) this;
    }
    @Override
    public void settledlands$setBuildingInspector461(boolean building) {
        this.buildingInspector = building;
    }
    @Override
    public void settledlands$deleteNode461(int nodeId) {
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
    private void settledlands$skipStockForCreateBlock461(CallbackInfo ci) {
        settledlands$createBlockNode461 = null;
        if (graph == null || selected < 0) return;
        NpcDialogueGraph.Node node = graph.get(selected);
        if (!CreateBlockNode461.isCreateBlockNode(node)) return;
        settledlands$createBlockNode461 = node;
        settledlands$createBlockSelected461 = selected;
        selected = -1;
    }

    @Inject(method = "widgets()V", at = @At("RETURN"), remap = false)
    private void settledlands$buildCreateBlockInspector461(CallbackInfo ci) {
        NpcDialogueGraph.Node node = settledlands$createBlockNode461;
        settledlands$createBlockNode461 = null;
        if (node == null) return;

        selected = settledlands$createBlockSelected461;
        sidebarHeight = CreateBlockInspector461.build(
                graph, node, inspectorX, inspectorY, inspectorW, inspectorH,
                sidebarScroll, inspectorWidgets, this);
    }
}
