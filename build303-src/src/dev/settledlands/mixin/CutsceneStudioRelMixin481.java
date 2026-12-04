package dev.settledlands.mixin;

import dev.settledlands.npc.client.CutsceneRelativeScreen481;
import dev.settledlands.npc.client.CutsceneStudioScreen;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Build 481: one button on the cutscene studio, opening the scene's «от блока» settings.
 *
 * <p>Placed beside the studio's own «Готово», which the stock screen centres at {@code width/2 - 50} with
 * a width of 100. Anchoring to the screen's own geometry rather than to the panel's rows means this does
 * not have to know whether the studio chose its compact or its wide layout - the two have different row
 * heights and the panel's buttons move between them.</p>
 *
 * <p>The mixin extends {@code Screen}, the target's own superclass, because {@code width} and {@code
 * height} are protected fields declared there: the injected body runs inside the target, which is a
 * Screen, so reading them is legal at run time - but the compiler needs the same supertype to see them.
 * They cannot be {@code @Shadow}ed instead: they are inherited, not declared on the target. The widget
 * call is made on the concrete {@code CutsceneStudioScreen} type, which is the owner the base jar itself
 * uses for it.</p>
 *
 * <p>The button is disabled until a scene is selected, exactly as the studio's play and delete buttons
 * are. The stock {@code syncPanel} runs after {@code init} and on every selection change, so the state is
 * refreshed at the head of {@code render} rather than only once at build time.</p>
 */
@Mixin(targets = "dev.settledlands.npc.client.CutsceneStudioScreen", remap = false)
public abstract class CutsceneStudioRelMixin481 extends Screen {

    @Shadow private String selected;

    @Unique private Button settledlands$relBtn481;

    protected CutsceneStudioRelMixin481(Component title) {
        super(title);
    }

    @Inject(method = "init()V", at = @At("TAIL"), remap = false)
    private void settledlands$addRelButton481(CallbackInfo ci) {
        CutsceneStudioScreen screen = (CutsceneStudioScreen) (Object) this;
        int h = 20;
        int w = 100;
        int doneY = this.height - 8 - h;
        // To the right of the centred «Готово», clamped so it stays on screen on a narrow GUI.
        int x = Math.min(this.width / 2 + 56, Math.max(4, this.width - w - 4));
        settledlands$relBtn481 = Button.builder(
                Component.translatable("gui.settledlands.cutscene_rel.open"),
                this::settledlands$openRel481)
                .bounds(x, doneY, w, h).build();
        settledlands$relBtn481.active = selected != null && !selected.isEmpty();
        screen.addRenderableWidget(settledlands$relBtn481);
    }

    @Inject(method = "render(Lnet/minecraft/client/gui/GuiGraphics;IIF)V",
            at = @At("HEAD"), remap = false)
    private void settledlands$syncRelButton481(GuiGraphics graphics, int mouseX, int mouseY,
            float partialTick, CallbackInfo ci) {
        if (settledlands$relBtn481 == null) return;
        settledlands$relBtn481.active = selected != null && !selected.isEmpty();
    }

    @Unique
    private void settledlands$openRel481(Button button) {
        if (selected == null || selected.isEmpty()) return;
        Minecraft.getInstance().setScreen(
                new CutsceneRelativeScreen481((Screen) (Object) this, selected));
    }
}
