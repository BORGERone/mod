package dev.settledlands.npc;

import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Build 471: the «отдающий» (emitting) half of the «Редстоун сигнал» node.
 *
 * <p>A receiving node listens to the power reaching its block. An emitting node does the opposite:
 * when the graph chain walks into it, the <b>block itself</b> becomes a redstone source of strength
 * {@link RedstoneNode469#EMIT_POWER}. Which of the two modes it uses is the same dropdown the
 * receiving side has:</p>
 *
 * <ul>
 *   <li><b>«Импульс»</b> - the block is powered for {@link RedstoneNode469#EMIT_PULSE_TICKS} ticks
 *       (one second) and then lets go. A new signal restarts the second.</li>
 *   <li><b>«Непрерывный»</b> - a switch: the first signal turns the block on and it stays on, the next
 *       signal turns it off again.</li>
 * </ul>
 *
 * <p>The registry is server-side and keyed by dimension and position. {@code RedstoneEmitMixin471}
 * answers the game's own {@code getSignal} / {@code getDirectSignal} reads from it, so dust, lamps,
 * repeaters, pistons and doors see an ordinary source; nothing is written into the block state or the
 * save. Neighbours are told through {@code Level#updateNeighborsAt} the moment the power changes, and
 * a pulse is dropped by the tick pass even when nothing else touches the block.</p>
 */
public final class RedstoneEmit471 {

    /** One powered place. {@code until < 0} means held (the continuous switch), else the end tick. */
    private static final class Entry {
        int power;
        long until;
    }

    private static final Map<String, Entry> EMITTERS = new ConcurrentHashMap<>();
    private static final int MAX_EMITTERS = 4096;

    private RedstoneEmit471() {}

    /** Cheap guard for the signal hooks: no emitters means no work at all on a normal world. */
    public static boolean any() {
        return !EMITTERS.isEmpty();
    }

    public static int count() {
        return EMITTERS.size();
    }

    private static String dim(ServerLevel level) {
        try {
            return String.valueOf(level.dimension().location());
        } catch (Throwable ignored) {
            return "?";
        }
    }

    public static String key(ServerLevel level, BlockPos pos) {
        return dim(level) + "|" + pos.getX() + "," + pos.getY() + "," + pos.getZ();
    }

    private static void notifyNeighbours(ServerLevel level, BlockPos pos) {
        try {
            BlockState state = level.getBlockState(pos);
            Block block = state == null ? null : state.getBlock();
            if (block == null) return;
            // The real owner of updateNeighborsAt is Level, so the call is made on that type.
            Level owner = level;
            owner.updateNeighborsAt(pos, block);
        } catch (Throwable failure) {
            BlockTrigger351.fail(failure);
        }
    }

    /**
     * The chain reached an emitting node: power the block (pulse) or flip it (continuous switch).
     *
     * @return true when the power of the block actually changed or was refreshed
     */
    public static boolean trigger(ServerLevel level, BlockPos pos, NpcDialogueGraph.Node node) {
        if (level == null || pos == null || node == null || level.isClientSide) return false;
        if (!RedstoneNode469.isEmit(node)) return false;
        String key = key(level, pos);
        long now = level.getGameTime();
        Entry e = EMITTERS.get(key);
        if (RedstoneNode469.isContinuous(node)) {
            // «Непрерывный»: a switch. On -> off, off -> on, and it holds until the next signal.
            if (e != null && e.power > 0) {
                EMITTERS.remove(key);
                notifyNeighbours(level, pos);
                return true;
            }
            if (EMITTERS.size() >= MAX_EMITTERS) EMITTERS.clear();
            Entry on = new Entry();
            on.power = RedstoneNode469.EMIT_POWER;
            on.until = -1L;
            EMITTERS.put(key, on);
            notifyNeighbours(level, pos);
            return true;
        }
        // «Импульс»: one second of power, restarted by every new signal.
        if (EMITTERS.size() >= MAX_EMITTERS) EMITTERS.clear();
        Entry pulse = e == null ? new Entry() : e;
        pulse.power = RedstoneNode469.EMIT_POWER;
        pulse.until = now + RedstoneNode469.EMIT_PULSE_TICKS;
        EMITTERS.put(key, pulse);
        notifyNeighbours(level, pos);
        return true;
    }

    /**
     * The power this place emits right now, or 0 when it is not an emitter. Called from the game's
     * signal reads, so it stays allocation-free and returns immediately on a world with no emitters.
     *
     * @param getter the {@code BlockGetter} the game handed to {@code BlockStateBase#getSignal}
     */
    public static int powerAt(Object getter, BlockPos pos) {
        if (EMITTERS.isEmpty() || pos == null) return 0;
        if (!(getter instanceof ServerLevel level)) return 0;
        Entry e = EMITTERS.get(key(level, pos));
        if (e == null) return 0;
        if (e.until >= 0L && level.getGameTime() >= e.until) return 0;
        return e.power;
    }

    /** True when this place is held on by the continuous switch (used by the card and by probes). */
    public static boolean isHeld(ServerLevel level, BlockPos pos) {
        if (level == null || pos == null) return false;
        Entry e = EMITTERS.get(key(level, pos));
        return e != null && e.power > 0 && e.until < 0L;
    }

    /** Drops an expired pulse and tells the neighbours. Called once per level per tick. */
    public static void tickLevel(ServerLevel level) {
        if (level == null || EMITTERS.isEmpty()) return;
        String prefix = dim(level) + "|";
        long now = level.getGameTime();
        Iterator<Map.Entry<String, Entry>> it = EMITTERS.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<String, Entry> row = it.next();
            String key = row.getKey();
            if (key == null || !key.startsWith(prefix)) continue;
            Entry e = row.getValue();
            if (e == null || e.until < 0L || now < e.until) continue;
            it.remove();
            BlockPos pos = parse(key.substring(prefix.length()));
            if (pos != null) notifyNeighbours(level, pos);
        }
    }

    /** Forgets one place (its graph or block went away) and lets the neighbours re-read it. */
    public static void clear(ServerLevel level, BlockPos pos) {
        if (level == null || pos == null) return;
        if (EMITTERS.remove(key(level, pos)) != null) notifyNeighbours(level, pos);
    }

    /** Test and cleanup hook: forget everything. */
    public static void clearAll() {
        EMITTERS.clear();
    }

    private static BlockPos parse(String xyz) {
        if (xyz == null) return null;
        String[] parts = xyz.split(",");
        if (parts.length != 3) return null;
        try {
            return new BlockPos(Integer.parseInt(parts[0]), Integer.parseInt(parts[1]),
                    Integer.parseInt(parts[2]));
        } catch (NumberFormatException ignored) {
            return null;
        }
    }
}
