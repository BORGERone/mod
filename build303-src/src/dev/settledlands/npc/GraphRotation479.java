package dev.settledlands.npc;

import java.util.Locale;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;

/**
 * Build 479: a graph's relative coordinates turn with the room that carries it.
 *
 * <p><b>The bug.</b> A dungeon room is placed with a rotation of 0..3 quarter turns. Every block of the
 * room is turned ({@code DungeonGenerator427.rotX}), every block entity is moved to its turned cell, and
 * an anchor's graph list is materialised at turned offsets ({@link NpcGraphAnchorCore420#turn}). But the
 * <i>contents</i> of a graph travelled unchanged. A Create Block node holds its target as text -
 * {@code trigger:createblock:minecraft:air||~|~1|~-5|replace} - and {@code ~-5} means "five blocks north
 * of the block that carries this graph". Turn the room a quarter turn and the carrier moves, while the
 * five blocks still point north: the ladder, the doorway and the hidden passage are built on the wrong
 * side of the room, in the wall or in the corridor outside it.</p>
 *
 * <p><b>The fix.</b> The offset inside the action is turned by the same rule the room itself is turned
 * by, once, at the moment the graph is written into its new home. Both roads a graph takes into a dungeon
 * are covered: the anchor's packed list ({@link NpcGraphAnchorCore420#materialize}) and a block entity's
 * own bag inside the room template ({@code DungeonTemplate425.placeBlockEntitiesAndEntities}). After that
 * the graph is ordinary world data again and nothing at run time needs to know about rotation.</p>
 *
 * <p><b>Why the original is never touched.</b> The anchor keeps its list for the next paste, which may be
 * turned differently or not at all. So the anchor road works on a {@link CompoundTag#copy()} and only the
 * room's own block-entity tag - already a private copy about to be loaded - is edited in place.</p>
 *
 * <p><b>What turns and what does not.</b> Only relative coordinates ({@code ~}, {@code ~n}) turn: they are
 * an offset from the carrier, so they mean the same thing in every room. An absolute coordinate is a place
 * in the world and is left alone; a pair where one axis is absolute and the other relative is left alone
 * as a whole, because half a turn would be worse than none. Height is never turned. A block's own
 * {@code facing}/{@code axis}/{@code rotation} property turns with the room, so a ladder that faced the
 * room's wall keeps facing it.</p>
 */
public final class GraphRotation479 {

    /** The graph's node list and the field a Create Block / Spawner node keeps its text in. */
    public static final String NODES = "Nodes";
    public static final String ACTION = "Action";

    /** NBT type ids: 10 = compound, 9 = list. */
    private static final int TAG_COMPOUND = 10;

    /**
     * The two keys a graph lives under in a block entity's bag. Written as literals on purpose: this class
     * is reached from {@link NpcGraphAnchorCore420}, which is deliberately free of every other subsystem so
     * it can be exercised on its own (tools/anchor_check.py runs it with nothing but stubs). Importing
     * TrialGraph446 or ChestGraph396 here would drag the whole trial and chest machinery behind the anchor
     * core. The values are part of the on-disk format and cannot change without breaking existing worlds;
     * Probe479 pins both literals to {@code TrialGraph446.BE_GRAPH_TAG} and
     * {@code ChestGraph396.BE_GRAPH_TAG} so a rename anywhere fails the gate instead of silently missing
     * every graph.
     */
    public static final String TRIAL_GRAPH_TAG = "SettledLandsTrialGraph";
    public static final String CHEST_GRAPH_TAG = "SettledLandsChestGraph";

    /**
     * Build 481: a «Катсцена» node also needs to know its room's turn, because a scene anchored to the
     * block has to turn with it. The turn is stamped into the node's own {@code action} field, which a
     * cutscene node leaves empty and the graph already saves for every node.
     *
     * <p>{@code Type} and the cutscene type number are literals for the same reason the two graph tags
     * above are: this class stays free of {@code NpcDialogueGraph} so the anchor probe can run it with
     * nothing but stubs. Probe481 pins both against {@code NpcDialogueGraph.CUTSCENE} and the tag names,
     * so a rename anywhere fails the gate instead of silently missing every cutscene.</p>
     */
    public static final String TYPE = "Type";
    public static final int CUTSCENE_TYPE = 14;
    public static final String CUTSCENE_TURN_PREFIX = "settledlands:cutscene_turn:";

    private static final String[] CREATE_PREFIXES = { "trigger:createblock:", "createblock:" };
    private static final String[] SPAWNER_PREFIXES = { "trigger:spawner:", "spawner:" };

    /** Both node kinds keep the dimension at 1 and the three coordinates at 2, 3, 4. */
    private static final int FIELD_X = 2;
    private static final int FIELD_Y = 3;
    private static final int FIELD_Z = 4;
    private static final int MIN_FIELDS = 5;

    private GraphRotation479() {
    }

    /** True when this turn would change nothing - the cheap way out of every call. */
    public static boolean isIdentity(int turn) {
        return (turn & 7) == 0;
    }

    /**
     * The same graph with its relative coordinates turned, as a <b>copy</b>. The caller's tag is never
     * edited: an anchor's list has to survive for the next paste, at whatever turn that one uses.
     */
    public static CompoundTag rotatedGraph(CompoundTag graph, int turn) {
        if (graph == null || graph.isEmpty() || isIdentity(turn)) return graph;
        CompoundTag copy = graph.copy();
        rotateInPlace(copy, turn);
        return copy;
    }

    /**
     * Turns every Create Block / Spawner node of this graph in place.
     *
     * @return how many node actions were rewritten
     */
    public static int rotateInPlace(CompoundTag graph, int turn) {
        if (graph == null || isIdentity(turn)) return 0;
        if (!graph.contains(NODES, 9)) return 0;
        ListTag nodes = graph.getList(NODES, TAG_COMPOUND);
        if (nodes == null || nodes.isEmpty()) return 0;
        int changed = 0;
        for (int i = 0; i < nodes.size(); i++) {
            CompoundTag node = nodes.getCompound(i);
            if (node == null) continue;
            // Build 481: a cutscene node has no coordinates to turn - it carries the room's turn instead,
            // so the scene it names can be anchored to this block and turned with the room at playback.
            if (node.getInt(TYPE) == CUTSCENE_TYPE) {
                String was = node.getString(ACTION);
                String stamped = stampCutsceneTurn(was, turn);
                if (stamped != null && !stamped.equals(was)) {
                    node.putString(ACTION, stamped);
                    changed++;
                }
                continue;
            }
            if (!node.contains(ACTION)) continue;
            String action = node.getString(ACTION);
            String turned = rotateAction(action, turn);
            if (turned == null || turned.equals(action)) continue;
            node.putString(ACTION, turned);
            changed++;
        }
        return changed;
    }

    /**
     * Turns the graphs a block entity carries in its own bag. The template's tag holds them under
     * {@code NeoForgeData} (1.21), {@code ForgeData} (older exports) or at the root, and the same bag is
     * what the dungeon's chest import and the periodic embedded-graph sync both read - so turning it here
     * turns the world store, the block entity and every later blueprint copy of it at once.
     *
     * @return how many node actions were rewritten
     */
    public static int rotateBeTag(CompoundTag beTag, int turn) {
        if (beTag == null || isIdentity(turn)) return 0;
        int changed = rotateHolder(beTag, turn);
        changed += rotateHolder(beTag.getCompound("NeoForgeData"), turn);
        changed += rotateHolder(beTag.getCompound("ForgeData"), turn);
        return changed;
    }

    private static int rotateHolder(CompoundTag holder, int turn) {
        if (holder == null || holder.isEmpty()) return 0;
        int changed = 0;
        if (holder.contains(TRIAL_GRAPH_TAG, TAG_COMPOUND)) {
            changed += rotateInPlace(holder.getCompound(TRIAL_GRAPH_TAG), turn);
        }
        if (holder.contains(CHEST_GRAPH_TAG, TAG_COMPOUND)) {
            changed += rotateInPlace(holder.getCompound(CHEST_GRAPH_TAG), turn);
        }
        return changed;
    }

    /**
     * One node action, turned. Returns the same string when there is nothing to turn, so a caller can
     * tell a real rewrite from a no-op by comparison.
     *
     * <p>The body is split on every {@code |} and joined again, which is lossless even for the spawner
     * node whose trailing config JSON may itself contain {@code |}.</p>
     */
    public static String rotateAction(String action, int turn) {
        if (action == null || isIdentity(turn)) return action;
        String trimmed = action.trim();
        if (trimmed.isEmpty()) return action;
        String lower = trimmed.toLowerCase(Locale.ROOT);
        String prefix = null;
        for (String candidate : CREATE_PREFIXES) {
            if (lower.startsWith(candidate)) {
                prefix = trimmed.substring(0, candidate.length());
                break;
            }
        }
        if (prefix == null) {
            for (String candidate : SPAWNER_PREFIXES) {
                if (lower.startsWith(candidate)) {
                    prefix = trimmed.substring(0, candidate.length());
                    break;
                }
            }
        }
        if (prefix == null) return action;

        String body = trimmed.substring(prefix.length());
        String[] parts = body.split("\\|", -1);
        if (parts.length < MIN_FIELDS) return action;

        String block = rotateBlockSpec(parts[0], turn);
        String[] coords = rotateCoords(parts[FIELD_X], parts[FIELD_Y], parts[FIELD_Z], turn);
        if (block.equals(parts[0]) && coords[0].equals(parts[FIELD_X])
                && coords[1].equals(parts[FIELD_Y]) && coords[2].equals(parts[FIELD_Z])) {
            return action;
        }
        parts[0] = block;
        parts[FIELD_X] = coords[0];
        parts[FIELD_Y] = coords[1];
        parts[FIELD_Z] = coords[2];
        // The tail (mode, flags, config JSON) is rejoined untouched.
        return prefix + String.join("|", parts);
    }

    /**
     * Build 481: the turn stamp for a cutscene node. Only an empty action or a previous stamp of ours is
     * written, so a node that somehow carries a real action is left alone. Mirrors
     * {@code CutsceneRelative481.stampTurn} exactly; Probe481 runs both over the same inputs and requires
     * the same answers, so the writer and the reader can never disagree.
     */
    public static String stampCutsceneTurn(String action, int turn) {
        String s = action == null ? "" : action.trim();
        boolean ours = s.toLowerCase(Locale.ROOT).startsWith(CUTSCENE_TURN_PREFIX);
        if (!s.isEmpty() && !ours) return action;
        if ((turn & 7) == 0) return ours ? "" : action;
        return CUTSCENE_TURN_PREFIX + (turn & 7);
    }

    /**
     * The three coordinate fields, turned together. Both horizontal fields must be relative for a turn to
     * mean anything; height is returned unchanged.
     */
    public static String[] rotateCoords(String rx, String ry, String rz, int turn) {
        String[] out = new String[] { rx, ry, rz };
        if (isIdentity(turn)) return out;
        Integer dx = relativeOffset(rx);
        Integer dz = relativeOffset(rz);
        if (dx == null || dz == null) return out;
        int[] turned = NpcGraphAnchorCore420.turn(
                new int[] { dx.intValue(), 0, dz.intValue() }, turn);
        out[0] = relativeText(turned[0]);
        out[2] = relativeText(turned[2]);
        return out;
    }

    /**
     * The block-cell offset a relative coordinate means, or {@code null} when it is an absolute world
     * coordinate. The offset is floored exactly as {@code CreateBlockNode461.resolveCoord} floors it, so
     * {@code ~0.5} turns as the cell it really selects ({@code ~0}) and not as {@code ~-1}.
     */
    static Integer relativeOffset(String raw) {
        if (raw == null) return Integer.valueOf(0);
        String s = raw.trim();
        if (s.isEmpty() || "~".equals(s)) return Integer.valueOf(0);
        if (!s.startsWith("~")) return null;
        String off = s.substring(1).trim();
        if (off.isEmpty()) return Integer.valueOf(0);
        try {
            double d = Double.parseDouble(off);
            if (!Double.isFinite(d)) return Integer.valueOf(0);
            return Integer.valueOf((int) Math.floor(d));
        } catch (NumberFormatException ignored) {
            return Integer.valueOf(0);
        }
    }

    static String relativeText(int offset) {
        return offset == 0 ? "~" : "~" + offset;
    }

    // ---- the block's own direction ------------------------------------------

    /**
     * A block spec's horizontal properties turn with the room: a ladder that faced the room's wall keeps
     * facing it after the turn. Only the direction is rewritten - a stair's {@code shape} is a corner
     * relative to its own facing, so it is already correct once the facing turns.
     */
    static String rotateBlockSpec(String spec, int turn) {
        if (spec == null || isIdentity(turn)) return spec;
        int open = spec.indexOf('[');
        int close = spec.lastIndexOf(']');
        if (open < 0 || close <= open) return spec;
        String id = spec.substring(0, open);
        String inner = spec.substring(open + 1, close);
        if (inner.trim().isEmpty()) return spec;
        String[] pairs = inner.split(",", -1);
        boolean changed = false;
        for (int i = 0; i < pairs.length; i++) {
            int eq = pairs[i].indexOf('=');
            if (eq <= 0) continue;
            String key = pairs[i].substring(0, eq).trim();
            String value = pairs[i].substring(eq + 1).trim();
            String turned = rotateProperty(key, value, turn);
            if (turned == null || turned.equals(value)) continue;
            pairs[i] = key + "=" + turned;
            changed = true;
        }
        if (!changed) return spec;
        return id + "[" + String.join(",", pairs) + "]";
    }

    /** The turned value of one blockstate property, or {@code null} when the property is not a direction. */
    static String rotateProperty(String key, String value, int turn) {
        if (key == null || value == null || isIdentity(turn)) return null;
        String low = key.toLowerCase(Locale.ROOT);
        String val = value.toLowerCase(Locale.ROOT);
        int quarters = turn & 3;
        if ("facing".equals(low) || "horizontal_facing".equals(low)) {
            int at = compassIndex(val);
            if (at < 0) return null; // up / down do not turn
            return COMPASS[(at + quarters) & 3];
        }
        if ("axis".equals(low) || "horizontal_axis".equals(low)) {
            if (quarters == 0) return null;
            if ((quarters & 1) == 0) return null; // a half turn leaves an axis where it was
            if ("x".equals(val)) return "z";
            if ("z".equals(val)) return "x";
            return null; // y is vertical
        }
        if ("rotation".equals(low)) {
            // Signs and banners: 0 = south, 4 = west, 8 = north, 12 = east - one quarter turn is +4.
            try {
                int at = Integer.parseInt(val);
                if (at < 0 || at > 15) return null;
                return Integer.toString((at + 4 * quarters) & 15);
            } catch (NumberFormatException ignored) {
                return null;
            }
        }
        return null;
    }

    /** north -> east -> south -> west, the same cycle a quarter turn of {@code (x,z) -> (-z,x)} walks. */
    private static final String[] COMPASS = { "north", "east", "south", "west" };

    private static int compassIndex(String value) {
        for (int i = 0; i < COMPASS.length; i++) {
            if (COMPASS[i].equals(value)) return i;
        }
        return -1;
    }
}
