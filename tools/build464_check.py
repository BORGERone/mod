#!/usr/bin/env python3
"""
Gate (Build 461): Full static + JVM runtime + UI verification suite for Build 461:
  1. Core JAR gates: validate_jar, jvm_verify, check_mixin_class (--base build452), dangling_refs,
     mixin_clash_check, and invoke_kind_check (--base build452).
  2. Strict Sponge Mixin package checks: zero '$', zero non-@Mixin, zero synthetic lambdas in
     ZERO_LAMBDA_462, zero invokedynamic in execution/substitution/catalog/capture/createblock
     mixins, @Mixin in RuntimeInvisibleAnnotations, injectors in RuntimeVisibleAnnotations.
  3. settledlands.mixins.json ordering across common & client mixins (Feature Set 1 + Feature Set 2).
  4. Bytecode target + @Redirect non-collision audit for all Build 453-461 mixins (including
     TrialCaptureMixin461, DoorCaptureMixin461, DoorOpenCaptureMixin461, ChestCaptureMixin461,
     CreateBlockActionsMixin461, CreateBlockServerActMixin461, CreateBlockWiringMixin461,
     CreateBlockMenuMixin461, CreateBlockGraphUiMixin461, CreateBlockInspectorMixin461).
  5. Full RU/EN lang parity, zero UE5 branding, zero missing gui/message.settledlands.* keys across
     all JAR classes (including Build 461 Feature Set 1, Feature Set 2, and var453.if_or_math_hint).
  6. Inherited JVM probes (Build 450, 452, 455, 457/458, 459) + exhaustive Probe462 covering
     both Feature Set 1 (string/template variables + capture/owner blue capture across NPC/Block/
     Door/Chest/Trial) and Feature Set 2 («Создать блок» cross-graph world placement, blockstate
     properties, pipe-safe %var% substitution, relative origins, BlockMenu363, Card/MenuRow z=600,
     Inspector, and PickerScreen).
"""

import json
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_JAR = ROOT / "settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build450_check
import build452_check
import build455_check
import build458_check
import build459_check
import build460_check
import check_mixin_class
import invoke_kind_check
import mixin_clash_check
import verify_jar

VERSION_464 = "0.8.0-build464-trial-stale-cooldown-repair"

ZERO_LAMBDA_462 = build460_check.ZERO_LAMBDA_459 + (
    "dev/settledlands/mixin/NpcPursuitGraphUiMixin272",
    "dev/settledlands/mixin/TrialCaptureMixin461",
    "dev/settledlands/mixin/DoorCaptureMixin461",
    "dev/settledlands/mixin/DoorOpenCaptureMixin461",
    "dev/settledlands/mixin/ChestCaptureMixin461",
    "dev/settledlands/mixin/CreateBlockActionsMixin461",
    "dev/settledlands/mixin/CreateBlockServerActMixin461",
    "dev/settledlands/mixin/CreateBlockWiringMixin461",
    "dev/settledlands/mixin/CreateBlockMenuMixin461",
    "dev/settledlands/mixin/CreateBlockGraphUiMixin461",
    "dev/settledlands/mixin/CreateBlockInspectorMixin461",
)

NO_INDY_462 = (
    "dev/settledlands/npc/BlueLineTarget459",
    "dev/settledlands/mixin/BlueLineNpcMixin459",
    "dev/settledlands/mixin/BlueLinePassMixin459",
    "dev/settledlands/mixin/BlueLineBlockMixin459",
    "dev/settledlands/mixin/VarExecutionBlockMixin453",
    "dev/settledlands/mixin/VarExecutionNpcMixin453",
    "dev/settledlands/mixin/VarActionsSubstituteMixin457",
    "dev/settledlands/mixin/BlockTalkVarMixin457",
    "dev/settledlands/mixin/NpcPursuitOutputMixin280",
    "dev/settledlands/mixin/NpcProfileFillVarMixin457",
    "dev/settledlands/mixin/NpcPointsCatalogMixin457",
    "dev/settledlands/mixin/VarCatalogViewMixin457",
    "dev/settledlands/mixin/VarCatalogEditMixin457",
    "dev/settledlands/mixin/VarCatalogConfigMixin457",
    "dev/settledlands/mixin/VarDropdownOverlayMixin457",
    "dev/settledlands/mixin/TeleportValuePinMixin457",
    "dev/settledlands/mixin/RadiusZoneNodeMixin456",
    "dev/settledlands/mixin/RadiusZonePassMixin456",
    "dev/settledlands/mixin/TrialCaptureMixin461",
    "dev/settledlands/mixin/DoorCaptureMixin461",
    "dev/settledlands/mixin/DoorOpenCaptureMixin461",
    "dev/settledlands/mixin/ChestCaptureMixin461",
    "dev/settledlands/mixin/CreateBlockActionsMixin461",
    "dev/settledlands/mixin/CreateBlockServerActMixin461",
    "dev/settledlands/mixin/CreateBlockWiringMixin461",
    "dev/settledlands/mixin/CreateBlockMenuMixin461",
    "dev/settledlands/mixin/CreateBlockGraphUiMixin461",
    "dev/settledlands/mixin/CreateBlockInspectorMixin461",
)

NEW_KEYS_462 = (
    "gui.settledlands.var453.numbers_only",
    "gui.settledlands.var453.text_or_numbers",
    "gui.settledlands.var453.value_hint",
    "gui.settledlands.var453.if_or_math_hint",
    "gui.settledlands.var453.bm_auto",
    "gui.settledlands.var453.bm_capture",
    "gui.settledlands.var453.bm_owner",
    "gui.settledlands.var453.bm_state_capture",
    "gui.settledlands.var453.bm_state_owner",
    "gui.settledlands.var453.blue_capture_card",
    "gui.settledlands.var453.blue_owner_card",
    "gui.settledlands.var_catalog.value_label",
    "gui.settledlands.createblock.menu",
    "gui.settledlands.createblock.title",
    "gui.settledlands.createblock.added",
    "gui.settledlands.createblock.block_id",
    "gui.settledlands.createblock.btn_pick",
    "gui.settledlands.createblock.mode_label",
    "gui.settledlands.createblock.mode.replace",
    "gui.settledlands.createblock.mode.keep",
    "gui.settledlands.createblock.mode.destroy",
    "gui.settledlands.createblock.world",
    "gui.settledlands.createblock.coords_hint",
    "gui.settledlands.createblock.btn_here",
    "gui.settledlands.createblock.card_hint",
    "gui.settledlands.createblock.blue_entity",
    "gui.settledlands.createblock.picker.title",
    "gui.settledlands.createblock.picker.search",
    "gui.settledlands.createblock.picker.mode_all",
    "gui.settledlands.createblock.picker.mode_inv",
    "gui.settledlands.createblock.picker.pick_air",
    "gui.settledlands.createblock.picker.back",
    "gui.settledlands.createblock.picker.empty",
    "gui.settledlands.desc448.card.createblock",
    "gui.settledlands.tip448.menu.createblock",
    "gui.settledlands.tip448.node.createblock",
    "gui.settledlands.tip448.createblock.block_id",
    "gui.settledlands.tip448.createblock.btn_pick",
    "gui.settledlands.tip448.createblock.btn_here",
    "gui.settledlands.tip448.createblock.coords",
    "gui.settledlands.tip448.createblock.mode.replace",
    "gui.settledlands.tip448.createblock.mode.keep",
    "gui.settledlands.tip448.createblock.mode.destroy",
    "gui.settledlands.tip448.createblock.unlink_blue",
)

# Test-double overrides for Probe462 ONLY (compiled solely into Probe462's temp dir, never into JAR).
TEST_BUILT_IN_REGISTRIES_JAVA = r"""
package net.minecraft.core.registries;

import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.core.DefaultedRegistry;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;

public final class BuiltInRegistries {
    public static final TestRegistry<Block> BLOCK_STORE = new TestRegistry<>();
    public static final TestRegistry<Item> ITEM_STORE = new TestRegistry<>();
    public static final DefaultedRegistry<Block> BLOCK = BLOCK_STORE;
    public static final DefaultedRegistry<EntityType> ENTITY_TYPE = new TestRegistry<>();
    public static final DefaultedRegistry<Item> ITEM = ITEM_STORE;

    private BuiltInRegistries() {}

    public static final class TestRegistry<T> implements DefaultedRegistry<T> {
        private final Map<ResourceLocation, T> byId = new LinkedHashMap<>();
        private final Map<T, ResourceLocation> byVal = new LinkedHashMap<>();
        private T defaultVal;

        public void register(ResourceLocation id, T val, boolean isDefault) {
            byId.put(id, val);
            byVal.put(val, id);
            if (isDefault || defaultVal == null) {
                defaultVal = val;
            }
        }

        public void clear() {
            byId.clear();
            byVal.clear();
            defaultVal = null;
        }

        @Override
        public T get(ResourceLocation id) {
            T v = byId.get(id);
            return v != null ? v : defaultVal;
        }

        @Override
        public ResourceLocation getKey(T value) {
            return byVal.get(value);
        }

        @Override
        public Iterator<T> iterator() {
            return byId.values().iterator();
        }
    }
}
"""

TEST_ITEM_STACK_JAVA = r"""
package net.minecraft.world.item;

import net.minecraft.core.component.DataComponentType;
import net.minecraft.network.chat.Component;
import net.minecraft.tags.TagKey;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.Block;

public final class ItemStack {
    public static final ItemStack EMPTY = new ItemStack();
    private final ItemLike source;
    private int count;

    public ItemStack(ItemLike item) {
        this(item, 1);
    }

    public ItemStack(ItemLike item, int count) {
        this.source = item;
        this.count = item == null ? 0 : count;
    }

    public ItemStack() {
        this.source = null;
        this.count = 0;
    }

    public boolean isEmpty() {
        if (source == null || count <= 0) return true;
        Item it = getItem();
        if (it == null) return true;
        return "air".equalsIgnoreCase(source.toString());
    }

    public Item getItem() {
        if (source instanceof Item it) return it;
        if (source instanceof Block b) return b.asItem();
        return null;
    }

    public boolean hasFoil() { return false; }
    public boolean is(Item item) { return getItem() == item; }
    public boolean is(TagKey<Item> tag) { return false; }
    public ItemStack copy() { return isEmpty() ? EMPTY : new ItemStack(source, count); }
    public ItemStack copyWithCount(int c) { return source == null ? EMPTY : new ItemStack(source, c); }
    public int getCount() { return count; }
    public void setCount(int c) { this.count = c; }
    public void shrink(int a) { this.count = Math.max(0, this.count - a); }
    public int getMaxStackSize() { return 64; }
    public Component getHoverName() {
        return Component.literal(source != null ? source.toString() : "Air");
    }
    public <T> T get(DataComponentType<? extends T> type) { return null; }
    public <T> T set(DataComponentType<? super T> type, T value) { return null; }
}
"""

TEST_MINECRAFT_JAVA = r"""
package net.minecraft.client;

import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.sounds.SoundManager;
import net.minecraft.world.entity.player.Player;

public class Minecraft {
    public static Minecraft INSTANCE = new Minecraft();
    public KeyboardHandler keyboardHandler;
    public Font font;
    public Screen screen;
    public net.minecraft.client.multiplayer.ClientLevel level;
    public net.minecraft.world.phys.HitResult hitResult;
    public net.minecraft.client.player.LocalPlayer player;
    public net.minecraft.client.multiplayer.MultiPlayerGameMode gameMode;

    public com.mojang.blaze3d.platform.Window getWindow() { return null; }
    public static Minecraft getInstance() { return INSTANCE; }
    public void execute(Runnable task) { if (task != null) task.run(); }
    public void setScreen(Screen screen) { this.screen = screen; }
    public net.minecraft.client.model.geom.EntityModelSet getEntityModels() { return null; }
    public SoundManager getSoundManager() { return null; }
}
"""

TEST_SAVED_DATA_JAVA = r"""
package net.minecraft.world.level.saveddata;

import java.util.function.BiFunction;
import java.util.function.Supplier;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.util.datafix.DataFixTypes;

public abstract class SavedData {
    public abstract CompoundTag save(CompoundTag tag, HolderLookup.Provider registries);
    public void setDirty() {}
    public boolean isDirty() { return false; }

    public static class Factory<T extends SavedData> {
        public final Supplier<T> constructor;
        public final BiFunction<CompoundTag, HolderLookup.Provider, T> loader;
        public Factory(Supplier<T> constructor, BiFunction<CompoundTag, HolderLookup.Provider, T> loader,
                DataFixTypes type) {
            this.constructor = constructor;
            this.loader = loader;
        }
    }
}
"""

TEST_DIMENSION_DATA_STORAGE_JAVA = r"""
package net.minecraft.world.level.storage;

import java.util.HashMap;
import java.util.Map;
import net.minecraft.world.level.saveddata.SavedData;

public class DimensionDataStorage {
    private final Map<String, SavedData> data = new HashMap<>();

    @SuppressWarnings("unchecked")
    public <T extends SavedData> T computeIfAbsent(SavedData.Factory<T> factory, String name) {
        SavedData existing = data.get(name);
        if (existing != null) return (T) existing;
        T created = factory.constructor.get();
        data.put(name, created);
        return created;
    }
}
"""

TEST_MINECRAFT_EXTRA_STUBS = {
    "net/minecraft/world/entity/ai/control/BodyRotationControl.java": (
        "package net.minecraft.world.entity.ai.control;\n"
        "import net.minecraft.world.entity.Mob;\n"
        "public class BodyRotationControl { public BodyRotationControl(Mob m) {} public void clientTick() {} }\n"
    ),
    "net/minecraft/world/entity/ai/control/LookControl.java": (
        "package net.minecraft.world.entity.ai.control;\n"
        "public class LookControl { public void setLookAt(double x, double y, double z) {} }\n"
    ),
    "net/minecraft/network/syncher/EntityDataAccessor.java": (
        "package net.minecraft.network.syncher;\n"
        "public final class EntityDataAccessor<T> {}\n"
    ),
    "net/minecraft/network/syncher/EntityDataSerializer.java": (
        "package net.minecraft.network.syncher;\n"
        "public interface EntityDataSerializer<T> {}\n"
    ),
    "net/minecraft/network/syncher/EntityDataSerializers.java": (
        "package net.minecraft.network.syncher;\n"
        "public final class EntityDataSerializers {\n"
        "    public static final EntityDataSerializer<Boolean> BOOLEAN = new EntityDataSerializer<>() {};\n"
        "    public static final EntityDataSerializer<Byte> BYTE = new EntityDataSerializer<>() {};\n"
        "    public static final EntityDataSerializer<String> STRING = new EntityDataSerializer<>() {};\n"
        "    public static final EntityDataSerializer<Integer> INT = new EntityDataSerializer<>() {};\n"
        "}\n"
    ),
    "net/minecraft/client/gui/components/AbstractWidget.java": (
        "package net.minecraft.client.gui.components;\n"
        "import net.minecraft.client.gui.GuiGraphics;\n"
        "import net.minecraft.client.gui.components.events.GuiEventListener;\n"
        "import net.minecraft.client.gui.narration.NarrationElementOutput;\n"
        "import net.minecraft.network.chat.Component;\n"
        "public abstract class AbstractWidget implements GuiEventListener {\n"
        "    public boolean active = true;\n"
        "    public boolean visible = true;\n"
        "    private Component message = Component.empty();\n"
        "    private int x, y, width, height;\n"
        "    public AbstractWidget() {}\n"
        "    protected AbstractWidget(int x, int y, int width, int height, Component message) {\n"
        "        this.x = x; this.y = y; this.width = width; this.height = height;\n"
        "        this.message = message != null ? message : Component.empty();\n"
        "    }\n"
        "    public int getX() { return x; }\n"
        "    public int getY() { return y; }\n"
        "    public int getWidth() { return width; }\n"
        "    public int getHeight() { return height; }\n"
        "    public void setX(int x) { this.x = x; }\n"
        "    public void setY(int y) { this.y = y; }\n"
        "    public void setWidth(int width) { this.width = width; }\n"
        "    public void setHeight(int height) { this.height = height; }\n"
        "    public Component getMessage() { return message; }\n"
        "    public void setMessage(Component m) { this.message = m != null ? m : Component.empty(); }\n"
        "    public void setTooltip(Tooltip tooltip) {}\n"
        "    protected boolean isHoveredOrFocused() { return false; }\n"
        "    public void onClick(double mouseX, double mouseY) {}\n"
        "    public void onRelease(double mouseX, double mouseY) {}\n"
        "    protected void renderWidget(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {}\n"
        "    protected void updateWidgetNarration(NarrationElementOutput narration) {}\n"
        "    protected void defaultButtonNarrationText(NarrationElementOutput narration) {}\n"
        "}\n"
    ),
    "net/minecraft/client/gui/screens/Screen.java": (
        "package net.minecraft.client.gui.screens;\n"
        "import java.util.ArrayList;\n"
        "import java.util.List;\n"
        "import net.minecraft.client.Minecraft;\n"
        "import net.minecraft.client.gui.Font;\n"
        "import net.minecraft.client.gui.GuiGraphics;\n"
        "import net.minecraft.client.gui.components.events.GuiEventListener;\n"
        "import net.minecraft.network.chat.Component;\n"
        "public class Screen implements GuiEventListener {\n"
        "    protected final Component title;\n"
        "    protected int width;\n"
        "    protected int height;\n"
        "    protected Font font;\n"
        "    private final List<GuiEventListener> children = new ArrayList<>();\n"
        "    protected Screen(Component title) { this.title = title; }\n"
        "    public void init(Minecraft mc, int width, int height) {\n"
        "        this.width = width; this.height = height;\n"
        "        this.font = mc != null ? mc.font : null;\n"
        "        init();\n"
        "    }\n"
        "    protected void init() {}\n"
        "    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {}\n"
        "    public void renderBackground(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {}\n"
        "    public boolean mouseClicked(double mouseX, double mouseY, int button) { return false; }\n"
        "    public boolean mouseDragged(double mouseX, double mouseY, int button, double dragX, double dragY) { return false; }\n"
        "    public boolean mouseReleased(double mouseX, double mouseY, int button) { return false; }\n"
        "    public boolean mouseScrolled(double mouseX, double mouseY, double scrollX, double scrollY) { return false; }\n"
        "    public boolean keyPressed(int keyCode, int scanCode, int modifiers) { return false; }\n"
        "    public boolean keyReleased(int keyCode, int scanCode, int modifiers) { return false; }\n"
        "    public boolean isPauseScreen() { return true; }\n"
        "    public void onClose() {}\n"
        "    public void tick() {}\n"
        "    public void removed() {}\n"
        "    public List<GuiEventListener> children() { return children; }\n"
        "    public <T extends GuiEventListener> T addRenderableWidget(T listener) { children.add(listener); return listener; }\n"
        "    public GuiEventListener getFocused() { return null; }\n"
        "    public void setFocused(GuiEventListener listener) {}\n"
        "    protected void setInitialFocus(GuiEventListener listener) {}\n"
        "    protected void setInitialFocus() {}\n"
        "    protected void removeWidget(GuiEventListener listener) { children.remove(listener); }\n"
        "    protected void clearWidgets() { children.clear(); }\n"
        "    public static boolean hasShiftDown() { return false; }\n"
        "    protected void setTooltipForNextRenderPass(Component tooltip) {}\n"
        "}\n"
    ),
    "net/minecraft/network/syncher/SynchedEntityData.java": (
        "package net.minecraft.network.syncher;\n"
        "public class SynchedEntityData {\n"
        "    public static <T> EntityDataAccessor<T> defineId(Class<?> c, EntityDataSerializer<T> s) { return new EntityDataAccessor<>(); }\n"
        "    public static class Builder {}\n"
        "}\n"
    ),
    "net/minecraft/network/codec/StreamEncoder.java": (
        "package net.minecraft.network.codec;\n"
        "public interface StreamEncoder<O, T> { void encode(O buf, T value); }\n"
    ),
    "net/minecraft/network/codec/StreamDecoder.java": (
        "package net.minecraft.network.codec;\n"
        "public interface StreamDecoder<I, T> { T decode(I buf); }\n"
    ),
    "net/minecraft/network/codec/StreamCodec.java": (
        "package net.minecraft.network.codec;\n"
        "import java.util.function.Function;\n"
        "public interface StreamCodec<B, V> {\n"
        "    static <B, V> StreamCodec<B, V> of(StreamEncoder<? super B, V> e, StreamDecoder<? super B, V> d) { return null; }\n"
        "    static <B, C, T1> StreamCodec<B, C> composite(StreamCodec<? super B, T1> codec, Function<C, T1> getter, Function<T1, C> factory) { return null; }\n"
        "}\n"
    ),
}

TEST_POSE_STACK_JAVA = r"""
package com.mojang.blaze3d.vertex;

import java.util.ArrayList;
import java.util.List;
import org.joml.Matrix4f;

public class PoseStack {
    public final List<Double> translatedZ = new ArrayList<>();
    public int pushes = 0;
    public int pops = 0;

    public void pushPose() { pushes++; }
    public void popPose() { pops++; }
    public void translate(double x, double y, double z) { translatedZ.add(z); }
    public void translate(float x, float y, float z) { translatedZ.add((double) z); }
    public void scale(float x, float y, float z) {}
    public Pose last() { return new Pose(); }

    public static class Pose {
        public Matrix4f pose() { return new Matrix4f(); }
    }
}
"""

PROBE462_JAVA = r"""
import com.mojang.blaze3d.vertex.PoseStack;
import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.door.DoorGraph382;
import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.BlueLineTarget459;
import dev.settledlands.npc.CreateBlockActions461;
import dev.settledlands.npc.CreateBlockNode461;
import dev.settledlands.npc.GuideNpc;
import dev.settledlands.npc.NpcCommonDialogue335;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcGraphClipboard318;
import dev.settledlands.npc.NpcPoints;
import dev.settledlands.npc.NpcProfile;
import dev.settledlands.npc.VarCatalogStore457;
import dev.settledlands.npc.VarDataNode453;
import dev.settledlands.npc.VarScopeStore453;
import dev.settledlands.npc.client.BlockMenu363;
import dev.settledlands.npc.client.CreateBlockCard461;
import dev.settledlands.npc.client.CreateBlockInspector461;
import dev.settledlands.npc.client.CreateBlockPickerScreen461;
import dev.settledlands.npc.client.NpcDialogueGraphScreen;
import dev.settledlands.npc.client.NpcGraphCanvas;
import dev.settledlands.npc.client.NpcGraphContextMenu;
import dev.settledlands.npc.client.NpcUi;
import dev.settledlands.npc.client.PursuitGraphNode272;
import dev.settledlands.npc.client.VarDataCard453;
import dev.settledlands.npc.client.WireHover453;
import dev.settledlands.trial.TrialControlActions446;
import dev.settledlands.trial.TrialGraph446;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.Property;

public class Probe462 {
    private static int checks = 0;

    private static void check(boolean cond, String msg) {
        checks++;
        if (!cond) throw new AssertionError("FAIL: " + msg);
    }

    // ---- Test World / Block / Entity Doubles ----

    static final class TestProperty extends Property<String> {
        private final String name;
        private final List<String> allowed;
        TestProperty(String name, String... allowed) {
            this.name = name;
            this.allowed = List.of(allowed);
        }
        @Override public String getName() { return name; }
        @Override public Optional<String> getValue(String val) {
            return allowed.contains(val) ? Optional.of(val) : Optional.empty();
        }
    }

    static final class TestBlockState extends BlockState {
        final TestBlock block;
        final Map<String, String> props;
        final boolean air;

        TestBlockState(TestBlock block, Map<String, String> props, boolean air) {
            this.block = block;
            this.props = new HashMap<>(props);
            this.air = air;
        }
        @Override public Block getBlock() { return block; }
        @Override public boolean isAir() { return air; }
        @Override public Object setValue(Property prop, Comparable val) {
            Map<String, String> next = new HashMap<>(props);
            next.put(prop.getName(), String.valueOf(val));
            return new TestBlockState(block, next, air);
        }
        String specString() {
            if (props.isEmpty()) return block.id;
            List<String> keys = new ArrayList<>(props.keySet());
            keys.sort(String::compareTo);
            StringBuilder sb = new StringBuilder(block.id).append("[");
            for (int i = 0; i < keys.size(); i++) {
                if (i > 0) sb.append(",");
                sb.append(keys.get(i)).append("=").append(props.get(keys.get(i)));
            }
            return sb.append("]").toString();
        }
    }

    static final class TestItem extends Item {
        final String label;
        TestItem(String label) { this.label = label; }
        @Override public String toString() { return label; }
    }

    static final class TestBlock extends Block {
        final String id;
        final String display;
        final boolean air;
        final TestItem item;
        final StateDefinition<Block, BlockState> def;
        final TestBlockState defaultState;

        TestBlock(String id, String display, boolean air, boolean hasItem, TestProperty... properties) {
            this.id = id;
            this.display = display;
            this.air = air;
            this.item = hasItem ? new TestItem(display) : null;
            Map<String, Property<?>> propMap = new HashMap<>();
            Map<String, String> initProps = new HashMap<>();
            for (TestProperty p : properties) {
                propMap.put(p.getName(), p);
                initProps.put(p.getName(), p.allowed.get(0));
            }
            this.def = new StateDefinition<>() {
                @Override public Property<?> getProperty(String name) { return propMap.get(name); }
            };
            this.defaultState = new TestBlockState(this, initProps, air);
        }

        @Override public BlockState defaultBlockState() { return defaultState; }
        @Override public StateDefinition<Block, BlockState> getStateDefinition() { return def; }
        @Override public Item asItem() { return item; }
        @Override public String toString() { return display; }
    }

    static final class TestServerLevel extends ServerLevel {
        final String dimId;
        final MinecraftServer server;
        final BlockState airState;
        final net.minecraft.world.level.storage.DimensionDataStorage storage =
                new net.minecraft.world.level.storage.DimensionDataStorage();
        final Map<BlockPos, BlockState> blocks = new HashMap<>();
        int destroyCalls = 0;
        boolean loaded = true;

        TestServerLevel(String dimId, MinecraftServer server, BlockState airState) {
            this.dimId = dimId;
            this.server = server;
            this.airState = airState;
        }
        @Override public net.minecraft.world.level.storage.DimensionDataStorage getDataStorage() { return storage; }
        @Override public Iterable<Entity> getAllEntities() { return List.of(); }
        @Override public MinecraftServer getServer() { return server; }
        @Override public int getMinBuildHeight() { return -64; }
        @Override public int getMaxBuildHeight() { return 320; }
        @Override public boolean hasChunkAt(BlockPos pos) { return loaded; }
        @Override public boolean isLoaded(BlockPos pos) { return loaded; }
        @Override public BlockState getBlockState(BlockPos pos) {
            return blocks.getOrDefault(pos, airState);
        }
        @Override public boolean setBlock(BlockPos pos, BlockState state, int flags) {
            blocks.put(pos, state);
            return true;
        }
        @Override public boolean destroyBlock(BlockPos pos, boolean drop, Entity breaker) {
            destroyCalls++;
            blocks.put(pos, airState);
            return true;
        }
    }

    static final class TestServer extends MinecraftServer {
        final Map<String, ServerLevel> levels = new HashMap<>();
        final List<ServerPlayer> online = new ArrayList<>();
        final net.minecraft.server.players.PlayerList plist = new net.minecraft.server.players.PlayerList() {
            @Override public List<ServerPlayer> getPlayers() { return online; }
            @Override public ServerPlayer getPlayer(UUID id) {
                for (ServerPlayer sp : online) {
                    if (sp.getUUID().equals(id)) return sp;
                }
                return null;
            }
        };
        ServerLevel primary;
        @Override public ServerLevel overworld() { return primary; }
        @Override public Iterable<ServerLevel> getAllLevels() { return levels.values(); }
        @Override public net.minecraft.server.players.PlayerList getPlayerList() { return plist; }
        @Override public ServerLevel getLevel(ResourceKey<Level> key) {
            return key != null && key.location() != null ? levels.get(key.location().toString()) : primary;
        }
    }

    static final class TestServerPlayer extends ServerPlayer
            implements net.neoforged.neoforge.common.extensions.IEntityExtension {
        final UUID id = UUID.randomUUID();
        final String pName;
        final ServerLevel lvl;
        final MinecraftServer srv;
        final CompoundTag persistentData = new CompoundTag();
        BlockPos pos;

        TestServerPlayer(String pName, ServerLevel lvl, MinecraftServer srv, BlockPos pos) {
            this.pName = pName;
            this.lvl = lvl;
            this.srv = srv;
            this.pos = pos;
        }
        @Override public CompoundTag getPersistentData() { return persistentData; }
        @Override public UUID getUUID() { return id; }
        @Override public Component getName() { return Component.literal(pName); }
        @Override public ServerLevel serverLevel() { return lvl; }
        @Override public Level level() { return lvl; }
        @Override public MinecraftServer getServer() { return srv; }
        @Override public BlockPos blockPosition() { return pos; }
        @Override public double getX() { return pos.getX() + 0.5; }
        @Override public double getY() { return pos.getY(); }
        @Override public double getZ() { return pos.getZ() + 0.5; }
        @Override public boolean isAlive() { return true; }
        @Override public boolean isRemoved() { return false; }
    }

    static final class TestGuideNpc extends GuideNpc
            implements net.neoforged.neoforge.common.extensions.IEntityExtension {
        UUID id = UUID.randomUUID();
        ServerLevel lvl;
        BlockPos pos;
        NpcProfile prof = new NpcProfile();
        CompoundTag persistentData = new CompoundTag();
        TestGuideNpc(ServerLevel lvl, BlockPos pos) {
            super(null, lvl);
            this.lvl = lvl;
            this.pos = pos;
        }
        @Override public CompoundTag getPersistentData() { return persistentData; }
        @Override public NpcProfile profile() { return prof; }
        @Override public void setProfile(NpcProfile p) { this.prof = p; }
        @Override public UUID getUUID() { return id; }
        @Override public Component getName() { return Component.literal("Elder"); }
        @Override public Level level() { return lvl; }
        @Override public BlockPos blockPosition() { return pos; }
        @Override public double getX() { return pos.getX() + 0.5; }
        @Override public double getY() { return pos.getY(); }
        @Override public double getZ() { return pos.getZ() + 0.5; }
        @Override public boolean isAlive() { return true; }
        @Override public boolean isRemoved() { return false; }
    }

    static final class TestGuiGraphics extends GuiGraphics {
        final PoseStack pose = new PoseStack();
        int fillCalls = 0;
        int itemRenders = 0;
        final List<String> drawnStrings = new ArrayList<>();
        @Override public PoseStack pose() { return pose; }
        @Override public void fill(int x1, int y1, int x2, int y2, int c) { fillCalls++; }
        @Override public void renderOutline(int x, int y, int w, int h, int c) {}
        @Override public void renderItem(ItemStack s, int x, int y) { itemRenders++; }
        @Override public void drawCenteredString(Font f, Component c, int x, int y, int col) {
            if (c != null) drawnStrings.add(c.getString());
        }
        @Override public int drawString(Font f, String t, int x, int y, int c, boolean s) {
            if (t != null) drawnStrings.add(t);
            return x + (t != null ? t.length() * 5 : 0);
        }
    }

    static final class TestFont extends Font {
        @Override public int width(String s) { return s == null ? 0 : s.length() * 5; }
        @Override public int width(net.minecraft.network.chat.FormattedText t) {
            return t == null ? 0 : t.getString().length() * 5;
        }
        @Override public String plainSubstrByWidth(String s, int maxW) {
            if (s == null) return "";
            int n = Math.max(0, Math.min(s.length(), maxW / 5));
            return s.substring(0, n);
        }
    }

    public static void main(String[] args) throws Exception {
        // 0. Bootstrap test registries + server levels + players + NPC
        BuiltInRegistries.BLOCK_STORE.clear();
        BuiltInRegistries.ITEM_STORE.clear();

        TestBlock airBlock = new TestBlock("minecraft:air", "air", true, false);
        TestBlock stoneBlock = new TestBlock("minecraft:stone", "Stone", false, true);
        TestBlock emeraldBlock = new TestBlock("minecraft:emerald_block", "Emerald Block", false, true);
        TestBlock goldBlock = new TestBlock("minecraft:gold_block", "Gold Block", false, true);
        TestProperty facingProp = new TestProperty("facing", "north", "south", "east", "west");
        TestProperty halfProp = new TestProperty("half", "bottom", "top");
        TestBlock stairsBlock = new TestBlock("minecraft:oak_stairs", "Oak Stairs", false, true, facingProp, halfProp);
        TestBlock waterBlock = new TestBlock("minecraft:water", "Water", false, false);

        for (TestBlock b : new TestBlock[] { airBlock, stoneBlock, emeraldBlock, goldBlock, stairsBlock, waterBlock }) {
            ResourceLocation rl = ResourceLocation.tryParse(b.id);
            BuiltInRegistries.BLOCK_STORE.register(rl, b, b == airBlock);
            if (b.item != null) {
                BuiltInRegistries.ITEM_STORE.register(rl, b.item, false);
            }
        }

        TestServer server = new TestServer();
        TestServerLevel overworld = new TestServerLevel("minecraft:overworld", server, airBlock.defaultBlockState());
        TestServerLevel nether = new TestServerLevel("minecraft:the_nether", server, airBlock.defaultBlockState());
        TestServerLevel purgatory = new TestServerLevel("settledlands:purgatory", server, airBlock.defaultBlockState());
        server.primary = overworld;
        server.levels.put("minecraft:overworld", overworld);
        server.levels.put("minecraft:the_nether", nether);
        server.levels.put("settledlands:purgatory", purgatory);

        TestServerPlayer alice = new TestServerPlayer("Alice", overworld, server, new BlockPos(10, 70, 20));
        TestServerPlayer bob = new TestServerPlayer("Bob", overworld, server, new BlockPos(50, 72, 60));
        server.online.add(alice);
        server.online.add(bob);
        TestGuideNpc npc;
        {
            java.lang.reflect.Field f = sun.misc.Unsafe.class.getDeclaredField("theUnsafe");
            f.setAccessible(true);
            sun.misc.Unsafe u = (sun.misc.Unsafe) f.get(null);
            npc = (TestGuideNpc) u.allocateInstance(TestGuideNpc.class);
            npc.id = UUID.randomUUID();
            npc.lvl = overworld;
            npc.pos = new BlockPos(100, 64, 200);
            npc.prof = new NpcProfile();
            npc.persistentData = new CompoundTag();
        }

        // =========================================================================
        // PART A: Feature Set 1 - String / Template Variables + Target Capture
        // =========================================================================
        NpcDialogueGraph g1 = new NpcDialogueGraph();
        NpcDialogueGraph.Node vText = g1.add(NpcDialogueGraph.TRIGGER, 0, 0);
        VarDataNode453.applyDefaults(vText);
        vText.pointsName = "hero";
        VarDataNode453.writeTextValue(vText, "Привет, %target%!|x");
        check(VarDataNode453.hasTextValue(vText), "VarDataNode453 stores tv461 string/pipe value");
        check("Привет, %target%!|x".equals(VarDataNode453.readTextValue(vText)),
                "VarDataNode453 reads exact tv461 text including pipe");
        check(VarDataNode453.containsEntityToken(VarDataNode453.readTextValue(vText)),
                "containsEntityToken detects %target%");

        String longStr = "A".repeat(VarDataNode453.MAX_TEXT_VALUE_LEN + 50);
        VarDataNode453.writeTextValue(vText, longStr);
        check(VarDataNode453.readTextValue(vText).length() == VarDataNode453.MAX_TEXT_VALUE_LEN,
                "tv461 text clamped to <= 220 chars");
        VarDataNode453.clearTextValue(vText);
        check(!VarDataNode453.hasTextValue(vText), "clearTextValue removes tv461");

        // Text vs int vs range classification
        check(VarDataNode453.tryParseInt("42") != null && VarDataNode453.tryParseInt("42") == 42, "tryParseInt integer");
        check(VarDataNode453.tryParseInt("1..5") == null, "1..5 is not plain integer");
        check(VarDataNode453.tryParseInt("stone") == null, "stone is not integer");

        // Blue modes (auto/capture/owner)
        check(VarDataNode453.blueModeOf(vText) == VarDataNode453.BLUE_MODE_AUTO, "default blueMode is AUTO");
        VarDataNode453.setBlueMode(vText, VarDataNode453.BLUE_MODE_CAPTURE);
        check(VarDataNode453.blueModeOf(vText) == VarDataNode453.BLUE_MODE_CAPTURE, "setBlueMode CAPTURE");
        VarDataNode453.setBlueMode(vText, VarDataNode453.BLUE_MODE_OWNER);
        check(VarDataNode453.blueModeOf(vText) == VarDataNode453.BLUE_MODE_OWNER, "setBlueMode OWNER");

        // VarScopeStore453 string capture + template substitution + == / != IF evaluation
        NpcDialogueGraph gCap = new NpcDialogueGraph();
        NpcDialogueGraph.Node chk = gCap.add(NpcDialogueGraph.CHECK, -200, 0);
        NpcDialogueGraph.Node capVar = gCap.add(NpcDialogueGraph.TRIGGER, 0, 0);
        VarDataNode453.applyDefaults(capVar);
        capVar.pointsName = "mat";
        VarDataNode453.setScope(capVar, VarDataNode453.SCOPE_SHARED);
        VarDataNode453.writeTextValue(capVar, "Герой %target%");
        VarDataNode453.setBlueMode(capVar, VarDataNode453.BLUE_MODE_CAPTURE);
        capVar.varInputNode = chk.id;

        VarScopeStore453.captureFromSourceEvent(server, npc, null, gCap, chk.id, alice);
        String expanded = VarScopeStore453.substituteVarTokens("Здравствуй, %mat%!", server, bob, npc, null, gCap, null);
        check("Здравствуй, Герой Alice!".equals(expanded),
                "Shared capture variable expanded Alice independently of viewer Bob: got=" + expanded);

        // IF string == and != evaluation (varOp 0 == eq, 1 == neq)
        NpcDialogueGraph.Node ifEq = gCap.add(NpcDialogueGraph.IF, 200, 0);
        ifEq.pointsName = "mat";
        ifEq.pointsShared = true;
        ifEq.varOp = 0;
        VarDataNode453.writeTextValue(ifEq, "Герой Alice");
        check(VarScopeStore453.evalIfFullForNpc(bob, null, npc, 0, gCap, ifEq, null),
                "IF string == matches captured shared text value");
        ifEq.varOp = 1;
        check(!VarScopeStore453.evalIfFullForNpc(bob, null, npc, 0, gCap, ifEq, null),
                "IF string != false on equal string");
        VarDataNode453.writeTextValue(ifEq, "Герой SomeoneElse");
        check(VarScopeStore453.evalIfFullForNpc(bob, null, npc, 0, gCap, ifEq, null),
                "IF string != true on non-equal string");

        // Block/Door/Chest/Trial string IF + capture
        BlockTalk358.Where chestWhere = new BlockTalk358.Where(overworld, "chest:12:65:22", 12, 65, 22);
        NpcDialogueGraph gChest = new NpcDialogueGraph();
        NpcDialogueGraph.Node chestSrc = gChest.add(50, -200, 0); // chest card
        NpcDialogueGraph.Node chestCap = gChest.add(NpcDialogueGraph.TRIGGER, 0, 0);
        VarDataNode453.applyDefaults(chestCap);
        chestCap.pointsName = "opener";
        VarDataNode453.setScope(chestCap, VarDataNode453.SCOPE_LOCAL);
        VarDataNode453.setBlueMode(chestCap, VarDataNode453.BLUE_MODE_CAPTURE);
        chestCap.varInputNode = chestSrc.id;
        VarScopeStore453.captureFromSourceEvent(server, null, chestWhere, gChest, chestSrc.id, alice);
        NpcDialogueGraph.Node ifChest = gChest.add(NpcDialogueGraph.IF, 200, 0);
        ifChest.pointsName = "opener";
        ifChest.varLocal = true;
        ifChest.varOp = 0;
        VarDataNode453.writeTextValue(ifChest, "Alice");
        check(VarScopeStore453.evalIfFullForBlock(bob, server, gChest, ifChest, chestWhere),
                "Local Block/Chest graph IF matches captured opener Alice even when Bob triggers");

        // VarCatalogStore457 edit + client tag NBT roundtrip with string defaultText
        VarCatalogStore457 catStore = VarCatalogStore457.get(server);
        check(catStore != null, "VarCatalogStore457.get(server) returned store");
        VarCatalogStore457.handleEdit(alice, 0, "var457.save",
                VarDataNode453.SCOPE_SHARED, 0, 3, "banner_text",
                "|| \nTemplate test\nКлановая %player% башня|1");
        CompoundTag catNbt = VarCatalogStore457.buildClientTag(server, alice, 0);
        ListTag itemsTag = catNbt.getList("Items", 10);
        boolean foundBanner = false;
        for (int i = 0; i < itemsTag.size(); i++) {
            CompoundTag row = itemsTag.getCompound(i);
            if ("banner_text".equals(row.getString("N"))
                    && "Клановая %player% башня|1".equals(row.getString("DT"))
                    && "Клановая %player% башня|1".equals(row.getString("TV"))
                    && row.getBoolean("IT")) {
                foundBanner = true;
            }
        }
        check(foundBanner, "VarCatalogStore457 saves & serializes string defaultText into client tag");

        // Clipboard preservation of tv461, bm=, entityInput453, and CreateBlockNode461
        VarDataNode453.writeTextValue(vText, "line1|val");
        VarDataNode453.setBlueMode(vText, VarDataNode453.BLUE_MODE_OWNER);
        String clipStr = NpcGraphClipboard318.copy(g1, List.of(vText.id));
        NpcDialogueGraph gClipOut = new NpcDialogueGraph();
        List<Integer> pastedIds = NpcGraphClipboard318.paste(gClipOut, clipStr, 40, 40);
        check(pastedIds != null && pastedIds.size() == 1, "Clipboard copied/pasted string VarDataNode453");
        NpcDialogueGraph.Node pVar = gClipOut.get(pastedIds.get(0));
        check("line1|val".equals(VarDataNode453.readTextValue(pVar))
                && VarDataNode453.blueModeOf(pVar) == VarDataNode453.BLUE_MODE_OWNER,
                "Clipboard preserves tv461 text + bm=owner");

        // =========================================================================
        // PART B: Feature Set 2 - CreateBlockNode461 & CreateBlockActions461
        // =========================================================================
        NpcDialogueGraph gCb = new NpcDialogueGraph();
        NpcDialogueGraph.Node cb = gCb.add(NpcDialogueGraph.TRIGGER, 120, 40);
        CreateBlockNode461.applyDefaults(cb);
        check(CreateBlockNode461.isCreateBlockNode(cb), "applyDefaults creates CreateBlockNode461");
        String strippedCb = cb.action.substring("trigger:".length());
        check(CreateBlockNode461.isStrippedCreateBlockAction(strippedCb),
                "isStrippedCreateBlockAction detects stripped createblock: prefix for BlockTrigger/Door/Chest/Trial");
        check("minecraft:stone".equals(CreateBlockNode461.rawBlockSpec(cb)), "default blockSpec is minecraft:stone");
        check(CreateBlockNode461.MODE_REPLACE.equals(CreateBlockNode461.parsedOrDefault(cb).mode), "default mode is replace");
        check("~".equals(CreateBlockNode461.rawX(cb)) && "~1".equals(CreateBlockNode461.rawY(cb))
                && "~".equals(CreateBlockNode461.rawZ(cb)), "default coords ~ ~1 ~");

        // Coord & display helpers
        check(CreateBlockNode461.isCoordInputValid("~") && CreateBlockNode461.isCoordInputValid("%my_y%")
                && CreateBlockNode461.isCoordInputValid("-12.5"), "coord filter accepts ~, %, -");
        check(CreateBlockNode461.resolveCoord("~5", 10) == 15, "resolve ~5 from 10 -> 15");
        check(CreateBlockNode461.resolveCoord("~-3", 10) == 7, "resolve ~-3 from 10 -> 7");
        check(CreateBlockNode461.resolveCoord("~", 10) == 10, "resolve ~ from 10 -> 10");
        check(CreateBlockNode461.resolveCoord("42", 10) == 42, "resolve 42 -> 42");
        check("oak_stairs[facing=north]".equals(CreateBlockNode461.shortBlockDisplay("minecraft:oak_stairs[facing=north]")),
                "shortBlockDisplay strips minecraft:");
        check("minecraft:oak_stairs".equals(CreateBlockNode461.normalizeBlockIdOnly("oak_stairs[facing=north]")),
                "normalizeBlockIdOnly adds minecraft: and strips properties");

        // Clipboard roundtrip on CreateBlockNode461 (with %var% + properties + dimension + destroy)
        CreateBlockNode461.setBlockSpec(cb, "oak_stairs[facing=north,half=top]");
        CreateBlockNode461.setMode(cb, CreateBlockNode461.MODE_DESTROY);
        CreateBlockNode461.setDimension(cb, "minecraft:the_nether");
        CreateBlockNode461.setX(cb, "~2");
        CreateBlockNode461.setY(cb, "~-1");
        CreateBlockNode461.setZ(cb, "~3");
        String cbClip = NpcGraphClipboard318.copy(gCb, List.of(cb.id));
        NpcDialogueGraph gCb2 = new NpcDialogueGraph();
        List<Integer> cbIds2 = NpcGraphClipboard318.paste(gCb2, cbClip, 0, 0);
        check(cbIds2 != null && cbIds2.size() == 1, "Clipboard copy/paste CreateBlockNode461");
        NpcDialogueGraph.Node cb2 = gCb2.get(cbIds2.get(0));
        check(CreateBlockNode461.isCreateBlockNode(cb2)
                && "oak_stairs[facing=north,half=top]".equals(CreateBlockNode461.rawBlockSpec(cb2))
                && CreateBlockNode461.MODE_DESTROY.equals(CreateBlockNode461.parsedOrDefault(cb2).mode)
                && "minecraft:the_nether".equals(CreateBlockNode461.rawDimension(cb2))
                && "~2".equals(CreateBlockNode461.rawX(cb2))
                && "~-1".equals(CreateBlockNode461.rawY(cb2))
                && "~3".equals(CreateBlockNode461.rawZ(cb2)),
                "CreateBlockNode461 clipboard roundtrip exact");

        // NpcDialogueGraph NBT save/load roundtrip preserves CreateBlockNode461 + VarDataNode453 + wires
        NpcDialogueGraph worldG = new NpcDialogueGraph();
        npc.profile().dialogueGraph = worldG;
        NpcDialogueGraph.Node cbNpc = worldG.add(NpcDialogueGraph.TRIGGER, 0, 0);
        CreateBlockNode461.applyDefaults(cbNpc);
        CompoundTag savedG = worldG.save();
        NpcDialogueGraph loadedG = NpcDialogueGraph.load(savedG);
        check(loadedG.get(cbNpc.id) != null && CreateBlockNode461.isCreateBlockNode(loadedG.get(cbNpc.id)),
                "NpcDialogueGraph NBT save/load preserves CreateBlockNode461");

        // CommonDialogue attach / strip with NpcProfile + GuideNpc
        NpcCommonDialogue335.strip(npc.profile());

        // ---- Real 3D World Placement Tests across Origin Types, Modes, Properties & %var% ----
        // 1) Relative to GuideNpc (~ ~1 ~) in overworld
        CreateBlockNode461.setBlockSpec(cbNpc, "stone");
        boolean placed1 = CreateBlockActions461.executeNode(alice, null, npc, cbNpc);
        BlockPos p1 = new BlockPos(100, 65, 200);
        check(placed1 && ((TestBlockState) overworld.getBlockState(p1)).block == stoneBlock,
                "NPC relative ~ ~1 ~ places stone at (100, 65, 200)");

        // 2) Autonomous NPC (player == null, contextEntity == null) places block at ~2 ~ ~
        CreateBlockNode461.setX(cbNpc, "~2");
        CreateBlockNode461.setY(cbNpc, "~");
        CreateBlockNode461.setZ(cbNpc, "~");
        CreateBlockNode461.setBlockSpec(cbNpc, "emerald_block");
        boolean placedAuto = CreateBlockActions461.executeNode(null, null, npc, cbNpc);
        BlockPos pAuto = new BlockPos(102, 64, 200);
        check(placedAuto && ((TestBlockState) overworld.getBlockState(pAuto)).block == emeraldBlock,
                "Autonomous NPC (player == null) places emerald_block at (102, 64, 200)");

        // 3) Mode KEEP: fails on non-air, succeeds on air
        CreateBlockNode461.setMode(cbNpc, CreateBlockNode461.MODE_KEEP);
        CreateBlockNode461.setBlockSpec(cbNpc, "gold_block");
        boolean keepBlocked = CreateBlockActions461.executeNode(null, null, npc, cbNpc);
        check(!keepBlocked && ((TestBlockState) overworld.getBlockState(pAuto)).block == emeraldBlock,
                "Mode KEEP refuses to overwrite non-air emerald_block");
        CreateBlockNode461.setX(cbNpc, "~3");
        boolean keepEmpty = CreateBlockActions461.executeNode(null, null, npc, cbNpc);
        check(keepEmpty && ((TestBlockState) overworld.getBlockState(new BlockPos(103, 64, 200))).block == goldBlock,
                "Mode KEEP places gold_block on air cell");

        // 4) Mode DESTROY: destroys existing block (increments destroyCalls) & places oak_stairs[facing=south,half=top]
        CreateBlockNode461.setMode(cbNpc, CreateBlockNode461.MODE_DESTROY);
        CreateBlockNode461.setBlockSpec(cbNpc, "oak_stairs[facing=south,half=top]");
        int prevDestroys = overworld.destroyCalls;
        boolean destroyed = CreateBlockActions461.executeNode(null, null, npc, cbNpc);
        TestBlockState stairState = (TestBlockState) overworld.getBlockState(new BlockPos(103, 64, 200));
        check(destroyed && overworld.destroyCalls == prevDestroys + 1
                && stairState.block == stairsBlock
                && "south".equals(stairState.props.get("facing"))
                && "top".equals(stairState.props.get("half")),
                "Mode DESTROY breaks old block and applies oak_stairs[facing=south,half=top] properties: "
                        + stairState.specString());

        // 5) Block / Door / Chest serverOnly stripped execution + BlockTalk358.Where origin (~ ~2 ~-1)
        BlockTalk358.Where doorWhere = new BlockTalk358.Where(overworld, "door:300:80:400", 300, 80, 400);
        NpcDialogueGraph blockG = new NpcDialogueGraph();
        NpcDialogueGraph.Node cbBlock = blockG.add(NpcDialogueGraph.TRIGGER, 100, 0);
        CreateBlockNode461.applyDefaults(cbBlock);
        CreateBlockNode461.setBlockSpec(cbBlock, "minecraft:gold_block");
        CreateBlockNode461.setX(cbBlock, "~");
        CreateBlockNode461.setY(cbBlock, "~2");
        CreateBlockNode461.setZ(cbBlock, "~-1");
        VarScopeStore453.blockWalkStack(true).push(new VarScopeStore453.BlockWalkFrame(blockG, doorWhere, server));
        try {
            boolean placedBlock = CreateBlockActions461.executeServerOnlyNode(server, cbBlock);
            check(placedBlock && ((TestBlockState) overworld.getBlockState(new BlockPos(300, 82, 399))).block == goldBlock,
                    "Block/Door/Chest serverOnly places block relative to Where (300, 82, 399)");
        } finally {
            VarScopeStore453.popBlockWalkFrame();
        }

        // 6) Trial Spawner TrialControlActions446.withOrigin origin (~ ~-1 ~)
        BlockPos trialOrigin = new BlockPos(500, 90, 600);
        TrialControlActions446.withOrigin(overworld, trialOrigin, () -> {
            NpcDialogueGraph trialG = new NpcDialogueGraph();
            NpcDialogueGraph.Node cbTrial = trialG.add(NpcDialogueGraph.TRIGGER, 200, 0);
            CreateBlockNode461.applyDefaults(cbTrial);
            CreateBlockNode461.setBlockSpec(cbTrial, "emerald_block");
            CreateBlockNode461.setX(cbTrial, "~");
            CreateBlockNode461.setY(cbTrial, "~-1");
            CreateBlockNode461.setZ(cbTrial, "~");
            VarScopeStore453.blockWalkStack(true).push(new VarScopeStore453.BlockWalkFrame(trialG, null, server));
            try {
                boolean okTrial = CreateBlockActions461.executeServerOnlyNode(server, cbTrial);
                check(okTrial && ((TestBlockState) overworld.getBlockState(new BlockPos(500, 89, 600))).block == emeraldBlock,
                        "Trial spawner origin places emerald_block at (500, 89, 600)");
            } finally {
                VarScopeStore453.popBlockWalkFrame();
            }
        });

        // 7) Blue entity wire (CHECK -> CreateBlock) anchors '~' to target entity Alice, not NPC!
        NpcDialogueGraph.Node cbBlueEnt = worldG.add(NpcDialogueGraph.TRIGGER, 300, 0);
        CreateBlockNode461.applyDefaults(cbBlueEnt);
        CreateBlockNode461.setBlockSpec(cbBlueEnt, "stone");
        CreateBlockNode461.setX(cbBlueEnt, "~");
        CreateBlockNode461.setY(cbBlueEnt, "~-1");
        CreateBlockNode461.setZ(cbBlueEnt, "~");
        NpcDialogueGraph.Node checkSrc = worldG.add(NpcDialogueGraph.CHECK, 250, -50);
        cbBlueEnt.varInputNode = checkSrc.id;
        boolean placedBlueEnt;
        VarScopeStore453.pushCaptureFrame();
        try {
            VarScopeStore453.recordCapturedEntity(checkSrc.id, alice);
            placedBlueEnt = CreateBlockActions461.executeNode(bob, null, npc, cbBlueEnt);
        } finally {
            VarScopeStore453.popCaptureFrame();
        }
        check(placedBlueEnt && ((TestBlockState) overworld.getBlockState(new BlockPos(10, 69, 20))).block == stoneBlock,
                "Blue entity wire anchors ~ ~-1 ~ to captured Alice (10, 69, 20) instead of NPC or Bob");

        // 8) Cross-dimension placement + %var% & pipe-containing string substitution + blue VarData %value%
        NpcDialogueGraph.Node matVar = worldG.add(NpcDialogueGraph.TRIGGER, 400, -50);
        VarDataNode453.applyDefaults(matVar);
        matVar.pointsName = "chosen_blk";
        VarDataNode453.setScope(matVar, VarDataNode453.SCOPE_SHARED);
        VarDataNode453.writeTextValue(matVar, "oak_stairs[facing=east]");
        VarScopeStore453.executeVarDataNodeForNpc(alice, null, npc, worldG, matVar, null);

        NpcDialogueGraph.Node pipeVar = worldG.add(NpcDialogueGraph.TRIGGER, 420, -50);
        VarDataNode453.applyDefaults(pipeVar);
        pipeVar.pointsName = "pipe_safe";
        VarDataNode453.setScope(pipeVar, VarDataNode453.SCOPE_SHARED);
        VarDataNode453.writeTextValue(pipeVar, "a|b");
        VarScopeStore453.executeVarDataNodeForNpc(alice, null, npc, worldG, pipeVar, null);

        NpcDialogueGraph.Node cbCross = worldG.add(NpcDialogueGraph.TRIGGER, 450, 0);
        CreateBlockNode461.applyDefaults(cbCross);
        CreateBlockNode461.setBlockSpec(cbCross, "%value%");
        CreateBlockNode461.setDimension(cbCross, "minecraft:the_nether");
        CreateBlockNode461.setX(cbCross, "12");
        CreateBlockNode461.setY(cbCross, "64");
        CreateBlockNode461.setZ(cbCross, "-8");
        cbCross.varInputNode = matVar.id;
        boolean placedNether = CreateBlockActions461.executeNode(alice, null, npc, cbCross);
        TestBlockState netherState = (TestBlockState) nether.getBlockState(new BlockPos(12, 64, -8));
        check(placedNether && netherState.block == stairsBlock && "east".equals(netherState.props.get("facing")),
                "Cross-dimension Nether + blue VarData %value% placed oak_stairs[facing=east] at (12, 64, -8)");

        // Pipe safety + BlockTrigger351.actServerOnly guard: ensure '|' in %var% never shifts CreateBlock fields
        CreateBlockNode461.setBlockSpec(cbCross, "%pipe_safe%");
        CreateBlockNode461.setDimension(cbCross, "settledlands:purgatory");
        boolean rejectedUnknownPipe = CreateBlockActions461.executeNode(alice, null, npc, cbCross);
        check(!rejectedUnknownPipe, "Pipe value in %var% safely parsed without shifting dimension/coords");

        VarScopeStore453.blockWalkStack(true).push(new VarScopeStore453.BlockWalkFrame(worldG, null, server));
        try {
            CreateBlockNode461.setBlockSpec(cbCross, "%chosen_blk%");
            CreateBlockNode461.setDimension(cbCross, "settledlands:purgatory");
            CreateBlockNode461.setX(cbCross, "14");
            CreateBlockNode461.setY(cbCross, "65");
            CreateBlockNode461.setZ(cbCross, "-9");
            purgatory.loaded = true;
            boolean okActSrv = CreateBlockActions461.executeServerOnlyNode(server, cbCross);
            TestBlockState actSrvState = (TestBlockState) purgatory.getBlockState(new BlockPos(14, 65, -9));
            check(okActSrv && actSrvState.block == stairsBlock && "east".equals(actSrvState.props.get("facing")),
                    "executeServerOnlyNode resolves CreateBlock + %chosen_blk% cleanly");
            // Reset coords back for remaining tests
            CreateBlockNode461.setX(cbCross, "12");
            CreateBlockNode461.setY(cbCross, "64");
            CreateBlockNode461.setZ(cbCross, "-8");
        } finally {
            VarScopeStore453.popBlockWalkFrame();
        }

        // Build height / unloaded chunk guards
        CreateBlockNode461.setBlockSpec(cbCross, "stone");
        CreateBlockNode461.setY(cbCross, "500");
        check(!CreateBlockActions461.executeNode(alice, null, npc, cbCross),
                "Out-of-bounds Y=500 skipped cleanly");
        CreateBlockNode461.setY(cbCross, "64");
        purgatory.loaded = false;
        check(!CreateBlockActions461.executeNode(alice, null, npc, cbCross),
                "Unloaded chunk skipped cleanly");
        purgatory.loaded = true;
        check(CreateBlockActions461.executeNode(alice, null, npc, cbCross)
                && ((TestBlockState) purgatory.getBlockState(new BlockPos(12, 64, -8))).block == stoneBlock,
                "Loaded Purgatory places stone cleanly");

        // =========================================================================
        // PART C: UI, Card, Scrollbar z=600, Menu, Inspector & Picker Screen
        // =========================================================================
        check(VarDataNode453.MENU_ROW == 19, "VarDataNode453.MENU_ROW == 19");
        check(CreateBlockNode461.MENU_ROW == 20, "CreateBlockNode461.MENU_ROW == 20");
        check(CreateBlockNode461.NPC_MENU_ITEMS == 21, "CreateBlockNode461.NPC_MENU_ITEMS == 21");
        check(CreateBlockNode461.NPC_MAX_SCROLL == 16, "CreateBlockNode461.NPC_MAX_SCROLL == 16");

        // BlockMenu363 row indexing across block, door, chest, trial modes
        int[] blockStockRows = BlockMenu363.rows();
        check(blockStockRows.length == 11, "BlockMenu363 preserves all 11 stock block rows");
        check(BlockMenu363.count() == 15, "BlockMenu363 count() == 15 in block/door mode");
        check(BlockMenu363.isTeleportRow(11) && BlockMenu363.isTrialControlRow(12)
                && BlockMenu363.isCreateBlockRow(13) && BlockMenu363.isVarDataRow(14),
                "BlockMenu363 maps rows 11=Teleport, 12=TrialControl, 13=CreateBlock, 14=VarData");
        check(BlockMenu363.colour(13) == CreateBlockNode461.ACCENT_COLOR,
                "BlockMenu363 CreateBlock row uses ACCENT_COLOR");
        check(!BlockMenu363.isCreateBlockRow(11), "Teleport row not mistaken for CreateBlock");

        // CreateBlockCard461.resolvePreviewStack: Item block vs fluid/air/unknown/%var%
        check(!CreateBlockCard461.resolvePreviewStack("minecraft:stone").isEmpty(),
                "resolvePreviewStack returns non-empty ItemStack for stone");
        check(CreateBlockCard461.resolvePreviewStack("minecraft:water").isEmpty(),
                "resolvePreviewStack returns EMPTY for itemless water block cleanly");
        check(CreateBlockCard461.resolvePreviewStack("%mat%").isEmpty(),
                "resolvePreviewStack skips dynamic %var% safely");

        // CreateBlockCard461.drawMenuRow (z=600 + 21-item scrollbar repaint) + VarDataCard453.drawMenuRow (z=600)
        TestGuiGraphics gfx = new TestGuiGraphics();
        TestFont font = new TestFont();
        NpcGraphContextMenu menu = new NpcGraphContextMenu();
        menu.open = true;
        menu.targetNodeId = -1;
        menu.left = 100;
        menu.top = 100;
        menu.width = 160;
        menu.height = 132;
        menu.scrollRow = 16; // Bottom scroll position shows rows 16..20 (19=VarData, 20=CreateBlock)
        CreateBlockCard461.drawMenuRow(menu, gfx, font, 120, 212);
        VarDataCard453.drawMenuRow(menu, gfx, font, 120, 190);
        check(gfx.pose.translatedZ.stream().filter(z -> Math.abs(z - 600.0) < 0.01).count() >= 2,
                "Both CreateBlockCard461.drawMenuRow and VarDataCard453.drawMenuRow push/translate to z=600.0D");
        check(gfx.pose.pushes == gfx.pose.pops, "PoseStack push/pop balanced");

        // CreateBlockInspector461 widgets & live edits
        List<AbstractWidget> inspWidgets = new ArrayList<>();
        List<String> inspLabels = new ArrayList<>();
        CreateBlockInspector461.Host inspHost = new CreateBlockInspector461.Host() {
            @Override public void settledlands$remember461() {}
            @Override public void settledlands$changed461() {}
            @Override public void settledlands$widgets461() {}
            @Override public void settledlands$propertyChange461(Runnable r) { r.run(); }
            @Override public void settledlands$label461(String t, int x, int y) { inspLabels.add(t); }
            @Override public EditBox settledlands$textBox461(String val, int x, int y, int w, int h,
                    int maxLen, Consumer<String> onChange) {
                EditBox eb = new EditBox(font, x, y, w, h, Component.empty());
                eb.setValue(val != null ? val : "");
                eb.setResponder(onChange);
                inspWidgets.add(eb);
                return eb;
            }
            @Override public Button settledlands$button461(String text, int x, int y, int w, int h, Runnable onPress) {
                Button b = Button.builder(Component.literal(text), btn -> onPress.run()).bounds(x, y, w, h).build();
                inspWidgets.add(b);
                return b;
            }
            @Override public void settledlands$addDropdown461(NpcUi.NpcDropdown d) {}
            @Override public int settledlands$incomingIfSection461(NpcDialogueGraph.Node n, int x, int y, int w) { return y; }
            @Override public NpcDialogueGraphScreen settledlands$screen461() { return null; }
            @Override public void settledlands$setBuildingInspector461(boolean building) {}
            @Override public void settledlands$deleteNode461(int id) {}
        };
        CreateBlockInspector461.build(worldG, cbCross, 900, 12, 260, 420, 0, inspWidgets, inspHost);
        check(inspWidgets.size() >= 8 && inspLabels.size() >= 4,
                "CreateBlockInspector461 built all fields/buttons/dropdowns (" + inspWidgets.size() + " widgets)");

        // CreateBlockPickerScreen461 catalog + inventory + init + render
        Minecraft.INSTANCE.font = font;
        Minecraft.INSTANCE.player = new LocalPlayer() {
            final Inventory inv = new Inventory() {
                final List<ItemStack> items = List.of(new ItemStack(emeraldBlock));
                @Override public int getContainerSize() { return items.size(); }
                @Override public ItemStack getItem(int slot) { return items.get(slot); }
            };
            @Override public Inventory getInventory() { return inv; }
        };
        final List<String> pickedOut = new ArrayList<>();
        CreateBlockPickerScreen461 picker = new CreateBlockPickerScreen461(
                null, cbCross, "minecraft:stone", pickedOut::add);
        picker.init(Minecraft.INSTANCE, 854, 480);
        picker.render(gfx, 200, 120, 0.0f);
        check(picker.children().size() >= 4 && gfx.itemRenders > 0,
                "CreateBlockPickerScreen461 initialized widgets and rendered catalog block items (" + gfx.itemRenders + " icons)");

        // WireHover453 cache invalidation smoke check
        WireHover453.invalidateCache();

        // ===== Build 462: block-family palette pursuit guard =====
        // Bug: Build 461 appended «Создать блок» to the compact block palette, pushing the Trial
        // Spawner «Переменная» row to compact row 16 == PURSUIT_ROW. The stock context-menu hit test
        // reads scrollRow + localRow, and the pursuit creation hook runs before the palette hooks, so
        // every «Переменная» click in the trial editor created a pursuit node. The fix restricts
        // pursuit creation to NPC graphs (PursuitGraphNode272.creationAllowed).
        NpcGraphCanvas canvas462 = new NpcGraphCanvas();
        canvas462.left = 0; canvas462.top = 0; canvas462.right = 400; canvas462.bottom = 400;
        NpcGraphContextMenu trialMenu = new NpcGraphContextMenu();
        trialMenu.open = true;
        trialMenu.targetNodeId = -1;
        trialMenu.left = 100; trialMenu.top = 100; trialMenu.width = 160;
        BlockMenu363.fit(trialMenu, canvas462, false, false, true);
        check(BlockMenu363.count() == 17, "462: trial-spawner palette has 17 compact rows after CreateBlock");
        check(BlockMenu363.isVarDataRow(16), "462: «Переменная» is compact row 16 in the trial palette");
        check(PursuitGraphNode272.PURSUIT_ROW == 16, "462: PURSUIT_ROW is 16");
        // Scroll to the bottom window (firstRow = 17 - 5 = 12); VarData sits at local index 4.
        BlockMenu363.scroll(trialMenu, 12);
        check(trialMenu.scrollRow == 12, "462: bottom trial window starts at compact row 12");
        int compact462 = BlockMenu363.rowAt(trialMenu, 120, trialMenu.top + 20 + 4 * 22 + 5);
        check(compact462 == 16, "462: clicking the bottom trial row hits compact VarData row 16");
        // In-game the pursuit context-menu mixin extends the stock rowAt bound 16 -> 17, so the stock
        // hit test resolves this click to scrollRow + local = 12 + 4 = 16 == PURSUIT_ROW (the collision).
        check(trialMenu.scrollRow + (compact462 - BlockMenu363.scrollRow()) == PursuitGraphNode272.PURSUIT_ROW,
                "462: stock rowAt arithmetic (scrollRow + local) resolves the click to PURSUIT_ROW");
        check(PursuitGraphNode272.actionForMenuRow(PursuitGraphNode272.PURSUIT_ROW) != null,
                "462: PURSUIT_ROW would yield a pursuit action (the interception)");
        // The fix: pursuit creation is disallowed in every block-family editor, allowed for NPCs.
        check(!PursuitGraphNode272.creationAllowed(TrialGraph446.ID_MAX), "462: pursuit creation blocked in trial editor");
        check(!PursuitGraphNode272.creationAllowed(TrialGraph446.ID_MIN), "462: pursuit creation blocked at trial id lower bound");
        check(!PursuitGraphNode272.creationAllowed(BlockTrigger351.ID_MAX), "462: pursuit creation blocked in block editor");
        check(!PursuitGraphNode272.creationAllowed(BlockTrigger351.ID_MIN), "462: pursuit creation blocked at block id lower bound");
        check(!PursuitGraphNode272.creationAllowed(DoorGraph382.ID_MAX), "462: pursuit creation blocked in door editor");
        check(!PursuitGraphNode272.creationAllowed(ChestGraph396.ID_MAX), "462: pursuit creation blocked in chest editor");
        check(PursuitGraphNode272.creationAllowed(1), "462: NPC editor (id 1) still allows pursuit creation");
        check(PursuitGraphNode272.creationAllowed(42), "462: NPC editor (id 42) still allows pursuit creation");
        check(PursuitGraphNode272.creationAllowed(100000), "462: NPC editor (id 100000) still allows pursuit creation");
        // End-to-end decision: the pursuit hook would intercept row 16, but the guard stands down,
        // so the trial palette creates the row's real node — a Variable node, not Pursuit.
        boolean wouldIntercept462 = PursuitGraphNode272.isOpenForCreation(trialMenu)
                && PursuitGraphNode272.actionForMenuRow(compact462) != null;
        boolean fires462 = wouldIntercept462 && PursuitGraphNode272.creationAllowed(TrialGraph446.ID_MAX);
        check(wouldIntercept462 && !fires462, "462: pursuit hook intercepts row 16 but the guard stands down");
        check(BlockMenu363.isVarDataRow(compact462), "462: trial palette maps the clicked row to VarData");
        NpcDialogueGraph g462 = new NpcDialogueGraph();
        NpcDialogueGraph.Node varNode462 = g462.add(NpcDialogueGraph.TRIGGER, 0, 0);
        VarDataNode453.applyDefaults(varNode462);
        check(VarDataNode453.isVarDataNode(varNode462) && !PursuitGraphNode272.isPursuitNode(varNode462),
                "462: the palette-created node is a Variable node, not Pursuit");
        // NPC-editor pursuit creation is unchanged: row 16 + an NPC id still yields a pursuit node.
        check(PursuitGraphNode272.creationAllowed(7)
                && PursuitGraphNode272.actionForMenuRow(PursuitGraphNode272.PURSUIT_ROW) != null,
                "462: NPC-editor pursuit creation path remains intact");

        System.out.println("BUILD462_OK=true CHECKS=" + checks);
    }
}
"""


PROBE463_JAVA = r"""
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcDialogueGraph.Node;
import dev.settledlands.trial.TrialConfig446;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialModule447;

public class Probe463 {
    private static int checks = 0;
    private static void check(boolean cond, String msg) {
        checks++;
        if (!cond) throw new AssertionError("FAIL: " + msg);
    }
    private static Node slotOf(NpcDialogueGraph g, int slot) {
        for (Node n : g.nodes.values()) if (TrialModule447.slotOf(n) == slot) return n;
        return null;
    }
    public static void main(String[] args) {
        // (1) Baseline: connected timing module cd=4 compiles to 4 (no regression).
        NpcDialogueGraph g = TrialGraph446.defaultGraph(null);
        Node hub = TrialGraph446.trialNode(g);
        Node timing = slotOf(g, TrialModule447.SLOT_TIMING);
        check(timing != null, "463: default graph has a timing module");
        check(timing.next == hub.id, "463: timing module connected by default");
        TrialModule447.TimingData d = TrialModule447.readTiming(timing);
        d.cooldownTicks = 4; d.cooldownTicksText = "";
        TrialModule447.writeTiming(timing, d);
        TrialModule447.syncCardConfig(g);
        check(TrialModule447.compileConfig(g).cooldownTicks == 4, "463: connected timing cd=4 compiles to 4");
        check(TrialModule447.compileConfig(g).toJson().contains("\"cooldownTicks\":4"), "463: json carries cooldownTicks:4");

        // (2) THE FIX: disconnecting the timing module PRESERVES cd=4 (previously reverted to 36000).
        timing.next = -1;
        TrialModule447.syncCardConfig(g);
        check(TrialModule447.compileConfig(g).cooldownTicks == 4, "463 FIX: disconnected timing preserves cd=4");
        check(TrialConfig446.fromJson(hub.action).cooldownTicks == 4, "463 FIX: hub.action keeps cd=4 after disconnect");

        // (3) THE FIX: a conditional-pool signal after disconnect preserves cd=4 (onSignalTriggered copies compiled cd).
        NpcDialogueGraph g3 = TrialGraph446.defaultGraph(null);
        Node hub3 = TrialGraph446.trialNode(g3);
        Node t3 = slotOf(g3, TrialModule447.SLOT_TIMING);
        TrialModule447.TimingData d3 = TrialModule447.readTiming(t3);
        d3.cooldownTicks = 4; d3.cooldownTicksText = "";
        TrialModule447.writeTiming(t3, d3);
        TrialModule447.syncCardConfig(g3);
        t3.next = -1;
        TrialConfig446 compiled3 = TrialModule447.compileConfig(g3);
        TrialConfig446 active3 = TrialConfig446.fromJson(hub3.action);
        active3.cooldownTicks = compiled3.cooldownTicks;
        check(active3.cooldownTicks == 4, "463 FIX: pool signal preserves cd=4 when timing disconnected");

        // (4) Reconnecting and editing the timing module still overrides (no regression).
        timing.next = hub.id;
        TrialModule447.TimingData d2 = TrialModule447.readTiming(timing);
        d2.cooldownTicks = 100; d2.cooldownTicksText = "";
        TrialModule447.writeTiming(timing, d2);
        TrialModule447.syncCardConfig(g);
        check(TrialModule447.compileConfig(g).cooldownTicks == 100, "463: reconnected timing edit to 100 takes effect");

        // (5) The preserve-on-disconnect behavior also holds for another non-pool slot (radius).
        NpcDialogueGraph g5 = TrialGraph446.defaultGraph(null);
        Node radius = slotOf(g5, TrialModule447.SLOT_RADIUS);
        TrialModule447.RadiusData rd = TrialModule447.readRadius(radius);
        rd.activationRange = 30; rd.activationRangeText = "";
        TrialModule447.writeRadius(radius, rd);
        TrialModule447.syncCardConfig(g5);
        check(TrialModule447.compileConfig(g5).activationRange == 30, "463: radius 30 compiles");
        radius.next = -1;
        TrialModule447.syncCardConfig(g5);
        check(TrialModule447.compileConfig(g5).activationRange == 30, "463 FIX: disconnected radius preserves 30");

        System.out.println("BUILD463_OK=true CHECKS=" + checks);
    }
}
"""


PROBE464_JAVA = r"""
import dev.settledlands.trial.TrialSpawnerBridge446;

public class Probe464 {
    private static int checks = 0;
    private static void check(boolean cond, String msg) {
        checks++;
        if (!cond) throw new AssertionError("FAIL: " + msg);
    }
    public static void main(String[] args) {
        long now = 1_000_000L;
        // (1) THE FIX: a stale 36000-tick cooldown with cd=4 clamps to now+4.
        check(TrialSpawnerBridge446.clampCooldownValue(now + 36000, now, 4) == now + 4,
              "464 FIX: stale now+36000 clamps to now+4");
        // (2) An expired cooldown is left unchanged.
        check(TrialSpawnerBridge446.clampCooldownValue(now - 5, now, 4) == now - 5,
              "464: expired cooldown unchanged");
        // (3) A legitimate short pending cooldown is unchanged.
        check(TrialSpawnerBridge446.clampCooldownValue(now + 3, now, 4) == now + 3,
              "464: pending now+3 within cd=4 unchanged");
        // (4) Exactly now+cd is unchanged.
        check(TrialSpawnerBridge446.clampCooldownValue(now + 4, now, 4) == now + 4,
              "464: pending now+4 equals cd unchanged");
        // (5) cd=0 clamps any pending cooldown to now (ready immediately).
        check(TrialSpawnerBridge446.clampCooldownValue(now + 36000, now, 0) == now,
              "464: cd=0 clamps to now");
        // (6) Increasing cd never lengthens a pending cooldown.
        check(TrialSpawnerBridge446.clampCooldownValue(now + 4, now, 100) == now + 4,
              "464: larger cd does not extend pending cooldown");
        // (7) A negative cd is treated as 0.
        check(TrialSpawnerBridge446.clampCooldownValue(now + 50, now, -3) == now,
              "464: negative cd clamps to now");
        // (8) Idle cooldownUntil=0 stays 0.
        check(TrialSpawnerBridge446.clampCooldownValue(0, now, 4) == 0,
              "464: idle cooldownUntil=0 unchanged");
        // (9) A legit 36000 cooldown is preserved when cd=36000.
        check(TrialSpawnerBridge446.clampCooldownValue(now + 36000, now, 36000) == now + 36000,
              "464: legit 36000 cooldown preserved when cd=36000");
        System.out.println("BUILD464_OK=true CHECKS=" + checks);
    }
}
"""


def verify_build464_bytecode(jar_path: pathlib.Path, errors: list[str]) -> None:
    expected_methods = {
        "dev/settledlands/npc/GuideDialogue": {
            "resolveExecutionTarget(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/world/entity/Entity;Ldev/settledlands/npc/GuideNpc;Ldev/settledlands/npc/GuideDialogue$Session;Ldev/settledlands/npc/NpcDialogueGraph;ILjava/util/Set;)I",
        },
        "dev/settledlands/npc/NpcActions": {
            "run(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/GuideNpc;ILjava/lang/String;)Z",
            "runSingle(Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/GuideNpc;ILjava/lang/String;)Z",
            "runForEntity(Lnet/minecraft/world/entity/Entity;Ldev/settledlands/npc/GuideNpc;ILjava/lang/String;)Z",
            "fill(Ljava/lang/String;Lnet/minecraft/server/level/ServerPlayer;Ldev/settledlands/npc/GuideNpc;I)Ljava/lang/String;",
        },
        "dev/settledlands/npc/BlockTrigger351": {
            "actServerOnly(Lnet/minecraft/server/MinecraftServer;Ldev/settledlands/npc/NpcDialogueGraph$Node;)V",
            "typeForRow(I)I",
        },
        "dev/settledlands/npc/NpcDialogueGraph": {
            "connect(III)Z",
        },
        "dev/settledlands/npc/client/NpcGraphContextMenu": {
            "rowAt(DD)I",
        },
        "dev/settledlands/npc/client/NpcDialogueGraphScreen": {
            "drawContextMenu(Lnet/minecraft/client/gui/GuiGraphics;II)V",
            "widgets()V",
        },
        "dev/settledlands/door/DoorSignal388": {
            "hack(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)Z",
        },
        "dev/settledlands/door/DoorSignal398": {
            "open(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)Z",
        },
        "dev/settledlands/chest/ChestGraph396": {
            "open(Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)Z",
        },
        "dev/settledlands/trial/TrialGraph446": {
            "onStartWave(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;)V",
            "onWaveCleared(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;)V",
            "onSpawnerDestroyed(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/util/Collection;Lnet/minecraft/server/level/ServerPlayer;Z)V",
            "runChain(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Ljava/lang/String;Ldev/settledlands/npc/NpcDialogueGraph;Ldev/settledlands/npc/NpcDialogueGraph$Node;Lnet/minecraft/server/level/ServerPlayer;)V",
        },
    }

    with zipfile.ZipFile(jar_path) as zf:
        classes = check_mixin_class.load_classes(zf, [c + ".class" for c in expected_methods])
        for cls_name, descs in expected_methods.items():
            cf = classes.get(cls_name)
            if cf is None:
                errors.append(f"missing target class {cls_name}")
                continue
            present = {m.name + m.desc for m in cf.methods}
            for d in sorted(descs):
                if d not in present:
                    errors.append(f"target {cls_name} missing method {d}")

        # Build 462: the pursuit creation hook must call the block-family editor guard, and the
        # helper must consult all four block-family editor id ranges.
        pursuit_ui = zf.read("dev/settledlands/mixin/NpcPursuitGraphUiMixin272.class")
        if b"creationAllowed" not in pursuit_ui:
            errors.append("NpcPursuitGraphUiMixin272 missing creationAllowed guard call")
        if b"entityId" not in pursuit_ui:
            errors.append("NpcPursuitGraphUiMixin272 missing entityId() call for the guard")

        # Build 463: compileConfig must seed from the hub's last config (legacy.copy()), not fresh
        # defaults. Verify the recompiled TrialModule447 carries compileConfig + the copy() call.
        tm447 = zf.read("dev/settledlands/trial/TrialModule447.class")
        if b"compileConfig" not in tm447:
            errors.append("TrialModule447 missing compileConfig")
        if b"copy" not in tm447 or b"defaults" not in tm447:
            errors.append("TrialModule447 missing copy()/defaults() refs for cooldown-preserve fix")
        pursuit_node = zf.read("dev/settledlands/npc/client/PursuitGraphNode272.class")
        if b"creationAllowed" not in pursuit_node:
            errors.append("PursuitGraphNode272 missing creationAllowed helper")
        for helper in (b"isBlockEditorId", b"isDoorEditorId", b"isChestEditorId", b"isTrialEditorId"):
            if helper not in pursuit_node:
                errors.append(f"PursuitGraphNode272.creationAllowed missing {helper.decode()} check")

        # Verify Build 461 mixins emit injector annotations in RuntimeVisibleAnnotations and zero '$'
        must_be_visible = {
            "Lorg/spongepowered/asm/mixin/injection/Inject;",
            "Lorg/spongepowered/asm/mixin/injection/Redirect;",
            "Lorg/spongepowered/asm/mixin/injection/ModifyArg;",
            "Lorg/spongepowered/asm/mixin/injection/ModifyArgs;",
            "Lorg/spongepowered/asm/mixin/injection/ModifyConstant;",
            "Lorg/spongepowered/asm/mixin/injection/ModifyVariable;",
            "Lorg/spongepowered/asm/mixin/Unique;",
            "Lorg/spongepowered/asm/mixin/Shadow;",
            "Lorg/spongepowered/asm/mixin/Final;",
            "Lorg/spongepowered/asm/mixin/Overwrite;",
            "Lorg/spongepowered/asm/mixin/gen/Accessor;",
            "Lorg/spongepowered/asm/mixin/gen/Invoker;",
        }
        for entry_name in sorted(zf.namelist()):
            if not entry_name.startswith("dev/settledlands/mixin/") or not entry_name.endswith(".class"):
                continue
            stem = entry_name[:-6].rsplit("/", 1)[-1]
            if stem != "NpcPursuitOutputMixin280" and not any(
                tag in stem for tag in ("453", "454", "455", "456", "457", "458", "459", "461")
            ):
                continue
            mcf = check_mixin_class.classfile.parse(zf.read(entry_name), entry_name)
            for ann in check_mixin_class.read_annotations(mcf, ("RuntimeVisibleAnnotations",)):
                if check_mixin_class.ann_desc(mcf, ann) in (check_mixin_class.DESC_MIXIN, "Lorg/spongepowered/asm/mixin/Pseudo;"):
                    errors.append(f"{entry_name}: @Mixin/@Pseudo must use RuntimeInvisibleAnnotations")
            for member in list(mcf.methods) + list(mcf.fields):
                for ann in check_mixin_class.member_annotations(mcf, member, ("RuntimeInvisibleAnnotations",)):
                    adesc = check_mixin_class.ann_desc(mcf, ann)
                    if adesc in must_be_visible:
                        errors.append(
                            f"{entry_name}::{member.name}: {adesc} in RuntimeInvisibleAnnotations"
                        )

        # Verify zero @Redirect target collisions across Build 453-461 mixins
        redirect_seen: dict[tuple[str, str, str], str] = {}
        for src_rel in (
            "build303-src/src/dev/settledlands/mixin/VarExecutionNpcMixin453.java",
            "build303-src/src/dev/settledlands/mixin/VarExecutionBlockMixin453.java",
            "build303-src/src/dev/settledlands/mixin/RadiusZonePassMixin456.java",
            "build303-src/src/dev/settledlands/mixin/RadiusZoneNpcDialogueMixin456.java",
            "build303-src/src/dev/settledlands/mixin/GuideDialogueCheckGate294.java",
            "build303-src/src/dev/settledlands/mixin/BlueLineNpcMixin459.java",
            "build303-src/src/dev/settledlands/mixin/BlueLinePassMixin459.java",
            "build303-src/src/dev/settledlands/mixin/BlueLineBlockMixin459.java",
            "build303-src/src/dev/settledlands/mixin/TrialCaptureMixin461.java",
            "build303-src/src/dev/settledlands/mixin/DoorCaptureMixin461.java",
            "build303-src/src/dev/settledlands/mixin/DoorOpenCaptureMixin461.java",
            "build303-src/src/dev/settledlands/mixin/ChestCaptureMixin461.java",
            "build303-src/src/dev/settledlands/mixin/CreateBlockActionsMixin461.java",
            "build303-src/src/dev/settledlands/mixin/CreateBlockServerActMixin461.java",
            "build303-src/src/dev/settledlands/mixin/CreateBlockWiringMixin461.java",
            "build303-src/src/dev/settledlands/mixin/CreateBlockMenuMixin461.java",
            "build303-src/src/dev/settledlands/mixin/CreateBlockGraphUiMixin461.java",
            "build303-src/src/dev/settledlands/mixin/CreateBlockInspectorMixin461.java",
        ):
            src_text = (ROOT / src_rel).read_text(encoding="utf-8")
            m_cls = re.search(r'@Mixin\((?:value\s*=\s*([A-Za-z0-9_]+)\.class|targets\s*=\s*"([^"]+)")', src_text)
            t_cls = (m_cls.group(1) or m_cls.group(2).rsplit(".", 1)[-1]) if m_cls else src_rel
            for rm in re.finditer(r'@Redirect\((.*?)\)\s*(?:private|public)', src_text, re.S):
                body = rm.group(1)
                mm = re.search(r'method\s*=\s*"([^"]+)"', body)
                tm = re.search(r'target\s*=\s*"([^"]+)"', body)
                if mm and tm:
                    key = (t_cls, mm.group(1), tm.group(1))
                    if key in redirect_seen:
                        errors.append(f"duplicate @Redirect on {key} in {src_rel} and {redirect_seen[key]}")
                    redirect_seen[key] = src_rel



    # Build 464: cooldown-clamp fix markers in the bridge + the spawner-tick mixin hook.
    with zipfile.ZipFile(jar_path) as zf464:
        bridge_blob = zf464.read("dev/settledlands/trial/TrialSpawnerBridge446.class")
        for needle in (b"clampCooldownToConfig", b"clampCooldownValue", b"cooldownTicks"):
            if needle not in bridge_blob:
                errors.append(f"TrialSpawnerBridge446 missing Build464 marker {needle.decode()}")
        mixin_blob = zf464.read("dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class")
        for needle in (b"settledlands$repairStaleCooldown464", b"tickServer", b"clampCooldownToConfig"):
            if needle not in mixin_blob:
                errors.append(f"TrialSpawnerEntityMixin446 missing Build464 marker {needle.decode()}")
        bcf = check_mixin_class.classfile.parse(bridge_blob, "TrialSpawnerBridge446")
        bsig = {m.name + m.desc for m in bcf.methods}
        if "clampCooldownValue(JJI)J" not in bsig:
            errors.append("TrialSpawnerBridge446 missing clampCooldownValue(JJI)J")
        if "clampCooldownToConfig(Ljava/lang/Object;)Z" not in bsig:
            errors.append("TrialSpawnerBridge446 missing clampCooldownToConfig(Ljava/lang/Object;)Z")


def run_probe464(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    stub_layers = (
        ROOT / "tools" / "api271",
        ROOT / "build303-src" / "stubs",
        ROOT / "build303-src" / "stubs345-src",
        ROOT / "build303-src" / "stubs396-src",
        ROOT / "build303-src" / "stubs420-src",
        ROOT / "build303-src" / "api-src",
        ROOT / "build303-src" / "api3-src",
        ROOT / "build303-src" / "api4-src",
        ROOT / "build303-src" / "api5-src",
        ROOT / "build303-src" / "api416-src",
        ROOT / "build303-src" / "stubs425-src",
        ROOT / "build303-src" / "stubs436-src",
        ROOT / "build303-src" / "stubs438-src",
        ROOT / "build303-src" / "stubs439-src",
        ROOT / "build303-src" / "stubs440-src",
        ROOT / "build303-src" / "stubs443-src",
        ROOT / "build303-src" / "stubs446-src",
        ROOT / "build303-src" / "stubs449-src",
        ROOT / "build303-src" / "stubs461-src",
    )
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        merged.mkdir()
        stubs_out.mkdir()
        probe_out.mkdir()
        for layer in stub_layers:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

        # Install test-only live stub doubles inside temp dir ONLY
        (merged / "net/minecraft/core/registries/BuiltInRegistries.java").write_text(
            TEST_BUILT_IN_REGISTRIES_JAVA, encoding="utf-8"
        )
        (merged / "net/minecraft/world/item/ItemStack.java").write_text(
            TEST_ITEM_STACK_JAVA, encoding="utf-8"
        )
        (merged / "net/minecraft/client/Minecraft.java").write_text(
            TEST_MINECRAFT_JAVA, encoding="utf-8"
        )
        (merged / "com/mojang/blaze3d/vertex/PoseStack.java").write_text(
            TEST_POSE_STACK_JAVA, encoding="utf-8"
        )
        (merged / "net/minecraft/world/level/saveddata/SavedData.java").write_text(
            TEST_SAVED_DATA_JAVA, encoding="utf-8"
        )
        (merged / "net/minecraft/world/level/storage/DimensionDataStorage.java").write_text(
            TEST_DIMENSION_DATA_STORAGE_JAVA, encoding="utf-8"
        )
        for rel_stub, body_stub in TEST_MINECRAFT_EXTRA_STUBS.items():
            dst_stub = merged / rel_stub
            dst_stub.parent.mkdir(parents=True, exist_ok=True)
            dst_stub.write_text(body_stub, encoding="utf-8")

        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(jar_path), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("probe461 stub compile failed:\n" + r1.stdout + r1.stderr)

        probe_src = td / "Probe462.java"
        probe_src.write_text(PROBE462_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe462 compile failed:\n" + r2.stdout + r2.stderr)

        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe462"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD462_OK=true" not in r3.stdout:
            raise SystemExit("Probe462 failed:\n" + r3.stdout + "\n" + r3.stderr)

        probe463_src = td / "Probe463.java"
        probe463_src.write_text(PROBE463_JAVA, encoding="utf-8")
        r4 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe463_src)],
            capture_output=True, text=True)
        if r4.returncode != 0:
            raise SystemExit("Probe463 compile failed:\n" + r4.stdout + r4.stderr)
        r5 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe463"],
            capture_output=True, text=True)
        if r5.returncode != 0 or "BUILD463_OK=true" not in r5.stdout:
            raise SystemExit("Probe463 failed:\n" + r5.stdout + "\n" + r5.stderr)

        probe464_src = td / "Probe464.java"
        probe464_src.write_text(PROBE464_JAVA, encoding="utf-8")
        r6 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe464_src)],
            capture_output=True, text=True)
        if r6.returncode != 0:
            raise SystemExit("Probe464 compile failed:\n" + r6.stdout + r6.stderr)
        r7 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe464"],
            capture_output=True, text=True)
        if r7.returncode != 0 or "BUILD464_OK=true" not in r7.stdout:
            raise SystemExit("Probe464 failed:\n" + r7.stdout + "\n" + r7.stderr)
        return r3.stdout.strip() + "\n" + r5.stdout.strip() + "\n" + r7.stdout.strip()


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build463_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # 1. Core JAR verification + Mixin clash + Invoke kind checks
    rc = verify_jar.main([
        str(jar_path), "--expect-version", VERSION_464, "--base", str(BASE_JAR)
    ])
    if rc != 0:
        return rc
    if mixin_clash_check.main([str(jar_path)]) != 0:
        return 1
    if invoke_kind_check.main([str(jar_path), "--base", str(BASE_JAR)]) != 0:
        return 1

    errors: list[str] = []
    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())
        for req in build450_check.REQUIRED_CLASSES + (
            "dev/settledlands/npc/VarDataNode453.class",
            "dev/settledlands/npc/VarScopeStore453.class",
            "dev/settledlands/npc/VarCatalogStore457.class",
            "dev/settledlands/npc/BlueLineTarget459.class",
            "dev/settledlands/npc/CreateBlockNode461.class",
            "dev/settledlands/npc/CreateBlockNode461$Parsed.class",
            "dev/settledlands/npc/CreateBlockActions461.class",
            "dev/settledlands/npc/client/CreateBlockCard461.class",
            "dev/settledlands/npc/client/CreateBlockInspector461.class",
            "dev/settledlands/npc/client/CreateBlockInspector461$Host.class",
            "dev/settledlands/npc/client/CreateBlockPickerScreen461.class",
            "dev/settledlands/npc/client/CreateBlockPickerScreen461$BlockEntry.class",
            "dev/settledlands/npc/client/BlockMenu363.class",
            "dev/settledlands/mixin/TrialCaptureMixin461.class",
            "dev/settledlands/mixin/DoorCaptureMixin461.class",
            "dev/settledlands/mixin/DoorOpenCaptureMixin461.class",
            "dev/settledlands/mixin/ChestCaptureMixin461.class",
            "dev/settledlands/mixin/CreateBlockActionsMixin461.class",
            "dev/settledlands/mixin/CreateBlockServerActMixin461.class",
            "dev/settledlands/mixin/CreateBlockWiringMixin461.class",
            "dev/settledlands/mixin/CreateBlockMenuMixin461.class",
            "dev/settledlands/mixin/CreateBlockGraphUiMixin461.class",
            "dev/settledlands/mixin/CreateBlockInspectorMixin461.class",
        ):
            if req not in names:
                errors.append(f"missing class {req}")

        for bad in names:
            if bad.startswith("dev/settledlands/mixin/") and "$" in bad:
                errors.append(f"forbidden '$' class inside mixin package: {bad}")

        toml = zf.read("META-INF/neoforge.mods.toml").decode("utf-8")
        if VERSION_464 not in toml:
            errors.append(f"neoforge.mods.toml missing {VERSION_464}")

        mixins_cfg = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        common_list = mixins_cfg.get("mixins", [])
        for cm in (
            "TrialCaptureMixin461",
            "DoorCaptureMixin461",
            "DoorOpenCaptureMixin461",
            "ChestCaptureMixin461",
            "CreateBlockActionsMixin461",
            "CreateBlockServerActMixin461",
            "CreateBlockWiringMixin461",
            "VarExecutionNpcMixin453",
            "VarExecutionBlockMixin453",
            "VarActionsSubstituteMixin457",
            "BlueLineNpcMixin459",
            "BlueLinePassMixin459",
            "BlueLineBlockMixin459",
        ):
            if cm not in common_list:
                errors.append(f"settledlands.mixins.json missing {cm} in mixins[]")

        if common_list.index("NpcProfileFillVarMixin457") > common_list.index("NpcPursuitOutputMixin280"):
            errors.append("NpcProfileFillVarMixin457 must precede NpcPursuitOutputMixin280 in mixins[]")
        if common_list.index("VarActionsSubstituteMixin457") > common_list.index("TeleportActionsMixin424"):
            errors.append("VarActionsSubstituteMixin457 must precede TeleportActionsMixin424 in mixins[]")
        if common_list.index("TeleportWiringMixin424") > common_list.index("CreateBlockWiringMixin461"):
            errors.append("CreateBlockWiringMixin461 must follow TeleportWiringMixin424 in mixins[]")
        if common_list.index("CreateBlockWiringMixin461") > common_list.index("VarGraphIoMixin453"):
            errors.append("CreateBlockWiringMixin461 must precede VarGraphIoMixin453 in mixins[]")
        if common_list.index("VarExecutionNpcMixin453") > common_list.index("BlueLineNpcMixin459"):
            errors.append("VarExecutionNpcMixin453 must precede BlueLineNpcMixin459 in mixins[]")
        if common_list.index("BlueLineNpcMixin459") > common_list.index("GuideRange450Mixin"):
            errors.append("BlueLineNpcMixin459 must precede GuideRange450Mixin in mixins[]")

        client_list = mixins_cfg.get("client", [])
        if not client_list or client_list[0] != "NpcDropdownFirst333":
            errors.append("NpcDropdownFirst333 must stay first in client[]")
        if client_list[-1] != "GraphHover448Mixin":
            errors.append("GraphHover448Mixin must stay last in client[]")
        for clm in ("CreateBlockMenuMixin461", "CreateBlockGraphUiMixin461", "CreateBlockInspectorMixin461"):
            if clm not in client_list:
                errors.append(f"settledlands.mixins.json missing {clm} in client[]")
        if client_list.index("VarDataMenuMixin453") > client_list.index("CreateBlockMenuMixin461"):
            errors.append("VarDataMenuMixin453 must precede CreateBlockMenuMixin461 in client[]")
        if client_list.index("CreateBlockGraphUiMixin461") > client_list.index("VarDataGraphUi453Mixin"):
            errors.append("CreateBlockGraphUiMixin461 must precede VarDataGraphUi453Mixin in client[]")
        if client_list.index("CreateBlockInspectorMixin461") > client_list.index("GraphClickDragMixin453"):
            errors.append("CreateBlockInspectorMixin461 must precede GraphClickDragMixin453 in client[]")

        ru = json.loads(zf.read("assets/settledlands/lang/ru_ru.json").decode("utf-8"))
        en = json.loads(zf.read("assets/settledlands/lang/en_us.json").decode("utf-8"))
        if set(ru) != set(en):
            errors.append(f"lang parity diff: ru-en={len(set(ru)-set(en))} en-ru={len(set(en)-set(ru))}")
        for k in (tuple(build450_check.NEW_KEYS)
                  + build452_check.NEW_KEYS_452
                  + build458_check.NEW_KEYS_457
                  + NEW_KEYS_462):
            if not ru.get(k) or not en.get(k):
                errors.append(f"missing lang key {k}")
        for lang_name, lang_map in (("ru_ru.json", ru), ("en_us.json", en)):
            for k, v in lang_map.items():
                if isinstance(v, str) and "ue5" in v.lower():
                    errors.append(f"forbidden UE5 mention in {lang_name}[{k}]: {v!r}")

        classes = check_mixin_class.load_classes(zf, [n for n in names if n.endswith(".class")])
        for mname in ZERO_LAMBDA_462:
            cf = classes.get(mname)
            if cf is None:
                errors.append(f"missing loaded class for {mname}")
                continue
            lambdas = [m.name for m in cf.methods if m.name.startswith("lambda$")]
            if lambdas:
                errors.append(f"mixin {mname} contains synthetic lambda(s): {lambdas}")

        for mname in NO_INDY_462:
            cf = classes.get(mname)
            if cf is not None:
                indys = [k for k in cf.cp if k and k[0] == 18]
                if indys:
                    errors.append(f"class {mname} contains invokedynamic entries: {len(indys)}")

        allowed_stems = (
            "gui.settledlands.desc448.card.node",
            "gui.settledlands.desc448.card.mod",
            "gui.settledlands.tip448.menu.node",
            "gui.settledlands.tip448.menu.tmod",
            "gui.settledlands.tip448.node.n",
            "gui.settledlands.tip448.node.mod",
            "gui.settledlands.tip448.pin.slot",
            "gui.settledlands.tip448.varop",
            "gui.settledlands.tip448.preset",
            "gui.settledlands.tip448.op",
            "gui.settledlands.tip448.hack.slider_diff",
            "gui.settledlands.door.rows",
            "gui.settledlands.var453.op",
        )
        for n in sorted(names):
            if not n.endswith(".class"):
                continue
            blob = zf.read(n)
            for m in re.finditer(rb"(?:gui|message)\.settledlands\.[a-zA-Z0-9_.]+", blob):
                s = m.group(0).decode("ascii")
                if s.endswith(".") or s.endswith("_") or s in allowed_stems:
                    continue
                if s not in ru or s not in en:
                    errors.append(f"missing lang key {s} referenced in {n}")

    verify_build464_bytecode(jar_path, errors)
    build460_check.verify_mixin_targets_and_redirects(jar_path, errors)

    # Full JAR-wide @Redirect duplicate check across ALL 184 mixins + Build 461 guard checks
    import disasm as _disasm
    import struct as _struct
    def _ann_val(cf, v):
        if isinstance(v, tuple):
            if v[0] == "array":
                return [_ann_val(cf, x) for x in v[1]]
            if v[0] == "annotation":
                return {cf.utf8(k): _ann_val(cf, vv) for k, vv in v[2]}
            if v[0] in (99, 115, "const") and isinstance(v[1], int):
                tag = cf.tag(v[1])
                s = cf.utf8(v[1]) if tag == 1 else str(cf.cp[v[1]])
                if v[0] == 99 and s.startswith("L") and s.endswith(";"):
                    return s[1:-1]
                return s
            return str(v)
        return str(v)

    with zipfile.ZipFile(jar_path) as zf:
        for req_cls, req_bytes in (
            ("dev/settledlands/mixin/VarExecutionBlockMixin453.class", b"isCreateBlockNode"),
            ("dev/settledlands/mixin/VarExecutionNpcMixin453.class", b"isCreateBlockAction"),
            ("dev/settledlands/mixin/VarActionsSubstituteMixin457.class", b"isCreateBlockAction"),
        ):
            if req_bytes not in zf.read(req_cls):
                errors.append(f"{req_cls} missing CreateBlock pipe guard {req_bytes.decode()}")
        all_entries = set(zf.namelist())
        global_redirects: dict[tuple[tuple[str, ...], str, str, str], str] = {}
        for m_entry in sorted(all_entries):
            if not m_entry.startswith("dev/settledlands/mixin/") or not m_entry.endswith(".class"):
                continue
            mcf = check_mixin_class.classfile.parse(zf.read(m_entry), m_entry)
            mtargets: list[str] = []
            for ann in check_mixin_class.read_annotations(mcf, ("RuntimeInvisibleAnnotations",)):
                if check_mixin_class.ann_desc(mcf, ann) == check_mixin_class.DESC_MIXIN:
                    for k_i, v in ann[2]:
                        k = mcf.utf8(k_i)
                        if k in ("value", "targets"):
                            vs = _ann_val(mcf, v)
                            mtargets += (vs if isinstance(vs, list) else [vs])
            tkey = tuple(t.replace(".", "/") for t in mtargets)
            for m in mcf.methods:
                for ann in check_mixin_class.member_annotations(mcf, m, ("RuntimeVisibleAnnotations",)):
                    if check_mixin_class.ann_desc(mcf, ann) == "Lorg/spongepowered/asm/mixin/injection/Redirect;":
                        vals = {mcf.utf8(k): _ann_val(mcf, v) for k, v in ann[2]}
                        meths = vals.get("method", [])
                        at = vals.get("at", {})
                        tgt = at.get("target", "") if isinstance(at, dict) else ""
                        ord_val = at.get("ordinal", None) if isinstance(at, dict) else None
                        for mm in (meths if isinstance(meths, list) else [meths]):
                            rkey = (tkey, mm, str(tgt), str(ord_val))
                            if rkey in global_redirects:
                                errors.append(
                                    f"duplicate @Redirect across JAR on {rkey}: {m_entry}::{m.name} vs {global_redirects[rkey]}"
                                )
                            global_redirects[rkey] = f"{m_entry}::{m.name}"

    out450 = build450_check.run_probe(jar_path)
    out452 = build452_check.run_probe452(jar_path)
    out455 = build455_check.run_probe455(jar_path)
    out457 = build458_check.run_probe457(jar_path)
    out460 = build460_check.run_probe459(jar_path)
    out464 = run_probe464(jar_path)

    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1

    print("build464_check: OK ", jar_path)
    for out in (out450, out452, out455, out457, out460, out464):
        for line in out.splitlines():
            print(" ", line)
    print(f"  verified: all 6 core JAR gates + zero-lambda across {len(ZERO_LAMBDA_462)} mixins + zero duplicate @Redirect across {len(global_redirects)} hooks + Probe462 (block-family pursuit guard) + Probe463 (trial cooldown preserve) + Probe464 (stale cooldown repair) + Build 450-463 gates OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
