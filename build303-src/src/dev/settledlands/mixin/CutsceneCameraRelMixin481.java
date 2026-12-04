package dev.settledlands.mixin;

import dev.settledlands.npc.CutsceneRelative481;
import dev.settledlands.npc.CutsceneStorage;
import java.util.List;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Build 481: the keyframes a block's cutscene plays are rebased onto that block.
 *
 * <p>The seam is the one call {@code CutsceneCamera.play} makes to {@code CutsceneStorage.scene(name)}.
 * Everything downstream of it - the size check, the {@code CutscenePlayPayload} array, the session's
 * return position, the camera mode, the playing flag - keeps working on whatever list comes back, so
 * redirecting that single read is enough and no part of the session is duplicated.</p>
 *
 * <p>{@code playChained} reads the same list the same way and gets the same treatment, so a scene chained
 * after another from the same block stays anchored to it.</p>
 *
 * <p>Outside a block context the redirect returns the recorded list untouched, and a scene whose «от
 * блока» flag is off is returned untouched even inside one. Both the NPC dialogue path and the studio's
 * own preview therefore behave exactly as they did before this build.</p>
 */
@Mixin(targets = "dev.settledlands.npc.CutsceneCamera", remap = false)
public abstract class CutsceneCameraRelMixin481 {

    @Redirect(method = "play(Lnet/minecraft/server/level/ServerPlayer;Ljava/lang/String;)Z",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/npc/CutsceneStorage;scene(Ljava/lang/String;)Ljava/util/List;"),
            remap = false)
    private static List<double[]> settledlands$rebasePlay481(CutsceneStorage storage, String name) {
        return CutsceneRelative481.rebasedForContext(storage, name, storage.scene(name));
    }

    @Redirect(method = "playChained(Lnet/minecraft/server/level/ServerPlayer;Ljava/lang/String;)Z",
            at = @At(value = "INVOKE",
                    target = "Ldev/settledlands/npc/CutsceneStorage;scene(Ljava/lang/String;)Ljava/util/List;"),
            remap = false)
    private static List<double[]> settledlands$rebaseChained481(CutsceneStorage storage, String name) {
        return CutsceneRelative481.rebasedForContext(storage, name, storage.scene(name));
    }
}
