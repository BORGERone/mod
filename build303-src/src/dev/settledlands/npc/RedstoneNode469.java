package dev.settledlands.npc;

import java.util.Locale;

/**
 * Build 469: the «Редстоун сигнал» ("Redstone signal") event node, offered by every block graph
 * (block, door, chest and trial spawner). It is stored inside stock {@link NpcDialogueGraph#TRIGGER}
 * ({@code type == 2}, {@code special == 0}) with the action
 * {@code "trigger:redstone:<mode>"}, the same carrier the «Создать блок» node of build 461 uses, so
 * it saves, loads, copies and undoes with the stock graph and needs no new NBT tag.
 *
 * <p>The node is a <b>source</b>, not a step: {@link RadiusPass354} reads the redstone power reaching
 * the block and fires the chain at {@code next}. Its action string is configuration only and is never
 * run as a command ({@link BlockTrigger351} skips it).</p>
 *
 * <p>Two modes, chosen in the inspector dropdown:</p>
 * <ul>
 *   <li>{@link #MODE_PULSE} — «импульс»: fires once on the rising edge, when the power goes from 0 to
 *       positive, and does not fire again until the signal has dropped back to 0;</li>
 *   <li>{@link #MODE_CONTINUOUS} — «непрерывный»: keeps firing every
 *       {@link #CONTINUOUS_PERIOD_TICKS} ticks for as long as the block is powered.</li>
 * </ul>
 */
public final class RedstoneNode469 {

    public static final String ACTION_PREFIX = "trigger:redstone:";
    public static final String STRIPPED_PREFIX = "redstone:";

    public static final String MODE_PULSE = "pulse";
    public static final String MODE_CONTINUOUS = "continuous";
    public static final String DEFAULT_MODE = MODE_PULSE;

    public static final String[] MODES = { MODE_PULSE, MODE_CONTINUOUS };

    public static final String DEFAULT_ACTION = ACTION_PREFIX + DEFAULT_MODE;

    /**
     * Build 471: which way the node faces. «принимающий» ({@link #DIR_RECEIVE}) is the build-469
     * behaviour - the block listens for redstone and fires the chain. «отдающий» ({@link #DIR_EMIT})
     * turns the node into a step: when the chain reaches it, the <b>block itself</b> starts emitting
     * redstone power {@link #EMIT_POWER}.
     *
     * <p>The direction rides in the same action string, after a {@code |}, so it saves, loads, copies
     * and undoes with the stock graph and needs no new NBT tag. A payload without the separator is a
     * receiving node, which is exactly what every build-469 save holds.</p>
     */
    public static final String DIR_RECEIVE = "receive";
    public static final String DIR_EMIT = "emit";
    public static final String DEFAULT_DIRECTION = DIR_RECEIVE;

    public static final String[] DIRECTIONS = { DIR_RECEIVE, DIR_EMIT };

    /** «отдающий» powers the block at full strength, like a redstone block. */
    public static final int EMIT_POWER = 15;
    /** «отдающий» + «импульс» holds the power for one second, then lets go. */
    public static final int EMIT_PULSE_TICKS = 20;

    public static final String DIRECTION_LABEL_KEY = "gui.settledlands.redstone.dir_label";

    /** «непрерывный» repeats once a second while the signal stays on. */
    public static final int CONTINUOUS_PERIOD_TICKS = 20;

    /** Red card, white output port - the colour the author asked for. */
    public static final int ACCENT_COLOR = 0xFFE0393E;

    public static final String MENU_LABEL_KEY = "gui.settledlands.redstone.menu";
    public static final String TITLE_KEY = "gui.settledlands.redstone.title";
    public static final String MODE_LABEL_KEY = "gui.settledlands.redstone.mode_label";

    private RedstoneNode469() {}

    // ---- identity -----------------------------------------------------------

    public static boolean isRedstoneAction(String action) {
        if (action == null) return false;
        String a = action.trim().toLowerCase(Locale.ROOT);
        return a.startsWith(ACTION_PREFIX) || a.startsWith(STRIPPED_PREFIX);
    }

    public static boolean isRedstoneNode(NpcDialogueGraph.Node node) {
        return node != null
                && node.type == NpcDialogueGraph.TRIGGER
                && node.special == 0
                && isRedstoneAction(node.action);
    }

    public static void applyDefaults(NpcDialogueGraph.Node node) {
        if (node == null) return;
        node.type = NpcDialogueGraph.TRIGGER;
        node.special = 0;
        node.next = -1;
        node.text = "";
        node.action = DEFAULT_ACTION;
    }

    // ---- mode ---------------------------------------------------------------

    public static String normalizeMode(String mode) {
        if (mode == null) return DEFAULT_MODE;
        String m = mode.trim().toLowerCase(Locale.ROOT);
        for (String known : MODES) {
            if (known.equals(m)) return known;
        }
        return DEFAULT_MODE;
    }

    /** The mode stored on the node; an unreadable payload reads as the default «импульс». */
    public static String mode(NpcDialogueGraph.Node node) {
        if (node == null || node.action == null) return DEFAULT_MODE;
        String a = node.action.trim().toLowerCase(Locale.ROOT);
        String rest;
        if (a.startsWith(ACTION_PREFIX)) rest = a.substring(ACTION_PREFIX.length());
        else if (a.startsWith(STRIPPED_PREFIX)) rest = a.substring(STRIPPED_PREFIX.length());
        else return DEFAULT_MODE;
        int bar = rest.indexOf('|');
        return normalizeMode(bar >= 0 ? rest.substring(0, bar) : rest);
    }

    public static void setMode(NpcDialogueGraph.Node node, String mode) {
        if (node == null) return;
        // A receiving node keeps the bare build-469 payload, so old saves and old probes read alike.
        node.action = ACTION_PREFIX + normalizeMode(mode) + suffix(direction(node));
    }

    // ---- direction (Build 471) ----------------------------------------------

    public static String normalizeDirection(String dir) {
        if (dir == null) return DEFAULT_DIRECTION;
        String d = dir.trim().toLowerCase(Locale.ROOT);
        for (String known : DIRECTIONS) {
            if (known.equals(d)) return known;
        }
        return DEFAULT_DIRECTION;
    }

    private static String suffix(String dir) {
        return DIR_EMIT.equals(normalizeDirection(dir)) ? "|" + DIR_EMIT : "";
    }

    /** The direction stored on the node; a payload without a {@code |} is «принимающий». */
    public static String direction(NpcDialogueGraph.Node node) {
        if (node == null || node.action == null) return DEFAULT_DIRECTION;
        String a = node.action.trim().toLowerCase(Locale.ROOT);
        String rest;
        if (a.startsWith(ACTION_PREFIX)) rest = a.substring(ACTION_PREFIX.length());
        else if (a.startsWith(STRIPPED_PREFIX)) rest = a.substring(STRIPPED_PREFIX.length());
        else return DEFAULT_DIRECTION;
        int bar = rest.indexOf('|');
        return bar < 0 ? DEFAULT_DIRECTION : normalizeDirection(rest.substring(bar + 1));
    }

    public static void setDirection(NpcDialogueGraph.Node node, String dir) {
        if (node == null) return;
        node.action = ACTION_PREFIX + mode(node) + suffix(dir);
    }

    /** True when the block emits power instead of listening for it. */
    public static boolean isEmit(NpcDialogueGraph.Node node) {
        return DIR_EMIT.equals(direction(node));
    }

    public static int directionIndex(String dir) {
        String d = normalizeDirection(dir);
        for (int i = 0; i < DIRECTIONS.length; i++) {
            if (DIRECTIONS[i].equals(d)) return i;
        }
        return 0;
    }

    public static String directionByIndex(int index) {
        return index >= 0 && index < DIRECTIONS.length ? DIRECTIONS[index] : DEFAULT_DIRECTION;
    }

    public static String directionKey(String dir) {
        return "gui.settledlands.redstone.dir_" + normalizeDirection(dir);
    }

    /** The hover hint of one direction, shown on the dropdown row rather than as a static label. */
    public static String directionHintKey(String dir) {
        return "gui.settledlands.redstone.dirhint_" + normalizeDirection(dir);
    }

    /** The hover hint of one mode. */
    public static String modeHintKey(String mode) {
        return "gui.settledlands.redstone.hint_" + normalizeMode(mode);
    }

    public static boolean isContinuous(NpcDialogueGraph.Node node) {
        return MODE_CONTINUOUS.equals(mode(node));
    }

    public static int modeIndex(String mode) {
        String m = normalizeMode(mode);
        for (int i = 0; i < MODES.length; i++) {
            if (MODES[i].equals(m)) return i;
        }
        return 0;
    }

    public static String modeByIndex(int index) {
        return index >= 0 && index < MODES.length ? MODES[index] : DEFAULT_MODE;
    }

    public static String modeKey(String mode) {
        return "gui.settledlands.redstone.mode_" + normalizeMode(mode);
    }

    /**
     * True when a node of this graph is a redstone source, so the tick pass can skip the power read
     * for the overwhelming majority of graphs that hold none.
     */
    public static boolean hasRedstoneNode(NpcDialogueGraph graph) {
        if (graph == null || graph.nodes == null) return false;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (isRedstoneNode(node)) return true;
        }
        return false;
    }

    /**
     * Build 471: true when a node of this graph <b>listens</b> for redstone. An «отдающий» node is a
     * step the chain walks into, not a source the tick pass polls, so the power read is skipped for
     * graphs that only emit.
     */
    public static boolean hasReceivingNode(NpcDialogueGraph graph) {
        if (graph == null || graph.nodes == null) return false;
        for (NpcDialogueGraph.Node node : graph.nodes.values()) {
            if (isRedstoneNode(node) && !isEmit(node)) return true;
        }
        return false;
    }
}
