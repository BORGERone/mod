#!/usr/bin/env python3
"""Gate (Build 477): a blueprint's blocks keep their graphs, and Create keeps their NBT.

Reuses the full Build 476 suite (which chains 475/474/... and the 449/450 pool checks) and adds
Probe477 plus a bytecode pass over the four new classes, the edited anchor classes and the datapack
file this build ships.

Probe477 walks both roads without a game:

- the BLOCK road: a server block entity's graph -> graphsOf -> encode -> parts -> the recorded
  payloads -> out of order and with a duplicate -> handleWire -> decode -> the CLIENT block entity's
  own persistent-data bag, which is the bag vanilla writes into a schematic;
- the CREATE road: Create's prepareBlockEntityData stood up as a faithful fake (SimpleRegistry with
  providers, SafeNbtWriterRegistry, SafeNbtWriter). Before the fix it answers null for a third-party
  spawner - no NBT at all. After it, the same call carries the graph. A plain chest with no graph is
  still left alone, so this build does not start copying every chest's inventory into every schematic;
- the INSPECT road: a real gzipped .nbt written the way Create writes one, found by name in
  schematics/uploaded/<owner>/, read back and reported - graphs present, graphs absent, empty marker.
"""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build450_check
import build464_check
import build465_check
import build466_check
import build467_check
import build468_check
import build469_check
import build470_check
import build471_check
import build472_check
import build473_check
import build474_check
import build475_check
import build476_check
import disasm

VERSION_477 = "0.8.0-build477-blueprint-blocks-keep-their-graphs"

# --- test doubles ---------------------------------------------------------------------------

# The client's world, with both lookups this build needs: an entity by network id (build 476) and a
# block entity by position (build 477).
TEST_CLIENT_LEVEL_477_JAVA = r"""
package net.minecraft.client.multiplayer;

import java.util.HashMap;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;

/** Probe double: the client's entity lookup by id and block entity lookup by position. */
public class ClientLevel extends Level {
    public final Map<Integer, Entity> byId = new HashMap<>();
    public final Map<String, BlockEntity> byPos = new HashMap<>();

    public Entity getEntity(int id) {
        return byId.get(Integer.valueOf(id));
    }

    @Override
    public BlockEntity getBlockEntity(BlockPos pos) {
        return pos == null ? null : byPos.get(key(pos));
    }

    public static String key(BlockPos pos) {
        return pos.getX() + "," + pos.getY() + "," + pos.getZ();
    }

    public void put(BlockPos pos, BlockEntity be) {
        byPos.put(key(pos), be);
    }
}
"""

# BlockEntityType has no compile mirror in this repo - the mod reaches it only by reflection - so the
# probe stands it up itself, with the one method the writer asks it: isValid(BlockState).
TEST_BLOCK_ENTITY_TYPE_JAVA = r"""
package net.minecraft.world.level.block.entity;

import java.util.LinkedHashSet;
import java.util.Set;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/** Probe double: MC 1.21.1 BlockEntityType#isValid(BlockState) - true for a block it accepts. */
public class BlockEntityType<T extends BlockEntity> {
    public final Set<Block> validBlocks = new LinkedHashSet<>();
    public String id = "";

    public BlockEntityType(String id, Block... blocks) {
        this.id = id;
        for (Block b : blocks) validBlocks.add(b);
    }

    public boolean isValid(BlockState state) {
        return state != null && validBlocks.contains(state.getBlock());
    }

    @Override
    public String toString() {
        return id;
    }
}
"""

TEST_BLOCK_477_JAVA = r"""
package net.minecraft.world.level.block;

import net.minecraft.world.level.block.state.BlockState;

/** Probe double: a block that knows its own default state, which the stub Block answers null for. */
public class ProbeBlock extends Block {
    public final String id;
    private BlockState state;

    public ProbeBlock(String id) {
        this.id = id;
    }

    public ProbeBlock withState(BlockState state) {
        this.state = state;
        return this;
    }

    @Override
    public BlockState defaultBlockState() {
        return state;
    }

    @Override
    public String toString() {
        return id;
    }
}
"""

TEST_BLOCK_STATE_477_JAVA = r"""
package net.minecraft.world.level.block.state;

import net.minecraft.world.level.block.Block;

/** Probe double: a state that knows its block, which the stub BlockState answers null for. */
public class ProbeState extends BlockState {
    private final Block block;

    public ProbeState(Block block) {
        this.block = block;
    }

    @Override
    public Block getBlock() {
        return block;
    }
}
"""

# Create's own shapes, copied from mc1.21.1-6.0.10: SimpleRegistry with lazy providers (direct
# registrations win, providers are asked newest-first and cached), and SafeNbtWriterRegistry.
FAKE_CREATE_477 = {
    "com/simibubi/create/api/registry/SimpleRegistry.java": r"""
package com.simibubi.create.api.registry;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public interface SimpleRegistry<K, V> {
    void register(K object, V value);

    void registerProvider(Provider<K, V> provider);

    void invalidate();

    V get(K object);

    static <K, V> SimpleRegistry<K, V> create() {
        return new MapRegistry<K, V>();
    }

    interface Provider<K, V> {
        V get(K object);

        default void onRegister(Runnable invalidate) {
        }
    }

    final class MapRegistry<K, V> implements SimpleRegistry<K, V> {
        private final Map<K, V> map = new LinkedHashMap<>();
        private final List<Provider<K, V>> providers = new ArrayList<>();
        private final Map<K, V> cached = new LinkedHashMap<>();
        public int providerCalls = 0;

        @Override
        public void register(K object, V value) {
            if (map.containsKey(object)) throw new IllegalArgumentException("already registered");
            map.put(object, value);
        }

        @Override
        public void registerProvider(Provider<K, V> provider) {
            for (Provider<K, V> p : providers) {
                if (p == provider) throw new IllegalArgumentException("provider already registered");
            }
            providers.add(0, provider);
            provider.onRegister(this::invalidate);
        }

        @Override
        public void invalidate() {
            cached.clear();
        }

        @Override
        public V get(K object) {
            V direct = map.get(object);
            if (direct != null) return direct;
            if (cached.containsKey(object)) return cached.get(object);
            providerCalls++;
            for (Provider<K, V> provider : providers) {
                V value = provider.get(object);
                if (value != null) {
                    cached.put(object, value);
                    return value;
                }
            }
            // Create caches the negative answer too (a null marker), which is why a provider
            // registered later MUST invalidate - otherwise the type stays answered "no" forever.
            cached.put(object, null);
            return null;
        }
    }
}
""",
    "com/simibubi/create/api/schematic/nbt/SafeNbtWriterRegistry.java": r"""
package com.simibubi.create.api.schematic.nbt;

import com.simibubi.create.api.registry.SimpleRegistry;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityType;

public class SafeNbtWriterRegistry {
    public static final SimpleRegistry<BlockEntityType<?>, SafeNbtWriter> REGISTRY =
            SimpleRegistry.create();

    @FunctionalInterface
    public interface SafeNbtWriter {
        void writeSafe(BlockEntity be, CompoundTag tag, HolderLookup.Provider registries);
    }

    private SafeNbtWriterRegistry() {}
}
""",
    "com/simibubi/create/content/schematics/requirement/ItemRequirement.java":
        build476_check.FAKE_CREATE[
            "com/simibubi/create/content/schematics/requirement/ItemRequirement.java"],
    "com/simibubi/create/api/schematic/requirement/SchematicRequirementRegistries.java":
        build476_check.FAKE_CREATE[
            "com/simibubi/create/api/schematic/requirement/SchematicRequirementRegistries.java"],
}


def _built_in_registries_477() -> str:
    """Build 464's registry double plus BLOCK_ENTITY_TYPE, which the safe-NBT writer looks up."""
    base = build464_check.TEST_BUILT_IN_REGISTRIES_JAVA
    base = base.replace(
        "import net.minecraft.world.level.block.Block;",
        "import net.minecraft.world.level.block.Block;\n"
        "import net.minecraft.world.level.block.entity.BlockEntityType;")
    base = base.replace(
        "    public static final DefaultedRegistry<Item> ITEM = ITEM_STORE;",
        "    public static final DefaultedRegistry<Item> ITEM = ITEM_STORE;\n"
        "    public static final TestRegistry<BlockEntityType> BLOCK_ENTITY_TYPE_STORE =\n"
        "            new TestRegistry<>();\n"
        "    public static final DefaultedRegistry<BlockEntityType> BLOCK_ENTITY_TYPE =\n"
        "            BLOCK_ENTITY_TYPE_STORE;")
    return base


PROBE477_JAVA = r"""
import com.simibubi.create.api.schematic.nbt.SafeNbtWriterRegistry;
import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.dungeon.CreateSafeNbt477;
import dev.settledlands.dungeon.DungeonNbt431;
import dev.settledlands.npc.AnchorBlueprint476;
import dev.settledlands.npc.AnchorSchematicInspect477;
import dev.settledlands.npc.BlueprintBlocks477;
import dev.settledlands.npc.NpcGraphAnchorCore420;
import dev.settledlands.npc.client.BlueprintBlocksClient477;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialGraph446Store;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.zip.GZIPOutputStream;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerChunkCache;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.ProbeBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.ProbeState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.neoforged.neoforge.network.PacketDistributor;

public class Probe477 {
    static int checks = 0;

    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    // ---- stand-ins -------------------------------------------------------------------------

    /** A graph-carrying block entity. The bag is the one NeoForge writes into NeoForgeData. */
    public static final class Carrier extends BlockEntity {
        public final BlockEntityType type;
        public final CompoundTag own = new CompoundTag();
        public int saves = 0;
        public int dirty = 0;

        public Carrier(BlockEntityType type) {
            this.type = type;
        }

        public BlockEntityType getType() {
            return type;
        }

        /** What vanilla's saveWithFullMetadata does: the block's own save plus NeoForgeData. */
        public CompoundTag saveWithFullMetadata(HolderLookup.Provider registries) {
            saves++;
            CompoundTag out = own.copy();
            if (!getPersistentData().isEmpty()) out.put("NeoForgeData", getPersistentData().copy());
            return out;
        }

        @Override
        public void setChanged() {
            dirty++;
        }
    }

    static final class Chunk extends LevelChunk {
        final Map<BlockPos, BlockEntity> bes = new LinkedHashMap<>();

        @Override
        public Map<BlockPos, BlockEntity> getBlockEntities() {
            return bes;
        }
    }

    static final class Cache extends ServerChunkCache {
        final Map<String, Chunk> chunks = new LinkedHashMap<>();
        int asks = 0;

        @Override
        public LevelChunk getChunkNow(int cx, int cz) {
            asks++;
            return chunks.get(cx + ":" + cz);
        }
    }

    static final class World extends ServerLevel {
        final Cache cache = new Cache();
        final net.minecraft.world.level.storage.DimensionDataStorage storage =
                new net.minecraft.world.level.storage.DimensionDataStorage();
        final Map<String, BlockState> states = new LinkedHashMap<>();
        Server server;

        @Override
        public ServerChunkCache getChunkSource() {
            return cache;
        }

        @Override
        public ResourceKey<Level> dimension() {
            return ResourceKey.create(null, ResourceLocation.tryParse("minecraft:overworld"));
        }

        @Override
        public net.minecraft.server.MinecraftServer getServer() {
            return server;
        }

        @Override
        public net.minecraft.world.level.storage.DimensionDataStorage getDataStorage() {
            return storage;
        }

        @Override
        public BlockState getBlockState(BlockPos pos) {
            return pos == null ? null : states.get(pos.getX() + "," + pos.getY() + "," + pos.getZ());
        }

        void state(BlockPos pos, BlockState state) {
            states.put(pos.getX() + "," + pos.getY() + "," + pos.getZ(), state);
        }

        @Override
        public BlockEntity getBlockEntity(BlockPos pos) {
            if (pos == null) return null;
            for (Chunk c : cache.chunks.values()) {
                for (Map.Entry<BlockPos, BlockEntity> e : c.bes.entrySet()) {
                    if (e.getKey().getX() == pos.getX() && e.getKey().getY() == pos.getY()
                            && e.getKey().getZ() == pos.getZ()) {
                        return e.getValue();
                    }
                }
            }
            return null;
        }
    }

    static final class Server extends net.minecraft.server.MinecraftServer {
        World world;

        @Override
        public ServerLevel overworld() {
            return world;
        }
    }

    static final class Viewer extends ServerPlayer {
        final World world;
        final double x;
        final double z;
        final UUID uuid;

        Viewer(World world, double x, double z, long id) {
            this.world = world;
            this.x = x;
            this.z = z;
            this.uuid = new UUID(477L, id);
        }

        @Override public ServerLevel serverLevel() { return world; }
        @Override public Level level() { return world; }
        @Override public double getX() { return x; }
        @Override public double getZ() { return z; }
        @Override public UUID getUUID() { return uuid; }
    }

    /** A client world for applyTo, which takes any Level. */
    static final class ClientWorld extends Level {
        final Map<String, BlockEntity> bes = new LinkedHashMap<>();

        @Override
        public BlockEntity getBlockEntity(BlockPos pos) {
            return pos == null ? null : bes.get(pos.getX() + "," + pos.getY() + "," + pos.getZ());
        }

        void put(BlockPos pos, BlockEntity be) {
            bes.put(pos.getX() + "," + pos.getY() + "," + pos.getZ(), be);
        }
    }

    // ---- helpers ---------------------------------------------------------------------------

    static CompoundTag graph(String kind, int nodes) {
        CompoundTag tag = new CompoundTag();
        tag.putString("Kind", kind);
        StringBuilder json = new StringBuilder();
        java.util.Random random = new java.util.Random(477L);
        for (int n = 0; n < nodes; n++) {
            json.append("{\"id\":").append(n).append(",\"text\":\"волна ").append(n).append("\",\"u\":\"")
                    .append(Integer.toHexString(random.nextInt())).append("\"},");
        }
        tag.putString("json", json.toString());
        return tag;
    }

    /**
     * A graph too big for one packet - random hex, so gzip cannot cheat. The bulk sits in a list of
     * entries, the way a real anchor holds many graphs; each single string stays under NBT's own
     * 64 KiB writeUTF ceiling, which is a property of the format and not of this build.
     */
    static CompoundTag bigGraph(int entries) {
        CompoundTag tag = new CompoundTag();
        tag.putString("Kind", "trial");
        tag.putString("json", "the small readable part");
        java.util.Random random = new java.util.Random(477L);
        ListTag bulk = new ListTag();
        for (int i = 0; i < entries; i++) {
            StringBuilder raw = new StringBuilder();
            for (int n = 0; n < 8000; n++) raw.append(Integer.toHexString(random.nextInt(16)));
            CompoundTag one = new CompoundTag();
            one.putString("u", raw.toString());
            bulk.add(one);
        }
        tag.put("Bulk", bulk);
        return tag;
    }

    static List<String> wires(List<CustomPacketPayload> sent) {
        List<String> out = new ArrayList<>();
        for (CustomPacketPayload p : sent) {
            check(p instanceof BlueprintBlocks477.BlockPart, "the payload is a block part");
            out.add(((BlueprintBlocks477.BlockPart) p).wire());
        }
        return out;
    }

    /** Create's BlockHelper.prepareBlockEntityData, the one method both print paths go through. */
    static CompoundTag prepare(Carrier be, boolean inSafeNbtTag) {
        CompoundTag data = null;
        SafeNbtWriterRegistry.SafeNbtWriter writer = SafeNbtWriterRegistry.REGISTRY.get(be.getType());
        if (inSafeNbtTag) {
            data = be.saveWithFullMetadata(null);
        } else if (writer != null) {
            data = new CompoundTag();
            writer.writeSafe(be, data, null);
        }
        return data;
    }

    static boolean hasTrialGraph(CompoundTag tag) {
        return tag != null && tag.contains("NeoForgeData", 10)
                && tag.getCompound("NeoForgeData").contains(TrialGraph446.BE_GRAPH_TAG, 10);
    }

    // ---- a real .nbt, written the way Create writes one --------------------------------------

    static DungeonNbt431.NbtValue list(int elemType, List<DungeonNbt431.NbtValue> items) {
        return new DungeonNbt431.NbtValue(9, elemType, items);
    }

    static DungeonNbt431.NbtValue compound(DungeonNbt431.NbtCompound c) {
        return new DungeonNbt431.NbtValue(10, 0, c);
    }

    static DungeonNbt431.NbtCompound block(int state, boolean withGraph, String key) {
        DungeonNbt431.NbtCompound b = new DungeonNbt431.NbtCompound();
        b.putInt("state", state);
        b.values.put("pos", list(3, List.of(new DungeonNbt431.NbtValue(3, 0, 0),
                new DungeonNbt431.NbtValue(3, 0, 64), new DungeonNbt431.NbtValue(3, 0, 0))));
        if (withGraph) {
            DungeonNbt431.NbtCompound inner = new DungeonNbt431.NbtCompound();
            inner.putString("json", "{\"nodes\":[1,2,3]}");
            DungeonNbt431.NbtCompound pd = new DungeonNbt431.NbtCompound();
            pd.putCompound(key, inner);
            DungeonNbt431.NbtCompound nbt = new DungeonNbt431.NbtCompound();
            nbt.putCompound("NeoForgeData", pd);
            b.putCompound("nbt", nbt);
        }
        return b;
    }

    static DungeonNbt431.NbtCompound entity(String id, boolean withGraphs) {
        DungeonNbt431.NbtCompound nbt = new DungeonNbt431.NbtCompound();
        nbt.putString("id", id);
        if (withGraphs) {
            DungeonNbt431.NbtCompound one = new DungeonNbt431.NbtCompound();
            one.putString("Kind", "trial");
            DungeonNbt431.NbtCompound pd = new DungeonNbt431.NbtCompound();
            pd.putInt(NpcGraphAnchorCore420.MARK, NpcGraphAnchorCore420.LAYOUT);
            pd.values.put(NpcGraphAnchorCore420.GRAPHS, list(10, List.of(compound(one))));
            nbt.putCompound("NeoForgeData", pd);
        }
        DungeonNbt431.NbtCompound wrapper = new DungeonNbt431.NbtCompound();
        wrapper.putCompound("nbt", nbt);
        return wrapper;
    }

    static DungeonNbt431.NbtCompound structure(boolean withGraphs, boolean markerWithGraphs) {
        DungeonNbt431.NbtCompound root = new DungeonNbt431.NbtCompound();
        List<DungeonNbt431.NbtValue> palette = new ArrayList<>();
        for (String name : List.of("trialtuner:trial_spawner", "minecraft:chest", "minecraft:stone")) {
            DungeonNbt431.NbtCompound p = new DungeonNbt431.NbtCompound();
            p.putString("Name", name);
            palette.add(compound(p));
        }
        root.values.put("palette", list(10, palette));
        root.values.put("blocks", list(10, List.of(
                compound(block(0, withGraphs, TrialGraph446.BE_GRAPH_TAG)),
                compound(block(1, withGraphs, ChestGraph396.BE_GRAPH_TAG)),
                compound(block(2, false, TrialGraph446.BE_GRAPH_TAG)),
                compound(block(0, false, TrialGraph446.BE_GRAPH_TAG)))));
        root.values.put("entities", list(10, List.of(
                compound(entity("settledlands:guide_trigger", markerWithGraphs)),
                compound(entity("minecraft:armor_stand", false)))));
        return root;
    }

    static Path writeNbt(Path file, DungeonNbt431.NbtCompound root) throws Exception {
        Files.createDirectories(file.getParent());
        ByteArrayOutputStream raw = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(raw);
             DataOutputStream out = new DataOutputStream(gz)) {
            out.writeByte(10);
            DungeonNbt431.writeString(out, "");
            DungeonNbt431.writeCompound(out, root);
        }
        Files.write(file, raw.toByteArray());
        return file;
    }

    static String joined(List<String> lines) {
        StringBuilder sb = new StringBuilder();
        for (String l : lines) sb.append(l).append('\n');
        return sb.toString();
    }

    public static void main(String[] args) throws Exception {
        // ---- 1. the slot wire's own rules ----------------------------------------------------
        check(AnchorBlueprint476.isSlot("12,64,-30"), "three integers are a slot");
        check(!AnchorBlueprint476.isSlot("12,64"), "two are not");
        check(!AnchorBlueprint476.isSlot("12,64,-30,7"), "four are not");
        check(!AnchorBlueprint476.isSlot("a,b,c"), "words are not");
        check(!AnchorBlueprint476.isSlot(""), "nothing is not");
        check(!AnchorBlueprint476.isSlot(null), "null is not");
        int[] at = AnchorBlueprint476.coordinatesOf("3150,248,-36");
        check(at != null && at[0] == 3150 && at[1] == 248 && at[2] == -36, "the coordinates survive");
        check(AnchorBlueprint476.coordinatesOf("999999999999,0,0") == null, "an absurd number is not one");

        String line = AnchorBlueprint476.wireSlot("3150,248,-36", 0, 1, "aa");
        AnchorBlueprint476.SlotPart part = AnchorBlueprint476.parseSlot(line);
        check(part != null, "a well-formed slot line parses");
        check("3150,248,-36".equals(part.slot), "the slot is kept verbatim");
        check(part.index == 0 && part.total == 1 && "aa".equals(part.body), "index, total and body");
        check(AnchorBlueprint476.parseSlot("41|0|1|aa") == null, "an entity line is not a slot line");
        check(AnchorBlueprint476.parseSlot("1,2,3|1|1|aa") == null, "an index past the total is not");
        check(AnchorBlueprint476.parseSlot("1,2,3|0|0|aa") == null, "a zero total is not");
        check(AnchorBlueprint476.parseSlot("1,2,3|0|9999|aa") == null, "an absurd total is not");
        check(AnchorBlueprint476.parseSlot(null) == null, "no line, no part");
        check(AnchorBlueprint476.parse(line) == null, "a slot line is not an entity part");

        AnchorBlueprint476.Feed slotFeed = new AnchorBlueprint476.Feed();
        check(slotFeed.accept(AnchorBlueprint476.parseSlot("1,2,3|0|2|aa")) == null, "half is not whole");
        check(slotFeed.openCount() == 1, "one slot is open");
        check("aabb".equals(slotFeed.accept(AnchorBlueprint476.parseSlot("1,2,3|1|2|bb"))),
                "the slot is whole");
        check(slotFeed.openCount() == 0, "a finished slot leaves no buffer");
        check(!"1,2,3".equals("41"), "a slot key and an entity key cannot collide");

        // ---- 2. graphsOf takes only the two graph keys ---------------------------------------
        BlockEntityType spawnerType = new BlockEntityType("trialtuner:trial_spawner");
        Carrier server = new Carrier(spawnerType);
        server.getPersistentData().put(TrialGraph446.BE_GRAPH_TAG, bigGraph(14));
        server.getPersistentData().putString("SomeOtherModsKey", "not ours");
        CompoundTag graphs = BlueprintBlocks477.graphsOf(server);
        check(graphs != null, "the block has graphs");
        check(graphs.contains(TrialGraph446.BE_GRAPH_TAG, 10), "the trial graph is there");
        check(!graphs.contains("SomeOtherModsKey"), "another mod's key is not copied");
        check(graphs.getAllKeys().size() == 1, "exactly one key travelled");
        check(BlueprintBlocks477.graphsOf(null) == null, "no block, no graphs");
        check(BlueprintBlocks477.graphsOf(new Carrier(spawnerType)) == null, "an empty block has none");
        Carrier chest = new Carrier(spawnerType);
        chest.getPersistentData().put(ChestGraph396.BE_GRAPH_TAG, graph("chest", 12));
        CompoundTag chestGraphs = BlueprintBlocks477.graphsOf(chest);
        check(chestGraphs != null && chestGraphs.contains(ChestGraph396.BE_GRAPH_TAG, 10),
                "a chest graph travels the same way");

        // ---- 3. server -> client, through the real chunk walk --------------------------------
        World world = new World();
        Chunk chunk = new Chunk();
        BlockPos spawnerPos = new BlockPos(3150, 248, -36);
        BlockPos chestPos = new BlockPos(3151, 248, -36);
        BlockPos plainPos = new BlockPos(3152, 248, -36);
        chunk.bes.put(spawnerPos, server);
        chunk.bes.put(chestPos, chest);
        chunk.bes.put(plainPos, new Carrier(spawnerType));      // a block with no graph
        world.cache.chunks.put("196:-3", chunk);                // 3150>>4 = 196, -36>>4 = -3
        Viewer viewer = new Viewer(world, 3150.5D, -35.5D, 1L);

        // The payload handler goes through Minecraft's own level, exactly as it does in game.
        ClientLevel client = new ClientLevel();
        Minecraft.INSTANCE.level = client;
        Carrier seen = new Carrier(spawnerType);
        Carrier seenChest = new Carrier(spawnerType);
        client.put(spawnerPos, seen);
        client.put(chestPos, seenChest);
        check(seen.getPersistentData().isEmpty(),
                "a client block starts empty - NeoForge never syncs the bag");

        BlueprintBlocks477.forget();
        PacketDistributor.reset();
        int sent = BlueprintBlocks477.syncNear(viewer, true);
        check(sent == 2, "two graph-carrying blocks were sent, the empty one was not (" + sent + ")");
        check(PacketDistributor.TO_PLAYER.size() >= 2, "one payload per part");
        check(world.cache.asks == (2 * BlueprintBlocks477.CHUNK_REACH + 1)
                        * (2 * BlueprintBlocks477.CHUNK_REACH + 1),
                "the walk covers exactly the reach around the player (" + world.cache.asks + ")");

        List<String> lines = wires(PacketDistributor.TO_PLAYER);
        check(lines.size() > 2, "a big graph takes several parts (" + lines.size() + ")");
        for (String l : lines) {
            AnchorBlueprint476.SlotPart p = AnchorBlueprint476.parseSlot(l);
            check(p != null, "every block part parses");
            check(p.body.length() <= AnchorBlueprint476.MAX_PART_CHARS, "no part is over the cap");
        }
        List<String> shuffled = new ArrayList<>();
        for (int i = lines.size() - 1; i >= 0; i--) shuffled.add(lines.get(i));
        if (lines.size() > 1) shuffled.add(lines.get(0));
        int applied = 0;
        for (String l : shuffled) if (BlueprintBlocks477.handleWire(l)) applied++;
        check(applied == 2, "each block was applied once, not once per part (" + applied + ")");
        check(seen.getPersistentData().contains(TrialGraph446.BE_GRAPH_TAG, 10),
                "the client spawner now carries its graph");
        check(seenChest.getPersistentData().contains(ChestGraph396.BE_GRAPH_TAG, 10),
                "and the client chest its own");
        check(seen.dirty == 1, "the block was marked dirty once");
        String serverJson = server.getPersistentData().getCompound(TrialGraph446.BE_GRAPH_TAG)
                .getString("json");
        String clientJson = seen.getPersistentData().getCompound(TrialGraph446.BE_GRAPH_TAG)
                .getString("json");
        check(serverJson.equals(clientJson), "the graph survived the wire byte for byte");

        // ---- 4. an unchanged block is not sent again; a changed one is -----------------------
        PacketDistributor.reset();
        check(BlueprintBlocks477.syncNear(viewer, false) == 0, "unchanged blocks are not re-sent");
        check(PacketDistributor.TO_PLAYER.isEmpty(), "nothing went down the wire");
        check(BlueprintBlocks477.syncNear(viewer, true) == 2, "force sends them anyway");
        PacketDistributor.reset();
        server.getPersistentData().put(TrialGraph446.BE_GRAPH_TAG, graph("trial", 60));
        check(BlueprintBlocks477.syncNear(viewer, false) == 1, "only the changed block is sent");
        for (String l : wires(PacketDistributor.TO_PLAYER)) BlueprintBlocks477.handleWire(l);
        check(seen.getPersistentData().getCompound(TrialGraph446.BE_GRAPH_TAG).getString("json")
                .equals(server.getPersistentData().getCompound(TrialGraph446.BE_GRAPH_TAG)
                        .getString("json")), "the client followed the change");
        BlueprintBlocks477.forget();
        PacketDistributor.reset();
        check(BlueprintBlocks477.syncNear(viewer, false) == 2, "forget makes the next pass tell again");
        check(BlueprintBlocks477.syncNear(null, true) == 0, "no player, no send");

        // ---- 5. the client write is narrow, and survives a missing block ---------------------
        CompoundTag incoming = new CompoundTag();
        incoming.put(TrialGraph446.BE_GRAPH_TAG, graph("trial", 3));
        incoming.putString("Evil", "do not write me");
        Carrier target = new Carrier(spawnerType);
        target.getPersistentData().putString("Unrelated", "keep me");
        BlockPos targetPos = new BlockPos(1, 2, 3);
        ClientWorld narrow = new ClientWorld();
        narrow.put(targetPos, target);
        check(BlueprintBlocksClient477.applyTo(narrow, targetPos, incoming), "the write happened");
        check(target.getPersistentData().contains(TrialGraph446.BE_GRAPH_TAG, 10), "the graph is in");
        check(!target.getPersistentData().contains("Evil"), "an unrelated key was NOT written");
        check("keep me".equals(target.getPersistentData().getString("Unrelated")),
                "an existing key is untouched");
        check(!BlueprintBlocksClient477.applyTo(narrow, new BlockPos(9, 9, 9), incoming),
                "a block this client does not hold is not invented");
        check(!BlueprintBlocksClient477.applyTo(narrow, targetPos, null), "no tag, no write");
        check(!BlueprintBlocksClient477.applyTo(narrow, targetPos, new CompoundTag()),
                "an empty tag is not written");
        check(!BlueprintBlocksClient477.applyTo(null, targetPos, incoming), "no world, no write");

        // apply() through Minecraft's own level, the path the payload handler takes
        ClientLevel mcLevel = new ClientLevel();
        Carrier mcTarget = new Carrier(spawnerType);
        mcLevel.put(targetPos, mcTarget);
        Minecraft.INSTANCE.level = mcLevel;
        check(BlueprintBlocksClient477.apply(1, 2, 3, incoming), "apply found the block on the level");
        check(mcTarget.getPersistentData().contains(TrialGraph446.BE_GRAPH_TAG, 10),
                "and wrote the graph there");
        check(!BlueprintBlocksClient477.apply(500, 500, 500, incoming), "an absent block says so");

        // ---- 6. Create's decision, before and after ------------------------------------------
        ProbeBlock spawnerBlock = new ProbeBlock("trialtuner:trial_spawner");
        BlockState spawnerState = new ProbeState(spawnerBlock);
        spawnerBlock.withState(spawnerState);
        ProbeBlock chestBlock = new ProbeBlock("minecraft:chest");
        BlockState chestState = new ProbeState(chestBlock);
        chestBlock.withState(chestState);
        BuiltInRegistries.BLOCK_STORE.register(
                ResourceLocation.tryParse("trialtuner:trial_spawner"), spawnerBlock, false);
        BuiltInRegistries.BLOCK_STORE.register(
                ResourceLocation.tryParse("minecraft:chest"), chestBlock, false);
        BlockEntityType trialType = new BlockEntityType("trialtuner:trial_spawner", spawnerBlock);
        BlockEntityType chestType = new BlockEntityType("minecraft:chest", chestBlock);
        BlockEntityType furnaceType = new BlockEntityType("minecraft:furnace");
        BuiltInRegistries.BLOCK_ENTITY_TYPE_STORE.register(
                ResourceLocation.tryParse("trialtuner:trial_spawner"), trialType, false);
        BuiltInRegistries.BLOCK_ENTITY_TYPE_STORE.register(
                ResourceLocation.tryParse("minecraft:chest"), chestType, false);
        BuiltInRegistries.BLOCK_ENTITY_TYPE_STORE.register(
                ResourceLocation.tryParse("minecraft:furnace"), furnaceType, false);

        Carrier printed = new Carrier(trialType);
        printed.own.putString("Config", "{\"cooldownTicks\":40}");
        printed.getPersistentData().put(TrialGraph446.BE_GRAPH_TAG, graph("trial", 20));

        check(SafeNbtWriterRegistry.REGISTRY.get(trialType) == null,
                "Create knows nothing about a third-party spawner to begin with");
        CompoundTag before = prepare(printed, false);
        check(before == null,
                "before the fix prepareBlockEntityData answers NULL - the print carries no NBT at all");

        check(CreateSafeNbt477.ensureRegistered(), "the provider was registered");
        check(CreateSafeNbt477.isRegistered(), "and it says so");
        check(CreateSafeNbt477.ensureRegistered(), "registering twice is harmless");
        check(SafeNbtWriterRegistry.REGISTRY.get(trialType) != null, "the spawner now has a writer");
        check(SafeNbtWriterRegistry.REGISTRY.get(chestType) != null, "and the chest");
        check(SafeNbtWriterRegistry.REGISTRY.get(furnaceType) == null,
                "a furnace is untouched - no blanket writer");

        CompoundTag after = prepare(printed, false);
        check(after != null, "after the fix the print carries NBT");
        check(hasTrialGraph(after), "and that NBT holds the graph");
        check("{\"cooldownTicks\":40}".equals(after.getString("Config")),
                "the spawner's own wave configuration travelled too");
        check(CreateSafeNbt477.answeredCount() > 0, "the provider was really asked");

        // the tag path and the writer path must agree
        CompoundTag viaTag = prepare(printed, true);
        check(hasTrialGraph(viaTag), "the create:safe_nbt tag path carries the graph as well");

        // a plain chest with no graph is left exactly as Create found it
        Carrier plainChest = new Carrier(chestType);
        plainChest.own.putString("Items", "a stack of diamonds");
        CompoundTag plainData = prepare(plainChest, false);
        check(plainData != null && plainData.isEmpty(),
                "a chest with no graph keeps its inventory out of the schematic");
        Carrier graphChest = new Carrier(chestType);
        graphChest.getPersistentData().put(ChestGraph396.BE_GRAPH_TAG, graph("chest", 8));
        check(prepare(graphChest, false).contains("NeoForgeData", 10),
                "a chest WITH a graph carries it");

        check(CreateSafeNbt477.isCarrierId("trialtuner:trial_spawner"), "the spawner is a carrier");
        check(CreateSafeNbt477.isCarrierId("minecraft:chest"), "a chest is a carrier");
        check(CreateSafeNbt477.isCarrierId("minecraft:trapped_chest"), "a trapped chest is a carrier");
        check(CreateSafeNbt477.isCarrierId("minecraft:barrel"), "a barrel is a carrier");
        check(CreateSafeNbt477.isCarrierId("minecraft:lectern"), "a lectern is a carrier");
        check(CreateSafeNbt477.isCarrierId("minecraft:chiseled_bookshelf"), "a shelf is a carrier");
        check(CreateSafeNbt477.isCarrierId("somemod:beer_fridge"), "a mod fridge is a carrier");
        check(!CreateSafeNbt477.isCarrierId("minecraft:stone"), "stone is not");
        check(!CreateSafeNbt477.isCarrierId("minecraft:furnace"), "a furnace is not");
        check(!CreateSafeNbt477.isCarrierId(null), "null is not");
        check(!CreateSafeNbt477.isCarrierId(""), "nothing is not");
        check(!CreateSafeNbt477.isCarrierId("_fridge"), "a bare suffix with no namespace is not");

        // ---- 7. inspect: a real .nbt, found by name and read back ----------------------------
        Path uploaded = Paths.get("schematics", "uploaded", "tester", "keep.nbt");
        writeNbt(uploaded, structure(true, true));
        Path empty = Paths.get("schematics", "uploaded", "tester", "lost.nbt");
        writeNbt(empty, structure(false, false));
        Path plain = Paths.get("schematics", "plain.nbt");
        writeNbt(plain, structure(true, false));

        Path found = AnchorSchematicInspect477.find("keep");
        check(found != null, "a schematic is found by name in the uploaded folder");
        check(found.toString().replace('\\', '/').endsWith("uploaded/tester/keep.nbt"),
                "and it is the uploaded one");
        check(AnchorSchematicInspect477.find("keep.nbt") != null, "the extension is optional");
        check(AnchorSchematicInspect477.find("plain") != null, "the plain folder is searched too");
        check(AnchorSchematicInspect477.find("nope") == null, "an absent file is absent");
        check(AnchorSchematicInspect477.find("../../etc/passwd") == null, "a path escape is refused");
        check(AnchorSchematicInspect477.find("a/b") == null, "a slash is refused");
        check(AnchorSchematicInspect477.find(null) == null, "no name, no file");

        String good = joined(AnchorSchematicInspect477.report(found));
        check(good.contains("носителей графов: 3"), "three graph-carrying blocks counted:\n" + good);
        check(good.contains("из них с графом: 2"), "two of them carry a graph:\n" + good);
        check(good.contains("маркеров: 1"), "the marker was found:\n" + good);
        check(good.contains("из них с графами: 1"), "and it carries its list:\n" + good);
        check(good.contains("графы в файле ЕСТЬ"), "the verdict says the file is good:\n" + good);

        String bad = joined(AnchorSchematicInspect477.report(empty));
        check(bad.contains("из них с графом: 0"), "the lost file carries no graph:\n" + bad);
        check(bad.contains("из них с графами: 0"), "and its marker is empty:\n" + bad);
        check(bad.contains("ПУСТОЙ"), "the marker is called empty by name:\n" + bad);
        check(bad.contains("anchor sync ПЕРЕД сохранением"),
                "the verdict names the fix - sync before saving:\n" + bad);

        String mixed = joined(AnchorSchematicInspect477.report(plain));
        check(mixed.contains("из них с графом: 2") && mixed.contains("из них с графами: 0"),
                "blocks good, marker empty - both facts are reported:\n" + mixed);

        List<String> missing = AnchorSchematicInspect477.report(null);
        check(missing.size() == 1 && missing.get(0).contains("файл не найден"), "no file, one clear line");
        check(joined(AnchorSchematicInspect477.reportRoot(null)).contains("пустой NBT"), "no NBT says so");

        check(AnchorSchematicInspect477.isCarrier("trialtuner:trial_spawner"), "inspect knows the spawner");
        check(AnchorSchematicInspect477.isCarrier("minecraft:barrel"), "and a barrel");
        check(!AnchorSchematicInspect477.isCarrier("minecraft:stone"), "but not stone");
        check(!AnchorSchematicInspect477.isCarrier(null), "and not nothing");

        // ---- 8. a graph that lives only in the world store is put back in the block ----------
        World late = new World();
        Server lateServer = new Server();
        lateServer.world = late;
        late.server = lateServer;
        BlockPos latePos = new BlockPos(100, 70, 100);
        late.state(latePos, spawnerState);
        Carrier lateBe = new Carrier(trialType);
        Chunk lateChunk = new Chunk();
        lateChunk.bes.put(latePos, lateBe);
        late.cache.chunks.put("6:6", lateChunk);
        Viewer lateViewer = new Viewer(late, 100.5D, 100.5D, 2L);

        dev.settledlands.npc.NpcDialogueGraph stored = TrialGraph446.defaultGraph(null);
        dev.settledlands.npc.NpcDialogueGraph.Node card = TrialGraph446.trialNode(stored);
        check(card != null, "the default trial graph has its card");
        card.text = "волна из стора";
        TrialGraph446Store store = TrialGraph446Store.get(lateServer);
        check(store != null, "the trial store is reachable");
        check(store.put(TrialGraph446Store.key(late, latePos), stored),
                "the graph is in the store");
        check(lateBe.getPersistentData().isEmpty(),
                "the block itself holds nothing - the graph lives only in the store");

        ClientLevel lateClient = new ClientLevel();
        Minecraft.INSTANCE.level = lateClient;
        Carrier lateSeen = new Carrier(trialType);
        lateClient.put(latePos, lateSeen);
        BlueprintBlocks477.forget();
        PacketDistributor.reset();
        int lateSent = BlueprintBlocks477.syncNear(lateViewer, true);
        check(lateSent == 1, "the block was sent after the store backfilled it (" + lateSent + ")");
        check(lateBe.getPersistentData().contains(TrialGraph446.BE_GRAPH_TAG, 10),
                "the server block now carries the graph in its own bag too");
        for (String l : wires(PacketDistributor.TO_PLAYER)) BlueprintBlocks477.handleWire(l);
        check(lateSeen.getPersistentData().contains(TrialGraph446.BE_GRAPH_TAG, 10),
                "and the client block carries it - so the export will too");
        int dirtyBefore = lateBe.dirty;
        PacketDistributor.reset();
        check(BlueprintBlocks477.syncNear(lateViewer, false) == 0, "the backfill does not re-send");
        check(lateBe.dirty == dirtyBefore, "and does not mark the block dirty again");

        System.out.println("BUILD477_OK=true checks=" + checks);
    }
}
"""


def stub_layers_477():
    import patch_build477  # noqa: F401  (applies the 477 layer on top of 476 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe477(jar_path: pathlib.Path) -> str:
    # The probe runs inside its own working directory (so inspect finds schematics/ there), which
    # means every classpath entry has to be absolute - a relative jar path would not resolve.
    jar_path = pathlib.Path(jar_path).resolve()
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_477())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        run_dir = td / "run"
        for d in (merged, stubs_out, probe_out, run_dir):
            d.mkdir()
        for layer in layers:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        (merged / "net/minecraft/core/registries/BuiltInRegistries.java").write_text(
            _built_in_registries_477(), encoding="utf-8")
        (merged / "net/minecraft/world/item/ItemStack.java").write_text(
            build464_check.TEST_ITEM_STACK_JAVA, encoding="utf-8")
        (merged / "net/minecraft/client/Minecraft.java").write_text(
            build464_check.TEST_MINECRAFT_JAVA, encoding="utf-8")
        (merged / "com/mojang/blaze3d/vertex/PoseStack.java").write_text(
            build464_check.TEST_POSE_STACK_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/level/saveddata/SavedData.java").write_text(
            build464_check.TEST_SAVED_DATA_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/level/storage/DimensionDataStorage.java").write_text(
            build464_check.TEST_DIMENSION_DATA_STORAGE_JAVA, encoding="utf-8")
        for rel_stub, body_stub in build464_check.TEST_MINECRAFT_EXTRA_STUBS.items():
            dst_stub = merged / rel_stub
            dst_stub.parent.mkdir(parents=True, exist_ok=True)
            dst_stub.write_text(body_stub, encoding="utf-8")
        extra = {
            "net/neoforged/neoforge/network/PacketDistributor.java":
                build476_check.TEST_PACKET_DISTRIBUTOR_JAVA,
            "net/minecraft/client/multiplayer/ClientLevel.java": TEST_CLIENT_LEVEL_477_JAVA,
            "net/minecraft/world/level/block/entity/BlockEntityType.java": TEST_BLOCK_ENTITY_TYPE_JAVA,
            "net/minecraft/world/level/block/ProbeBlock.java": TEST_BLOCK_477_JAVA,
            "net/minecraft/world/level/block/state/ProbeState.java": TEST_BLOCK_STATE_477_JAVA,
        }
        extra.update(FAKE_CREATE_477)
        for rel, body in extra.items():
            dst = merged / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(body, encoding="utf-8")
        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(jar_path), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("probe477 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe477.java"
        probe_src.write_text(PROBE477_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe477 compile failed:\n" + r2.stdout + r2.stderr)
        # Run inside its own directory: inspect looks for schematics/ relative to the game directory,
        # which is exactly what the probe stands up.
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe477"],
            capture_output=True, text=True, cwd=str(run_dir))
        if r3.returncode != 0 or "BUILD477_OK=true" not in r3.stdout:
            raise SystemExit("Probe477 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build477_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/npc/BlueprintBlocks477.class": (
                b"blueprint_block", b"syncNear", b"graphsOf", b"handleWire", b"forget", b"backfill",
                b"SettledLandsTrialGraph", b"SettledLandsChestGraph"),
            "dev/settledlands/npc/BlueprintBlocks477$BlockPart.class": (
                b"wire", b"STREAM_CODEC", b"TYPE"),
            "dev/settledlands/npc/client/BlueprintBlocksClient477.class": (
                b"applyTo", b"getBlockEntity", b"getPersistentData", b"setChanged",
                b"SettledLandsTrialGraph", b"SettledLandsChestGraph"),
            "dev/settledlands/dungeon/CreateSafeNbt477.class": (
                b"com.simibubi.create.api.schematic.nbt.SafeNbtWriterRegistry",
                b"com.simibubi.create.api.registry.SimpleRegistry",
                b"registerProvider", b"ensureRegistered", b"isCarrierId",
                b"trialtuner:trial_spawner"),
            "dev/settledlands/dungeon/CreateSafeNbt477$FullCopy.class": (
                b"writeSafe", b"saveWithFullMetadata", b"merge", b"NeoForgeData",
                b"carriesGraph", b"alwaysCopy"),
            "dev/settledlands/dungeon/CreateSafeNbt477$CarrierProvider.class": (
                b"get", b"onRegister"),
            "dev/settledlands/npc/AnchorSchematicInspect477.class": (
                b"reportRoot", b"find", b"isCarrier", b"hasGraph", b"hasAnchorList",
                b"NeoForgeData", b"uploaded"),
            "dev/settledlands/npc/AnchorBlueprint476.class": (
                b"wireSlot", b"parseSlot", b"isSlot", b"coordinatesOf"),
            "dev/settledlands/npc/AnchorBlueprint476$SlotPart.class": (
                b"slot", b"index", b"total", b"body"),
            "dev/settledlands/npc/AnchorBlueprintNet476.class": (
                b"CreateSafeNbt477", b"ensureRegistered"),
            "dev/settledlands/npc/NpcGraphAnchorCommand420.class": (
                b"inspect", b"AnchorSchematicInspect477", b"getString", b"syncNear"),
        }
        for rel, markers in expectations.items():
            try:
                data = body(rel)
            except KeyError:
                errors.append(f"{rel} is missing from the jar")
                continue
            for marker in markers:
                if marker not in data:
                    errors.append(f"{rel} is missing {marker!r}")

        # The datapack file is the documented way in, and it must MERGE, not replace Create's tag.
        tag_rel = "data/create/tags/block/safe_nbt.json"
        if tag_rel not in zf.namelist():
            errors.append(f"{tag_rel} is missing - Create would keep dropping the spawner's NBT")
        else:
            try:
                doc = json.loads(zf.read(tag_rel).decode("utf-8"))
            except Exception as exc:
                errors.append(f"{tag_rel} is not valid JSON: {exc}")
                doc = {}
            if doc.get("replace") is not False:
                errors.append(f"{tag_rel} must say replace:false, or it wipes Create's own entries")
            values = doc.get("values") or []
            ids = [v.get("id") if isinstance(v, dict) else v for v in values]
            if "trialtuner:trial_spawner" not in ids:
                errors.append(f"{tag_rel} does not list trialtuner:trial_spawner")
            for v in values:
                if isinstance(v, dict) and v.get("id", "").startswith("trialtuner:") \
                        and v.get("required") is not False:
                    errors.append(f"{tag_rel}: a TrialTuner entry must be required:false, "
                                  "or the tag fails to load without that mod")

        # Create's classes must be reached by reflection only - no compile-time dependency.
        for rel in ("dev/settledlands/dungeon/CreateSafeNbt477.class",
                    "dev/settledlands/dungeon/CreateSafeNbt477$FullCopy.class",
                    "dev/settledlands/dungeon/CreateSafeNbt477$CarrierProvider.class"):
            if b"com/simibubi/create" in body(rel):
                errors.append(f"{rel} has a hard reference to Create - it must stay reflective")

        # The client write must stay narrow: two graph keys, never a whole-tag merge.
        client = body("dev/settledlands/npc/client/BlueprintBlocksClient477.class")
        if b"merge" in client:
            errors.append("the client block write must copy two keys, not merge a whole tag")

        # The periodic pass and the sync command must both feed the blocks.
        anchor = disasm.parse_class(body("dev/settledlands/npc/NpcGraphAnchor420.class"))
        acp = anchor["cp"]
        seen_calls = {}
        for _acc, n, _d, attrs in anchor["methods"]:
            try:
                name = acp[n][1]
            except Exception:
                continue
            if name not in ("passLevel", "syncBlueprints"):
                continue
            code = disasm.code_of(attrs, acp)
            text, _targets = disasm.disasm(code["code"], acp)
            seen_calls[name] = text.count("BlueprintBlocks477.syncNear")
        for name in ("passLevel", "syncBlueprints"):
            if seen_calls.get(name, 0) < 1:
                errors.append(f"NpcGraphAnchor420.{name} does not feed the blocks to the client")

        # The payload handler must be a real subscribed MOD-bus handler.
        net = body("dev/settledlands/npc/BlueprintBlocks477.class")
        if b"SubscribeEvent" not in net:
            errors.append("BlueprintBlocks477 has no @SubscribeEvent payload registration")
        if b"RegisterPayloadHandlersEvent" not in net:
            errors.append("BlueprintBlocks477 does not register on RegisterPayloadHandlersEvent")
        if b"playToClient" not in net:
            errors.append("the block payload is not registered playToClient")

        # Nothing new may enter the mixin lists: this build adds no mixin.
        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        for key in ("mixins", "client"):
            for name in doc.get(key, []):
                if "477" in name:
                    errors.append("build 477 must add no mixin, found " + name)


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build477_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    build464_check.VERSION_464 = VERSION_477
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    build467_check.verify_build467_bytecode(jar_path, errors)
    build468_check.verify_build468_bytecode(jar_path, errors)
    build469_check.verify_build469_bytecode(jar_path, errors)
    build470_check.verify_build470_bytecode(jar_path, errors)
    build471_check.verify_build471_bytecode(jar_path, errors)
    build472_check.verify_build472_bytecode(jar_path, errors)
    build473_check.verify_build473_bytecode(jar_path, errors)
    build474_check.verify_build474_bytecode(jar_path, errors)
    build475_check.verify_build475_bytecode(jar_path, errors)
    build476_check.verify_build476_bytecode(jar_path, errors)
    verify_build477_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = build467_check._run_probe467(jar_path)
    out468 = build468_check._run_probe468(jar_path)
    out469 = build469_check._run_probe469(jar_path)
    out470 = build470_check._run_probe470(jar_path)
    out471 = build471_check._run_probe471(jar_path)
    out472 = build472_check._run_probe472(jar_path)
    out473 = build473_check._run_probe473(jar_path)
    out474 = build474_check._run_probe474(jar_path)
    out475 = build475_check._run_probe475(jar_path)
    out476 = build476_check._run_probe476(jar_path)
    out477 = _run_probe477(jar_path)
    print("build477_check: OK ", jar_path)
    for line in (out465, out466, out467, out468, out469, out470, out471, out472, out473,
                 out474, out475, out476, out477):
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
