package dev.settledlands.npc;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.chest.ChestGraph396Store;
import dev.settledlands.door.DoorGraph382Store;
import dev.settledlands.door.DoorStore368;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialGraph446Store;
import dev.settledlands.trial.TrialSpawnerBridge446;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.SignalGetter;
import net.minecraft.world.phys.AABB;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 354: everything the "В радиусе" node shows and does, in one pass.
 *
 * <p>Build 352 had one pass for everything at eight ticks, which made two things wrong. The wand
 * highlight is sparks, and a spark lives a few ticks: refreshed twice a second it blinked on and off
 * between every refresh. And the ring was a still picture of the circle, because the same points were
 * put back in the same places. So the pass now has two speeds - the picture runs every
 * {@link #VISUAL_PERIOD} ticks (ten times a second, faster than a spark dies, so nothing blinks and
 * the ring can travel), the radius events stay at {@link #CHECK_PERIOD} ticks (twice a second, as
 * before, because that is the expensive half).</p>
 *
 * <ul>
 *   <li><b>Подсветка</b> - a block that carries a graph sparks on its eight corners while the wand of
 *       NPC settings is in a player's hand, refreshed every picture tick.</li>
 *   <li><b>Кольцо блока</b> - the radius of a "В радиусе" node whose visibility is on, as particles
 *       that travel around the circle: each picture tick the whole ring steps {@link #RING_STEP}
 *       further, and the particles that are still alive sketch the way they came.</li>
 *   <li><b>Кольцо НПС</b> - the same ring around a body. Build 320 drew one from the NPC tick;
 *       {@code NpcRadiusRingMixin354} takes that drawing over so both rings are the same picture and
 *       both travel. The node lookup stays 320's, so a body and a block agree on what a radius node
 *       is.</li>
 *   <li><b>Событие</b> - the node fires with its own rules (target, radius, per-body cooldown); when
 *       it fires the node's action runs and the chain continues from it.</li>
 * </ul>
 *
 * <p>Nothing runs when the store is empty or nobody is online, the block walk stays per dimension,
 * and a failure is reported once and disables the pass for the session instead of taking the server
 * down (build 349 rule).</p>
 *
 * <p><b>Build 394: a door's graph is a graph too.</b> The editor of a door offers the whole palette of a
 * block ({@link dev.settledlands.door.DoorGraph382#paletteRows()}), so a door's graph can hold «В радиусе»,
 * «Цель», «Время» and «Таймер» - the four nodes that fire on their own and are run by nothing else. Until
 * this build the pass walked block graphs only, so an event node on a door was placed, wired, and never
 * fired - the author's report «теперь не работает нода в радиусе». A door is now a {@link Spot} like a
 * block is: same rules, same cooldowns, same ring, and the same interpreter behind it
 * ({@link dev.settledlands.npc.BlockTrigger351#fire}).</p>
 */
@EventBusSubscriber(modid = "settledlands")
public final class RadiusPass354 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/RadiusPass354");

    /** Ten pictures a second: faster than a spark dies, so the highlight is steady, not blinking. */
    private static final int VISUAL_PERIOD = 2;

    /** The radius event itself stays twice a second - it is the half that asks the world questions. */
    private static final int CHECK_PERIOD = 8;

    /** How far a wand holder sees a block's spark. */
    private static final double HIGHLIGHT_RANGE = 24.0D;

    /** How far a ring is worth sending. */
    private static final double RING_RANGE = 48.0D;

    /** Highlighted places per pass (blocks and shelves/chests), sorted nearest-first. */
    private static final int MAX_HIGHLIGHT = 64;

    /** Points on the ring: thirty degrees apart, enough to read as a circle. */
    private static final int RING_POINTS = 12;

    /** How far the ring travels per picture tick: a full turn in about four seconds. */
    private static final double RING_STEP = Math.PI / 20.0D;

    /** The ring sits just above the block's or the body's feet, not inside it. */
    private static final double RING_LIFT = 0.15D;

    private static final double TAU = Math.PI * 2.0D;

    /** Cooldowns per block and node, keyed by body; pruned so a busy world cannot grow it forever. */
    private static final Map<String, Map<Integer, Map<UUID, Long>>> COOLDOWNS = new HashMap<>();

    private static boolean disabled;
    private static boolean reported;

    /** Build 394: the door's half is reported once, and only it is stopped. */
    private static boolean doorReported;

    /** Build 396: the same courtesy for the chests - one report, blocks and doors keep theirs. */
    private static boolean chestReported;

    private RadiusPass354() {}

    // ---- the node's flag ----------------------------------------------------

    /**
     * A node that carries a radius, and therefore a ring: "В радиусе" (the check node, the one the
     * palette adds under that name) and "Цель" (the radius node build 320 draws for a body).
     */
    public static boolean isRadiusNode(NpcDialogueGraph.Node node) {
        return node != null && (node.type == NpcDialogueGraph.CHECK
                || node.type == NpcDialogueGraph.RADIUS);
    }

    /**
     * Build 365: every node this pass fires. The radius pair came in 354; Время and Таймер joined in
     * 365, together with the five new palette rows of a block. A walk steps over all four.
     */
    public static boolean isEventNode(NpcDialogueGraph.Node node) {
        return node != null && isEventType(node.type);
    }

    /**
     * Build 394: the four types this pass fires, and the only types in a block's or a door's palette that
     * are <b>not</b> steps of a chain. Together with {@link BlockTrigger351#isStep} this is the whole
     * promise a graph's create menu makes - every node the menu offers is run by someone.
     */
    public static boolean isEventType(int type) {
        return type == NpcDialogueGraph.CHECK || type == NpcDialogueGraph.RADIUS
                || type == NpcDialogueGraph.TIME || type == NpcDialogueGraph.TIMER;
    }

    /** The radius the node actually fires with, and the one its ring must show. */
    public static int radius(NpcDialogueGraph.Node node) {
        if (node == null) return 1;
        int value = node.type == NpcDialogueGraph.RADIUS ? node.radius : node.checkRadius;
        return Math.max(1, Math.min(64, value));
    }

    /** The visibility toggle: build 320's flag, the one the card box writes. */
    public static boolean visible(NpcDialogueGraph.Node node) {
        return node != null && node.timerRepeat;
    }

    public static void setVisible(NpcDialogueGraph.Node node, boolean on) {
        if (node != null) node.timerRepeat = on;
    }

    /**
     * Build 367: a radius node starts with its zone <b>off</b>. {@code Node#timerRepeat} is a saved
     * field of the stock node and its own default is {@code true}, so every node that carries a radius
     * drew a ring the moment it was placed - eleven rows of new nodes in a block graph, and a ring
     * around each. The author asked for the toggle to start switched off; this is the rule, and
     * {@code RadiusDefault367Mixin} applies it to every node the graph creates, in an NPC graph and in
     * a block graph alike. A node that was saved with the flag on keeps it - this is a default, not an
     * eraser.
     */
    public static void hideByDefault(NpcDialogueGraph.Node node) {
        if (isRadiusNode(node)) node.timerRepeat = false;
    }

    // ---- places -------------------------------------------------------------

    /**
     * Build 394: one place whose graph this pass runs - a block that carries a graph, or a door that does.
     *
     * <p>Everything this pass does is about a place and its graph, never about the block: which node fires,
     * what its ring is drawn around, which key the cooldowns belong to. {@code BlockTriggerStore351.Entry}
     * is one such place; {@link DoorSpot} is the other. The two numbers a place is measured from are the
     * block or the door itself, and both are one block wide, so nothing in the rules changes.</p>
     */
    public interface Spot {
        /** The key of the place - what the cooldowns, the day and the timer are remembered under. */
        String key();

        int x();

        int y();

        int z();

        NpcDialogueGraph graph();

        /** True when the graph holds an event node with somewhere to go. */
        boolean check();

        /** True when a «В радиусе» node has its visibility toggle on. */
        boolean ring();

        /** True for a door: kept because the door's half is the one that reports itself. */
        default boolean door() {
            return false;
        }

        /**
         * Build 396: what this place is, for the one line the log gets when its event fires - «door» or
         * «chest». A block's firing has never been logged and stays unlogged.
         */
        default String place() {
            return "block";
        }

        default double centerX() {
            return x() + 0.5D;
        }

        default double centerY() {
            return y();
        }

        default double centerZ() {
            return z() + 0.5D;
        }

        /** Squared distance from a point to the middle of the place's face, in blocks. */
        default double distanceSqr(double px, double py, double pz) {
            double dx = centerX() - px;
            double dy = (y() + 0.5D) - py;
            double dz = centerZ() - pz;
            return dx * dx + dy * dy + dz * dz;
        }
    }

    /** Build 394: the graph of one door, seen by this pass as one more place. */
    static final class DoorSpot implements Spot {
        private final String key;
        private final int x;
        private final int y;
        private final int z;
        private final NpcDialogueGraph graph;
        private final boolean check;
        private final boolean ring;

        DoorSpot(String key, int x, int y, int z, NpcDialogueGraph graph) {
            this.key = key;
            this.x = x;
            this.y = y;
            this.z = z;
            this.graph = graph;
            this.check = hasFiringEvent(graph);
            this.ring = hasVisibleRadius(graph);
        }

        @Override
        public String key() {
            return key;
        }

        @Override
        public int x() {
            return x;
        }

        @Override
        public int y() {
            return y;
        }

        @Override
        public int z() {
            return z;
        }

        @Override
        public NpcDialogueGraph graph() {
            return graph;
        }

        @Override
        public boolean check() {
            return check;
        }

        @Override
        public boolean ring() {
            return ring;
        }

        @Override
        public boolean door() {
            return true;
        }

        @Override
        public String place() {
            return "door";
        }
    }

    /**
     * Build 396: the graph of one chest, seen by this pass as one more place.
     *
     * <p>The same reason the doors joined in build 394: the chest's create menu is the block's menu, so a
     * chest's graph can hold «В радиусе», «Цель», «Время» and «Таймер» - the four nodes that fire on their own
     * and are run by nothing else. A node that is placed, wired and never fired is the author's «не работает
     * нода в радиусе», and it must not happen a second time, on a second kind of graph.</p>
     */
    static final class ChestSpot implements Spot {
        private final String key;
        private final int x;
        private final int y;
        private final int z;
        private final NpcDialogueGraph graph;
        private final boolean check;
        private final boolean ring;

        ChestSpot(String key, int x, int y, int z, NpcDialogueGraph graph) {
            this.key = key;
            this.x = x;
            this.y = y;
            this.z = z;
            this.graph = graph;
            this.check = hasFiringEvent(graph);
            this.ring = hasVisibleRadius(graph);
        }

        @Override
        public String key() {
            return key;
        }

        @Override
        public int x() {
            return x;
        }

        @Override
        public int y() {
            return y;
        }

        @Override
        public int z() {
            return z;
        }

        @Override
        public NpcDialogueGraph graph() {
            return graph;
        }

        @Override
        public boolean check() {
            return check;
        }

        @Override
        public boolean ring() {
            return ring;
        }

        @Override
        public String place() {
            return "chest";
        }
    }

    /**
     * Build 446: clears per-block event cooldowns, day markers, timers, and pending cutscene tails
     * when a graph is deleted by block destruction.
     */
    public static void clearCooldowns(String key) {
        if (key == null || key.isEmpty()) return;
        COOLDOWNS.remove(key);
        String prefix = key + "#";
        TIME_DAY.keySet().removeIf(k -> k != null && k.startsWith(prefix));
        TIMER_AT.keySet().removeIf(k -> k != null && k.startsWith(prefix));
        clearRedstoneState(prefix);
        synchronized (AFTER) {
            AFTER.removeIf(a -> a != null && a.where != null && key.equals(a.where.key()));
        }
    }

    /** Build 446: the graph of one trial spawner, seen by this pass as one more place. */
    static final class TrialSpot implements Spot {
        private final String key;
        private final int x;
        private final int y;
        private final int z;
        private final NpcDialogueGraph graph;
        private final boolean check;
        private final boolean ring;

        TrialSpot(String key, int x, int y, int z, NpcDialogueGraph graph) {
            this.key = key;
            this.x = x;
            this.y = y;
            this.z = z;
            this.graph = graph;
            this.check = hasFiringEvent(graph);
            this.ring = hasVisibleRadius(graph);
        }

        @Override public String key() { return key; }
        @Override public int x() { return x; }
        @Override public int y() { return y; }
        @Override public int z() { return z; }
        @Override public NpcDialogueGraph graph() { return graph; }
        @Override public boolean check() { return check; }
        @Override public boolean ring() { return ring; }
        @Override public String place() { return "trial"; }
    }

    /** True when a graph holds an event node that has somewhere to go (block and door alike). */
    public static boolean hasFiringEvent(NpcDialogueGraph graph) {
        if (graph == null || graph.nodes == null) return false;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            // Build 473: a «принимающий» «Редстоун сигнал» is a source that fires on its own, exactly
            // like the four event nodes - but its type is TRIGGER, so isEventNode never saw it. A graph
            // whose only source was redstone therefore reported «nothing to tick», the pass skipped it
            // and the signal was never read. That is why a torch on the spawner started no wave.
            boolean source = isEventNode(node)
                    || (RedstoneNode469.isRedstoneNode(node) && !RedstoneNode469.isEmit(node));
            if (!source) continue;
            if (node.next >= 0 || !node.triggers.isEmpty()
                    || (node.action != null && !node.action.isBlank())) {
                return true;
            }
        }
        return false;
    }

    /** True when a graph holds a «В радиусе»/«Цель» node whose ring is switched on. */
    public static boolean hasVisibleRadius(NpcDialogueGraph graph) {
        if (graph == null || graph.nodes == null) return false;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (isRadiusNode(node) && visible(node)) return true;
        }
        // Build 472: the spawner's white activation card can show a ring of its own.
        return dev.settledlands.trial.TrialRadius472.hasVisibleActivationRing(graph);
    }

    // ---- the tick -----------------------------------------------------------

    @SubscribeEvent
    public static void onServerTick(ServerTickEvent.Post event) {
        if (disabled) return;
        MinecraftServer server = event == null ? null : event.getServer();
        if (server == null) return;
        ServerLevel overworld = server.overworld();
        if (overworld == null) return;
        long now = overworld.getGameTime();
        boolean visual = now % VISUAL_PERIOD == 0L;
        boolean check = now % CHECK_PERIOD == 0L;
        if (!visual && !check) return;
        try {
            BlockTriggerStore351 store = BlockTriggerStore351.get(server);
            DoorGraph382Store doors = null;
            try {
                doors = DoorGraph382Store.get(server);
            } catch (Throwable doorFailure) {
                doorFailureSeen(doorFailure);
            }
            ChestGraph396Store chests = null;
            try {
                chests = ChestGraph396Store.get(server);
            } catch (Throwable chestFailure) {
                chestFailureSeen(chestFailure);
            }
            TrialGraph446Store trials = null;
            try {
                trials = TrialGraph446Store.get(server);
            } catch (Throwable ignored) {
            }
            DoorStore368 locks = null;
            try {
                locks = DoorStore368.get(server);
            } catch (Throwable ignored) {
            }
            boolean anyBlocks = store != null && store.size() > 0;
            boolean anyDoor = doors != null && doors.size() > 0;
            boolean anyChest = chests != null && chests.size() > 0;
            boolean anyTrial = trials != null && trials.size() > 0;
            boolean anyLock = locks != null && locks.size() > 0;
            // Build 394/396/446: tick whenever any block, door, chest, trial spawner, or lock exists.
            if (!anyBlocks && !anyDoor && !anyChest && !anyTrial && !anyLock) return;
            List<ServerPlayer> players = server.getPlayerList().getPlayers();
            if (players.isEmpty()) return;
            for (ServerLevel level : server.getAllLevels()) {
                if (check) {
                    try {
                        GraphBlockCleanup446.reconcileLoaded(level);
                    } catch (Throwable cleanupFailure) {
                        LOG.warn("block graph cleanup skipped: {}", String.valueOf(cleanupFailure));
                    }
                    try {
                        TrialGraph446.syncEmbeddedGraphsNear(level, players);
                    } catch (Throwable ignored) {
                    }
                }
                String dimension = BlockTriggerStore351.dimensionOf(level);
                List<BlockTriggerStore351.Entry> blocks = (store != null && store.size() > 0)
                        ? store.ofDimension(dimension) : new ArrayList<BlockTriggerStore351.Entry>();
                List<Spot> spots = new ArrayList<Spot>(blocks);
                if (doors != null && doors.size() > 0) {
                    try {
                        addDoors(level, dimension, doors, spots);
                    } catch (Throwable doorFailure) {
                        doorFailureSeen(doorFailure);
                    }
                }
                if (chests != null && chests.size() > 0) {
                    try {
                        addChests(level, dimension, chests, spots);
                    } catch (Throwable chestFailure) {
                        chestFailureSeen(chestFailure);
                    }
                }
                if (trials != null && trials.size() > 0) {
                    try {
                        addTrials(level, dimension, trials, spots);
                    } catch (Throwable ignored) {
                    }
                }
                if (spots.isEmpty()) continue;
                pass(level, blocks, spots, players, now, visual, check);
            }
        } catch (Throwable failure) {
            fail(failure);
        }
    }

    /**
     * Build 394: the graphs of the doors of one dimension, as places this pass watches.
     *
     * <p>A door's editor offers the whole palette of a block, so a door's graph can hold the four event
     * nodes - and until this build nothing walked a door's graph at all except the hack of the card. A node
     * that is placed, wired and never fired is the author's «теперь не работает нода в радиусе». The key of a
     * door is the same string the lock store and the sync use ({@code minecraft:overworld@12,64,-30}), so the
     * dimension and the position come from it and nothing else is stored twice.</p>
     */
    private static void addDoors(ServerLevel level, String dimension, DoorGraph382Store doors,
            List<Spot> spots) {
        List<String> keys = doors.ofDimension(dimension);
        for (int i = 0; i < keys.size(); i++) {
            String key = keys.get(i);
            if (key == null || key.isEmpty()) continue;
            if (!dimension.equals(DoorStore368.dimensionOf(key))) continue;  // the key carries it too
            BlockPos pos = DoorStore368.positionOf(key);
            if (pos == null) continue;
            // A door that was broken is not a place any more: its graph waits for the block to come back.
            if (!DoorGraph382Store.isDoorAt(level, pos)) continue;
            NpcDialogueGraph graph = doors.graph(key);
            if (graph == null || graph.nodes == null || graph.nodes.isEmpty()) continue;
            spots.add(new DoorSpot(key, pos.getX(), pos.getY(), pos.getZ(), graph));
        }
    }

    /**
     * Build 396: the graphs of the chests of one dimension, as places this pass watches.
     *
     * <p>Written the way {@link #addDoors} is written, because a chest is a place exactly as a door is: the key
     * carries the dimension and the position, the chest must still be a chest in the world (a broken chest's
     * graph waits for the block to come back) and a graph without nodes is not a place.</p>
     */
    private static void addChests(ServerLevel level, String dimension, ChestGraph396Store chests,
            List<Spot> spots) {
        List<String> keys = chests.ofDimension(dimension);
        for (int i = 0; i < keys.size(); i++) {
            String key = keys.get(i);
            if (key == null || key.isEmpty()) continue;
            if (!dimension.equals(ChestGraph396Store.dimensionOf(key))) continue;  // the key carries it too
            BlockPos pos = ChestGraph396Store.positionOf(key);
            if (pos == null) continue;
            // A chest that was broken is not a place any more: its graph waits for the block to come back.
            if (!ChestGraph396.isChestAt(level, pos)) continue;
            NpcDialogueGraph graph = chests.graph(key);
            if (graph == null || graph.nodes == null || graph.nodes.isEmpty()) continue;
            spots.add(new ChestSpot(key, pos.getX(), pos.getY(), pos.getZ(), graph));
        }
    }

    /** Build 446: trial spawner graphs as places this pass highlights and ticks. */
    private static void addTrials(ServerLevel level, String dimension, TrialGraph446Store trials,
            List<Spot> spots) {
        List<String> keys = trials.keysOfDimension(dimension);
        for (int i = 0; i < keys.size(); i++) {
            String key = keys.get(i);
            if (key == null || key.isEmpty()) continue;
            BlockPos pos = TrialGraph446Store.positionOf(key);
            if (pos == null) continue;
            if (!level.hasChunkAt(pos) || !TrialSpawnerBridge446.isSpawnerAt(level, pos)) continue;
            NpcDialogueGraph graph = trials.graph(key);
            if (graph == null || graph.nodes == null || graph.nodes.isEmpty()) continue;
            spots.add(new TrialSpot(key, pos.getX(), pos.getY(), pos.getZ(), graph));
        }
    }

    private static void pass(ServerLevel level, List<BlockTriggerStore351.Entry> blocks,
            List<Spot> spots, List<ServerPlayer> players, long now, boolean visual, boolean check) {
        List<ServerPlayer> here = new ArrayList<>();
        for (int i = 0; i < players.size(); i++) {
            ServerPlayer player = players.get(i);
            if (player != null && player.level() == level) here.add(player);
        }
        if (here.isEmpty()) return;
        // Build 365: a scene started by a block or a door is resumed from here too, before the places
        // walk on.
        if (check) resumeCutscenes(here);
        int lit = 0;

        // Build 354 / Build 438: highlight both blocks (BlockTriggerStore351) AND shelves/cabinets/
        // chests (ChestSpot from ChestGraph396Store) while a player holds the NPC wand, sorted closest
        // first. Doors stay unhighlighted (Build 382 rule: a wand click opens their graph directly).
        if (visual) {
            List<ServerPlayer> wandHolders = new ArrayList<>();
            for (int p = 0; p < here.size(); p++) {
                ServerPlayer player = here.get(p);
                if (holdingWand(player)) wandHolders.add(player);
            }
            if (!wandHolders.isEmpty()) {
                double rangeSq = HIGHLIGHT_RANGE * HIGHLIGHT_RANGE;
                List<HighlightCandidate> candidates = new ArrayList<>();
                for (int i = 0; i < spots.size(); i++) {
                    Spot spot = spots.get(i);
                    if (spot == null || spot.door()) continue;
                    double bestDist = Double.MAX_VALUE;
                    for (int p = 0; p < wandHolders.size(); p++) {
                        ServerPlayer player = wandHolders.get(p);
                        double d2 = spot.distanceSqr(player.getX(), player.getY(), player.getZ());
                        if (d2 <= rangeSq && d2 < bestDist) {
                            bestDist = d2;
                        }
                    }
                    if (bestDist <= rangeSq) {
                        candidates.add(new HighlightCandidate(spot, bestDist));
                    }
                }
                if (candidates.size() > 1) {
                    candidates.sort((a, b) -> Double.compare(a.distSq, b.distSq));
                }
                int limit = Math.min(candidates.size(), MAX_HIGHLIGHT);
                for (int i = 0; i < limit; i++) {
                    Spot spot = candidates.get(i).spot;
                    highlight(level, spot.x(), spot.y(), spot.z());
                }
            }
        }

        // Build 471: an «отдающий» redstone node's pulse ends on its own, even if nothing else touches
        // the block. One sweep per level per tick, and it does nothing at all when no block emits.
        RedstoneEmit471.tickLevel(level);

        for (int i = 0; i < spots.size(); i++) {
            Spot spot = spots.get(i);
            NpcDialogueGraph graph = spot.graph();
            if (graph == null) continue;

            if (visual && spot.ring() && near(spot, here)) rings(level, spot, graph, now);
            if (check && spot.check()) {
                check(level, spot, graph, here, now);
                timeEvents(level, spot, graph, here);
                timerEvents(level, spot, graph, here);
                redstoneEvents(level, spot, graph, here);
            }
        }
    }

    /** True when a player stands close enough to a place for its ring to be worth sending. */
    private static boolean near(Spot spot, List<ServerPlayer> players) {
        for (int i = 0; i < players.size(); i++) {
            ServerPlayer player = players.get(i);
            if (player == null) continue;
            if (spot.distanceSqr(player.getX(), player.getY(), player.getZ())
                    <= RING_RANGE * RING_RANGE) {
                return true;
            }
        }
        return false;
    }

    /** True when the wand of NPC settings is in either hand - the author's own "show me the blocks". */
    private static boolean holdingWand(ServerPlayer player) {
        if (player == null || NpcContent.wand() == null) return false;
        return player.getItemInHand(InteractionHand.MAIN_HAND).is(NpcContent.wand())
                || player.getItemInHand(InteractionHand.OFF_HAND).is(NpcContent.wand());
    }

    // ---- the highlight ------------------------------------------------------

    private static final class HighlightCandidate {
        final Spot spot;
        final double distSq;

        HighlightCandidate(Spot spot, double distSq) {
            this.spot = spot;
            this.distSq = distSq;
        }
    }

    private static void highlight(ServerLevel level, BlockTriggerStore351.Entry block) {
        if (block != null) highlight(level, block.x, block.y, block.z);
    }

    private static void highlight(ServerLevel level, int bx, int by, int bz) {
        double x = bx;
        double y = by;
        double z = bz;
        // Four bottom and four top corners, one spark each: reads as an outline, costs eight points.
        spark(level, x, y + 0.05D, z);
        spark(level, x + 1.0D, y + 0.05D, z);
        spark(level, x, y + 0.05D, z + 1.0D);
        spark(level, x + 1.0D, y + 0.05D, z + 1.0D);
        spark(level, x, y + 1.0D, z);
        spark(level, x + 1.0D, y + 1.0D, z);
        spark(level, x, y + 1.0D, z + 1.0D);
        spark(level, x + 1.0D, y + 1.0D, z + 1.0D);
    }

    private static void spark(ServerLevel level, double x, double y, double z) {
        level.sendParticles(ParticleTypes.ELECTRIC_SPARK, x, y, z, 1, 0.0D, 0.0D, 0.0D, 0.0D);
    }

    // ---- the rings ----------------------------------------------------------

    /** Every visible radius node of a place's graph - a block's or a door's. */
    private static void rings(ServerLevel level, Spot spot, NpcDialogueGraph graph, long now) {
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (!isRadiusNode(node) || !visible(node)) continue;
            ring(level, spot.centerX(), spot.y(), spot.centerZ(), radius(node), now);
        }
        // Build 472: the spawner's activation card draws its own ring when nothing is wired into it.
        // With a «В радиусе» wired in, the loop above has already drawn that node's ring.
        dev.settledlands.trial.TrialRadius472.drawActivationRing(
                level, spot.centerX(), spot.y(), spot.centerZ(), graph, now);
    }

    /**
     * Every ring of a body: its "В радиусе" node and its "Цель" node, whichever carry the visibility
     * flag. Called by {@code NpcRadiusRingMixin354} in place of build 320's own drawing, which is why
     * a body and a block now show the same travelling ring and a body gets one for either node.
     */
    public static void npcTick(GuideNpc npc) {
        if (disabled || npc == null) return;
        Level level = npc.level();
        if (!(level instanceof ServerLevel server)) return;
        long now = server.getGameTime();
        if (now % VISUAL_PERIOD != 0L) return;
        try {
            NpcProfile profile = npc.profile();
            NpcDialogueGraph graph = profile == null ? null : profile.dialogueGraph;
            if (graph == null || graph.nodes.isEmpty()) return;
            MinecraftServer owner = server.getServer();
            if (owner == null) return;
            List<ServerPlayer> players = owner.getPlayerList().getPlayers();
            if (players.isEmpty()) return;
            double x = npc.getX();
            double y = npc.getY();
            double z = npc.getZ();
            boolean near = false;
            for (int i = 0; i < players.size(); i++) {
                ServerPlayer player = players.get(i);
                if (player.level() != level) continue;
                if (player.distanceToSqr(x, y, z) <= RING_RANGE * RING_RANGE) {
                    near = true;
                    break;
                }
            }
            if (!near) return;
            for (NpcDialogueGraph.Node node : graph.nodes.values()) {
                if (!isRadiusNode(node) || !visible(node)) continue;
                ring(server, x, y, z, radius(node), now);
            }
        } catch (Throwable failure) {
            fail(failure);
        }
    }

    /**
     * Points that travel around the circle: each picture tick the whole ring steps a little further,
     * and the particles that are still alive draw the trail behind every point.
     */
    private static void ring(ServerLevel level, double centerX, double centerY, double centerZ,
            int radius, long now) {
        int r = Math.max(1, Math.min(64, radius));
        double phase = ((now / VISUAL_PERIOD) * RING_STEP) % TAU;
        double y = centerY + RING_LIFT;
        double step = TAU / RING_POINTS;
        for (int i = 0; i < RING_POINTS; i++) {
            double angle = phase + i * step;
            level.sendParticles(ParticleTypes.ENCHANT,
                    centerX + Math.cos(angle) * r, y, centerZ + Math.sin(angle) * r,
                    1, 0.0D, 0.0D, 0.0D, 0.0D);
        }
    }

    // ---- the check node -----------------------------------------------------

    private static void check(ServerLevel level, Spot block,
            NpcDialogueGraph graph, List<ServerPlayer> players, long now) {
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (!isRadiusNode(node)) continue;
            if (node.next < 0 && node.triggers.isEmpty()
                    && (node.action == null || node.action.isBlank())) {
                continue;
            }
            int radius = radius(node);
            // A radius node has no cooldown control of its own in every tab; never let it fire more
            // than once a second, or a body standing in the zone would run the chain non-stop.
            long cooldownTicks = Math.max(1, node.checkCooldown) * 20L;
            Map<UUID, Long> seen = cooldowns(block.key(), node.id, now, cooldownTicks);
            Entity matched = findTarget(level, block, kind(node), radius, seen, now, cooldownTicks);
            if (matched == null) continue;
            seen.put(matched.getUUID(), now);

            ServerPlayer source = matched instanceof ServerPlayer player ? player
                    : nearestPlayer(level, block, radius + 32.0D, players);
            BlockTrigger351.fire(source, graph, node,
                    new BlockTalk358.Where(level, block.key(), block.x(), block.y(), block.z()));
            fired(block, node, source);
        }
    }

    /**
     * The kind «Цель» watches. The check node keeps its own field; a radius node carries its kind in
     * {@code radiusTarget}, and anything the palette does not know means "any body" - a zone that
     * fires on nobody is a zone the author cannot see working.
     */
    private static int kind(NpcDialogueGraph.Node node) {
        int value = node.type == NpcDialogueGraph.RADIUS ? node.radiusTarget : node.checkTarget;
        return value >= 0 && value <= NpcDialogueGraph.TARGET_PASSIVE ? value
                : NpcDialogueGraph.TARGET_ANY;
    }

    // ---- build 365: Время, Таймер, Катсцена ----------------------------------

    /** The world day a «Время» node last fired on, per block and node. */
    private static final Map<String, Long> TIME_DAY = new HashMap<>();

    /** When a «Таймер» node last fired, per block and node; {@link #SPENT} means it is done. */
    private static final Map<String, Long> TIMER_AT = new HashMap<>();

    /** A one-shot timer that has fired and must never fire again this session. */
    private static final long SPENT = -1L;

    /** Build 469: the redstone power a «Редстоун сигнал» node last saw, per block and node. */
    private static final Map<String, Integer> REDSTONE_POWER = new HashMap<>();

    /** Build 469: when a «непрерывный» redstone node last fired, per block and node. */
    private static final Map<String, Long> REDSTONE_AT = new HashMap<>();

    /**
     * Build 469: drops the redstone state of one place. Written as an explicit iterator walk rather
     * than {@code removeIf} on purpose: a new lambda here would renumber the synthetic methods of this
     * class, and the square-zone redirect of build 456 targets one of them by its compiled name.
     */
    private static void clearRedstoneState(String prefix) {
        for (Iterator<String> it = REDSTONE_POWER.keySet().iterator(); it.hasNext();) {
            String k = it.next();
            if (k != null && k.startsWith(prefix)) it.remove();
        }
        for (Iterator<String> it = REDSTONE_AT.keySet().iterator(); it.hasNext();) {
            String k = it.next();
            if (k != null && k.startsWith(prefix)) it.remove();
        }
    }

    /** The stock window a time event may fire in, and the stock reach of a scene-less event. */
    private static final long TIME_WINDOW = 400L;

    private static final double EVENT_RANGE = 32.0D;

    /** A scene nobody finishes within this long stops holding its chain. */
    private static final long SCENE_MS = 300_000L;

    /** A scene is never considered finished this soon, or {@code play} would be undone at once. */
    private static final long SCENE_GRACE_MS = 500L;

    private static final List<After> AFTER = new ArrayList<>();

    private static final class After {
        final UUID player;
        final NpcDialogueGraph graph;
        final int next;
        final BlockTalk358.Where where;
        final long at;

        After(UUID player, NpcDialogueGraph graph, int next, BlockTalk358.Where where, long at) {
            this.player = player;
            this.graph = graph;
            this.next = next;
            this.where = where;
            this.at = at;
        }
    }

    /**
     * Build 365: a «Катсцена» node of a block started a scene and the chain waits for it. The player
     * is polled here, and when the playback is over the chain walks on from the node after the scene.
     */
    public static void afterCutscene(ServerPlayer player, NpcDialogueGraph graph, int next,
            BlockTalk358.Where where) {
        if (player == null || graph == null) return;
        synchronized (AFTER) {
            if (AFTER.size() > 64) AFTER.clear();
            AFTER.add(new After(player.getUUID(), graph, next, where, System.currentTimeMillis()));
        }
    }

    private static void resumeCutscenes(List<ServerPlayer> players) {
        synchronized (AFTER) {
            if (AFTER.isEmpty()) return;
            long now = System.currentTimeMillis();
            for (Iterator<After> it = AFTER.iterator(); it.hasNext();) {
                After after = it.next();
                if (now - after.at > SCENE_MS) {
                    it.remove();
                    continue;
                }
                if (now - after.at < SCENE_GRACE_MS) continue;
                ServerPlayer player = null;
                for (int i = 0; i < players.size(); i++) {
                    ServerPlayer candidate = players.get(i);
                    if (candidate != null && candidate.getUUID().equals(after.player)) {
                        player = candidate;
                        break;
                    }
                }
                if (player == null) {
                    it.remove();
                    continue;
                }
                if (CutsceneCamera.isPlaying(player)) continue;
                it.remove();
                if (after.next >= 0) {
                    BlockTrigger351.resume(player, after.graph, after.next, after.where);
                }
            }
        }
    }

    /**
     * Build 365: the «Время» node - the stock rule of {@code GuideDialogue#tickGraphTimeNodes}. A mode
     * picks the hour (0 dawn, 6000 noon, 12000 sunset, 18000 midnight, 4 the author's own ticks); the
     * node fires once a day, inside a 400 tick window after that hour, for the nearest player within
     * 32 blocks.
     */
    private static void timeEvents(ServerLevel level, Spot block,
            NpcDialogueGraph graph, List<ServerPlayer> players) {
        long dayTime = level.getDayTime();
        long day = dayTime / 24000L;
        long tod = ((dayTime % 24000L) + 24000L) % 24000L;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (node.type != NpcDialogueGraph.TIME) continue;
            if (node.next < 0 && node.triggers.isEmpty()
                    && (node.action == null || node.action.isBlank())) {
                continue;
            }
            long start;
            if (node.timeMode == 1) start = 6000L;
            else if (node.timeMode == 2) start = 12000L;
            else if (node.timeMode == 3) start = 18000L;
            else if (node.timeMode == 4) start = Math.max(0L, Math.min(23999L, node.timeTicks));
            else start = 0L;
            if (tod < start || tod >= start + TIME_WINDOW) continue;
            String key = block.key() + "#" + node.id;
            Long seen = TIME_DAY.get(key);
            if (seen != null && seen.longValue() == day) continue;
            ServerPlayer source = nearestPlayer(level, block, EVENT_RANGE, players);
            if (source == null || source.isSpectator()) continue;
            TIME_DAY.put(key, day);
            BlockTrigger351.fire(source, graph, node,
                    new BlockTalk358.Where(level, block.key(), block.x(), block.y(), block.z()));
            fired(block, node, source);
        }
    }

    /**
     * Build 365: the «Таймер» node - the stock rule of {@code GuideDialogue#tickGraphTimerNodes}. The
     * interval is in seconds and counts from the moment the node was first seen; a repeating node
     * restarts from the moment it fired, a one-shot node is spent and never fires again.
     */
    private static void timerEvents(ServerLevel level, Spot block,
            NpcDialogueGraph graph, List<ServerPlayer> players) {
        long now = level.getGameTime();
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (node.type != NpcDialogueGraph.TIMER) continue;
            if (node.next < 0 && node.triggers.isEmpty()
                    && (node.action == null || node.action.isBlank())) {
                continue;
            }
            long period = Math.max(1, node.timerInterval) * 20L;
            String key = block.key() + "#" + node.id;
            Long last = TIMER_AT.get(key);
            if (last == null) {
                if (TIMER_AT.size() > 4096) TIMER_AT.clear();
                TIMER_AT.put(key, now);
                continue;
            }
            if (last.longValue() == SPENT) continue;
            if (now - last.longValue() < period) continue;
            ServerPlayer source = nearestPlayer(level, block, EVENT_RANGE, players);
            if (source == null || source.isSpectator()) {
                TIMER_AT.put(key, now);
                continue;
            }
            TIMER_AT.put(key, node.timerRepeat ? now : SPENT);
            BlockTrigger351.fire(source, graph, node,
                    new BlockTalk358.Where(level, block.key(), block.x(), block.y(), block.z()));
            fired(block, node, source);
        }
    }

    /**
     * Build 469: the «Редстоун сигнал» node - the redstone power reaching the block, read on the same
     * event pass as «Время» and «Таймер» and fired through the same {@link BlockTrigger351#fire}.
     *
     * <p>«импульс» fires once on the rising edge (0 -&gt; positive) and stays quiet until the signal has
     * dropped back to 0; «непрерывный» keeps firing while the block is powered, at most once every
     * {@link RedstoneNode469#CONTINUOUS_PERIOD_TICKS} ticks. Like the two clocks above, the chain runs
     * for the nearest player in reach - a block graph always speaks to somebody.</p>
     *
     * <p>Build 471: only «принимающий» nodes are polled here. An «отдающий» node does the opposite -
     * the chain walks into it and {@link RedstoneEmit471} powers the block instead.</p>
     */
    private static void redstoneEvents(ServerLevel level, Spot block,
            NpcDialogueGraph graph, List<ServerPlayer> players) {
        if (level == null || block == null || graph == null) return;
        if (!RedstoneNode469.hasReceivingNode(graph)) return;
        int power = redstonePower(level, block);
        long now = level.getGameTime();
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (!RedstoneNode469.isRedstoneNode(node)) continue;
            // Build 471: an «отдающий» node is a step the chain walks into, not a source to poll.
            if (RedstoneNode469.isEmit(node)) continue;
            if (node.next < 0 && node.triggers.isEmpty()) continue;
            String key = block.key() + "#" + node.id;
            Integer was = REDSTONE_POWER.get(key);
            int previous = was == null ? 0 : was.intValue();
            if (REDSTONE_POWER.size() > 4096) REDSTONE_POWER.clear();
            REDSTONE_POWER.put(key, Integer.valueOf(power));
            if (power <= 0) {
                REDSTONE_AT.remove(key);
                continue;
            }
            if (RedstoneNode469.isContinuous(node)) {
                Long last = REDSTONE_AT.get(key);
                if (last != null && now - last.longValue() < RedstoneNode469.CONTINUOUS_PERIOD_TICKS) {
                    continue;
                }
            } else if (previous > 0) {
                // «импульс»: already powered on the previous pass, so this is not a new pulse.
                continue;
            }
            ServerPlayer source = nearestPlayer(level, block, EVENT_RANGE, players);
            if (source == null || source.isSpectator()) continue;
            if (REDSTONE_AT.size() > 4096) REDSTONE_AT.clear();
            REDSTONE_AT.put(key, Long.valueOf(now));
            BlockTrigger351.fire(source, graph, node,
                    new BlockTalk358.Where(level, block.key(), block.x(), block.y(), block.z()));
            fired(block, node, source);
        }
    }

    /**
     * Build 469: the strongest redstone signal reaching this place. The read goes through
     * {@link SignalGetter}, the interface that carries it in 1.21.1 and that {@code ServerLevel}
     * implements, so the call is the one the game really has.
     */
    private static int redstonePower(ServerLevel level, Spot spot) {
        try {
            SignalGetter getter = (SignalGetter) level;
            int power = getter.getBestNeighborSignal(
                    new BlockPos(spot.x(), spot.y(), spot.z()));
            return Math.max(0, Math.min(15, power));
        } catch (Throwable failure) {
            BlockTrigger351.fail(failure);
            return 0;
        }
    }

    private static Map<UUID, Long> cooldowns(String key, int nodeId, long now, long cooldownTicks) {
        Map<Integer, Map<UUID, Long>> perNode = COOLDOWNS.get(key);
        if (perNode == null) {
            if (COOLDOWNS.size() > BlockTriggerStore351.MAX_BLOCKS) COOLDOWNS.clear();
            perNode = new HashMap<>();
            COOLDOWNS.put(key, perNode);
        }
        Map<UUID, Long> seen = perNode.get(nodeId);
        if (seen == null) {
            seen = new HashMap<>();
            perNode.put(nodeId, seen);
        }
        if (seen.size() > 64) {
            final long limit = Math.max(cooldownTicks, 200L);
            seen.entrySet().removeIf(entry -> now - entry.getValue() > limit);
        }
        return seen;
    }

    /**
     * Build 394: one line when a <b>door's</b> event node fires, and nothing for a block.
     *
     * <p>A block's event node fires in a graph the author has watched work for twenty builds; a door's has
     * never fired before this build, and "the door's node does nothing" is the picture whether the pass did
     * not see the door, the rule did not match, or the chain went nowhere. One line per firing answers it
     * without drowning the log: doors that carry events fire rarely.</p>
     */
    private static void fired(Spot spot, NpcDialogueGraph.Node node, ServerPlayer source) {
        // Build 396: a chest's event node has never fired either, so the same one line is owed to it.
        if (!spot.door() && !"chest".equals(spot.place())) return;
        String kind = node.type == NpcDialogueGraph.RADIUS ? "В радиусе"
                : node.type == NpcDialogueGraph.CHECK ? "Цель"
                : node.type == NpcDialogueGraph.TIME ? "Время" : "Таймер";
        LOG.info(spot.place() + ": a «" + kind + "» node of " + spot.key() + " fired for "
                + (source == null ? "nobody" : source.getName().getString())
                + " - the chain of that " + spot.place() + " starts here");
    }

    /** The node's own rules, copied from {@code GuideDialogue#findCheckTarget}. */
    private static Entity findTarget(ServerLevel level, Spot block,
            int kind, int radius, Map<UUID, Long> seen, long now, long cooldownTicks) {
        double r = radius;
        AABB box = new AABB(block.x(), block.y(), block.z(), block.x() + 1.0D, block.y() + 1.0D,
                block.z() + 1.0D).inflate(r);

        if (kind == NpcDialogueGraph.TARGET_MONSTER) {
            return first(level, box, r, block, seen, now, cooldownTicks, body -> body instanceof Enemy);
        }
        if (kind == NpcDialogueGraph.TARGET_ANY) {
            return first(level, box, r, block, seen, now, cooldownTicks,
                    body -> !(body instanceof Player player && player.isSpectator()));
        }
        if (kind == NpcDialogueGraph.TARGET_NPC) {
            return first(level, box, r, block, seen, now, cooldownTicks,
                    body -> !(body instanceof Player));
        }
        if (kind == NpcDialogueGraph.TARGET_PASSIVE) {
            return first(level, box, r, block, seen, now, cooldownTicks,
                    body -> !(body instanceof Player) && !(body instanceof Enemy));
        }
        return first(level, box, r, block, seen, now, cooldownTicks, body -> body instanceof ServerPlayer);
    }

    private static Entity first(ServerLevel level, AABB box, double radius,
            Spot block, Map<UUID, Long> seen, long now, long cooldownTicks,
            java.util.function.Predicate<Entity> kind) {
        List<Entity> bodies = level.getEntitiesOfClass(Entity.class, box,
                body -> body != null && body.isAlive() && !body.isRemoved() && kind.test(body)
                        && block.distanceSqr(body.getX(), body.getY(), body.getZ()) <= radius * radius);
        for (int i = 0; i < bodies.size(); i++) {
            Entity body = bodies.get(i);
            Long last = seen.get(body.getUUID());
            if (last != null && now - last < cooldownTicks) continue;
            return body;
        }
        return null;
    }

    private static ServerPlayer nearestPlayer(ServerLevel level, Spot block,
            double range, List<ServerPlayer> players) {
        ServerPlayer best = null;
        double bestDistance = range * range;
        for (int i = 0; i < players.size(); i++) {
            ServerPlayer player = players.get(i);
            if (player == null || player.level() != level) continue;
            double distance = block.distanceSqr(player.getX(), player.getY(), player.getZ());
            if (distance <= bestDistance) {
                bestDistance = distance;
                best = player;
            }
        }
        return best;
    }

    /**
     * Build 394: a failure of the door's half is reported once and the pass keeps its blocks.
     *
     * <p>{@link #fail} switches the whole pass off for the session, which is right for a failure of the pass
     * itself (build 349: a broken tick loop must not take the server down) and wrong for one bad door file:
     * the author's radius nodes are on blocks and doors at once, and one of the two must not be lost to the
     * other.</p>
     */
    private static void doorFailureSeen(Throwable failure) {
        if (doorReported) return;
        doorReported = true;
        LOG.warn("radius pass: the door graphs could not be read, blocks keep their events: {}",
                String.valueOf(failure));
    }

    /** Build 396: the chest's half reports itself once, and only it is stopped. */
    private static void chestFailureSeen(Throwable failure) {
        if (chestReported) return;
        chestReported = true;
        LOG.warn("radius pass: the chest graphs could not be read, blocks and doors keep their events: {}",
                String.valueOf(failure));
    }

    private static void fail(Throwable failure) {
        disabled = true;
        if (reported) return;
        reported = true;
        LOG.warn("radius pass switched off for this session: {}", String.valueOf(failure));
    }
}
