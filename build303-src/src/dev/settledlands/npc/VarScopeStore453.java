package dev.settledlands.npc;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.door.DoorGraph382;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialSpawnerBridge446;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.datafix.DataFixTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.saveddata.SavedData;
import net.neoforged.neoforge.common.extensions.IEntityExtension;

/**
 * Build 453/456/461: persistent world storage for object-local integers &amp; strings
 * ({@code LocalScopes}, {@code StringScopes}, {@code SharedStrings}, {@code PersonalStrings}),
 * one-time initialization markers, reactive + live blue-source entity/player capture, and unified
 * integer + string/template evaluation for {@link VarDataNode453}, {@link NpcDialogueGraph#VARIABLE},
 * and {@link NpcDialogueGraph#IF} across NPC and block/door/chest/trial graphs.
 */
public final class VarScopeStore453 extends SavedData {

    private static final String FILE = "settledlands_var_scope453";
    private static final String TAG_SCOPES = "Scopes";
    private static final String TAG_STR_SCOPES = "StringScopes";
    private static final String TAG_SHARED_STRINGS = "SharedStrings";
    private static final String TAG_PERSONAL_STRINGS = "PersonalStrings";
    private static final String TAG_KEY = "K";
    private static final String TAG_UUID = "U";
    private static final String TAG_VARS = "V";
    private static final String TAG_INIT = "Init";

    public static final UUID ZERO_UUID = new UUID(0L, 0L);

    private final Map<String, Map<String, Integer>> localScopes = new HashMap<>();
    private final Map<String, Map<String, String>> localStrings = new HashMap<>();
    private final Map<String, String> sharedStrings = new HashMap<>();
    private final Map<UUID, Map<String, String>> personalStrings = new HashMap<>();
    private final Set<String> initializedKeys = new HashSet<>();

    /** Typed runtime variable/expression value (either canonical int or string). */
    public static final class ValResult {
        public final boolean exists;
        public final boolean isString;
        public final int intVal;
        public final String strVal;

        private ValResult(boolean exists, boolean isString, int intVal, String strVal) {
            this.exists = exists;
            this.isString = isString;
            this.intVal = intVal;
            this.strVal = strVal == null ? "" : strVal;
        }

        public static ValResult ofInt(int v) {
            return new ValResult(true, false, v, "");
        }

        public static ValResult ofString(String s) {
            return new ValResult(true, true, 0, s == null ? "" : s);
        }

        public static ValResult emptyInt() {
            return new ValResult(false, false, 0, "");
        }

        public String asText() {
            if (isString) return strVal;
            return exists ? String.valueOf(intVal) : "";
        }

        public String asNumericAwareText() {
            return isString ? strVal : String.valueOf(intVal);
        }

        public Integer asStrictInt() {
            if (!isString) return exists ? intVal : 0;
            return VarDataNode453.tryParseInt(strVal);
        }
    }

    /** Execution context for substituting variable placeholders inside lines, choices, triggers, and actions. */
    public static final class TextVarContext {
        public final MinecraftServer server;
        public final ServerPlayer player;
        public final GuideNpc npc;
        public final BlockTalk358.Where where;
        public final NpcDialogueGraph graph;
        public NpcDialogueGraph.Node node;

        public TextVarContext(MinecraftServer server, ServerPlayer player, GuideNpc npc,
                BlockTalk358.Where where, NpcDialogueGraph graph, NpcDialogueGraph.Node node) {
            this.server = server;
            this.player = player;
            this.npc = npc;
            this.where = where;
            this.graph = graph;
            this.node = node;
        }
    }

    private static final ThreadLocal<Deque<TextVarContext>> TEXT_VAR_STACK = new ThreadLocal<>();

    public static void pushTextContext(MinecraftServer server, ServerPlayer player, GuideNpc npc,
            BlockTalk358.Where where, NpcDialogueGraph graph, NpcDialogueGraph.Node node) {
        Deque<TextVarContext> st = TEXT_VAR_STACK.get();
        if (st == null) {
            st = new ArrayDeque<>();
            TEXT_VAR_STACK.set(st);
        }
        st.push(new TextVarContext(server, player, npc, where, graph, node));
    }

    public static void popTextContext() {
        Deque<TextVarContext> st = TEXT_VAR_STACK.get();
        if (st == null) return;
        if (!st.isEmpty()) st.pop();
        if (st.isEmpty()) TEXT_VAR_STACK.remove();
    }

    public static TextVarContext peekTextContext() {
        Deque<TextVarContext> st = TEXT_VAR_STACK.get();
        return st == null ? null : st.peek();
    }

    /** Per-execution ThreadLocal map from blue source node id -> live captured entity. */
    public static final class ExecutionCaptureFrame {
        public final Map<Integer, Entity> entities = new HashMap<>(4);
    }

    private static final ThreadLocal<Deque<ExecutionCaptureFrame>> CAPTURE_STACK = new ThreadLocal<>();

    public static void pushCaptureFrame() {
        Deque<ExecutionCaptureFrame> st = CAPTURE_STACK.get();
        if (st == null) {
            st = new ArrayDeque<>();
            CAPTURE_STACK.set(st);
        }
        st.push(new ExecutionCaptureFrame());
    }

    public static void popCaptureFrame() {
        Deque<ExecutionCaptureFrame> st = CAPTURE_STACK.get();
        if (st == null) return;
        if (!st.isEmpty()) st.pop();
        if (st.isEmpty()) CAPTURE_STACK.remove();
    }

    public static void recordCapturedEntity(int sourceNodeId, Entity entity) {
        if (sourceNodeId < 0 || entity == null) return;
        Deque<ExecutionCaptureFrame> st = CAPTURE_STACK.get();
        if (st == null || st.isEmpty()) return;
        st.peek().entities.put(sourceNodeId, entity);
    }

    public static Entity peekCapturedEntity(int sourceNodeId) {
        if (sourceNodeId < 0) return null;
        Deque<ExecutionCaptureFrame> st = CAPTURE_STACK.get();
        if (st == null || st.isEmpty()) return null;
        for (ExecutionCaptureFrame f : st) {
            Entity e = f.entities.get(sourceNodeId);
            if (e != null) return e;
        }
        return null;
    }

    public interface NpcLocalVarBridge {
        CompoundTag getOrCreate(GuideNpc npc, boolean create);
    }

    /** Execution frame for {@link BlockTrigger351} walk / server-only loops (lives outside mixin pkg). */
    public static final class BlockWalkFrame {
        public final NpcDialogueGraph graph;
        public final BlockTalk358.Where where;
        public final MinecraftServer server;
        public NpcDialogueGraph.Node activeIfNode;
        public ServerPlayer blueLineOverride;
        public boolean suppressStep;

        public BlockWalkFrame(NpcDialogueGraph graph, BlockTalk358.Where where,
                MinecraftServer server) {
            this.graph = graph;
            this.where = where;
            this.server = server;
        }
    }

    private static final ThreadLocal<Deque<BlockWalkFrame>> BLOCK_WALK_STACK = new ThreadLocal<>();

    public static Deque<BlockWalkFrame> blockWalkStack(boolean create) {
        Deque<BlockWalkFrame> st = BLOCK_WALK_STACK.get();
        if (st == null && create) {
            st = new ArrayDeque<>();
            BLOCK_WALK_STACK.set(st);
        }
        return st;
    }

    public static BlockWalkFrame peekBlockWalkFrame() {
        Deque<BlockWalkFrame> st = BLOCK_WALK_STACK.get();
        return st == null ? null : st.peek();
    }

    public static void popBlockWalkFrame() {
        Deque<BlockWalkFrame> st = BLOCK_WALK_STACK.get();
        if (st == null) return;
        if (!st.isEmpty()) st.pop();
        if (st.isEmpty()) BLOCK_WALK_STACK.remove();
    }

    /** Execution frame for {@link GuideDialogue#resolveExecutionTarget} (lives outside mixin pkg). */
    public static final class NpcResolveFrame {
        public final ServerPlayer player;
        public final Entity contextEntity;
        public final GuideNpc npc;
        public final NpcDialogueGraph graph;
        public final boolean hasSession;
        public NpcDialogueGraph.Node activeIfNode;
        public NpcDialogueGraph.Node activeNode;
        public boolean radiusTargetedInitiator;
        public boolean nodeHasAttachedRadiusPlayerGate;

        public NpcResolveFrame(ServerPlayer player, Entity contextEntity,
                GuideNpc npc, NpcDialogueGraph graph) {
            this(player, contextEntity, npc, graph, false);
        }

        public NpcResolveFrame(ServerPlayer player, Entity contextEntity,
                GuideNpc npc, NpcDialogueGraph graph, boolean hasSession) {
            this.player = player;
            this.contextEntity = contextEntity;
            this.npc = npc;
            this.graph = graph;
            this.hasSession = hasSession;
        }
    }

    private static final ThreadLocal<Deque<NpcResolveFrame>> NPC_RESOLVE_STACK = new ThreadLocal<>();

    public static Deque<NpcResolveFrame> resolveStack(boolean create) {
        Deque<NpcResolveFrame> st = NPC_RESOLVE_STACK.get();
        if (st == null && create) {
            st = new ArrayDeque<>();
            NPC_RESOLVE_STACK.set(st);
        }
        return st;
    }

    public static NpcResolveFrame peekResolveFrame() {
        Deque<NpcResolveFrame> st = NPC_RESOLVE_STACK.get();
        return st == null ? null : st.peek();
    }

    public static void popResolveFrame() {
        Deque<NpcResolveFrame> st = NPC_RESOLVE_STACK.get();
        if (st == null) return;
        if (!st.isEmpty()) st.pop();
        if (st.isEmpty()) NPC_RESOLVE_STACK.remove();
    }

    /** Execution frame for {@link GuideDialogue#executeGraphTriggers} (lives outside mixin pkg). */
    public static final class NpcTriggerFrame {
        public final ServerPlayer player;
        public final Entity contextEntity;
        public final GuideNpc npc;
        public final NpcDialogueGraph graph;
        public NpcDialogueGraph.Node currentNode;

        public NpcTriggerFrame(ServerPlayer player, Entity contextEntity,
                GuideNpc npc, NpcDialogueGraph graph) {
            this.player = player;
            this.contextEntity = contextEntity;
            this.npc = npc;
            this.graph = graph;
        }
    }

    /** Direct PersistentData lookup matching {@code GuideDialogue.localVars(GuideNpc, boolean)}. */
    public static CompoundTag getOrCreateNpcLocalTag(GuideNpc npc, boolean create) {
        if (npc == null) return null;
        CompoundTag persistent = ((IEntityExtension) (Object) npc).getPersistentData();
        CompoundTag vars = persistent.getCompound("settledlands_local_vars");
        if (create && !persistent.contains("settledlands_local_vars", 10)) {
            persistent.put("settledlands_local_vars", vars);
        }
        return vars;
    }

    private VarScopeStore453() {}

    public static VarScopeStore453 get(MinecraftServer server) {
        if (server == null) return null;
        ServerLevel overworld = server.overworld();
        if (overworld == null) return null;
        return overworld.getDataStorage().computeIfAbsent(factory(), FILE);
    }

    private static SavedData.Factory<VarScopeStore453> factory() {
        return new SavedData.Factory<>(VarScopeStore453::new, VarScopeStore453::load,
                DataFixTypes.LEVEL);
    }

    private static VarScopeStore453 load(CompoundTag tag, HolderLookup.Provider registries) {
        VarScopeStore453 store = new VarScopeStore453();
        if (tag.contains(TAG_SCOPES, 9)) {
            ListTag scopes = tag.getList(TAG_SCOPES, 10);
            for (int i = 0; i < scopes.size(); i++) {
                CompoundTag entry = scopes.getCompound(i);
                String k = entry.getString(TAG_KEY);
                if (k.isEmpty()) continue;
                CompoundTag vars = entry.getCompound(TAG_VARS);
                Map<String, Integer> map = new HashMap<>();
                for (String varName : vars.getAllKeys()) {
                    map.put(varName, vars.getInt(varName));
                }
                if (!map.isEmpty()) {
                    store.localScopes.put(k, map);
                }
            }
        }
        if (tag.contains(TAG_STR_SCOPES, 9)) {
            ListTag scopes = tag.getList(TAG_STR_SCOPES, 10);
            for (int i = 0; i < scopes.size(); i++) {
                CompoundTag entry = scopes.getCompound(i);
                String k = entry.getString(TAG_KEY);
                if (k.isEmpty()) continue;
                CompoundTag vars = entry.getCompound(TAG_VARS);
                Map<String, String> map = new HashMap<>();
                for (String varName : vars.getAllKeys()) {
                    if (vars.contains(varName, 8)) {
                        map.put(varName, vars.getString(varName));
                    }
                }
                if (!map.isEmpty()) {
                    store.localStrings.put(k, map);
                }
            }
        }
        if (tag.contains(TAG_SHARED_STRINGS, 10)) {
            CompoundTag shared = tag.getCompound(TAG_SHARED_STRINGS);
            for (String varName : shared.getAllKeys()) {
                if (shared.contains(varName, 8)) {
                    store.sharedStrings.put(varName, shared.getString(varName));
                }
            }
        }
        if (tag.contains(TAG_PERSONAL_STRINGS, 9)) {
            ListTag pers = tag.getList(TAG_PERSONAL_STRINGS, 10);
            for (int i = 0; i < pers.size(); i++) {
                CompoundTag entry = pers.getCompound(i);
                String rawUuid = entry.getString(TAG_UUID);
                if (rawUuid.isEmpty()) continue;
                UUID uid;
                try {
                    uid = UUID.fromString(rawUuid);
                } catch (IllegalArgumentException ignored) {
                    continue;
                }
                CompoundTag vars = entry.getCompound(TAG_VARS);
                Map<String, String> map = new HashMap<>();
                for (String varName : vars.getAllKeys()) {
                    if (vars.contains(varName, 8)) {
                        map.put(varName, vars.getString(varName));
                    }
                }
                if (!map.isEmpty()) {
                    store.personalStrings.put(uid, map);
                }
            }
        }
        if (tag.contains(TAG_INIT, 10)) {
            CompoundTag init = tag.getCompound(TAG_INIT);
            for (String s : init.getAllKeys()) {
                if (s != null && !s.isEmpty() && init.getBoolean(s)) {
                    store.initializedKeys.add(s);
                }
            }
        }
        return store;
    }

    @Override
    public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
        ListTag scopes = new ListTag();
        for (Map.Entry<String, Map<String, Integer>> entry : localScopes.entrySet()) {
            if (entry.getValue() == null || entry.getValue().isEmpty()) continue;
            CompoundTag one = new CompoundTag();
            one.putString(TAG_KEY, entry.getKey());
            CompoundTag vars = new CompoundTag();
            for (Map.Entry<String, Integer> v : entry.getValue().entrySet()) {
                vars.putInt(v.getKey(), v.getValue());
            }
            one.put(TAG_VARS, vars);
            scopes.add(one);
        }
        tag.put(TAG_SCOPES, scopes);

        ListTag strScopes = new ListTag();
        for (Map.Entry<String, Map<String, String>> entry : localStrings.entrySet()) {
            if (entry.getValue() == null || entry.getValue().isEmpty()) continue;
            CompoundTag one = new CompoundTag();
            one.putString(TAG_KEY, entry.getKey());
            CompoundTag vars = new CompoundTag();
            for (Map.Entry<String, String> v : entry.getValue().entrySet()) {
                vars.putString(v.getKey(), v.getValue() == null ? "" : v.getValue());
            }
            one.put(TAG_VARS, vars);
            strScopes.add(one);
        }
        tag.put(TAG_STR_SCOPES, strScopes);

        CompoundTag shStr = new CompoundTag();
        for (Map.Entry<String, String> entry : sharedStrings.entrySet()) {
            if (entry.getKey() != null && !entry.getKey().isEmpty()) {
                shStr.putString(entry.getKey(), entry.getValue() == null ? "" : entry.getValue());
            }
        }
        tag.put(TAG_SHARED_STRINGS, shStr);

        ListTag persList = new ListTag();
        for (Map.Entry<UUID, Map<String, String>> entry : personalStrings.entrySet()) {
            if (entry.getKey() == null || entry.getValue() == null || entry.getValue().isEmpty()) continue;
            CompoundTag one = new CompoundTag();
            one.putString(TAG_UUID, entry.getKey().toString());
            CompoundTag vars = new CompoundTag();
            for (Map.Entry<String, String> v : entry.getValue().entrySet()) {
                vars.putString(v.getKey(), v.getValue() == null ? "" : v.getValue());
            }
            one.put(TAG_VARS, vars);
            persList.add(one);
        }
        tag.put(TAG_PERSONAL_STRINGS, persList);

        CompoundTag init = new CompoundTag();
        for (String key : initializedKeys) {
            if (key != null && !key.isEmpty()) {
                init.putBoolean(key, true);
            }
        }
        tag.put(TAG_INIT, init);
        return tag;
    }

    // ---- Scoped local / shared / personal int & string store helpers ----

    public int getScopedLocal(String scopeKey, String varName) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return 0;
        Map<String, Integer> map = localScopes.get(scopeKey);
        if (map == null) return 0;
        Integer val = map.get(cleanVarName(varName));
        return val == null ? 0 : val;
    }

    public boolean hasScopedLocal(String scopeKey, String varName) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return false;
        Map<String, Integer> map = localScopes.get(scopeKey);
        return map != null && map.containsKey(cleanVarName(varName));
    }

    public void setScopedLocal(String scopeKey, String varName, int value) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return;
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return;
        removeScopedLocalString(scopeKey, clean);
        localScopes.computeIfAbsent(scopeKey, k -> new HashMap<>()).put(clean, value);
        setDirty();
    }

    public boolean removeScopedLocal(String scopeKey, String varName) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return false;
        String clean = cleanVarName(varName);
        boolean changed = false;
        Map<String, Integer> map = localScopes.get(scopeKey);
        if (map != null && map.remove(clean) != null) {
            if (map.isEmpty()) localScopes.remove(scopeKey);
            changed = true;
        }
        if (removeScopedLocalString(scopeKey, clean)) {
            changed = true;
        }
        if (changed) setDirty();
        return changed;
    }

    public String getScopedLocalString(String scopeKey, String varName) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return "";
        Map<String, String> map = localStrings.get(scopeKey);
        if (map == null) return "";
        String val = map.get(cleanVarName(varName));
        return val == null ? "" : val;
    }

    public boolean hasScopedLocalString(String scopeKey, String varName) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return false;
        Map<String, String> map = localStrings.get(scopeKey);
        return map != null && map.containsKey(cleanVarName(varName));
    }

    public void setScopedLocalString(String scopeKey, String varName, String value) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return;
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return;
        Map<String, Integer> ints = localScopes.get(scopeKey);
        if (ints != null && ints.remove(clean) != null && ints.isEmpty()) {
            localScopes.remove(scopeKey);
        }
        localStrings.computeIfAbsent(scopeKey, k -> new HashMap<>()).put(clean, value == null ? "" : value);
        setDirty();
    }

    public boolean removeScopedLocalString(String scopeKey, String varName) {
        if (scopeKey == null || scopeKey.isEmpty() || varName == null || varName.isBlank()) return false;
        Map<String, String> map = localStrings.get(scopeKey);
        if (map == null) return false;
        String clean = cleanVarName(varName);
        if (map.remove(clean) != null) {
            if (map.isEmpty()) localStrings.remove(scopeKey);
            setDirty();
            return true;
        }
        return false;
    }

    public boolean hasSharedString(String varName) {
        String clean = cleanVarName(varName);
        return !clean.isEmpty() && sharedStrings.containsKey(clean);
    }

    public String getSharedString(String varName) {
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return "";
        String s = sharedStrings.get(clean);
        return s == null ? "" : s;
    }

    public void setSharedString(String varName, String value) {
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return;
        sharedStrings.put(clean, value == null ? "" : value);
        setDirty();
    }

    public boolean removeSharedString(String varName) {
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return false;
        if (sharedStrings.remove(clean) != null) {
            setDirty();
            return true;
        }
        return false;
    }

    public boolean hasPersonalString(UUID playerId, String varName) {
        if (playerId == null) return false;
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return false;
        Map<String, String> map = personalStrings.get(playerId);
        return map != null && map.containsKey(clean);
    }

    public String getPersonalString(UUID playerId, String varName) {
        if (playerId == null) return "";
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return "";
        Map<String, String> map = personalStrings.get(playerId);
        if (map == null) return "";
        String s = map.get(clean);
        return s == null ? "" : s;
    }

    public void setPersonalString(UUID playerId, String varName, String value) {
        if (playerId == null) return;
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return;
        personalStrings.computeIfAbsent(playerId, k -> new HashMap<>()).put(clean, value == null ? "" : value);
        setDirty();
    }

    public boolean removePersonalString(UUID playerId, String varName) {
        if (playerId == null) return false;
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return false;
        Map<String, String> map = personalStrings.get(playerId);
        if (map == null) return false;
        if (map.remove(clean) != null) {
            if (map.isEmpty()) personalStrings.remove(playerId);
            setDirty();
            return true;
        }
        return false;
    }

    public void removePersonalStringAll(String varName) {
        String clean = cleanVarName(varName);
        if (clean.isEmpty() || personalStrings.isEmpty()) return;
        boolean changed = false;
        var it = personalStrings.entrySet().iterator();
        while (it.hasNext()) {
            var e = it.next();
            if (e.getValue() != null && e.getValue().remove(clean) != null) {
                changed = true;
                if (e.getValue().isEmpty()) it.remove();
            }
        }
        if (changed) setDirty();
    }

    public Map<String, Map<String, Integer>> snapshotLocalScopes() {
        Map<String, Map<String, Integer>> copy = new HashMap<>();
        for (Map.Entry<String, Map<String, Integer>> e : localScopes.entrySet()) {
            if (e.getValue() != null && !e.getValue().isEmpty()) {
                copy.put(e.getKey(), new HashMap<>(e.getValue()));
            }
        }
        return copy;
    }

    public Map<String, Map<String, String>> snapshotLocalStringScopes() {
        Map<String, Map<String, String>> copy = new HashMap<>();
        for (Map.Entry<String, Map<String, String>> e : localStrings.entrySet()) {
            if (e.getValue() != null && !e.getValue().isEmpty()) {
                copy.put(e.getKey(), new HashMap<>(e.getValue()));
            }
        }
        return copy;
    }

    public Map<String, String> snapshotSharedStrings() {
        return new HashMap<>(sharedStrings);
    }

    public Map<UUID, Map<String, String>> snapshotPersonalStrings() {
        Map<UUID, Map<String, String>> copy = new HashMap<>();
        for (Map.Entry<UUID, Map<String, String>> e : personalStrings.entrySet()) {
            if (e.getValue() != null && !e.getValue().isEmpty()) {
                copy.put(e.getKey(), new HashMap<>(e.getValue()));
            }
        }
        return copy;
    }

    public void removeInitKeysFor(String varName, int scope, String scopeTag) {
        String clean = cleanVarName(varName);
        if (clean.isEmpty()) return;
        boolean changed = false;
        if (scope == VarDataNode453.SCOPE_SHARED) {
            changed = initializedKeys.remove("s:" + clean);
        } else if (scope == VarDataNode453.SCOPE_LOCAL) {
            if (scopeTag != null && !scopeTag.isEmpty()) {
                changed = initializedKeys.remove("l:" + scopeTag + ":" + clean);
            }
        } else {
            String suffix = ":" + clean;
            changed = initializedKeys.removeIf(k -> k.startsWith("p:") && k.endsWith(suffix));
        }
        if (changed) setDirty();
    }

    public boolean isInitialized(String initKey) {
        return initKey != null && initializedKeys.contains(initKey);
    }

    public void markInitialized(String initKey) {
        if (initKey != null && !initKey.isEmpty() && initializedKeys.add(initKey)) {
            setDirty();
        }
    }

    public static String cleanVarName(String name) {
        return name == null ? "" : NpcPoints.cleanName(name);
    }

    private static String initKey(String name, boolean shared, boolean local, UUID playerId, String scopeTag) {
        String clean = cleanVarName(name);
        if (clean.isEmpty()) return "";
        if (local) return "l:" + (scopeTag == null ? "" : scopeTag) + ":" + clean;
        if (shared) return "s:" + clean;
        if (playerId == null) return "";
        return "p:" + playerId + ":" + clean;
    }

    // ---- Blue entity resolution & reactive capture (Build 461) ----

    /** True when {@code varNode} should capture/expand its blue source entity name/template. */
    public static boolean isCaptureActive(NpcDialogueGraph graph, NpcDialogueGraph.Node varNode) {
        if (!VarDataNode453.isVarDataNode(varNode)) return false;
        if (findBlueSourceNodeId(graph, varNode) < 0) return false;
        int mode = VarDataNode453.blueModeOf(varNode);
        if (mode == VarDataNode453.BLUE_MODE_OWNER) return false;
        if (mode == VarDataNode453.BLUE_MODE_CAPTURE) return true;
        if (VarDataNode453.resolveOrangeSource(graph, varNode) != null) return false;
        if (VarDataNode453.hasTextValue(varNode)) {
            return VarDataNode453.containsEntityToken(VarDataNode453.readTextValue(varNode));
        }
        return (varNode.varLocal || varNode.pointsShared) && varNode.varValue == 0;
    }

    /** Resolves the ultimate non-Pursuit blue entity source id feeding {@code consumer}, or -1. */
    public static int findBlueSourceNodeId(NpcDialogueGraph graph, NpcDialogueGraph.Node consumer) {
        if (graph == null || consumer == null) return -1;
        int srcId = VarDataNode453.entityInput(graph, consumer);
        if (srcId >= 0) {
            NpcDialogueGraph.Node src = graph.get(srcId);
            if (src != null && !VarDataNode453.isVarDataNode(src)) {
                if (NpcPursuit269.isPursuitAction(src.action)) {
                    int pSrc = pursuitSourceId(src.action);
                    return pSrc >= 0 ? pSrc : srcId;
                }
                return srcId;
            }
        }
        if (graph.nodes != null) {
            for (NpcDialogueGraph.Node cand : graph.nodes.values()) {
                if (cand != null && NpcPursuit269.isPursuitAction(cand.action)
                        && pursuitHasConsumer(cand.action, consumer.id)) {
                    int pSrc = pursuitSourceId(cand.action);
                    return pSrc >= 0 ? pSrc : cand.id;
                }
            }
        }
        return -1;
    }

    public static void captureBlueSource(MinecraftServer server, BlockTalk358.Where where,
            NpcDialogueGraph graph, int sourceNodeId, Entity capturedEntity, ServerPlayer fallbackPlayer) {
        captureBlueSource(server, null, where, graph, sourceNodeId, capturedEntity, fallbackPlayer);
    }

    /** Alias used by source-event capture mixins (`BlueLine*Mixin459`, `*CaptureMixin461`). */
    public static void captureFromSourceEvent(MinecraftServer server, GuideNpc npc,
            BlockTalk358.Where where, NpcDialogueGraph graph, int sourceNodeId, Entity capturedEntity) {
        ServerPlayer fallback = capturedEntity instanceof ServerPlayer sp ? sp : null;
        captureBlueSource(server, npc, where, graph, sourceNodeId, capturedEntity, fallback);
    }

    /**
     * Records {@code capturedEntity} on the active execution stack and immediately persists captured
     * entity names/templates into every listening {@link VarDataNode453} wired from {@code sourceNodeId}.
     */
    public static void captureBlueSource(MinecraftServer server, GuideNpc npc, BlockTalk358.Where where,
            NpcDialogueGraph graph, int sourceNodeId, Entity capturedEntity, ServerPlayer fallbackPlayer) {
        if (sourceNodeId < 0) return;
        Entity eff = capturedEntity != null ? capturedEntity : fallbackPlayer;
        if (eff != null) {
            recordCapturedEntity(sourceNodeId, eff);
            if (graph != null && graph.nodes != null) {
                for (NpcDialogueGraph.Node cand : graph.nodes.values()) {
                    if (cand != null && NpcPursuit269.isPursuitAction(cand.action)
                            && pursuitSourceId(cand.action) == sourceNodeId) {
                        recordCapturedEntity(cand.id, eff);
                    }
                }
            }
        }
        if (server == null) {
            if (eff != null && eff.level() != null) server = eff.level().getServer();
            else if (npc != null && npc.level() != null) server = npc.level().getServer();
            else if (where != null && where.level() != null) server = where.level().getServer();
        }
        if (server == null || graph == null || graph.nodes == null || eff == null) return;

        for (NpcDialogueGraph.Node vNode : graph.nodes.values()) {
            if (!VarDataNode453.isVarDataNode(vNode)) continue;
            int directId = VarDataNode453.entityInput(graph, vNode);
            int rootId = findBlueSourceNodeId(graph, vNode);
            if (directId != sourceNodeId && rootId != sourceNodeId) continue;
            if (!isCaptureActive(graph, vNode)) continue;

            String effName = effectiveVarName(vNode);
            if (effName.isBlank()) continue;

            String capturedName = entityDisplayName(eff);
            String rawTpl = VarDataNode453.hasTextValue(vNode) ? VarDataNode453.readTextValue(vNode) : "";
            String finalText;
            if (!rawTpl.isEmpty()) {
                finalText = substituteCaptureTemplate(rawTpl, server, eff, fallbackPlayer, npc, where, graph, vNode);
            } else {
                finalText = capturedName;
            }

            ServerPlayer sp = vNode.varLocal || vNode.pointsShared
                    ? fallbackPlayer
                    : (eff instanceof ServerPlayer p ? p : fallbackPlayer);
            GuideNpc targetNpc = npc;
            if (!vNode.varLocal && !vNode.pointsShared && sp == null) continue;
            if (vNode.varLocal && targetNpc == null && where == null) continue;

            writeStringRaw(server, sp, targetNpc, null, where, effName,
                    vNode.pointsShared, vNode.varLocal, finalText);
        }
    }

    private static String entityDisplayName(Entity ent) {
        if (ent == null) return "";
        Component c = ent.getName();
        return c == null ? "" : c.getString();
    }

    private static String substituteCaptureTemplate(
            String template,
            MinecraftServer server,
            Entity captured,
            ServerPlayer fallbackPlayer,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node consumerNode) {
        if (template == null || template.indexOf('%') < 0) return template == null ? "" : template;
        String name = entityDisplayName(captured);
        String kind = captured instanceof ServerPlayer ? "player"
                : (captured instanceof GuideNpc ? "npc" : "entity");
        String uuid = captured != null ? captured.getUUID().toString() : "";
        ServerPlayer sp = captured instanceof ServerPlayer p ? p : fallbackPlayer;

        StringBuilder sb = new StringBuilder(template.length() + 16);
        int i = 0;
        while (i < template.length()) {
            char c = template.charAt(i);
            if (c == '%') {
                int close = template.indexOf('%', i + 1);
                if (close > i + 1 && close - i - 1 <= 40) {
                    String tok = template.substring(i + 1, close);
                    String lower = tok.toLowerCase(Locale.ROOT);
                    String rep = switch (lower) {
                        case "target", "entity" -> name;
                        case "player" -> !name.isEmpty() && captured instanceof ServerPlayer
                                ? name : (sp != null ? entityDisplayName(sp) : name);
                        case "target_kind" -> kind;
                        case "target_uuid" -> uuid;
                        default -> null;
                    };
                    if (rep != null) {
                        sb.append(rep);
                        i = close + 1;
                        continue;
                    }
                }
            }
            sb.append(c);
            i++;
        }
        return substituteVarTokens(sb.toString(), server, sp, npc, where, graph, consumerNode, 0);
    }

    public static Entity resolveNpcBlueEntity(GuideNpc npc, NpcDialogueGraph graph, NpcDialogueGraph.Node consumer) {
        if (graph == null || consumer == null) return null;
        int srcId = VarDataNode453.entityInput(graph, consumer);
        if (srcId >= 0) {
            Entity captured = peekCapturedEntity(srcId);
            if (captured != null) return captured;
        }
        if (npc == null) return null;
        if (srcId < 0) {
            if (graph.nodes != null) {
                for (NpcDialogueGraph.Node cand : graph.nodes.values()) {
                    if (cand != null && NpcPursuit269.isPursuitAction(cand.action)
                            && pursuitHasConsumer(cand.action, consumer.id)) {
                        Entity cap = peekCapturedEntity(cand.id);
                        if (cap != null) return cap;
                        Entity pe = resolvePursuitEntity(npc, cand);
                        if (pe != null) return pe;
                    }
                }
            }
            return null;
        }
        NpcDialogueGraph.Node src = graph.get(srcId);
        if (src == null || VarDataNode453.isVarDataNode(src)) return null;
        if (NpcValueSource290.isSource(npc, srcId)) {
            return NpcValueSource290.resolve(npc, srcId);
        }
        if (NpcPursuit269.isPursuitAction(src.action)) {
            return resolvePursuitEntity(npc, src);
        }
        return null;
    }

    /**
     * Resolves a {@link VarDataNode453} wired into {@code consumer}'s blue input (either directly
     * via {@code entityInput453}/{@code varInputNode} or forwarded through a {@code Pursuit} node).
     */
    public static NpcDialogueGraph.Node resolveBlueVarNode(NpcDialogueGraph graph,
            NpcDialogueGraph.Node consumer) {
        if (graph == null || consumer == null) return null;
        int srcId = VarDataNode453.entityInput(graph, consumer);
        if (srcId >= 0) {
            NpcDialogueGraph.Node src = graph.get(srcId);
            if (VarDataNode453.isVarDataNode(src)) return src;
            if (src != null && NpcPursuit269.isPursuitAction(src.action)) {
                int pSrc = pursuitSourceId(src.action);
                if (pSrc >= 0) {
                    NpcDialogueGraph.Node ps = graph.get(pSrc);
                    if (VarDataNode453.isVarDataNode(ps)) return ps;
                }
            }
            return null;
        }
        if (graph.nodes != null) {
            for (NpcDialogueGraph.Node cand : graph.nodes.values()) {
                if (cand != null && NpcPursuit269.isPursuitAction(cand.action)
                        && pursuitHasConsumer(cand.action, consumer.id)) {
                    int pSrc = pursuitSourceId(cand.action);
                    if (pSrc >= 0) {
                        NpcDialogueGraph.Node ps = graph.get(pSrc);
                        if (VarDataNode453.isVarDataNode(ps)) return ps;
                    }
                }
            }
        }
        return null;
    }

    private static int pursuitSourceId(String action) {
        if (action == null) return -1;
        int hash = action.lastIndexOf("|#");
        if (hash < 0) return -1;
        try {
            String tail = action.substring(hash + 2);
            int bar = tail.indexOf('|');
            return Integer.parseInt((bar >= 0 ? tail.substring(0, bar) : tail).trim());
        } catch (NumberFormatException ignored) {
            return -1;
        }
    }

    private static Entity resolvePursuitEntity(GuideNpc npc, NpcDialogueGraph.Node src) {
        if (npc == null || src == null) return null;
        String act = src.action;
        if (act != null) {
            int hash = act.lastIndexOf("|#");
            if (hash >= 0) {
                try {
                    String tail = act.substring(hash + 2);
                    int bar = tail.indexOf('|');
                    int pSrc = Integer.parseInt((bar >= 0 ? tail.substring(0, bar) : tail).trim());
                    if (pSrc >= 0) {
                        Entity cap = peekCapturedEntity(pSrc);
                        if (cap != null) return cap;
                        if (NpcValueSource290.isSource(npc, pSrc)) {
                            Entity ent = NpcValueSource290.resolve(npc, pSrc);
                            if (ent != null) return ent;
                        }
                    }
                } catch (NumberFormatException ignored) {}
            }
            Entity parsed = resolvePursuitActionTarget(npc, act);
            if (parsed != null) return parsed;
        }
        return ((Mob) (Object) npc).getTarget();
    }

    private static Entity resolvePursuitActionTarget(GuideNpc npc, String rawAction) {
        if (npc == null || rawAction == null) return null;
        String body = rawAction.trim();
        if (body.regionMatches(true, 0, "trigger:", 0, 8)) {
            body = body.substring(8).trim();
        }
        if (!body.regionMatches(true, 0, "pursuit:", 0, 8)) return null;
        String[] parts = body.split(":", 4);
        if (parts.length < 4 || !"start".equalsIgnoreCase(parts[1].trim())) return null;
        String kind = parts[2].trim();
        String target = parts[3].trim();
        int bar = target.indexOf('|');
        if (bar >= 0) target = target.substring(0, bar).trim();
        if (target.isEmpty() || !(npc.level() instanceof ServerLevel curLevel)) return null;
        MinecraftServer server = curLevel.getServer();

        if ("player".equalsIgnoreCase(kind)) {
            Entity best = findMatchingPursuitPlayer(curLevel, npc, target);
            if (best != null) return best;
            if (server != null) {
                for (ServerLevel lvl : server.getAllLevels()) {
                    if (lvl == null || lvl == curLevel) continue;
                    best = findMatchingPursuitPlayer(lvl, npc, target);
                    if (best != null) return best;
                }
            }
            return null;
        }
        if ("npc".equalsIgnoreCase(kind)) {
            Entity best = findMatchingPursuitNpc(curLevel, npc, target);
            if (best != null) return best;
            if (server != null) {
                for (ServerLevel lvl : server.getAllLevels()) {
                    if (lvl == null || lvl == curLevel) continue;
                    best = findMatchingPursuitNpc(lvl, npc, target);
                    if (best != null) return best;
                }
            }
            return null;
        }
        return null;
    }

    private static Entity findMatchingPursuitPlayer(ServerLevel level, GuideNpc npc, String target) {
        List<ServerPlayer> players = level.players();
        if (players == null) return null;
        ServerPlayer best = null;
        double bestD2 = Double.MAX_VALUE;
        for (int i = 0; i < players.size(); i++) {
            ServerPlayer sp = players.get(i);
            if (sp == null || !sp.isAlive() || sp.isRemoved()) continue;
            if (sp.getName() == null || !target.equalsIgnoreCase(sp.getName().getString())) continue;
            double d2 = sp.distanceToSqr(npc);
            if (d2 < bestD2) {
                bestD2 = d2;
                best = sp;
            }
        }
        return best;
    }

    private static Entity findMatchingPursuitNpc(ServerLevel level, GuideNpc npc, String target) {
        Iterable<Entity> entities = level.getAllEntities();
        if (entities == null) return null;
        GuideNpc best = null;
        double bestD2 = Double.MAX_VALUE;
        for (Entity ent : entities) {
            if (!(ent instanceof GuideNpc gn) || gn == npc || gn instanceof GuideTriggerNpc) {
                continue;
            }
            if (!gn.isAlive() || gn.isRemoved()) continue;
            NpcProfile prof = gn.profile();
            if (prof == null || prof.identifier == null || !target.equals(prof.identifier)) {
                continue;
            }
            double d2 = gn.distanceToSqr(npc);
            if (d2 < bestD2) {
                bestD2 = d2;
                best = gn;
            }
        }
        return best;
    }

    private static boolean pursuitHasConsumer(String action, int nodeId) {
        if (action == null) return false;
        int at = action.indexOf("|@");
        if (at < 0) return false;
        int end = action.indexOf('|', at + 2);
        String list = end < 0 ? action.substring(at + 2) : action.substring(at + 2, end);
        for (String part : list.split(",")) {
            try {
                if (Integer.parseInt(part.trim()) == nodeId) return true;
            } catch (NumberFormatException ignored) {}
        }
        return false;
    }

    public static ServerPlayer resolveBlockBluePlayer(ServerLevel level, ServerPlayer actor,
            NpcDialogueGraph graph, NpcDialogueGraph.Node consumer, BlockTalk358.Where where) {
        if (graph == null || consumer == null) return actor;
        int srcId = VarDataNode453.entityInput(graph, consumer);
        if (srcId < 0) return actor;
        Entity captured = peekCapturedEntity(srcId);
        if (captured instanceof ServerPlayer sp) return sp;
        NpcDialogueGraph.Node src = graph.get(srcId);
        if (src == null) return null;
        if (VarDataNode453.isVarDataNode(src)) return actor;
        if (level == null && where != null) level = where.level();
        if (TrialGraph446.isTrialNode(src) && level != null && where != null) {
            BlockPos pos = new BlockPos(where.x(), where.y(), where.z());
            BlockEntity be = level.getBlockEntity(pos);
            List<UUID> participants = TrialSpawnerBridge446.readParticipants(be);
            return TrialSpawnerBridge446.resolveBestPlayer(level, pos, participants, actor);
        }
        if (src.type == NpcDialogueGraph.CHECK && level != null && where != null) {
            return BlueLineTarget459.resolveBlockCheckPlayer(level, src, where);
        }
        if (src.type == 40) {
            if (actor != null) return actor;
            return BlueLineTarget459.findOnlinePlayerByName(level, DoorGraph382.opener(src));
        }
        if (src.type == 50) {
            if (actor != null) return actor;
            return BlueLineTarget459.findOnlinePlayerByName(level, ChestGraph396.opener(src));
        }
        if (src.type == NpcDialogueGraph.DAMAGE) {
            return actor;
        }
        return actor;
    }

    /** Resolves ANY entity (Player, Mob, NPC, etc.) on a blue source in either NPC or block context. */
    private static Entity resolveCaptureEntityForNode(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc hostNpc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node varNode) {
        if (graph == null || varNode == null) return null;
        int directId = VarDataNode453.entityInput(graph, varNode);
        int rootId = findBlueSourceNodeId(graph, varNode);
        if (directId >= 0) {
            Entity e = peekCapturedEntity(directId);
            if (e != null) return e;
        }
        if (rootId >= 0) {
            Entity e = peekCapturedEntity(rootId);
            if (e != null) return e;
        }
        if (hostNpc != null) {
            return resolveNpcBlueEntity(hostNpc, graph, varNode);
        }
        ServerLevel lvl = where != null ? where.level()
                : (player != null ? player.serverLevel()
                        : (server != null ? server.overworld() : null));
        return resolveBlockBluePlayer(lvl, player, graph, varNode, where);
    }

    // ---- Low-level typed read / write (mutually exclusive int XOR string) ----

    private static ValResult readTypedRaw(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            String name,
            boolean shared,
            boolean local,
            boolean hasDefaultInt,
            int defaultInt,
            boolean hasDefaultText,
            String defaultText) {
        String clean = cleanVarName(name);
        if (clean.isEmpty()) {
            if (hasDefaultText) return ValResult.ofString(defaultText);
            return hasDefaultInt ? ValResult.ofInt(defaultInt) : ValResult.emptyInt();
        }

        VarScopeStore453 store = get(server);
        if (local) {
            if (npc != null) {
                CompoundTag tag = npcLocals != null
                        ? npcLocals.getOrCreate(npc, false)
                        : getOrCreateNpcLocalTag(npc, false);
                if (tag != null) {
                    if (tag.contains(clean, 8)) {
                        return ValResult.ofString(tag.getString(clean));
                    }
                    if (tag.contains(clean, 99) || tag.contains(clean)) {
                        return ValResult.ofInt(tag.getInt(clean));
                    }
                }
                String iKey = initKey(clean, false, true, null, npc.getUUID().toString());
                if (store == null || !store.isInitialized(iKey)) {
                    if (hasDefaultText) return ValResult.ofString(defaultText);
                    if (hasDefaultInt) return ValResult.ofInt(defaultInt);
                }
                return ValResult.emptyInt();
            }
            if (where != null && store != null) {
                if (store.hasScopedLocalString(where.key(), clean)) {
                    return ValResult.ofString(store.getScopedLocalString(where.key(), clean));
                }
                if (store.hasScopedLocal(where.key(), clean)) {
                    return ValResult.ofInt(store.getScopedLocal(where.key(), clean));
                }
                String iKey = initKey(clean, false, true, null, where.key());
                if (!store.isInitialized(iKey)) {
                    if (hasDefaultText) return ValResult.ofString(defaultText);
                    if (hasDefaultInt) return ValResult.ofInt(defaultInt);
                }
            } else {
                if (hasDefaultText) return ValResult.ofString(defaultText);
                if (hasDefaultInt) return ValResult.ofInt(defaultInt);
            }
            return ValResult.emptyInt();
        }

        if (server == null) {
            if (hasDefaultText) return ValResult.ofString(defaultText);
            return hasDefaultInt ? ValResult.ofInt(defaultInt) : ValResult.emptyInt();
        }

        UUID pid = shared ? ZERO_UUID : (player == null ? null : player.getUUID());
        if (!shared && pid == null) {
            if (hasDefaultText) return ValResult.ofString(defaultText);
            return hasDefaultInt ? ValResult.ofInt(defaultInt) : ValResult.emptyInt();
        }

        if (store != null) {
            if (shared && store.hasSharedString(clean)) {
                return ValResult.ofString(store.getSharedString(clean));
            }
            if (!shared && store.hasPersonalString(pid, clean)) {
                return ValResult.ofString(store.getPersonalString(pid, clean));
            }
        }

        NpcPoints pts = NpcPoints.get(server);
        int cur = pts.get(pid, clean, shared);
        if (cur != 0) return ValResult.ofInt(cur);

        String iKey = initKey(clean, shared, false, pid, null);
        if (store != null && store.isInitialized(iKey)) {
            return ValResult.ofInt(0);
        }
        if (hasDefaultText) return ValResult.ofString(defaultText);
        if (hasDefaultInt) return ValResult.ofInt(defaultInt);
        return ValResult.emptyInt();
    }

    private static void writeRaw(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            String name,
            boolean shared,
            boolean local,
            int nextValue) {
        String clean = cleanVarName(name);
        if (clean.isEmpty()) return;
        VarScopeStore453 store = get(server);

        if (local) {
            if (npc != null) {
                CompoundTag tag = npcLocals != null
                        ? npcLocals.getOrCreate(npc, true)
                        : getOrCreateNpcLocalTag(npc, true);
                if (tag != null) {
                    tag.putInt(clean, nextValue);
                }
                if (store != null) {
                    store.markInitialized(initKey(clean, false, true, null, npc.getUUID().toString()));
                }
                return;
            }
            if (where != null && store != null) {
                store.setScopedLocal(where.key(), clean, nextValue);
                store.markInitialized(initKey(clean, false, true, null, where.key()));
            }
            return;
        }

        if (server == null) return;
        UUID pid = shared ? ZERO_UUID : (player == null ? null : player.getUUID());
        if (!shared && pid == null) return;
        if (store != null) {
            if (shared) store.removeSharedString(clean);
            else store.removePersonalString(pid, clean);
            store.markInitialized(initKey(clean, shared, false, pid, null));
        }
        NpcPoints.get(server).set(pid, clean, shared, nextValue);
    }

    private static void writeStringRaw(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            String name,
            boolean shared,
            boolean local,
            String nextValue) {
        String clean = cleanVarName(name);
        if (clean.isEmpty()) return;
        String safe = nextValue == null ? "" : nextValue;
        VarScopeStore453 store = get(server);

        if (local) {
            if (npc != null) {
                CompoundTag tag = npcLocals != null
                        ? npcLocals.getOrCreate(npc, true)
                        : getOrCreateNpcLocalTag(npc, true);
                if (tag != null) {
                    tag.putString(clean, safe);
                }
                if (store != null) {
                    store.markInitialized(initKey(clean, false, true, null, npc.getUUID().toString()));
                }
                return;
            }
            if (where != null && store != null) {
                store.setScopedLocalString(where.key(), clean, safe);
                store.markInitialized(initKey(clean, false, true, null, where.key()));
            }
            return;
        }

        if (server == null) return;
        UUID pid = shared ? ZERO_UUID : (player == null ? null : player.getUUID());
        if (!shared && pid == null) return;
        if (store != null) {
            if (shared) store.setSharedString(clean, safe);
            else store.setPersonalString(pid, clean, safe);
            store.markInitialized(initKey(clean, shared, false, pid, null));
        }
        NpcPoints.get(server).set(pid, clean, shared, 0);
    }

    private static void writeTypedRaw(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            String name,
            boolean shared,
            boolean local,
            ValResult val) {
        if (val == null) return;
        if (val.isString) {
            writeStringRaw(server, player, npc, npcLocals, where, name, shared, local, val.strVal);
        } else {
            writeRaw(server, player, npc, npcLocals, where, name, shared, local, val.intVal);
        }
    }

    // ---- Execution & Evaluation for VarDataNode453, VARIABLE (4) and IF (3) ----

    /** Executes {@link VarDataNode453} inside an NPC graph. */
    public static void executeVarDataNodeForNpc(
            ServerPlayer player,
            Entity contextEntity,
            GuideNpc npc,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            NpcLocalVarBridge npcLocals) {
        if (!VarDataNode453.isVarDataNode(node)) return;
        MinecraftServer server = player != null ? player.getServer()
                : (npc != null && npc.level() != null ? npc.level().getServer()
                : (contextEntity != null && contextEntity.level() != null
                        ? contextEntity.level().getServer() : null));
        if (server == null) return;

        ServerPlayer targetPlayer = player;
        GuideNpc targetNpc = npc;
        int blueId = VarDataNode453.entityInput(graph, node);
        boolean blueIsVar = resolveBlueVarNode(graph, node) != null;
        if (!blueIsVar && blueId >= 0) {
            Entity blueEnt = resolveNpcBlueEntity(npc, graph, node);
            if (blueEnt instanceof ServerPlayer sp) {
                targetPlayer = sp;
            } else if (blueEnt instanceof GuideNpc gn && !isCaptureActive(graph, node)) {
                targetNpc = gn;
                targetPlayer = null;
            } else if (!isCaptureActive(graph, node)) {
                targetPlayer = null;
            }
        } else if (targetPlayer == null && contextEntity instanceof ServerPlayer sp) {
            targetPlayer = sp;
        }

        executeVarDataNodeCommon(server, targetPlayer, targetNpc, npcLocals, null, graph, node);
    }

    /** Executes {@link VarDataNode453} inside a block/door/chest/trial graph. */
    public static void executeVarDataNodeForBlock(
            ServerPlayer actor,
            MinecraftServer server,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        if (!VarDataNode453.isVarDataNode(node)) return;
        ServerLevel level = where != null ? where.level()
                : (actor != null ? actor.serverLevel() : null);
        if (server == null && level != null) server = level.getServer();
        if (server == null && actor != null) server = actor.getServer();
        if (server == null) return;

        ServerPlayer targetPlayer = resolveBlockBluePlayer(level, actor, graph, node, where);
        executeVarDataNodeCommon(server, targetPlayer, null, null, where, graph, node);
    }

    private static void executeVarDataNodeCommon(
            MinecraftServer server,
            ServerPlayer targetPlayer,
            GuideNpc targetNpc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node) {
        String effName = effectiveVarName(node);
        if (node == null || effName.isBlank()) return;
        NpcDialogueGraph.Node orangeSrc = VarDataNode453.resolveOrangeSource(graph, node);
        ValResult valueToWrite;
        if (orangeSrc != null) {
            valueToWrite = readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals,
                    where, graph, orangeSrc, 0);
        } else {
            NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, node);
            if (blueVar != null) {
                valueToWrite = readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals,
                        where, graph, blueVar, 0);
            } else if (isCaptureActive(graph, node)) {
                Entity captured = resolveCaptureEntityForNode(server, targetPlayer, targetNpc, where, graph, node);
                String rawTpl = VarDataNode453.hasTextValue(node) ? VarDataNode453.readTextValue(node) : "";
                String s = !rawTpl.isEmpty()
                        ? substituteCaptureTemplate(rawTpl, server, captured, targetPlayer, targetNpc, where, graph, node)
                        : entityDisplayName(captured);
                valueToWrite = ValResult.ofString(s);
            } else if (VarDataNode453.hasTextValue(node)) {
                valueToWrite = evalNodeTextLiteral(VarDataNode453.readTextValue(node), server, targetPlayer, targetNpc, where, graph, node);
            } else {
                valueToWrite = ValResult.ofInt(node.varValue);
            }
        }
        writeTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                effName, node.pointsShared, node.varLocal, valueToWrite);
    }

    /** Executes {@link NpcDialogueGraph#VARIABLE} inside an NPC graph. */
    public static void executeVariableForNpc(
            ServerPlayer player,
            Entity contextEntity,
            GuideNpc npc,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            NpcLocalVarBridge npcLocals) {
        if (node == null || node.type != NpcDialogueGraph.VARIABLE) return;
        MinecraftServer server = player != null ? player.getServer()
                : (npc != null && npc.level() != null ? npc.level().getServer() : null);
        if (server == null) return;

        ServerPlayer targetPlayer = player;
        GuideNpc targetNpc = npc;
        int blueId = VarDataNode453.entityInput(graph, node);
        boolean blueIsVar = resolveBlueVarNode(graph, node) != null;
        if (!blueIsVar && blueId >= 0) {
            Entity blueEnt = resolveNpcBlueEntity(npc, graph, node);
            if (blueEnt instanceof ServerPlayer sp) {
                targetPlayer = sp;
            } else if (blueEnt instanceof GuideNpc gn) {
                targetNpc = gn;
                targetPlayer = null;
            } else {
                targetPlayer = null;
            }
        } else if (targetPlayer == null && contextEntity instanceof ServerPlayer sp) {
            targetPlayer = sp;
        }

        executeVariableCommon(server, targetPlayer, targetNpc, npcLocals, null, graph, node);
    }

    /** Executes {@link NpcDialogueGraph#VARIABLE} inside a block/door/chest/trial graph. */
    public static void executeVariableForBlock(
            ServerPlayer actor,
            MinecraftServer server,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        if (node == null || node.type != NpcDialogueGraph.VARIABLE) return;
        ServerLevel level = where != null ? where.level()
                : (actor != null ? actor.serverLevel() : null);
        if (server == null && level != null) server = level.getServer();
        if (server == null && actor != null) server = actor.getServer();
        if (server == null) return;

        ServerPlayer targetPlayer = resolveBlockBluePlayer(level, actor, graph, node, where);
        executeVariableCommon(server, targetPlayer, null, null, where, graph, node);
    }

    private static ValResult resolveVariableOperand(
            MinecraftServer server,
            ServerPlayer targetPlayer,
            GuideNpc targetNpc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            NpcDialogueGraph.Node sourceOverride) {
        if (sourceOverride != null) {
            return readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, sourceOverride, 0);
        }
        if (VarDataNode453.hasTextValue(node)) {
            return evalNodeTextLiteral(VarDataNode453.readTextValue(node),
                    server, targetPlayer, targetNpc, where, graph, node);
        }
        return ValResult.ofInt(node.varValue);
    }

    private static ValResult computeVariableNext(ValResult cur, int op, ValResult operand) {
        int norm = VarDataNode453.normalizeOp(op);
        if (norm == VarDataNode453.OP_SET && operand.isString) {
            return ValResult.ofString(operand.strVal);
        }
        if (norm == VarDataNode453.OP_ADD && (cur.isString || operand.isString)) {
            String left = cur.asText();
            String right = operand.asNumericAwareText();
            return ValResult.ofString(left + right);
        }
        Integer curInt = cur.asStrictInt();
        Integer opInt = operand.asStrictInt();
        int c = curInt == null ? 0 : curInt;
        int o = opInt == null ? 0 : opInt;
        return ValResult.ofInt(VarDataNode453.applyMathOp(c, norm, o));
    }

    private static void executeVariableCommon(
            MinecraftServer server,
            ServerPlayer targetPlayer,
            GuideNpc targetNpc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node) {
        NpcDialogueGraph.Node orangeSrc = VarDataNode453.resolveOrangeSource(graph, node);
        NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, node);
        boolean hasOwnName = node.pointsName != null && !node.pointsName.isBlank();

        if (orangeSrc != null && !hasOwnName) {
            String tName = effectiveVarName(orangeSrc);
            if (tName.isBlank()) return;
            ServerPlayer tPlayer = resolveNodePlayer(server, targetPlayer, targetNpc, where, graph, orangeSrc);
            GuideNpc tNpc = resolveNodeNpc(targetNpc, graph, orangeSrc);
            ValResult operand = resolveVariableOperand(server, targetPlayer, targetNpc, npcLocals,
                    where, graph, node, blueVar);
            boolean hasDefText = VarDataNode453.isVarDataNode(orangeSrc) && VarDataNode453.hasTextValue(orangeSrc);
            boolean hasDefInt = VarDataNode453.isVarDataNode(orangeSrc) && !hasDefText && orangeSrc.varValue != 0;
            ValResult cur = readTypedRaw(server, tPlayer, tNpc, npcLocals, where,
                    tName, orangeSrc.pointsShared, orangeSrc.varLocal,
                    hasDefInt, orangeSrc.varValue,
                    hasDefText, hasDefText ? VarDataNode453.readTextValue(orangeSrc) : "");
            ValResult next = computeVariableNext(cur, node.varOp, operand);
            writeTypedRaw(server, tPlayer, tNpc, npcLocals, where,
                    tName, orangeSrc.pointsShared, orangeSrc.varLocal, next);
            propagateToLinkedVarNodesTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, node.id, next);
            return;
        }

        if (orangeSrc != null) {
            ValResult operand = readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, orangeSrc, 0);
            ValResult cur = readTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                    node.pointsName, node.pointsShared, node.varLocal, false, 0, false, "");
            ValResult next = computeVariableNext(cur, node.varOp, operand);
            writeTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                    node.pointsName, node.pointsShared, node.varLocal, next);
            propagateToLinkedVarNodesTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, node.id, next);
            return;
        }

        if (blueVar != null && hasOwnName) {
            ValResult operand = readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, blueVar, 0);
            ValResult cur = readTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                    node.pointsName, node.pointsShared, node.varLocal, false, 0, false, "");
            ValResult next = computeVariableNext(cur, node.varOp, operand);
            writeTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                    node.pointsName, node.pointsShared, node.varLocal, next);
            propagateToLinkedVarNodesTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, node.id, next);
            return;
        }

        if (blueVar != null && !hasOwnName) {
            String tName = effectiveVarName(blueVar);
            if (!tName.isBlank()) {
                ValResult operand = resolveVariableOperand(server, targetPlayer, targetNpc, npcLocals,
                        where, graph, node, null);
                boolean hasDefText = VarDataNode453.hasTextValue(blueVar);
                boolean hasDefInt = !hasDefText && blueVar.varValue != 0;
                ValResult cur = readTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                        tName, blueVar.pointsShared, blueVar.varLocal,
                        hasDefInt, blueVar.varValue,
                        hasDefText, hasDefText ? VarDataNode453.readTextValue(blueVar) : "");
                ValResult next = computeVariableNext(cur, node.varOp, operand);
                writeTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                        tName, blueVar.pointsShared, blueVar.varLocal, next);
                propagateToLinkedVarNodesTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, node.id, next);
                return;
            }
        }

        if (!hasOwnName) {
            List<NpcDialogueGraph.Node> targets = VarDataNode453.findLinkedOrangeTargets(graph, node.id);
            if (targets.isEmpty()) return;
            ValResult operand = resolveVariableOperand(server, targetPlayer, targetNpc, npcLocals,
                    where, graph, node, null);
            for (NpcDialogueGraph.Node outTarget : targets) {
                String tName = effectiveVarName(outTarget);
                if (tName.isBlank()) continue;
                ServerPlayer tPlayer = resolveNodePlayer(server, targetPlayer, targetNpc, where, graph, outTarget);
                GuideNpc tNpc = resolveNodeNpc(targetNpc, graph, outTarget);
                boolean hasDefText = VarDataNode453.hasTextValue(outTarget);
                boolean hasDefInt = !hasDefText && outTarget.varValue != 0;
                ValResult cur = readTypedRaw(server, tPlayer, tNpc, npcLocals, where,
                        tName, outTarget.pointsShared, outTarget.varLocal,
                        hasDefInt, outTarget.varValue,
                        hasDefText, hasDefText ? VarDataNode453.readTextValue(outTarget) : "");
                ValResult next = computeVariableNext(cur, node.varOp, operand);
                writeTypedRaw(server, tPlayer, tNpc, npcLocals, where,
                        tName, outTarget.pointsShared, outTarget.varLocal, next);
                propagateToLinkedVarNodesTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, outTarget.id, next);
            }
            return;
        }

        ValResult operand = resolveVariableOperand(server, targetPlayer, targetNpc, npcLocals,
                where, graph, node, null);
        ValResult cur = readTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                node.pointsName, node.pointsShared, node.varLocal, false, 0, false, "");
        ValResult next = computeVariableNext(cur, node.varOp, operand);
        writeTypedRaw(server, targetPlayer, targetNpc, npcLocals, where,
                node.pointsName, node.pointsShared, node.varLocal, next);
        propagateToLinkedVarNodesTyped(server, targetPlayer, targetNpc, npcLocals, where, graph, node.id, next);
    }

    private static ValResult evalNodeTextLiteral(
            String rawLiteral,
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node) {
        if (rawLiteral == null) return ValResult.ofString("");
        if (!VarDataNode453.containsPlaceholder(rawLiteral)) {
            return ValResult.ofString(rawLiteral);
        }
        String sub = substituteVarTokens(rawLiteral, server, player, npc, where, graph, node, 0);
        Integer strict = VarDataNode453.tryParseInt(sub);
        if (strict != null) return ValResult.ofInt(strict);
        return ValResult.ofString(sub);
    }

    private static String effectiveVarName(NpcDialogueGraph.Node node) {
        if (node == null) return "";
        if (node.pointsName != null && !node.pointsName.isBlank()) return node.pointsName;
        if (VarDataNode453.isVarDataNode(node)) return "__slvar_" + node.id;
        return "";
    }

    private static ServerPlayer resolveNodePlayer(
            MinecraftServer server,
            ServerPlayer fallbackPlayer,
            GuideNpc hostNpc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node dataNode) {
        if (graph == null || dataNode == null) return fallbackPlayer;
        int blueId = VarDataNode453.entityInput(graph, dataNode);
        if (blueId < 0) return fallbackPlayer;
        NpcDialogueGraph.Node blueSrc = graph.get(blueId);
        if (blueSrc == null || VarDataNode453.isVarDataNode(blueSrc)) return fallbackPlayer;
        if (hostNpc != null) {
            Entity e = resolveNpcBlueEntity(hostNpc, graph, dataNode);
            return e instanceof ServerPlayer sp ? sp : null;
        }
        ServerLevel lvl = where != null ? where.level()
                : (fallbackPlayer != null ? fallbackPlayer.serverLevel()
                        : (server != null ? server.overworld() : null));
        return resolveBlockBluePlayer(lvl, fallbackPlayer, graph, dataNode, where);
    }

    private static GuideNpc resolveNodeNpc(
            GuideNpc fallbackNpc,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node dataNode) {
        if (fallbackNpc == null || graph == null || dataNode == null) return fallbackNpc;
        int blueId = VarDataNode453.entityInput(graph, dataNode);
        if (blueId < 0) return fallbackNpc;
        NpcDialogueGraph.Node blueSrc = graph.get(blueId);
        if (blueSrc == null || VarDataNode453.isVarDataNode(blueSrc)) return fallbackNpc;
        Entity e = resolveNpcBlueEntity(fallbackNpc, graph, dataNode);
        return e instanceof GuideNpc gn ? gn : fallbackNpc;
    }

    private static boolean hasStoredValue(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            String name,
            boolean shared,
            boolean local) {
        String clean = cleanVarName(name);
        if (clean.isEmpty()) return false;
        VarScopeStore453 store = get(server);
        if (local) {
            if (npc != null) {
                CompoundTag tag = npcLocals != null
                        ? npcLocals.getOrCreate(npc, false)
                        : getOrCreateNpcLocalTag(npc, false);
                return tag != null && tag.contains(clean);
            }
            if (where != null && store != null) {
                return store.hasScopedLocalString(where.key(), clean)
                        || store.hasScopedLocal(where.key(), clean)
                        || store.isInitialized(initKey(clean, false, true, null, where.key()));
            }
            return false;
        }
        UUID pid = shared ? ZERO_UUID : (player == null ? null : player.getUUID());
        if (!shared && pid == null) return false;
        if (store != null) {
            if (shared && store.hasSharedString(clean)) return true;
            if (!shared && store.hasPersonalString(pid, clean)) return true;
            if (store.isInitialized(initKey(clean, shared, false, pid, null))) return true;
        }
        return server != null && NpcPoints.get(server).get(pid, clean, shared) != 0;
    }

    private static void propagateToLinkedVarNodesTyped(
            MinecraftServer server,
            ServerPlayer fallbackPlayer,
            GuideNpc hostNpc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            int sourceId,
            ValResult value) {
        if (graph == null || graph.nodes == null || sourceId < 0) return;
        Set<Integer> visited = new HashSet<>();
        visited.add(sourceId);
        Deque<Integer> queue = new ArrayDeque<>();
        queue.add(sourceId);
        while (!queue.isEmpty() && visited.size() < 64) {
            int curId = queue.poll();
            List<NpcDialogueGraph.Node> targets = VarDataNode453.findLinkedOrangeTargets(graph, curId);
            for (NpcDialogueGraph.Node tgt : targets) {
                if (!visited.add(tgt.id)) continue;
                String tName = effectiveVarName(tgt);
                if (!tName.isBlank()) {
                    ServerPlayer tPlayer = resolveNodePlayer(server, fallbackPlayer, hostNpc, where, graph, tgt);
                    GuideNpc tNpc = resolveNodeNpc(hostNpc, graph, tgt);
                    writeTypedRaw(server, tPlayer, tNpc, npcLocals, where,
                            tName, tgt.pointsShared, tgt.varLocal, value);
                }
                queue.add(tgt.id);
            }
        }
    }

    /** Reads the numeric value supplied by a Variable node across NPC/block graphs. */
    public static int readVarNodeValue(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node varNode) {
        return readOrangeNodeValue(server, player, npc, null, where, graph, varNode, 0);
    }

    /** Reads the numeric value supplied by an orange source node (Variable or Math Expression). */
    public static int readOrangeNodeValue(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph.Node src) {
        return readOrangeNodeValue(server, player, npc, npcLocals, where, null, src, 0);
    }

    public static int readOrangeNodeValue(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node src,
            int depth) {
        ValResult res = readOrangeNodeTyped(server, player, npc, npcLocals, where, graph, src, depth);
        Integer strict = res.asStrictInt();
        return strict == null ? 0 : strict;
    }

    /** Reads full typed value (int or string, with Way 1 persistence + Way 2 live capture fallback). */
    public static ValResult readOrangeNodeTyped(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            NpcLocalVarBridge npcLocals,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node src,
            int depth) {
        if (src == null) return ValResult.ofInt(0);
        ServerPlayer effPlayer = resolveNodePlayer(server, player, npc, where, graph, src);
        GuideNpc effNpc = resolveNodeNpc(npc, graph, src);

        if (VarDataNode453.isVarDataNode(src)) {
            boolean hasExplicitName = src.pointsName != null && !src.pointsName.isBlank();
            String effName = effectiveVarName(src);
            if (!effName.isBlank()) {
                boolean stored = hasStoredValue(server, effPlayer, effNpc, npcLocals, where,
                        effName, src.pointsShared, src.varLocal);
                if (stored) {
                    return readTypedRaw(server, effPlayer, effNpc, npcLocals, where,
                            effName, src.pointsShared, src.varLocal, false, 0, false, "");
                }
                if (depth < 16 && graph != null) {
                    NpcDialogueGraph.Node chained = VarDataNode453.resolveOrangeSource(graph, src);
                    if (chained != null && chained != src) {
                        return readOrangeNodeTyped(server, player, npc, npcLocals, where, graph, chained, depth + 1);
                    }
                    NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, src);
                    if (blueVar != null && blueVar != src) {
                        return readOrangeNodeTyped(server, player, npc, npcLocals, where, graph, blueVar, depth + 1);
                    }
                }
                if (isCaptureActive(graph, src)) {
                    Entity captured = resolveCaptureEntityForNode(server, effPlayer, effNpc, where, graph, src);
                    if (captured != null) {
                        String tpl = VarDataNode453.hasTextValue(src) ? VarDataNode453.readTextValue(src) : "";
                        String s = !tpl.isEmpty()
                                ? substituteCaptureTemplate(tpl, server, captured, effPlayer, effNpc, where, graph, src)
                                : entityDisplayName(captured);
                        if (!s.isEmpty()) return ValResult.ofString(s);
                    }
                }
                if (VarDataNode453.hasTextValue(src)) {
                    return evalNodeTextLiteral(VarDataNode453.readTextValue(src),
                            server, effPlayer, effNpc, where, graph, src);
                }
                if (hasExplicitName) {
                    return readTypedRaw(server, effPlayer, effNpc, npcLocals, where,
                            effName, src.pointsShared, src.varLocal, src.varValue != 0, src.varValue, false, "");
                }
            }
            if (VarDataNode453.hasTextValue(src)) {
                return evalNodeTextLiteral(VarDataNode453.readTextValue(src),
                        server, effPlayer, effNpc, where, graph, src);
            }
            return ValResult.ofInt(src.varValue);
        }

        if (src.pointsName != null && !src.pointsName.isBlank()) {
            return readTypedRaw(server, effPlayer, effNpc, npcLocals, where,
                    src.pointsName, src.pointsShared, src.varLocal, false, 0, false, "");
        }
        if (depth < 16 && graph != null) {
            NpcDialogueGraph.Node chained = VarDataNode453.resolveOrangeSource(graph, src);
            if (chained != null && chained != src) {
                return readOrangeNodeTyped(server, player, npc, npcLocals, where, graph, chained, depth + 1);
            }
        }
        if (VarDataNode453.hasTextValue(src)) {
            return evalNodeTextLiteral(VarDataNode453.readTextValue(src),
                    server, effPlayer, effNpc, where, graph, src);
        }
        return ValResult.ofInt(src.varValue);
    }

    // ---- IF (3) condition evaluation across NPC and block/door/chest/trial graphs ----

    private static ValResult readIfLeftTypedForNpc(
            ServerPlayer player,
            Entity contextEntity,
            GuideNpc npc,
            int fallback,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            NpcLocalVarBridge npcLocals) {
        if (node == null) return ValResult.ofInt(fallback);
        MinecraftServer server = player != null ? player.getServer()
                : (npc != null && npc.level() != null ? npc.level().getServer()
                : (contextEntity != null && contextEntity.level() != null
                        ? contextEntity.level().getServer() : null));

        ServerPlayer targetPlayer = player;
        GuideNpc targetNpc = npc;
        int blueId = VarDataNode453.entityInput(graph, node);
        NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, node);
        if (blueVar == null && blueId >= 0) {
            Entity blueEnt = resolveNpcBlueEntity(npc, graph, node);
            if (blueEnt instanceof ServerPlayer sp) {
                targetPlayer = sp;
            } else if (blueEnt instanceof GuideNpc gn) {
                targetNpc = gn;
                targetPlayer = null;
            } else {
                targetPlayer = null;
            }
        } else if (targetPlayer == null && contextEntity instanceof ServerPlayer sp) {
            targetPlayer = sp;
        }

        NpcDialogueGraph.Node orangeSrc = VarDataNode453.resolveOrangeSource(graph, node);
        if (orangeSrc != null) {
            return readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals, null, graph, orangeSrc, 0);
        }
        if (node.pointsName != null && !node.pointsName.isBlank()) {
            ValResult cur = readTypedRaw(server, targetPlayer, targetNpc, npcLocals, null,
                    node.pointsName, node.pointsShared, node.varLocal, false, 0, false, "");
            if (!cur.exists) {
                if (npc != null && blueId < 0 && !node.pointsShared && !node.varLocal) {
                    int vp = NpcValueSource290.variablePresence(npc, cleanVarName(node.pointsName));
                    if (vp >= 0) return ValResult.ofInt(vp);
                }
                ValResult graphCap = tryReadMatchingVarNodeTyped(server, targetPlayer, targetNpc, null,
                        graph, node.pointsName, node.pointsShared, node.varLocal);
                if (graphCap != null) return graphCap;
            }
            return cur;
        }
        if (blueVar != null) {
            return readOrangeNodeTyped(server, targetPlayer, targetNpc, npcLocals, null, graph, blueVar, 0);
        }
        return ValResult.ofInt(fallback);
    }

    private static ValResult readIfLeftTypedForBlock(
            ServerPlayer actor,
            MinecraftServer server,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        if (node == null) return ValResult.ofInt(0);
        ServerLevel level = where != null ? where.level()
                : (actor != null ? actor.serverLevel() : null);
        if (server == null && level != null) server = level.getServer();
        if (server == null && actor != null) server = actor.getServer();

        ServerPlayer targetPlayer = resolveBlockBluePlayer(level, actor, graph, node, where);
        NpcDialogueGraph.Node orangeSrc = VarDataNode453.resolveOrangeSource(graph, node);
        if (orangeSrc != null) {
            return readOrangeNodeTyped(server, targetPlayer, null, null, where, graph, orangeSrc, 0);
        }
        if (node.pointsName != null && !node.pointsName.isBlank()) {
            ValResult cur = readTypedRaw(server, targetPlayer, null, null, where,
                    node.pointsName, node.pointsShared, node.varLocal, false, 0, false, "");
            if (!cur.exists) {
                ValResult graphCap = tryReadMatchingVarNodeTyped(server, targetPlayer, null, where,
                        graph, node.pointsName, node.pointsShared, node.varLocal);
                if (graphCap != null) return graphCap;
            }
            return cur;
        }
        NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, node);
        if (blueVar != null) {
            return readOrangeNodeTyped(server, targetPlayer, null, null, where, graph, blueVar, 0);
        }
        return ValResult.ofInt(0);
    }

    private static ValResult tryReadMatchingVarNodeTyped(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            String rawName,
            boolean shared,
            boolean local) {
        if (graph == null || graph.nodes == null || rawName == null || rawName.isBlank()) return null;
        String clean = cleanVarName(rawName);
        for (NpcDialogueGraph.Node n : graph.nodes.values()) {
            if (!VarDataNode453.isVarDataNode(n)) continue;
            if (n.pointsName == null || !cleanVarName(n.pointsName).equalsIgnoreCase(clean)) continue;
            if (n.pointsShared != shared || n.varLocal != local) continue;
            return readOrangeNodeTyped(server, player, npc, null, where, graph, n, 0);
        }
        return null;
    }

    private static ValResult readIfRightTyped(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node ifNode) {
        if (ifNode == null) return ValResult.ofInt(0);
        NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, ifNode);
        boolean hasLeftSource = VarDataNode453.resolveOrangeSource(graph, ifNode) != null
                || (ifNode.pointsName != null && !ifNode.pointsName.isBlank());
        if (blueVar != null && hasLeftSource) {
            return readOrangeNodeTyped(server, player, npc, null, where, graph, blueVar, 0);
        }
        if (VarDataNode453.hasTextValue(ifNode)) {
            return evalNodeTextLiteral(VarDataNode453.readTextValue(ifNode),
                    server, player, npc, where, graph, ifNode);
        }
        return ValResult.ofInt(ifNode.varCompare);
    }

    private static boolean evalTypedComparison(ValResult left, int op, ValResult right,
            NpcDialogueGraph.Node ifNode) {
        if (ifNode != null && GraphRanges450.hasRange(ifNode, GraphRanges450.KEY_IF_COMPARE)) {
            if (op == 0 || op == 1) {
                Integer num = left.asStrictInt();
                if (num == null) {
                    return op != 0;
                }
                boolean in = GraphRanges450.inRange(ifNode, GraphRanges450.KEY_IF_COMPARE, num);
                return op == 0 ? in : !in;
            }
            GraphRanges450.rerollNode(ifNode, ThreadLocalRandom.current());
        }

        if (left.isString || right.isString) {
            if (!left.isString && left.exists) {
                Integer rInt = right.asStrictInt();
                if (rInt != null) {
                    return evalIntOp(left.intVal, op, rInt);
                }
            }
            if (left.isString && !right.isString) {
                Integer lInt = left.asStrictInt();
                if (lInt != null) {
                    return evalIntOp(lInt, op, right.intVal);
                }
            }
            return VarDataNode453.compareText(left.asText(), op, right.asText());
        }
        return evalIntOp(left.intVal, op, right.intVal);
    }

    private static boolean evalIntOp(int actual, int op, int target) {
        return switch (op) {
            case 0 -> actual == target;
            case 1 -> actual != target;
            case 2 -> actual >= target;
            case 3 -> actual > target;
            case 4 -> actual <= target;
            case 5 -> actual < target;
            default -> false;
        };
    }

    /** Full typed {@link NpcDialogueGraph#IF} evaluator for NPC graphs. */
    public static boolean evalIfFullForNpc(
            ServerPlayer player,
            Entity contextEntity,
            GuideNpc npc,
            int fallback,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            NpcLocalVarBridge npcLocals) {
        if (node == null || node.type != NpcDialogueGraph.IF) return true;
        MinecraftServer server = player != null ? player.getServer()
                : (npc != null && npc.level() != null ? npc.level().getServer()
                : (contextEntity != null && contextEntity.level() != null
                        ? contextEntity.level().getServer() : null));
        ServerPlayer sp = player != null ? player
                : (contextEntity instanceof ServerPlayer p ? p : null);
        ValResult left = readIfLeftTypedForNpc(player, contextEntity, npc, fallback, graph, node, npcLocals);
        ValResult right = readIfRightTyped(server, sp, npc, null, graph, node);
        return evalTypedComparison(left, node.varOp, right, node);
    }

    /** Full typed {@link NpcDialogueGraph#IF} evaluator for block/door/chest/trial graphs. */
    public static boolean evalIfFullForBlock(
            ServerPlayer actor,
            MinecraftServer server,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        if (node == null || node.type != NpcDialogueGraph.IF) return true;
        ServerLevel level = where != null ? where.level()
                : (actor != null ? actor.serverLevel() : null);
        if (server == null && level != null) server = level.getServer();
        if (server == null && actor != null) server = actor.getServer();
        ValResult left = readIfLeftTypedForBlock(actor, server, graph, node, where);
        ValResult right = readIfRightTyped(server, actor, null, where, graph, node);
        return evalTypedComparison(left, node.varOp, right, node);
    }

    /** Legacy int-returning helpers preserved for full API compatibility. */
    public static int readIfLeftValueForNpc(
            ServerPlayer player,
            Entity contextEntity,
            GuideNpc npc,
            int fallback,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            NpcLocalVarBridge npcLocals) {
        Integer strict = readIfLeftTypedForNpc(player, contextEntity, npc, fallback, graph, node, npcLocals)
                .asStrictInt();
        return strict == null ? 0 : strict;
    }

    public static int readIfRightValueForNpc(
            ServerPlayer player,
            Entity contextEntity,
            GuideNpc npc,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node) {
        MinecraftServer server = player != null ? player.getServer()
                : (npc != null && npc.level() != null ? npc.level().getServer()
                : (contextEntity != null && contextEntity.level() != null
                        ? contextEntity.level().getServer() : null));
        ServerPlayer sp = player != null ? player
                : (contextEntity instanceof ServerPlayer p ? p : null);
        Integer strict = readIfRightTyped(server, sp, npc, null, graph, node).asStrictInt();
        return strict == null ? 0 : strict;
    }

    public static int readIfLeftValueForBlock(
            ServerPlayer actor,
            MinecraftServer server,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        Integer strict = readIfLeftTypedForBlock(actor, server, graph, node, where).asStrictInt();
        return strict == null ? 0 : strict;
    }

    public static int readIfRightValueForBlock(
            ServerPlayer actor,
            MinecraftServer server,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        ServerLevel level = where != null ? where.level()
                : (actor != null ? actor.serverLevel() : null);
        if (server == null && level != null) server = level.getServer();
        if (server == null && actor != null) server = actor.getServer();
        Integer strict = readIfRightTyped(server, actor, null, where, graph, node).asStrictInt();
        return strict == null ? 0 : strict;
    }

    // ---- Placeholder substitution for LINE / BUTTON / TRIGGER / Teleport / Pursuit / CreateBlock ----

    private static boolean isReservedPlaceholder(String token) {
        return switch (token) {
            case "player", "npc", "npc_id", "npc_uuid", "uuid", "relation",
                    "target", "target_kind", "target_uuid",
                    "pursuit", "pursuit_kind", "pursuit_uuid" -> true;
            default -> false;
        };
    }

    public static String substituteVarTokens(
            String text,
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node consumerNode) {
        return substituteVarTokens(text, server, player, npc, where, graph, consumerNode, 0);
    }

    private static String substituteVarTokens(
            String text,
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node consumerNode,
            int depth) {
        if (text == null || text.isEmpty() || text.indexOf('%') < 0 || depth > 4) return text;
        if (server == null) {
            if (player != null) server = player.getServer();
            else if (npc != null && npc.level() != null) server = npc.level().getServer();
            else if (where != null && where.level() != null) server = where.level().getServer();
        }
        NpcDialogueGraph.Node blueVar = resolveBlueVarNode(graph, consumerNode);
        ValResult blueRes = null;
        String blueClean = "";
        String blueDisplayName = "";
        if (blueVar != null) {
            blueRes = readOrangeNodeTyped(server, player, npc, null, where, graph, blueVar, 0);
            blueClean = cleanVarName(blueVar.pointsName);
            blueDisplayName = (blueVar.pointsName != null && !blueVar.pointsName.isBlank())
                    ? blueVar.pointsName : ("#" + blueVar.id);
        }

        StringBuilder sb = null;
        int len = text.length();
        int i = 0;
        while (i < len) {
            char c = text.charAt(i);
            if (c == '%') {
                int close = text.indexOf('%', i + 1);
                if (close > i + 1 && close - i - 1 <= 40) {
                    String rawTok = text.substring(i + 1, close);
                    String lowerTok = rawTok.toLowerCase(Locale.ROOT);
                    String replacement = null;
                    if (blueVar != null && blueRes != null) {
                        if ("var".equals(lowerTok) || "value".equals(lowerTok)
                                || "target_value".equals(lowerTok) || "target".equals(lowerTok)) {
                            replacement = blueRes.asNumericAwareText();
                        } else if ("var_name".equals(lowerTok)) {
                            replacement = blueDisplayName;
                        } else if ("target_kind".equals(lowerTok)) {
                            replacement = "variable";
                        } else if ("target_uuid".equals(lowerTok)) {
                            replacement = "var:" + blueVar.id;
                        } else if (!blueClean.isEmpty() && cleanVarName(rawTok).equalsIgnoreCase(blueClean)) {
                            replacement = blueRes.asNumericAwareText();
                        }
                    }
                    if (replacement == null && isSimpleVarToken(rawTok) && !isReservedPlaceholder(lowerTok)) {
                        String resolved = lookupNamedVarDisplay(server, player, npc, where, graph, rawTok, depth);
                        if (resolved != null) {
                            replacement = resolved;
                        }
                    }
                    if (replacement != null) {
                        if (sb == null) {
                            sb = new StringBuilder(len + 16);
                            sb.append(text, 0, i);
                        }
                        sb.append(replacement);
                        i = close + 1;
                        continue;
                    }
                }
            }
            if (sb != null) sb.append(c);
            i++;
        }
        return sb == null ? text : sb.toString();
    }

    /** Convenience substitution using the active {@link TextVarContext} if one is on the thread stack. */
    public static String substituteActiveTextVars(String text, ServerPlayer player, GuideNpc npc) {
        if (text == null || text.isEmpty() || text.indexOf('%') < 0) return text;
        TextVarContext ctx = peekTextContext();
        NpcResolveFrame rf = peekResolveFrame();
        BlockWalkFrame bf = peekBlockWalkFrame();
        MinecraftServer srv = ctx != null && ctx.server != null ? ctx.server
                : (bf != null && bf.server != null ? bf.server
                : (player != null ? player.getServer()
                : (npc != null && npc.level() != null ? npc.level().getServer() : null)));
        ServerPlayer effPlayer = player != null ? player
                : (ctx != null && ctx.player != null ? ctx.player
                : (rf != null ? rf.player : null));
        GuideNpc effNpc = npc != null ? npc
                : (ctx != null && ctx.npc != null ? ctx.npc
                : (rf != null ? rf.npc : null));
        BlockTalk358.Where where = ctx != null && ctx.where != null ? ctx.where
                : (bf != null ? bf.where : null);
        NpcDialogueGraph graph = ctx != null && ctx.graph != null ? ctx.graph
                : (rf != null && rf.graph != null ? rf.graph
                : (bf != null ? bf.graph : null));
        NpcDialogueGraph.Node node = ctx != null && ctx.node != null ? ctx.node
                : (rf != null ? rf.activeNode : null);
        return substituteVarTokens(text, srv, effPlayer, effNpc, where, graph, node);
    }

    /** Convenience substitution for block/door/chest/trial dialogue lines and chat fallbacks. */
    public static String substituteBlockText(String text, ServerPlayer player,
            NpcDialogueGraph graph, NpcDialogueGraph.Node node) {
        if (text == null || text.isEmpty() || text.indexOf('%') < 0) return text;
        TextVarContext ctx = peekTextContext();
        MinecraftServer srv = player != null ? player.getServer() : (ctx != null ? ctx.server : null);
        BlockTalk358.Where where = ctx != null ? ctx.where : null;
        return substituteVarTokens(text, srv, player, null, where, graph, node);
    }

    private static boolean isSimpleVarToken(String s) {
        if (s == null || s.isBlank()) return false;
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (!Character.isLetterOrDigit(c) && c != '_' && c != '-' && c != ' ') return false;
        }
        return true;
    }

    private static String lookupNamedVarDisplay(
            MinecraftServer server,
            ServerPlayer player,
            GuideNpc npc,
            BlockTalk358.Where where,
            NpcDialogueGraph graph,
            String rawName,
            int depth) {
        String clean = cleanVarName(rawName);
        if (clean.isEmpty()) return null;

        if (npc != null) {
            CompoundTag tag = getOrCreateNpcLocalTag(npc, false);
            if (tag != null) {
                if (tag.contains(clean, 8)) return tag.getString(clean);
                if (tag.contains(clean)) return String.valueOf(tag.getInt(clean));
            }
        }
        VarScopeStore453 store = server == null ? null : get(server);
        if (where != null && store != null) {
            if (store.hasScopedLocalString(where.key(), clean)) {
                return store.getScopedLocalString(where.key(), clean);
            }
            if (store.hasScopedLocal(where.key(), clean)) {
                return String.valueOf(store.getScopedLocal(where.key(), clean));
            }
        }

        if (graph != null && graph.nodes != null) {
            for (NpcDialogueGraph.Node n : graph.nodes.values()) {
                if (n == null || n.pointsName == null || n.pointsName.isBlank()) continue;
                if (cleanVarName(n.pointsName).equalsIgnoreCase(clean)) {
                    ValResult v = readOrangeNodeTyped(server, player, npc, null, where, graph, n, depth + 1);
                    return v.asNumericAwareText();
                }
            }
        }
        if (server == null) return null;

        if (player != null) {
            if (store != null && store.hasPersonalString(player.getUUID(), clean)) {
                return store.getPersonalString(player.getUUID(), clean);
            }
            Map<String, Integer> pMap = NpcPoints.get(server).personalPoints(player.getUUID());
            if (pMap != null && pMap.containsKey(clean)) {
                return String.valueOf(pMap.get(clean));
            }
        }
        if (store != null && store.hasSharedString(clean)) {
            return store.getSharedString(clean);
        }
        Map<String, Integer> sMap = NpcPoints.get(server).sharedPoints();
        if (sMap != null && sMap.containsKey(clean)) {
            return String.valueOf(sMap.get(clean));
        }
        return null;
    }
}
