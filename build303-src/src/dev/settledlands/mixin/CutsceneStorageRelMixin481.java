package dev.settledlands.mixin;

import dev.settledlands.npc.CutsceneRelative481;
import dev.settledlands.npc.CutsceneStorage;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Build 481: the per-scene «от блока» settings live on {@code CutsceneStorage} and travel in its own NBT.
 *
 * <p>The settings are a sibling of the scene, not a field of it: {@code CutsceneStorage.Scene} is a record
 * in the shipped jar with {@code keys}, {@code speed} and {@code smooth}, and widening it would mean
 * rewriting every place that constructs it. A side map keyed by scene name leaves the scene's own shape
 * alone, and the whole feature disappears cleanly when the flag is off.</p>
 *
 * <p>Persistence is injected at the <b>tail</b> of the stock {@code save} and {@code load}, walking the
 * {@code Scenes} list they already built rather than injecting inside their per-scene loop. Each scene's
 * compound gains one {@code Rel481} child. An old world has no such child and reads back as the absolute
 * default, which is exactly how it played before this build.</p>
 *
 * <p>The map is per-instance, not static: {@code CutsceneStorage} is {@code SavedData}, one per server, so a
 * static map would leak one world's scenes into the next.</p>
 */
@Mixin(targets = "dev.settledlands.npc.CutsceneStorage", remap = false)
public abstract class CutsceneStorageRelMixin481 implements CutsceneRelative481.Host {

    private static final int TAG_COMPOUND = 10;

    @Unique
    private final Map<String, CutsceneRelative481.Settings> settledlands$rel481 =
            new HashMap<String, CutsceneRelative481.Settings>();

    @Override
    public CutsceneRelative481.Settings settledlands$rel481(String name) {
        if (name == null || name.isEmpty()) return null;
        return settledlands$rel481.get(name);
    }

    @Override
    public void settledlands$setRel481(String name, CutsceneRelative481.Settings settings) {
        if (name == null || name.isEmpty()) return;
        if (settings == null) {
            settledlands$rel481.remove(name);
        } else {
            settledlands$rel481.put(name, settings);
        }
        ((CutsceneStorage) (Object) this).setDirty();
    }

    // ---- persistence --------------------------------------------------------

    @Inject(method = "save(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/HolderLookup$Provider;)"
            + "Lnet/minecraft/nbt/CompoundTag;", at = @At("TAIL"), remap = false)
    private void settledlands$writeRel481(CompoundTag tag, HolderLookup.Provider provider,
            CallbackInfoReturnable<CompoundTag> cir) {
        if (tag == null || settledlands$rel481.isEmpty()) return;
        ListTag scenes = tag.getList("Scenes", TAG_COMPOUND);
        if (scenes == null) return;
        for (int i = 0; i < scenes.size(); i++) {
            CompoundTag scene = scenes.getCompound(i);
            if (scene == null) continue;
            CutsceneRelative481.Settings settings = settledlands$rel481.get(scene.getString("N"));
            if (settings == null) continue;
            scene.put(CutsceneRelative481.TAG, settings.toTag());
        }
    }

    @Inject(method = "load(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/HolderLookup$Provider;)"
            + "Ldev/settledlands/npc/CutsceneStorage;", at = @At("TAIL"), remap = false)
    private static void settledlands$readRel481(CompoundTag tag, HolderLookup.Provider provider,
            CallbackInfoReturnable<CutsceneStorage> cir) {
        if (tag == null) return;
        // Through Object: the Host interface is added to CutsceneStorage by this very mixin, so the
        // compiler cannot see it on the declared type.
        Object raw = cir.getReturnValue();
        if (!(raw instanceof CutsceneRelative481.Host host)) return;
        ListTag scenes = tag.getList("Scenes", TAG_COMPOUND);
        if (scenes == null) return;
        for (int i = 0; i < scenes.size(); i++) {
            CompoundTag scene = scenes.getCompound(i);
            if (scene == null || !scene.contains(CutsceneRelative481.TAG, TAG_COMPOUND)) continue;
            String name = scene.getString("N");
            if (name.isEmpty()) continue;
            host.settledlands$setRel481(name,
                    CutsceneRelative481.Settings.fromTag(scene.getCompound(CutsceneRelative481.TAG)));
        }
    }

    // ---- the map follows the scene it belongs to ----------------------------

    @Inject(method = "delete(Ljava/lang/String;)Z", at = @At("TAIL"), remap = false)
    private void settledlands$dropRel481(String name, CallbackInfoReturnable<Boolean> cir) {
        if (name != null) settledlands$rel481.remove(name);
    }

    @Inject(method = "rename(Ljava/lang/String;Ljava/lang/String;)Z", at = @At("TAIL"), remap = false)
    private void settledlands$moveRel481(String from, String to, CallbackInfoReturnable<Boolean> cir) {
        if (from == null || to == null || !Boolean.TRUE.equals(cir.getReturnValue())) return;
        CutsceneRelative481.Settings settings = settledlands$rel481.remove(from);
        if (settings != null) settledlands$rel481.put(to, settings);
    }

    @Inject(method = "clear()I", at = @At("TAIL"), remap = false)
    private void settledlands$clearRel481(CallbackInfoReturnable<Integer> cir) {
        settledlands$rel481.clear();
    }

    // A re-recorded scene may be shorter than its old anchor. Nothing is rewritten here: rebase() clamps
    // the anchor to the track it is given, and the studio clamps it for display, so a stale index can
    // never address a keyframe that is not there.
}
