package dev.settledlands.npc;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;

/**
 * Build 481: a cutscene can be played <b>relative to the block that triggered it</b>.
 *
 * <p><b>What a cutscene is today.</b> {@code CutsceneStorage} keeps a scene as a flat list of keyframes,
 * five doubles each: {@code x, y, z, yaw, pitch}. They are recorded straight off
 * {@code ServerPlayer.getEyePosition()} / {@code getYRot()} / {@code getXRot()}, so they are <b>absolute
 * world coordinates</b> - a scene is welded to the place it was recorded in. {@code CutsceneCamera.play}
 * hands that list to the client untouched and {@code CutsceneCameraClient} interpolates it. Move the
 * build, paste the same dungeon room somewhere else, or paste it turned, and the camera flies through
 * empty air where the room used to be.</p>
 *
 * <p><b>What the author asked for.</b> The scene should start relative to a block. Three choices were his:</p>
 * <ol>
 *   <li>the <b>anchor keyframe</b> - one keyframe the author marks in the studio - is the point that lands
 *       on the block. Not necessarily the first one: a scene may begin with a fly-in, and the block belongs
 *       in the middle of it;</li>
 *   <li>the scene <b>turns with the room</b>, both its positions and the direction it looks in, so a
 *       quarter-turned dungeon room gets a quarter-turned camera path;</li>
 *   <li>the offset from the block is stored <b>on the scene</b>, once, in the studio - every node that
 *       plays it plays it the same way.</li>
 * </ol>
 *
 * <p><b>How it is done.</b> The whole track is translated so the anchor keyframe sits at
 * {@code block + offset}, and every other keyframe keeps its recorded displacement from that anchor. Both
 * the offset and those displacements are turned by the room's own quarter turns, using the same rule the
 * room's blocks are turned by ({@link NpcGraphAnchorCore420#turn}); yaw turns with them, pitch never does.
 * Nothing about the recording is edited - the stored scene stays absolute, and the rebase happens on a
 * copy at the moment of playback. A scene with the flag off is returned untouched, byte for byte, so every
 * existing cutscene keeps playing exactly as before.</p>
 *
 * <p><b>Where the turn comes from.</b> A room's turn is known when the room is placed, not when a block is
 * clicked. Build 479 already stamps a graph's relative coordinates at that moment; this build also stamps
 * the turn onto each «Катсцена» node's {@code action} string ({@link #TURN_PREFIX}), which is a field every
 * node already carries and the graph already saves. So playback needs no lookup: the node knows its own
 * room's turn, and a graph that was never in a dungeon reports turn 0.</p>
 */
public final class CutsceneRelative481 {

    /** One keyframe is {@code x, y, z, yaw, pitch} - the layout CutsceneCamera records and the client reads. */
    public static final int KEY_LEN = 5;
    public static final int X = 0;
    public static final int Y = 1;
    public static final int Z = 2;
    public static final int YAW = 3;
    public static final int PITCH = 4;

    /**
     * The node field the room's turn travels in. A «Катсцена» node keeps its scene in {@code cutsceneName}
     * and leaves {@code action} empty, and {@code action} is written for every node by the graph's own
     * save - so it is a free, already-persisted carrier. The prefix is namespaced so it can never be
     * mistaken for a {@code trigger:} action, and build 479's coordinate turner ignores it.
     */
    public static final String TURN_PREFIX = "settledlands:cutscene_turn:";

    /** NBT keys of the per-scene settings block. */
    public static final String TAG = "Rel481";
    public static final String TAG_ON = "On";
    public static final String TAG_ANCHOR = "A";
    public static final String TAG_OFF_X = "Ox";
    public static final String TAG_OFF_Y = "Oy";
    public static final String TAG_OFF_Z = "Oz";

    /**
     * The default offset: the middle of the block, at a player's eye height. A scene left at the default
     * therefore opens with its anchor keyframe where a player standing on that block would be looking
     * from - not inside the block, which is what a bare (0,0,0) would give.
     */
    public static final double DEFAULT_OFF_X = 0.5D;
    public static final double DEFAULT_OFF_Y = 1.62D;
    public static final double DEFAULT_OFF_Z = 0.5D;

    /** A camera path further than this from its block is a mis-typed offset, not a scene. */
    public static final double MAX_OFFSET = 4096.0D;

    private CutsceneRelative481() {
    }

    // ---- the per-scene settings ---------------------------------------------

    /** What the author sets once per scene in the studio. Immutable, so a playback copy can never edit it. */
    public static final class Settings {
        public final boolean relative;
        public final int anchor;
        public final double offX;
        public final double offY;
        public final double offZ;

        public Settings(boolean relative, int anchor, double offX, double offY, double offZ) {
            this.relative = relative;
            this.anchor = Math.max(0, anchor);
            this.offX = clampOffset(offX);
            this.offY = clampOffset(offY);
            this.offZ = clampOffset(offZ);
        }

        public static Settings absolute() {
            return new Settings(false, 0, DEFAULT_OFF_X, DEFAULT_OFF_Y, DEFAULT_OFF_Z);
        }

        public Settings withRelative(boolean on) {
            return new Settings(on, anchor, offX, offY, offZ);
        }

        public Settings withAnchor(int index) {
            return new Settings(relative, index, offX, offY, offZ);
        }

        public Settings withOffset(double x, double y, double z) {
            return new Settings(relative, anchor, x, y, z);
        }

        public CompoundTag toTag() {
            CompoundTag tag = new CompoundTag();
            tag.putBoolean(TAG_ON, relative);
            tag.putInt(TAG_ANCHOR, anchor);
            tag.putDouble(TAG_OFF_X, offX);
            tag.putDouble(TAG_OFF_Y, offY);
            tag.putDouble(TAG_OFF_Z, offZ);
            return tag;
        }

        public static Settings fromTag(CompoundTag tag) {
            if (tag == null || tag.isEmpty()) return absolute();
            return new Settings(tag.getBoolean(TAG_ON), tag.getInt(TAG_ANCHOR),
                    tag.getDouble(TAG_OFF_X), tag.getDouble(TAG_OFF_Y), tag.getDouble(TAG_OFF_Z));
        }

        @Override
        public String toString() {
            return "rel=" + relative + " anchor=" + anchor
                    + " off=" + offX + "," + offY + "," + offZ;
        }
    }

    static double clampOffset(double v) {
        if (!Double.isFinite(v)) return 0.0D;
        if (v > MAX_OFFSET) return MAX_OFFSET;
        if (v < -MAX_OFFSET) return -MAX_OFFSET;
        return v;
    }

    /** Implemented by {@code CutsceneStorage} through {@code CutsceneStorageRelMixin481}. */
    public interface Host {
        CutsceneRelative481.Settings settledlands$rel481(String name);

        void settledlands$setRel481(String name, CutsceneRelative481.Settings settings);
    }

    /** The scene's settings, or the absolute default when the storage carries none. */
    public static Settings settingsOf(Object storage, String name) {
        if (storage instanceof Host host && name != null && !name.isEmpty()) {
            Settings found = host.settledlands$rel481(name);
            if (found != null) return found;
        }
        return Settings.absolute();
    }

    /** Stores the scene's settings. False when the storage does not carry them (an older jar). */
    public static boolean setSettings(Object storage, String name, Settings settings) {
        if (!(storage instanceof Host host) || name == null || name.isEmpty() || settings == null) {
            return false;
        }
        host.settledlands$setRel481(name, settings);
        return true;
    }

    // ---- the room's turn, carried on the node -------------------------------

    /** The turn a «Катсцена» node's action reports, or 0 when it carries none. */
    public static int turnOf(String action) {
        if (action == null) return 0;
        String s = action.trim();
        if (!s.toLowerCase(Locale.ROOT).startsWith(TURN_PREFIX)) return 0;
        try {
            return Integer.parseInt(s.substring(TURN_PREFIX.length()).trim()) & 7;
        } catch (NumberFormatException ignored) {
            return 0;
        }
    }

    /**
     * The same action with this turn stamped on it. A real {@code trigger:} action is never overwritten -
     * only an empty field or a previous stamp of ours is written, so this can be called on any node
     * without risking another subsystem's data.
     */
    public static String stampTurn(String action, int turn) {
        String s = action == null ? "" : action.trim();
        boolean ours = s.toLowerCase(Locale.ROOT).startsWith(TURN_PREFIX);
        if (!s.isEmpty() && !ours) return action;
        if ((turn & 7) == 0) return ours ? "" : action;
        return TURN_PREFIX + (turn & 7);
    }

    // ---- the rebase ---------------------------------------------------------

    /**
     * The track, moved so its anchor keyframe sits at {@code block + offset} and turned by the room's turn.
     *
     * <p>A new list of new arrays is returned: the stored scene is never edited, because the same scene may
     * be played next from a different block, at a different turn, or absolutely.</p>
     *
     * @param keys the recorded keyframes, five doubles each
     * @param settings the scene's settings; when {@code relative} is off the input is returned as-is
     * @param bx the block's corner, as the graph store knows it
     * @param turn the room's turn: {@code &3} quarter turns, {@code &4} mirror - the same encoding
     *             {@link NpcGraphAnchorCore420#turn} takes
     */
    public static List<double[]> rebase(List<double[]> keys, Settings settings,
            double bx, double by, double bz, int turn) {
        if (keys == null || keys.isEmpty() || settings == null || !settings.relative) return keys;
        int anchor = Math.max(0, Math.min(keys.size() - 1, settings.anchor));
        double[] origin = keys.get(anchor);
        if (origin == null || origin.length < KEY_LEN) return keys;

        double[] off = turnXZ(settings.offX, settings.offZ, turn);
        double baseX = bx + off[0];
        double baseY = by + settings.offY;
        double baseZ = bz + off[1];

        List<double[]> out = new ArrayList<double[]>(keys.size());
        for (double[] key : keys) {
            if (key == null || key.length < KEY_LEN) {
                // A short keyframe is not ours to repair; pass it through so the client sees the same
                // malformed input it would have seen without this build.
                out.add(key);
                continue;
            }
            double[] moved = new double[KEY_LEN];
            double[] d = turnXZ(key[X] - origin[X], key[Z] - origin[Z], turn);
            moved[X] = baseX + d[0];
            moved[Y] = baseY + (key[Y] - origin[Y]);
            moved[Z] = baseZ + d[1];
            moved[YAW] = turnYaw(key[YAW], turn);
            moved[PITCH] = key[PITCH];
            out.add(moved);
        }
        return out;
    }

    /**
     * The horizontal part of {@link NpcGraphAnchorCore420#turn}, on doubles. The integer rule is not
     * reused directly because a camera offset is fractional ({@code 0.5} centres it on a block) and
     * rounding it would move the camera by up to half a block. Probe481 pins this against the integer
     * rule for every turn and a grid of offsets, so the two can never drift apart.
     */
    public static double[] turnXZ(double x, double z, int turn) {
        if ((turn & 4) != 0) x = -x;
        for (int i = 0; i < (turn & 3); i++) {
            double nx = -z;
            z = x;
            x = nx;
        }
        return new double[] { x, z };
    }

    /**
     * Yaw follows the same turn. A quarter turn of {@code (x,z) -> (-z,x)} walks north -> east -> south ->
     * west, which is {@code +90} of yaw; a mirror across the YZ plane negates it. The mirror is applied
     * first, exactly as the integer rule applies it first. Pitch is a look up/down and never turns.
     */
    public static double turnYaw(double yaw, int turn) {
        double out = (turn & 4) != 0 ? -yaw : yaw;
        out += 90.0D * (turn & 3);
        return out;
    }

    // ---- the playback context -----------------------------------------------

    /** Where the block is and how its room is turned, for the duration of one play call. */
    public static final class Context {
        public final double x;
        public final double y;
        public final double z;
        public final int turn;

        public Context(double x, double y, double z, int turn) {
            this.x = x;
            this.y = y;
            this.z = z;
            this.turn = turn & 7;
        }
    }

    /**
     * Set only around a play call made by a block. A ThreadLocal rather than a plain static so a second
     * server thread (or a nested play) can never read another block's position; the previous value is
     * restored, not cleared, so a nested call is safe.
     */
    private static final ThreadLocal<Context> CONTEXT = new ThreadLocal<Context>();

    /** True while a block's play call is on the stack. */
    public static boolean inBlockContext() {
        return CONTEXT.get() != null;
    }

    /**
     * Plays a scene as this block sees it. The stock {@code CutsceneCamera.play} does all the session
     * bookkeeping - return position, camera mode, the playing flag - and the storage mixin rebases the
     * keyframes it reads while this context is set. Nothing about the session is duplicated here.
     */
    public static boolean playFromBlock(ServerPlayer player, String name,
            int x, int y, int z, int turn) {
        Context previous = CONTEXT.get();
        CONTEXT.set(new Context(x, y, z, turn));
        try {
            return CutsceneCamera.play(player, name);
        } finally {
            CONTEXT.set(previous);
        }
    }

    /**
     * Called by the storage mixin from inside {@code CutsceneCamera.play}. Outside a block context, or for
     * a scene whose flag is off, the recorded list is returned unchanged.
     */
    public static List<double[]> rebasedForContext(Object storage, String name, List<double[]> keys) {
        Context ctx = CONTEXT.get();
        if (ctx == null) return keys;
        Settings settings = settingsOf(storage, name);
        if (!settings.relative) return keys;
        return rebase(keys, settings, ctx.x, ctx.y, ctx.z, ctx.turn);
    }
}
