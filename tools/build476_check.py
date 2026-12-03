#!/usr/bin/env python3
"""Gate (Build 476): a Create schematic carries the anchor, and the cannon places it.

Reuses the full Build 475 suite (which chains 474/473/... and the 449/450 pool checks) and adds
Probe476 plus a bytecode pass over the four new classes and the three edited anchor classes.

Probe476 walks the whole road without a game:

- a server marker's NBT -> blueprintCopy -> encode -> parts -> the recorded payloads;
- those payloads, out of order and with a duplicate, back through handleWire -> decode -> the client
  marker's own persistent-data bag (the bag vanilla writes into a schematic);
- the content guard, so an unchanged build is not sent every two seconds;
- Create's requirement registry, stood up as a faithful fake (SimpleRegistry / EntityRequirement /
  ItemRequirement.NONE and INVALID), proving both the reflection path and the decision the
  schematicannon makes: INVALID before, NONE after.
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
import disasm

VERSION_476 = "0.8.0-build476-create-schematics-carry-the-anchor"

# --- test doubles ---------------------------------------------------------------------------

TEST_PACKET_DISTRIBUTOR_JAVA = r"""
package net.neoforged.neoforge.network;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;

/** Probe double: records what would go down the wire, and to whom. */
public final class PacketDistributor {
    public static final List<CustomPacketPayload> TO_TRACKERS = new ArrayList<>();
    public static final List<CustomPacketPayload> TO_PLAYER = new ArrayList<>();
    public static final List<Entity> TRACKED = new ArrayList<>();

    public static void sendToPlayer(ServerPlayer player, CustomPacketPayload first,
            CustomPacketPayload... rest) {
        TO_PLAYER.add(first);
        for (CustomPacketPayload p : rest) TO_PLAYER.add(p);
    }

    public static void sendToPlayersInDimension(ServerLevel level, CustomPacketPayload first,
            CustomPacketPayload... rest) {}

    public static void sendToServer(CustomPacketPayload first, CustomPacketPayload... rest) {}

    public static void sendToPlayersTrackingEntity(Entity entity, CustomPacketPayload first,
            CustomPacketPayload... rest) {
        TRACKED.add(entity);
        TO_TRACKERS.add(first);
        for (CustomPacketPayload p : rest) TO_TRACKERS.add(p);
    }

    public static void reset() {
        TO_TRACKERS.clear();
        TO_PLAYER.clear();
        TRACKED.clear();
    }

    private PacketDistributor() {}
}
"""

TEST_CLIENT_LEVEL_JAVA = r"""
package net.minecraft.client.multiplayer;

import java.util.HashMap;
import java.util.Map;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;

/** Probe double: the client's entity lookup by network id. */
public class ClientLevel extends Level {
    public final Map<Integer, Entity> byId = new HashMap<>();

    public Entity getEntity(int id) {
        return byId.get(Integer.valueOf(id));
    }
}
"""

# Create's own shapes, copied from mc1.21.1/dev: SimpleRegistry (register / get), the EntityRequirement
# functional interface, and ItemRequirement's NONE / INVALID sentinels. Nothing here is bundled into
# the mod jar - it exists so the reflection path can be proved without Create.
FAKE_CREATE = {
    "com/simibubi/create/api/registry/SimpleRegistry.java": r"""
package com.simibubi.create.api.registry;

import java.util.LinkedHashMap;
import java.util.Map;

public interface SimpleRegistry<K, V> {
    void register(K object, V value);

    V get(K object);

    static <K, V> SimpleRegistry<K, V> create() {
        return new MapRegistry<K, V>();
    }

    final class MapRegistry<K, V> implements SimpleRegistry<K, V> {
        private final Map<K, V> map = new LinkedHashMap<>();

        @Override
        public void register(K object, V value) {
            if (map.containsKey(object)) throw new IllegalArgumentException("already registered");
            map.put(object, value);
        }

        @Override
        public V get(K object) {
            return map.get(object);
        }
    }
}
""",
    "com/simibubi/create/content/schematics/requirement/ItemRequirement.java": r"""
package com.simibubi.create.content.schematics.requirement;

public class ItemRequirement {
    public static final ItemRequirement NONE = new ItemRequirement();
    public static final ItemRequirement INVALID = new ItemRequirement();

    public boolean isEmpty() { return this == NONE; }
    public boolean isInvalid() { return this == INVALID; }
}
""",
    "com/simibubi/create/api/schematic/requirement/SchematicRequirementRegistries.java": r"""
package com.simibubi.create.api.schematic.requirement;

import com.simibubi.create.api.registry.SimpleRegistry;
import com.simibubi.create.content.schematics.requirement.ItemRequirement;
import net.minecraft.world.entity.Entity;

public class SchematicRequirementRegistries {
    public static final SimpleRegistry<Object, EntityRequirement> ENTITIES = SimpleRegistry.create();

    @FunctionalInterface
    public interface EntityRequirement {
        ItemRequirement getRequiredItems(Entity entity);
    }

    private SchematicRequirementRegistries() {}
}
""",
}

PROBE476_JAVA = r"""
import com.simibubi.create.api.schematic.requirement.SchematicRequirementRegistries;
import com.simibubi.create.content.schematics.requirement.ItemRequirement;
import dev.settledlands.dungeon.CreateAnchorRequirement476;
import dev.settledlands.npc.AnchorBlueprint476;
import dev.settledlands.npc.AnchorBlueprintNet476;
import dev.settledlands.npc.NpcGraphAnchor420;
import dev.settledlands.npc.NpcGraphAnchorCore420;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.world.entity.Entity;
import net.neoforged.neoforge.common.extensions.IEntityExtension;
import net.neoforged.neoforge.network.PacketDistributor;

public class Probe476 {
    static int checks = 0;

    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    /** A marker: an entity whose graphs live in the bag NeoForge does not sync. */
    static final class Marker extends Entity implements IEntityExtension {
        final CompoundTag bag = new CompoundTag();
        final int id;
        final UUID uuid;

        Marker(int id) {
            this.id = id;
            this.uuid = new UUID(17L, id);
        }

        @Override public CompoundTag getPersistentData() { return bag; }
        @Override public int getId() { return id; }
        @Override public UUID getUUID() { return uuid; }
    }

    static final String STAMP = "SettledLandsAnchorAt";
    static final String STAMP_DIM = "SettledLandsAnchorDim";

    static CompoundTag graphs(int count) {
        return graphs(count, false);
    }

    /** Real graphs are not repetitive text; {@code noise} stands for that, so gzip cannot cheat. */
    static CompoundTag graphs(int count, boolean noise) {
        java.util.Random random = new java.util.Random(476L);
        CompoundTag tag = new CompoundTag();
        ListTag list = new ListTag();
        for (int i = 0; i < count; i++) {
            CompoundTag entry = new CompoundTag();
            entry.putString("Kind", "trial");
            entry.putIntArray("Off", new int[] {i, -1, i * 2});
            CompoundTag graph = new CompoundTag();
            StringBuilder nodes = new StringBuilder();
            for (int n = 0; n < 40; n++) nodes.append("{\"id\":").append(n).append(",\"text\":\"волна ").append(i).append("\"},");
            graph.putString("json", nodes.toString());
            if (noise) {
                StringBuilder raw = new StringBuilder();
                for (int n = 0; n < 900; n++) raw.append(Integer.toHexString(random.nextInt(16)));
                graph.putString("uuids", raw.toString());
            }
            entry.put("G", graph);
            list.add(entry);
        }
        tag.put(NpcGraphAnchorCore420.GRAPHS, list);
        ListTag fp = new ListTag();
        for (int i = 0; i < 4; i++) {
            CompoundTag block = new CompoundTag();
            block.putIntArray("Off", new int[] {i, 0, -i});
            block.putString("B", "minecraft:stone_bricks");
            fp.add(block);
        }
        tag.put(NpcGraphAnchorCore420.FP, fp);
        tag.putInt(NpcGraphAnchorCore420.MARK, NpcGraphAnchorCore420.LAYOUT);
        return tag;
    }

    static void fill(Marker marker, int count, int x) {
        fill(marker, count, x, false);
    }

    static void fill(Marker marker, int count, int x, boolean noise) {
        CompoundTag src = graphs(count, noise);
        marker.bag.put(NpcGraphAnchorCore420.GRAPHS, src.getList(NpcGraphAnchorCore420.GRAPHS, 10));
        marker.bag.put(NpcGraphAnchorCore420.FP, src.getList(NpcGraphAnchorCore420.FP, 10));
        marker.bag.putInt(NpcGraphAnchorCore420.MARK, NpcGraphAnchorCore420.LAYOUT);
        marker.bag.putIntArray(STAMP, new int[] {x, 63, -16, 0});
        marker.bag.putString(STAMP_DIM, "minecraft:overworld");
    }

    static List<String> wires(List<CustomPacketPayload> sent) {
        List<String> out = new ArrayList<>();
        for (CustomPacketPayload p : sent) {
            check(p instanceof AnchorBlueprintNet476.AnchorPart, "the payload is an anchor part");
            out.add(((AnchorBlueprintNet476.AnchorPart) p).wire());
        }
        return out;
    }

    static int graphsIn(CompoundTag tag) {
        return tag.getList(NpcGraphAnchorCore420.GRAPHS, 10).size();
    }

    public static void main(String[] args) {
        ClientLevel client = new ClientLevel();
        Minecraft.INSTANCE.level = client;

        // ---- 1. the bag a client holds is what the server's marker holds ----------------------
        Marker server = new Marker(41);
        fill(server, 3, 2178);
        Marker seen = new Marker(41);
        client.byId.put(Integer.valueOf(41), seen);
        check(graphsIn(seen.bag) == 0, "a client marker starts empty - NeoForge never syncs the bag");

        CompoundTag copy = NpcGraphAnchor420.blueprintCopy(server);
        check(graphsIn(copy) == 3, "the copy carries every graph");
        check(copy.getIntArray(STAMP).length == 4, "the copy carries the stamp");
        check("minecraft:overworld".equals(copy.getString(STAMP_DIM)), "the copy carries the dimension");

        PacketDistributor.reset();
        int parts = AnchorBlueprintNet476.syncToTrackers(server);
        check(parts > 0, "the marker was sent");
        check(PacketDistributor.TO_TRACKERS.size() == parts, "one payload per part");
        check(PacketDistributor.TRACKED.get(0) == server, "it went to the players tracking this marker");

        List<String> lines = wires(PacketDistributor.TO_TRACKERS);
        // Out of order, with a duplicate: the client must still put it together exactly once.
        List<String> shuffled = new ArrayList<>();
        for (int i = lines.size() - 1; i >= 0; i--) shuffled.add(lines.get(i));
        if (lines.size() > 1) shuffled.add(lines.get(0));
        int applied = 0;
        for (String line : shuffled) if (AnchorBlueprintNet476.handleWire(line)) applied++;
        check(applied == 1, "the marker was applied once, not once per part (" + applied + ")");
        check(graphsIn(seen.bag) == 3, "the client marker now carries the graphs");
        check(seen.bag.getIntArray(STAMP)[0] == 2178, "the client marker carries the stamp");
        check("minecraft:overworld".equals(seen.bag.getString(STAMP_DIM)), "and the dimension");
        check(seen.bag.getInt(NpcGraphAnchorCore420.MARK) == NpcGraphAnchorCore420.LAYOUT,
                "and the layout mark");
        String serverJson = server.bag.getList(NpcGraphAnchorCore420.GRAPHS, 10).getCompound(2)
                .getCompound("G").getString("json");
        String clientJson = seen.bag.getList(NpcGraphAnchorCore420.GRAPHS, 10).getCompound(2)
                .getCompound("G").getString("json");
        check(serverJson.equals(clientJson), "the graph itself survived the wire byte for byte");

        // ---- 2. an unchanged marker is not sent again; a changed one is -----------------------
        PacketDistributor.reset();
        check(AnchorBlueprintNet476.syncToTrackers(server) == 0, "an unchanged marker is not re-sent");
        check(PacketDistributor.TO_TRACKERS.isEmpty(), "nothing went down the wire");
        fill(server, 5, 2178);
        check(AnchorBlueprintNet476.syncToTrackers(server) > 0, "a changed marker is sent");
        for (String line : wires(PacketDistributor.TO_TRACKERS)) AnchorBlueprintNet476.handleWire(line);
        check(graphsIn(seen.bag) == 5, "the client followed the change");

        // ---- 3. a build too big for one packet -----------------------------------------------
        Marker big = new Marker(77);
        fill(big, 60, -300, true);
        Marker bigSeen = new Marker(77);
        client.byId.put(Integer.valueOf(77), bigSeen);
        PacketDistributor.reset();
        int bigParts = AnchorBlueprintNet476.syncToTrackers(big);
        check(bigParts > 1, "a big build takes several parts (" + bigParts + ")");
        List<String> bigLines = wires(PacketDistributor.TO_TRACKERS);
        for (String line : bigLines) {
            AnchorBlueprint476.Part part = AnchorBlueprint476.parse(line);
            check(part != null, "every part parses");
            check(part.body.length() <= AnchorBlueprint476.MAX_PART_CHARS, "no part is over the cap");
        }
        for (int i = bigLines.size() - 1; i >= 0; i--) AnchorBlueprintNet476.handleWire(bigLines.get(i));
        check(graphsIn(bigSeen.bag) == 60, "the big build arrived whole");

        // ---- 4. a fresh player is told even when nothing changed ------------------------------
        PacketDistributor.reset();
        check(AnchorBlueprintNet476.syncToPlayer(null, big) == 0, "no player, no send");
        // syncToPlayer needs a ServerPlayer; the guard itself is proved on Seen below.

        // ---- 5. the wire's own rules ----------------------------------------------------------
        check(AnchorBlueprint476.parse(null) == null, "no line, no part");
        check(AnchorBlueprint476.parse("") == null, "an empty line is not a part");
        check(AnchorBlueprint476.parse("41|0|1") == null, "a line without a body field is not a part");
        check(AnchorBlueprint476.parse("x|0|1|aa") == null, "a non-numeric id is not a part");
        check(AnchorBlueprint476.parse("41|1|1|aa") == null, "an index past the total is not a part");
        check(AnchorBlueprint476.parse("41|0|0|aa") == null, "a zero total is not a part");
        check(AnchorBlueprint476.parse("41|0|-2|aa") == null, "a negative total is not a part");
        check(AnchorBlueprint476.parse("41|0|9999|aa") == null, "an absurd total is not a part");
        check(AnchorBlueprint476.parse(AnchorBlueprint476.wire(41, 0, 1, "aa")) != null,
                "a well-formed line is a part");
        check(AnchorBlueprint476.decode("not base64 at all !!") == null, "rubbish decodes to nothing");
        check(AnchorBlueprint476.decode("") == null, "an empty body decodes to nothing");
        check(AnchorBlueprint476.encode(null).isEmpty(), "no tag, no body");

        String body = AnchorBlueprint476.encode(graphs(4));
        List<String> split = AnchorBlueprint476.split(body);
        StringBuilder joined = new StringBuilder();
        for (String s : split) joined.append(s);
        check(joined.toString().equals(body), "split and join are inverses");
        CompoundTag back = AnchorBlueprint476.decode(body);
        check(back != null && graphsIn(back) == 4, "encode and decode are inverses");

        AnchorBlueprint476.Feed feed = new AnchorBlueprint476.Feed();
        check(feed.accept(AnchorBlueprint476.parse("9|0|2|aa")) == null, "half a marker is not whole");
        check(feed.openCount() == 1, "one marker is open");
        check("aabb".equals(feed.accept(AnchorBlueprint476.parse("9|1|2|bb"))), "the marker is whole");
        check(feed.openCount() == 0, "a finished marker leaves no buffer");
        for (int i = 0; i < AnchorBlueprint476.MAX_OPEN + 4; i++) {
            feed.accept(AnchorBlueprint476.parse(i + "|0|2|aa"));
        }
        check(feed.openCount() <= AnchorBlueprint476.MAX_OPEN, "half-received markers are bounded");

        AnchorBlueprint476.Seen seenGuard = new AnchorBlueprint476.Seen();
        check(seenGuard.changed("a", 1), "the first telling is a change");
        check(!seenGuard.changed("a", 1), "the same content is not a change");
        check(seenGuard.changed("a", 2), "new content is a change");
        check(seenGuard.changed("b", 1), "another marker is told on its own");
        seenGuard.forget("a");
        check(seenGuard.changed("a", 2), "a forgotten marker is told again");
        seenGuard.clear();
        check(seenGuard.size() == 0, "clear empties the guard");

        // ---- 6. a stale client copy is replaced, not merged -----------------------------------
        Marker stale = new Marker(52);
        stale.bag.putString("Unrelated", "keep me");
        fill(stale, 9, 0);
        CompoundTag incoming = NpcGraphAnchor420.blueprintCopy(server);
        check(NpcGraphAnchor420.applyBlueprintCopy(stale, incoming), "the copy was written");
        check(graphsIn(stale.bag) == 5, "the old nine graphs were replaced by the new five");
        check("keep me".equals(stale.bag.getString("Unrelated")), "an unrelated key is untouched");
        check(!NpcGraphAnchor420.applyBlueprintCopy(null, incoming), "no marker, no write");
        check(!NpcGraphAnchor420.applyBlueprintCopy(stale, null), "no copy, no write");

        // ---- 7. the schematicannon's decision, before and after -------------------------------
        Object markerType = new Object();
        Object otherType = new Object();
        check(SchematicRequirementRegistries.ENTITIES.get(markerType) == null,
                "Create knows nothing about the marker to begin with");
        ItemRequirement before = priceOf(markerType);
        check(before.isInvalid(), "before the fix the cannon prices the marker INVALID - and skips it");
        check(CreateAnchorRequirement476.registerType(markerType), "the marker was registered");
        ItemRequirement after = priceOf(markerType);
        check(after == ItemRequirement.NONE, "after the fix the marker costs NONE");
        check(!after.isInvalid(), "so the cannon no longer skips it");
        check(after.isEmpty(), "and it consumes no item");
        check(CreateAnchorRequirement476.registerType(markerType), "registering twice is harmless");
        check(priceOf(otherType).isInvalid(), "no blanket provider: other entities are untouched");
        check(!CreateAnchorRequirement476.registerType(null), "no type, no registration");
        check(!CreateAnchorRequirement476.ensureRegistered(),
                "with no marker type in the registry the attempt says so instead of throwing");

        System.out.println("BUILD476_OK=true checks=" + checks);
    }

    /** What ItemRequirement.of(Entity) answers, and what tickPrinter does with it. */
    static ItemRequirement priceOf(Object type) {
        SchematicRequirementRegistries.EntityRequirement req =
                SchematicRequirementRegistries.ENTITIES.get(type);
        return req == null ? ItemRequirement.INVALID : req.getRequiredItems(null);
    }
}
"""


def stub_layers_476():
    import patch_build476  # noqa: F401  (applies the 476 layer on top of 475 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe476(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_476())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        merged.mkdir()
        stubs_out.mkdir()
        probe_out.mkdir()
        for layer in layers:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        (merged / "net/minecraft/core/registries/BuiltInRegistries.java").write_text(
            build464_check.TEST_BUILT_IN_REGISTRIES_JAVA, encoding="utf-8")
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
        # This build's own doubles and the stand-in Create registries.
        extra = {
            "net/neoforged/neoforge/network/PacketDistributor.java": TEST_PACKET_DISTRIBUTOR_JAVA,
            "net/minecraft/client/multiplayer/ClientLevel.java": TEST_CLIENT_LEVEL_JAVA,
        }
        extra.update(FAKE_CREATE)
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
            raise SystemExit("probe476 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe476.java"
        probe_src.write_text(PROBE476_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe476 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe476"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD476_OK=true" not in r3.stdout:
            raise SystemExit("Probe476 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build476_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/npc/AnchorBlueprint476.class": (
                b"encode", b"decode", b"fingerprintOf", b"split", b"wire", b"parse"),
            "dev/settledlands/npc/AnchorBlueprintNet476.class": (
                b"anchor_blueprint", b"syncToTrackers", b"syncToPlayer", b"handleWire",
                b"sendToPlayersTrackingEntity"),
            "dev/settledlands/npc/client/AnchorBlueprintClient476.class": (
                b"applyBlueprintCopy", b"getEntity"),
            "dev/settledlands/dungeon/CreateAnchorRequirement476.class": (
                b"com.simibubi.create.api.schematic.requirement.SchematicRequirementRegistries",
                b"com.simibubi.create.api.registry.SimpleRegistry",
                b"com.simibubi.create.content.schematics.requirement.ItemRequirement",
                b"ENTITIES", b"NONE", b"registerType"),
            "dev/settledlands/npc/NpcGraphAnchor420.class": (
                b"blueprintCopy", b"applyBlueprintCopy", b"syncBlueprints"),
            "dev/settledlands/npc/NpcGraphAnchorEvents420.class": (
                b"onStartTracking", b"PlayerEvent$StartTracking", b"getTarget"),
            "dev/settledlands/npc/NpcGraphAnchorCommand420.class": (
                b"syncBlueprints",),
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

        # The seal must tell the clients, or an exported schematic keeps an empty marker.
        cf = disasm.parse_class(body("dev/settledlands/npc/NpcGraphAnchor420.class"))
        cp = cf["cp"]
        seal_sends = 0
        for _acc, n, _d, attrs in cf["methods"]:
            try:
                name = cp[n][1]
            except Exception:
                continue
            if name != "seal":
                continue
            code = disasm.code_of(attrs, cp)
            text, _targets = disasm.disasm(code["code"], cp)
            seal_sends = text.count("AnchorBlueprintNet476.syncToTrackers")
        if seal_sends < 3:
            errors.append("seal does not tell the clients on every exit (found %d)" % seal_sends)

        # The tracking event must be a real subscribed handler naming the real event type.
        ev = disasm.parse_class(body("dev/settledlands/npc/NpcGraphAnchorEvents420.class"))
        ecp = ev["cp"]
        found_handler = False
        for _acc, n, d, attrs in ev["methods"]:
            try:
                name = ecp[n][1]
                desc = ecp[d][1]
            except Exception:
                continue
            if name != "onStartTracking":
                continue
            found_handler = True
            if desc != "(Lnet/neoforged/neoforge/event/entity/player/PlayerEvent$StartTracking;)V":
                errors.append("onStartTracking does not take PlayerEvent.StartTracking: " + desc)
            code = disasm.code_of(attrs, ecp)
            text, _targets = disasm.disasm(code["code"], ecp)
            if "PlayerEvent$StartTracking.getTarget" not in text:
                errors.append("the tracking handler does not read the tracked entity")
            if "AnchorBlueprintNet476.syncToPlayer" not in text:
                errors.append("the tracking handler does not tell the player")
        if not found_handler:
            errors.append("NpcGraphAnchorEvents420 has no onStartTracking handler")
        raw_events = body("dev/settledlands/npc/NpcGraphAnchorEvents420.class")
        if b"SubscribeEvent" not in raw_events:
            errors.append("the tracking handler is not annotated with @SubscribeEvent")

        # The requirement must be NONE, never INVALID, and reached through the interface method.
        req = body("dev/settledlands/dungeon/CreateAnchorRequirement476.class")
        if b"INVALID" in req:
            errors.append("the anchor requirement must not answer INVALID")
        if b"getRequiredItems" not in body(
                "dev/settledlands/dungeon/CreateAnchorRequirement476$FreeRequirement.class"):
            errors.append("the free requirement does not answer getRequiredItems")

        # The payload id and the client apply path.
        net = body("dev/settledlands/npc/AnchorBlueprintNet476.class")
        if b"settledlands" not in net or b"anchor_blueprint" not in net:
            errors.append("the anchor payload id is not settledlands:anchor_blueprint")
        client = body("dev/settledlands/npc/client/AnchorBlueprintClient476.class")
        if b"net/minecraft/client/multiplayer/ClientLevel" not in client:
            errors.append("the client apply does not look the marker up on ClientLevel")

        # Nothing new may enter the mixin lists: this build adds no mixin.
        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        for key in ("mixins", "client"):
            for name in doc.get(key, []):
                if "476" in name:
                    errors.append("build 476 must add no mixin, found " + name)


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build476_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    build464_check.VERSION_464 = VERSION_476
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
    verify_build476_bytecode(jar_path, errors)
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
    out476 = _run_probe476(jar_path)
    print("build476_check: OK ", jar_path)
    for line in (out465, out466, out467, out468, out469, out470, out471, out472, out473,
                 out474, out475, out476):
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
