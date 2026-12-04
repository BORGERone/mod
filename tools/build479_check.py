#!/usr/bin/env python3
"""Gate (Build 479): the three things the author had to work around by hand.

The lesson of builds 476 and 477 is that a green structural gate proves nothing about behaviour: 477 shipped
a command that Brigadier could not run, and every gate passed because the Brigadier mirrors were no-ops. So
Probe479 does not look at shapes, it runs the three fixes:

1. ROTATION. Every quarter turn of a Create Block node's `~` offsets is checked against the arithmetic the
   room itself is placed with, on both roads into a dungeon - including the one that matters most, that the
   anchor's OWN stored list is left untouched so the next paste at a different turn is still correct.
   Absolute coordinates must NOT turn. A spawner node's trailing config JSON must survive byte for byte.
   And NpcGraphAnchorCore420.materialize is driven end to end with a recording sink, so the check is on the
   graph that really reaches the store, not on the helper alone.

2. BURIED SPAWNER. A fake world is built around a spawner and BuriedSpawner479.findFreeAbove is run on it:
   solid everywhere above must fail, one air block must fail (the author asked for TWO), two air blocks with
   a floor must succeed, the nearest cell must win over a farther one, and the game's own noCollision veto
   must be honoured.

3. AUTOMATION. The three client-rebuild handlers must exist AND carry @SubscribeEvent on a class that carries
   @EventBusSubscriber - a handler that is not registered is exactly the 477 failure. BlueprintBlocks477's
   sent-memory must really be cleared by forget(), and its expiry must be finite.

The negative control at the end runs the same rotation probe against the build 478 jar and requires it to
FAIL: a probe that cannot see the bug it was written for is not evidence.
"""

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
import build469_check
import build472_check
import build473_check
import build478_check

VERSION_479 = "0.8.0-build479-rotation-autosync-buried-spawner"

PROBE479_JAVA = r"""
import dev.settledlands.npc.GraphRotation479;
import dev.settledlands.npc.NpcGraphAnchorCore420;
import dev.settledlands.npc.BlueprintBlocks477;
import dev.settledlands.npc.NpcGraphAnchorEvents420;
import dev.settledlands.trial.BuriedSpawner479;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;

public class Probe479 {
    static int checks = 0;

    static void check(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError("FAILED: " + what);
        System.out.println("ok: " + what);
    }

    static CompoundTag graph(String action) {
        CompoundTag node = new CompoundTag();
        node.putInt("Id", 11);
        node.putInt("Type", 2);
        node.putString("Action", action);
        ListTag nodes = new ListTag();
        nodes.add(node);
        CompoundTag g = new CompoundTag();
        g.put("Nodes", nodes);
        return g;
    }

    static String actionOf(CompoundTag g) {
        return g.getList("Nodes", 10).getCompound(0).getString("Action");
    }

    static CompoundTag coords(String block, String rx, String ry, String rz) {
        return graph("trigger:createblock:" + block + "||" + rx + "|" + ry + "|" + rz + "|replace");
    }

    static String turned(String action, int turn) {
        return GraphRotation479.rotateAction(action, turn);
    }

    static String coordsOf(String action) {
        String[] p = action.split("\\|", -1);
        return p[2] + " " + p[3] + " " + p[4];
    }

    // ---- a world the probe controls ----------------------------------------
    static class State extends BlockState {
        final boolean air;
        State(boolean air) { this.air = air; }
        @Override public boolean isAir() { return air; }
    }

    static class World extends ServerLevel {
        final Map<String, Boolean> air = new HashMap<String, Boolean>();
        boolean defaultFits = true;
        /** Veto this many candidates from the start, so the search must continue past a refusal. */
        int vetoFirst = 0;
        int calls = 0;

        static String k(BlockPos p) { return p.getX() + "," + p.getY() + "," + p.getZ(); }
        void set(BlockPos p, boolean isAir) { air.put(k(p), Boolean.valueOf(isAir)); }

        @Override public BlockState getBlockState(BlockPos pos) {
            Boolean a = air.get(k(pos));
            // Unset cells are solid rock: the spawner is buried unless the probe says otherwise.
            return new State(a != null && a.booleanValue());
        }
        @Override public int getMaxBuildHeight() { return 320; }
        @Override public boolean noCollision(Entity e) {
            calls++;
            if (calls <= vetoFirst) return false;
            return defaultFits;
        }
    }

    static class Mover extends Entity {
    }

    static class Sink implements NpcGraphAnchorCore420.StoreSink {
        CompoundTag sawBlock;
        CompoundTag sawChest;
        CompoundTag sawTrial;
        CompoundTag sawDoor;
        int x, y, z;
        public boolean block(int x, int y, int z, CompoundTag g) {
            this.x = x; this.y = y; this.z = z; sawBlock = g; return true;
        }
        public boolean door(int x, int y, int z, CompoundTag g) { sawDoor = g; return true; }
        public boolean chest(int x, int y, int z, CompoundTag g) { sawChest = g; return true; }
        public boolean lock(int x, int y, int z) { return true; }
        @Override public boolean trial(int x, int y, int z, CompoundTag g) { sawTrial = g; return true; }
    }

    public static void main(String[] args) throws Exception {
        // ---- 1. the author's own node: air at ~ ~1 ~-5 ----------------------
        String original = "trigger:createblock:minecraft:air||~|~1|~-5|replace";
        check(turned(original, 0).equals(original), "turn 0 leaves the node alone");
        // The room's own rule: (x,z) -> (-z,x) per quarter turn. (0,-5) -> (5,0) -> (0,5) -> (-5,0).
        check(coordsOf(turned(original, 1)).equals("~5 ~1 ~"), "turn 1: five north becomes five east");
        check(coordsOf(turned(original, 2)).equals("~ ~1 ~5"), "turn 2: five north becomes five south");
        check(coordsOf(turned(original, 3)).equals("~-5 ~1 ~"), "turn 3: five north becomes five west");
        check(coordsOf(turned(original, 4)).equals("~ ~1 ~-5"), "a full four turns is the identity");
        check(turned(original, 1).startsWith("trigger:createblock:minecraft:air||"),
                "the block spec and prefix survive");
        check(turned(original, 1).endsWith("|replace"), "the mode survives");

        // Height never turns.
        check(coordsOf(turned("trigger:createblock:minecraft:air||~2|~7|~-3|replace", 2))
                .equals("~-2 ~7 ~3"), "height is never turned, both horizontal axes are");

        // Absolute coordinates are places in the world, not offsets: they must not move.
        String absolute = "trigger:createblock:minecraft:air||100|~1|-5|replace";
        check(turned(absolute, 1).equals(absolute), "an absolute pair is left alone");
        String mixed = "trigger:createblock:minecraft:air||100|~1|~-5|replace";
        check(turned(mixed, 1).equals(mixed), "a half-absolute pair is left alone as a whole");

        // resolveCoord FLOORS: ~0.5 selects cell 0, ~-0.5 selects cell -1 (not 0). So the pair (0,-1)
        // turns to (1,0) - the offset must turn as the cell it really selects, not as the raw double.
        check(coordsOf(turned("trigger:createblock:minecraft:air||~0.5|~|~-0.5|replace", 1))
                .equals("~1 ~ ~"), "a fractional offset turns as the cell it really selects");
        check(coordsOf(turned("trigger:createblock:minecraft:air||~0.5|~|~0.5|replace", 1))
                .equals("~ ~ ~"), "two positive fractions both select the carrier's own cell");

        // The stripped prefix and the spawner node use the same three fields.
        check(coordsOf(turned("createblock:minecraft:air||~|~1|~-5|replace", 1))
                .equals("~5 ~1 ~"), "the stripped createblock prefix turns too");
        String spawnerAction = "trigger:spawner:start|minecraft:overworld|~2|~|~-3|0|{\"mobs\":\"a|b\"}";
        String turnedSpawner = turned(spawnerAction, 1);
        check(coordsOf(turnedSpawner).equals("~3 ~ ~2"), "the spawner node's coordinates turn");
        check(turnedSpawner.endsWith("|0|{\"mobs\":\"a|b\"}"),
                "the spawner node's config JSON survives byte for byte, pipes included");

        // A node that is not a block placer is none of this business.
        String say = "say:hello|~|~1|~-5";
        check(turned(say, 1).equals(say), "an unrelated action is untouched");

        // ---- the block's own direction -------------------------------------
        check(turned("trigger:createblock:minecraft:ladder[facing=north]||~|~1|~-5|replace", 1)
                .contains("facing=east"), "a ladder turns to keep facing the room's wall");
        check(turned("trigger:createblock:minecraft:ladder[facing=north]||~|~1|~-5|replace", 3)
                .contains("facing=west"), "three turns the other way round");
        check(turned("trigger:createblock:minecraft:ladder[facing=up]||~|~1|~-5|replace", 1)
                .contains("facing=up"), "up and down do not turn");
        check(turned("trigger:createblock:minecraft:oak_log[axis=x]||~|~1|~-5|replace", 1)
                .contains("axis=z"), "a horizontal axis turns");
        check(turned("trigger:createblock:minecraft:oak_log[axis=y]||~|~1|~-5|replace", 1)
                .contains("axis=y"), "a vertical axis does not");
        check(turned("trigger:createblock:minecraft:oak_log[axis=x]||~|~1|~-5|replace", 2)
                .contains("axis=x"), "a half turn leaves an axis where it was");
        check(turned("trigger:createblock:minecraft:oak_sign[rotation=0]||~|~1|~-5|replace", 1)
                .contains("rotation=4"), "a sign's rotation turns by four sixteenths");
        check(turned("trigger:createblock:minecraft:oak_sign[rotation=14]||~|~1|~-5|replace", 1)
                .contains("rotation=2"), "a sign's rotation wraps at 16");
        check(turned("trigger:createblock:minecraft:stone[half=top]||~|~1|~-5|replace", 1)
                .contains("half=top"), "a non-direction property is untouched");

        // ---- the graph as a whole, and the copy rule ------------------------
        CompoundTag g = coords("minecraft:air", "~", "~1", "~-5");
        String before = actionOf(g);
        CompoundTag rotated = GraphRotation479.rotatedGraph(g, 1);
        check(coordsOf(actionOf(rotated)).equals("~5 ~1 ~"), "the graph's node is turned");
        check(actionOf(g).equals(before), "the caller's graph is NOT edited - the next paste needs it");
        check(rotated != g, "a turned graph is a copy");
        check(GraphRotation479.rotatedGraph(g, 0) == g, "turn 0 hands back the same tag, no copy");
        check(GraphRotation479.rotateInPlace(g, 1) == 1, "rotateInPlace reports one rewritten node");
        check(coordsOf(actionOf(g)).equals("~5 ~1 ~"), "rotateInPlace really edits in place");
        check(GraphRotation479.rotateInPlace(graph("say:hi"), 1) == 0, "a graph with no placer reports 0");
        check(GraphRotation479.rotateInPlace(null, 1) == 0, "a null graph is safe");
        check(GraphRotation479.rotateAction(null, 1) == null, "a null action is safe");

        // ---- the block entity's own bag, all three places it can live -------
        for (String holder : new String[] { "NeoForgeData", "ForgeData", "" }) {
            for (String key : new String[] { "SettledLandsTrialGraph", "SettledLandsChestGraph" }) {
                CompoundTag inner = coords("minecraft:air", "~", "~1", "~-5");
                CompoundTag bag = new CompoundTag();
                bag.put(key, inner);
                CompoundTag be = new CompoundTag();
                if (holder.isEmpty()) be = bag; else be.put(holder, bag);
                int n = GraphRotation479.rotateBeTag(be, 2);
                check(n == 1, "a graph in " + (holder.isEmpty() ? "the root" : holder)
                        + "/" + key + " is found and turned");
                check(coordsOf(actionOf(inner)).equals("~ ~1 ~5"),
                        "the turned graph is the one the store import will read");
            }
        }
        check(GraphRotation479.rotateBeTag(new CompoundTag(), 1) == 0, "an empty bag is safe");
        check(GraphRotation479.rotateBeTag(null, 1) == 0, "a null bag is safe");

        // ---- 2. the anchor road, end to end ---------------------------------
        // The turn is applied at the world-facing sink (NpcGraphAnchorFiles420.TurningSink479), not in the
        // pure rule. So the probe composes exactly what the mod composes: the real sink wrapper around a
        // recording delegate, driven by the real Core420.materialize.
        Class<?> turningClass = Class.forName(
                "dev.settledlands.npc.NpcGraphAnchorFiles420$TurningSink479");
        java.lang.reflect.Constructor<?> ctor = turningClass.getDeclaredConstructor(
                NpcGraphAnchorCore420.StoreSink.class, int.class);
        ctor.setAccessible(true);

        CompoundTag entryGraph = coords("minecraft:air", "~", "~1", "~-5");
        String entryBefore = actionOf(entryGraph);
        List<NpcGraphAnchorCore420.Entry> entries = new ArrayList<NpcGraphAnchorCore420.Entry>();
        entries.add(new NpcGraphAnchorCore420.Entry("block", 3, 0, 0, entryGraph, null));
        Sink recorder = new Sink();
        NpcGraphAnchorCore420.StoreSink turning =
                (NpcGraphAnchorCore420.StoreSink) ctor.newInstance(recorder, Integer.valueOf(1));
        NpcGraphAnchorCore420.Result res = NpcGraphAnchorCore420.materialize(
                entries, 1, new BlockPos(100, 64, 200), turning);
        check(res.blocks == 1, "the anchor road wrote one block graph");
        // The entry's own place turns by the same rule: (3,0) -> (0,3).
        check(recorder.x == 100 && recorder.y == 64 && recorder.z == 203,
                "the entry's place turned as before (room rotation preserved)");
        check(coordsOf(actionOf(recorder.sawBlock)).equals("~5 ~1 ~"),
                "the graph that reached the store has its offsets turned");
        check(actionOf(entryGraph).equals(entryBefore),
                "the anchor's stored list is untouched, so another turn is still correct");

        // A second paste of the SAME list at a different turn must be independent of the first.
        Sink again = new Sink();
        NpcGraphAnchorCore420.materialize(entries, 3, new BlockPos(0, 64, 0),
                (NpcGraphAnchorCore420.StoreSink) ctor.newInstance(again, Integer.valueOf(3)));
        check(coordsOf(actionOf(again.sawBlock)).equals("~-5 ~1 ~"),
                "the same list pasted at turn 3 turns the other way, not twice");

        // Chest, trial and door entries take the same road; a lock has no graph and passes through.
        List<NpcGraphAnchorCore420.Entry> mixedEntries = new ArrayList<NpcGraphAnchorCore420.Entry>();
        mixedEntries.add(new NpcGraphAnchorCore420.Entry("chest", 0, 0, 0,
                coords("minecraft:air", "~", "~1", "~-5"), null));
        mixedEntries.add(new NpcGraphAnchorCore420.Entry("trial", 0, 0, 0,
                coords("minecraft:air", "~", "~1", "~-5"), null));
        Sink both = new Sink();
        NpcGraphAnchorCore420.materialize(mixedEntries, 1, new BlockPos(0, 64, 0),
                (NpcGraphAnchorCore420.StoreSink) ctor.newInstance(both, Integer.valueOf(1)));
        check(coordsOf(actionOf(both.sawChest)).equals("~5 ~1 ~"), "a chest graph turns");
        check(coordsOf(actionOf(both.sawTrial)).equals("~5 ~1 ~"), "a trial graph turns");
        Sink doorSink = new Sink();
        check(((NpcGraphAnchorCore420.StoreSink) ctor.newInstance(doorSink, Integer.valueOf(1)))
                .lock(0, 64, 0), "a lock passes straight through the turning sink");
        Sink plainDoor = new Sink();
        NpcGraphAnchorCore420.materialize(
                java.util.Collections.singletonList(new NpcGraphAnchorCore420.Entry(
                        "door", 0, 0, 0, coords("minecraft:air", "~", "~1", "~-5"), null)),
                1, new BlockPos(0, 64, 0),
                (NpcGraphAnchorCore420.StoreSink) ctor.newInstance(plainDoor, Integer.valueOf(1)));
        check(coordsOf(actionOf(plainDoor.sawDoor)).equals("~5 ~1 ~"), "a door graph turns");

        // The pure rule must STAY pure: on its own it does not rewrite anything. That is the invariant
        // tools/anchor_check.py enforces, and it is why the turn lives in the sink instead.
        Sink bare = new Sink();
        NpcGraphAnchorCore420.materialize(entries, 1, new BlockPos(0, 64, 0), bare);
        check(coordsOf(actionOf(bare.sawBlock)).equals("~ ~1 ~-5"),
                "the pure anchor rule is unchanged - it still hands the graph over untouched");

        // ---- 3. the buried spawner ------------------------------------------
        BlockPos spawner = new BlockPos(0, 64, 0);
        World buried = new World();
        check(BuriedSpawner479.findFreeAbove(buried, spawner, new Mover()) == null,
                "solid rock above a buried spawner: no cell, no spawn");

        // One air block is NOT enough - the author asked for two.
        World oneBlock = new World();
        oneBlock.set(spawner.offset(0, 1, 0), true);
        check(BuriedSpawner479.findFreeAbove(oneBlock, spawner, new Mover()) == null,
                "a single air block above is refused: two blocks of height are required");

        // Two air blocks with a floor: the cell directly above wins.
        World room = new World();
        room.set(spawner.offset(0, 1, 0), true);
        room.set(spawner.offset(0, 2, 0), true);
        BlockPos found = BuriedSpawner479.findFreeAbove(room, spawner, new Mover());
        check(found != null && found.equals(spawner.offset(0, 1, 0)),
                "two air blocks directly above the spawner are used");

        // The floor matters: air all the way down is a fall, not a spawn place.
        World shaft = new World();
        shaft.set(spawner.offset(0, 1, 0), true);
        shaft.set(spawner.offset(0, 2, 0), true);
        shaft.set(spawner, true);
        check(BuriedSpawner479.findFreeAbove(shaft, spawner, new Mover()) == null,
                "air under the feet is refused - a mob must stand on something");

        // Nearest wins: a free cell one layer up beats a free cell three layers up.
        World near = new World();
        near.set(spawner.offset(0, 1, 0), true);
        near.set(spawner.offset(0, 2, 0), true);
        near.set(spawner.offset(0, 5, 0), true);
        near.set(spawner.offset(0, 6, 0), true);
        BlockPos nearest = BuriedSpawner479.findFreeAbove(near, spawner, new Mover());
        check(nearest != null && nearest.getY() == 65, "the lowest free layer wins");

        // Sideways only when the column above is blocked, and then the closest ring.
        World side = new World();
        side.set(spawner.offset(1, 1, 0), true);
        side.set(spawner.offset(1, 2, 0), true);
        side.set(spawner.offset(3, 1, 0), true);
        side.set(spawner.offset(3, 2, 0), true);
        BlockPos lateral = BuriedSpawner479.findFreeAbove(side, spawner, new Mover());
        check(lateral != null && lateral.equals(spawner.offset(1, 1, 0)),
                "the nearest ring around the column wins over a farther one");

        // The game's own veto is honoured: two air blocks are necessary, not sufficient.
        World veto = new World();
        veto.set(spawner.offset(0, 1, 0), true);
        veto.set(spawner.offset(0, 2, 0), true);
        veto.defaultFits = false;
        check(BuriedSpawner479.findFreeAbove(veto, spawner, new Mover()) == null,
                "noCollision has the last word - a wide mob is not forced into a narrow gap");
        check(veto.calls > 0, "the game was actually asked, not just the block states");

        // A refusal on one cell must not end the search: the next free cell is still tried.
        World refused = new World();
        refused.set(spawner.offset(0, 1, 0), true);
        refused.set(spawner.offset(0, 2, 0), true);
        refused.set(spawner.offset(1, 1, 0), true);
        refused.set(spawner.offset(1, 2, 0), true);
        refused.vetoFirst = 1;
        BlockPos afterVeto = BuriedSpawner479.findFreeAbove(refused, spawner, new Mover());
        check(afterVeto != null && afterVeto.equals(spawner.offset(1, 1, 0)),
                "a refused cell does not end the search - the next free one is used");

        check(BuriedSpawner479.MIN_HEADROOM == 2, "the headroom requirement is two blocks");
        check(BuriedSpawner479.findFreeAbove(null, spawner, null) == null, "null arguments are safe");
        check(BuriedSpawner479.spawnAbove(null, null, null) == null, "a null spawner is safe");

        // The two bag keys are literals in GraphRotation479 so the anchor core stays free of the trial
        // and chest subsystems. Pin them to the real constants: a rename must fail here, not silently
        // miss every graph in a rotated room.
        check(GraphRotation479.TRIAL_GRAPH_TAG.equals(dev.settledlands.trial.TrialGraph446.BE_GRAPH_TAG),
                "the trial bag key matches TrialGraph446.BE_GRAPH_TAG");
        check(GraphRotation479.CHEST_GRAPH_TAG.equals(dev.settledlands.chest.ChestGraph396.BE_GRAPH_TAG),
                "the chest bag key matches ChestGraph396.BE_GRAPH_TAG");

        // ---- 4. automation: wired, not merely written -----------------------
        Class<?> events = NpcGraphAnchorEvents420.class;
        check(events.getAnnotation(EventBusSubscriber.class) != null,
                "the events class is still on the bus");
        String[][] handlers = {
            { "onPlayerLoggedIn", "net.neoforged.neoforge.event.entity.player.PlayerEvent$PlayerLoggedInEvent" },
            { "onPlayerRespawn", "net.neoforged.neoforge.event.entity.player.PlayerEvent$PlayerRespawnEvent" },
            { "onPlayerChangedDimension", "net.neoforged.neoforge.event.entity.player.PlayerEvent$PlayerChangedDimensionEvent" },
        };
        for (String[] h : handlers) {
            Method m = events.getMethod(h[0], Class.forName(h[1]));
            check(m.getAnnotation(SubscribeEvent.class) != null,
                    h[0] + " is a registered subscriber, not just a method");
        }
        check(BlueprintBlocks477.RESEND_MS > 0 && BlueprintBlocks477.RESEND_MS <= 60000L,
                "the sent-memory expires on its own within a minute");
        Field sentAt = BlueprintBlocks477.class.getDeclaredField("SENT_AT");
        sentAt.setAccessible(true);
        @SuppressWarnings("unchecked")
        Map<String, Long> memory = (Map<String, Long>) sentAt.get(null);
        memory.put("probe@dim#0,0,0", Long.valueOf(0L));
        check(!memory.isEmpty(), "the sent-memory can hold an entry");
        BlueprintBlocks477.forget();
        check(memory.isEmpty(), "forget() really clears the sent-memory (it was never called before 479)");

        System.out.println("BUILD479_OK=true checks=" + checks);
    }
}
"""

# The same rotation section, run against the PREVIOUS build. It must FAIL there: that is what makes the
# probe evidence rather than decoration. Kept minimal so it compiles against 478 (no GraphRotation479).
NEG479_JAVA = r"""
import dev.settledlands.npc.NpcGraphAnchorCore420;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;

/**
 * The same road on any jar: compose the world-facing turning sink if this build HAS one, and the bare
 * sink if it does not. Run against 478 it must report rotates=false (the bug), against 479 rotates=true.
 * One probe, two jars, so the difference measured is the jar's behaviour and not the probe's.
 */
public class Neg479 {
    static class Sink implements NpcGraphAnchorCore420.StoreSink {
        CompoundTag saw;
        int x, y, z;
        public boolean block(int x, int y, int z, CompoundTag g) { saw = g; this.x = x; this.y = y; this.z = z; return true; }
        public boolean door(int x, int y, int z, CompoundTag g) { return true; }
        public boolean chest(int x, int y, int z, CompoundTag g) { return true; }
        public boolean lock(int x, int y, int z) { return true; }
    }

    public static void main(String[] args) throws Exception {
        CompoundTag node = new CompoundTag();
        node.putString("Action", "trigger:createblock:minecraft:air||~|~1|~-5|replace");
        ListTag nodes = new ListTag();
        nodes.add(node);
        CompoundTag g = new CompoundTag();
        g.put("Nodes", nodes);
        List<NpcGraphAnchorCore420.Entry> entries = new ArrayList<NpcGraphAnchorCore420.Entry>();
        entries.add(new NpcGraphAnchorCore420.Entry("block", 3, 0, 0, g, null));
        Sink sink = new Sink();
        NpcGraphAnchorCore420.StoreSink road = sink;
        boolean hasTurning = false;
        try {
            Class<?> t = Class.forName("dev.settledlands.npc.NpcGraphAnchorFiles420$TurningSink479");
            java.lang.reflect.Constructor<?> c = t.getDeclaredConstructor(
                    NpcGraphAnchorCore420.StoreSink.class, int.class);
            c.setAccessible(true);
            road = (NpcGraphAnchorCore420.StoreSink) c.newInstance(sink, Integer.valueOf(1));
            hasTurning = true;
        } catch (ClassNotFoundException absent) {
            hasTurning = false;
        }
        NpcGraphAnchorCore420.materialize(entries, 1, new BlockPos(100, 64, 200), road);
        String action = sink.saw.getList("Nodes", 10).getCompound(0).getString("Action");
        String[] p = action.split("\\|", -1);
        String coords = p[2] + " " + p[3] + " " + p[4];
        boolean rotates = coords.equals("~5 ~1 ~");
        boolean placeTurned = sink.x == 100 && sink.y == 64 && sink.z == 203;
        System.out.println("NEG479 coords=\"" + coords + "\" rotates=" + rotates
                + " placeTurned=" + placeTurned + " hasTurningSink=" + hasTurning);
        System.out.println(rotates ? "NEG479_ROTATES=true" : "NEG479_CAUGHT=true");
    }
}
"""


def stub_layers_479():
    import patch_build479  # noqa: F401  (applies the 479 layer on top of 478 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _compile_and_run(jar_path, source_name, source_body, marker, layers=None):
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(layers if layers is not None else stub_layers_479())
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
        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(jar_path), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("probe479 stub compile failed:\n" + r1.stdout + r1.stderr)
        src = td / source_name
        src.write_text(source_body, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit(f"{source_name} compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", source_name[:-5]],
            capture_output=True, text=True, cwd=str(run_dir))
        return r3


def _run_probe479(jar_path: pathlib.Path) -> str:
    r = _compile_and_run(pathlib.Path(jar_path).resolve(), "Probe479.java", PROBE479_JAVA,
                         "BUILD479_OK=true")
    if r.returncode != 0 or "BUILD479_OK=true" not in r.stdout:
        raise SystemExit("Probe479 failed:\n" + r.stdout + "\n" + r.stderr)
    return r.stdout.strip().splitlines()[-1]


def _negative_control_479(jar_path: pathlib.Path) -> str:
    """One probe, two jars. On 478 the graph must NOT turn; on this build it must."""
    old = ROOT / "settledlands-0.8.0-build478-anchor-command-and-diagnostics.jar"
    here = _compile_and_run(pathlib.Path(jar_path).resolve(), "Neg479.java", NEG479_JAVA, "")
    if "NEG479_ROTATES=true" not in here.stdout:
        raise SystemExit("the new jar does not rotate the anchor road:\n" + here.stdout + "\n" + here.stderr)
    if not old.is_file():
        return "negative control: this build rotates (build 478 jar not in the workspace for comparison)"
    import patch_build478  # noqa: F401
    import patch_build464
    there = _compile_and_run(old.resolve(), "Neg479.java", NEG479_JAVA, "",
                             layers=patch_build464.STUB_LAYERS)
    if "NEG479_CAUGHT=true" not in there.stdout:
        raise SystemExit("negative control did not catch the 478 bug:\n" + there.stdout + "\n" + there.stderr)

    def line(out):
        got = [l for l in out.splitlines() if l.startswith("NEG479 coords")]
        return got[0] if got else out.strip()

    return ("negative control: 478 " + line(there.stdout) + " | 479 " + line(here.stdout))


def verify_build479_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())

        def body(rel):
            return zf.read(rel)

        rot = "dev/settledlands/npc/GraphRotation479.class"
        buried = "dev/settledlands/trial/BuriedSpawner479.class"
        files = "dev/settledlands/npc/NpcGraphAnchorFiles420.class"
        turning = "dev/settledlands/npc/NpcGraphAnchorFiles420$TurningSink479.class"
        tpl = "dev/settledlands/dungeon/DungeonTemplate425.class"
        events = "dev/settledlands/npc/NpcGraphAnchorEvents420.class"
        blocks = "dev/settledlands/npc/BlueprintBlocks477.class"
        bridge = "dev/settledlands/trial/TrialSpawnerBridge446.class"
        mixin = "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class"

        for rel, tokens in (
            (rot, (b"rotatedGraph", b"rotateInPlace", b"rotateBeTag", b"rotateAction",
                   b"trigger:createblock:", b"trigger:spawner:", b"NeoForgeData", b"ForgeData",
                   b"SettledLandsTrialGraph", b"SettledLandsChestGraph", b"copy")),
            (buried, (b"spawnAbove", b"findFreeAbove", b"noCollision", b"setPersistenceRequired",
                      b"noteFallbackSpawn", b"entityId")),
            (files, (b"TurningSink479", b"materialize")),
            (turning, (b"GraphRotation479", b"rotatedGraph", b"block", b"chest", b"trial",
                       b"door", b"lock")),
            (tpl, (b"GraphRotation479", b"rotateBeTag")),
            (events, (b"onPlayerLoggedIn", b"onPlayerRespawn", b"onPlayerChangedDimension",
                      b"rebuildClientCopy", b"forget", b"ensureForPlayer", b"SubscribeEvent")),
            (blocks, (b"RESEND_MS", b"SENT_AT", b"currentTimeMillis", b"forget")),
            (bridge, (b"noteFallbackSpawn", b"spawnedTotal", b"activeMobs", b"setChanged")),
            (mixin, (b"settledlands$buriedSpawn479", b"settledlands$rememberPick479",
                     b"settledlands$lastPick479", b"settledlands$fallback479",
                     b"spawnAbove", b"spawnOne", b"commitBudgetSpawn")),
        ):
            if rel not in names:
                errors.append(f"missing class {rel}")
                continue
            data = body(rel)
            for token in tokens:
                if token not in data:
                    errors.append(f"{rel}: missing marker {token!r}")

        # The double-charge guard, read out of the instructions rather than counted in the constant pool
        # (a Utf8 entry is stored once no matter how many instructions use it). The 465 commit injector must
        # READ the 479 flag, the fallback must WRITE it, and the HEAD gate must clear it. Without all three
        # a budgeted wave is charged twice or not at all, depending on the order Mixin happens to apply the
        # two RETURN injectors in - and that order is not promised.
        import disasm

        parsed = disasm.parse_class(body(mixin))
        cp = parsed["cp"]
        reads: dict = {}
        for _acc, ni, _di, attrs in parsed["methods"]:
            mname = cp[ni][1]
            code = disasm.code_of(attrs, cp)
            if code is None:
                continue
            text, _ = disasm.disasm(code["code"], cp)
            reads[mname] = text
        flag = b"settledlands$fallback479".decode()
        commit = reads.get("settledlands$budgetSpawnCommit465", "")
        fallback = reads.get("settledlands$buriedSpawn479", "")
        gate = reads.get("settledlands$budgetSpawnGate465", "")
        if "getfield" not in commit or flag not in commit:
            errors.append("the 465 budget commit does not read the 479 fallback flag")
        if "putfield" not in fallback or flag not in fallback:
            errors.append("the 479 fallback does not set the fallback flag")
        if "putfield" not in gate or flag not in gate:
            errors.append("the spawnOne HEAD gate does not clear the fallback flag")
        if "commitBudgetSpawn" not in fallback:
            errors.append("the 479 fallback does not draw its own cost from the budget")
        if "spawnAbove" not in fallback:
            errors.append("the 479 fallback does not call BuriedSpawner479.spawnAbove")

        # The tuner jar must not have been touched, and the 477/478 payloads must still be there.
        for rel in ("data/create/tags/block/safe_nbt.json",
                    "dev/settledlands/dungeon/CreateSafeNbt477.class",
                    "dev/settledlands/npc/AnchorDiagnostics478.class"):
            if rel not in names:
                errors.append(f"an earlier payload lost {rel}")

        with zipfile.ZipFile(jar_path) as again:
            all_names = again.namelist()
        for rel in (rot, buried):
            if all_names.count(rel) != 1:
                errors.append(f"{rel} appears more than once in the jar")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build479_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    import build465_check
    import build466_check
    import build467_check
    import build468_check
    import build470_check
    import build471_check
    import build474_check
    import build475_check
    import build476_check
    import build477_check

    # The whole 478 suite, including Probe478 and every inherited gate.
    build464_check.VERSION_464 = VERSION_479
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
    build477_check.verify_build477_bytecode(jar_path, errors)
    build478_check.verify_build478_bytecode(jar_path, errors)
    verify_build479_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1

    outs = [
        build465_check.run_probe465(jar_path),
        build466_check._run_probe466(jar_path),
        build467_check._run_probe467(jar_path),
        build468_check._run_probe468(jar_path),
        build469_check._run_probe469(jar_path),
        build470_check._run_probe470(jar_path),
        build471_check._run_probe471(jar_path),
        build472_check._run_probe472(jar_path),
        build473_check._run_probe473(jar_path),
        build474_check._run_probe474(jar_path),
        build475_check._run_probe475(jar_path),
        build476_check._run_probe476(jar_path),
        build477_check._run_probe477(jar_path),
        build478_check._run_probe478(jar_path),
        _run_probe479(jar_path),
        _negative_control_479(jar_path),
    ]
    print("build479_check: OK ", jar_path)
    for line in outs:
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
