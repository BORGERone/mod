package dev.settledlands.npc;

import java.util.Locale;

/**
 * Build 461: Cross-graph «Создать блок» ("Create Block") trigger node storing its configuration
 * inside {@link NpcDialogueGraph#TRIGGER} ({@code type == 2}, {@code special == 0}) using:
 * {@code "trigger:createblock:<blockSpec>|<dimension>|<rx>|<ry>|<rz>|<mode>"}.
 *
 * <p>Supports {@code %var%} / {@code %value%} / {@code %<varName>%} placeholders across all fields,
 * relative {@code ~offset} coordinates anchored at the active execution origin (block/door/chest/trial
 * spawner, NPC, or wired blue entity source), optional {@code [prop=val,...]} blockstate properties,
 * and three placement modes ({@code replace}, {@code keep}, {@code destroy}).</p>
 */
public final class CreateBlockNode461 {

    public static final String ACTION_PREFIX = "trigger:createblock:";
    public static final String STRIPPED_PREFIX = "createblock:";

    public static final String DEFAULT_BLOCK = "minecraft:stone";
    public static final String DEFAULT_DIMENSION = "";
    public static final String DEFAULT_X = "~";
    public static final String DEFAULT_Y = "~1";
    public static final String DEFAULT_Z = "~";

    public static final String MODE_REPLACE = "replace";
    public static final String MODE_KEEP = "keep";
    public static final String MODE_DESTROY = "destroy";
    public static final String DEFAULT_MODE = MODE_REPLACE;

    public static final String[] MODES = { MODE_REPLACE, MODE_KEEP, MODE_DESTROY };

    public static final String DEFAULT_ACTION =
            ACTION_PREFIX + DEFAULT_BLOCK + "|" + DEFAULT_DIMENSION
                    + "|" + DEFAULT_X + "|" + DEFAULT_Y + "|" + DEFAULT_Z + "|" + DEFAULT_MODE;

    /** Context menu row in NPC / common graphs (row 19 is Variable, row 20 is Create Block). */
    public static final int MENU_ROW = 20;
    public static final int NPC_VISIBLE_ROWS = VarDataNode453.NPC_VISIBLE_ROWS;
    public static final int NPC_MENU_ITEMS = VarDataNode453.NPC_MENU_ITEMS;
    public static final int NPC_MAX_SCROLL = VarDataNode453.NPC_MAX_SCROLL;

    /** Distinct bright jade-mint accent color (unmistakable vs cyan Teleport & teal Spawner). */
    public static final int ACCENT_COLOR = 0xFF66E384; // -10034300

    public static final String MENU_LABEL_KEY = "gui.settledlands.createblock.menu";
    public static final String TITLE_KEY = "gui.settledlands.createblock.title";

    public static final int MAX_BLOCK_LEN = 220;
    public static final int MAX_COORD_LEN = 64;

    public static final class Parsed {
        public final String blockSpec;
        public final String dimension;
        public final String rx;
        public final String ry;
        public final String rz;
        public final String mode;

        public Parsed(String blockSpec, String dimension, String rx, String ry, String rz, String mode) {
            this.blockSpec = cleanBlockSpec(blockSpec);
            this.dimension = sanitizeField(dimension);
            this.rx = cleanCoord(rx, DEFAULT_X);
            this.ry = cleanCoord(ry, DEFAULT_Y);
            this.rz = cleanCoord(rz, DEFAULT_Z);
            this.mode = normalizeMode(mode);
        }

        public String baseBlockId() {
            int br = blockSpec.indexOf('[');
            String raw = (br >= 0 ? blockSpec.substring(0, br) : blockSpec).trim();
            return raw;
        }

        public String propertySpec() {
            int br = blockSpec.indexOf('[');
            if (br < 0) return "";
            int close = blockSpec.lastIndexOf(']');
            if (close <= br) return "";
            return blockSpec.substring(br + 1, close).trim();
        }

        public boolean hasProperties() {
            return !propertySpec().isEmpty();
        }

        public int resolveX(int originX) {
            return resolveCoord(rx, originX);
        }

        public int resolveY(int originY) {
            return resolveCoord(ry, originY);
        }

        public int resolveZ(int originZ) {
            return resolveCoord(rz, originZ);
        }
    }

    private CreateBlockNode461() {}

    public static boolean isCreateBlockAction(String action) {
        if (action == null) return false;
        return action.trim().toLowerCase(Locale.ROOT).startsWith(ACTION_PREFIX);
    }

    public static boolean isStrippedCreateBlockAction(String action) {
        if (action == null) return false;
        return action.trim().toLowerCase(Locale.ROOT).startsWith(STRIPPED_PREFIX);
    }

    public static boolean isCreateBlockNode(NpcDialogueGraph.Node node) {
        return node != null
                && node.type == NpcDialogueGraph.TRIGGER
                && node.special == 0
                && isCreateBlockAction(node.action);
    }

    public static void applyDefaults(NpcDialogueGraph.Node node) {
        if (node == null) return;
        node.action = DEFAULT_ACTION;
    }

    public static Parsed parse(String action) {
        if (action == null) return null;
        String trimmed = action.trim();
        String lower = trimmed.toLowerCase(Locale.ROOT);
        String body;
        if (lower.startsWith(ACTION_PREFIX)) {
            body = trimmed.substring(ACTION_PREFIX.length());
        } else if (lower.startsWith(STRIPPED_PREFIX)) {
            body = trimmed.substring(STRIPPED_PREFIX.length());
        } else {
            return null;
        }
        String[] parts = body.split("\\|", -1);
        String block = parts.length > 0 ? parts[0].trim() : DEFAULT_BLOCK;
        if (block.isEmpty()) block = DEFAULT_BLOCK;
        String dim = parts.length > 1 ? parts[1].trim() : DEFAULT_DIMENSION;
        String rx = parts.length > 2 ? parts[2].trim() : DEFAULT_X;
        String ry = parts.length > 3 ? parts[3].trim() : DEFAULT_Y;
        String rz = parts.length > 4 ? parts[4].trim() : DEFAULT_Z;
        String mode = parts.length > 5 ? parts[5].trim() : DEFAULT_MODE;
        return new Parsed(block, dim, rx, ry, rz, mode);
    }

    public static Parsed parsedOrDefault(NpcDialogueGraph.Node node) {
        if (node == null) {
            return new Parsed(DEFAULT_BLOCK, DEFAULT_DIMENSION, DEFAULT_X, DEFAULT_Y, DEFAULT_Z, DEFAULT_MODE);
        }
        Parsed p = parse(node.action);
        return p != null
                ? p
                : new Parsed(DEFAULT_BLOCK, DEFAULT_DIMENSION, DEFAULT_X, DEFAULT_Y, DEFAULT_Z, DEFAULT_MODE);
    }

    public static String encode(String blockSpec, String dimension, String rx, String ry, String rz,
            String mode) {
        String blk = cleanBlockSpec(blockSpec);
        String dim = sanitizeField(dimension);
        String sx = sanitizeField(rx);
        String sy = sanitizeField(ry);
        String sz = sanitizeField(rz);
        String sm = normalizeMode(mode);
        return ACTION_PREFIX + blk + "|" + dim + "|" + sx + "|" + sy + "|" + sz + "|" + sm;
    }

    public static void write(NpcDialogueGraph.Node node, String blockSpec, String dimension,
            String rx, String ry, String rz, String mode) {
        if (node == null) return;
        node.action = encode(blockSpec, dimension, rx, ry, rz, mode);
    }

    public static void setBlockSpec(NpcDialogueGraph.Node node, String blockSpec) {
        Parsed p = parsedOrDefault(node);
        write(node, blockSpec, p.dimension, p.rx, p.ry, p.rz, p.mode);
    }

    public static void setDimension(NpcDialogueGraph.Node node, String dimension) {
        Parsed p = parsedOrDefault(node);
        write(node, p.blockSpec, dimension, p.rx, p.ry, p.rz, p.mode);
    }

    public static void setX(NpcDialogueGraph.Node node, String rx) {
        Parsed p = parsedOrDefault(node);
        if (node == null) return;
        node.action = ACTION_PREFIX + p.blockSpec + "|" + p.dimension + "|"
                + sanitizeField(rx) + "|" + p.ry + "|" + p.rz + "|" + p.mode;
    }

    public static void setY(NpcDialogueGraph.Node node, String ry) {
        Parsed p = parsedOrDefault(node);
        if (node == null) return;
        node.action = ACTION_PREFIX + p.blockSpec + "|" + p.dimension + "|"
                + p.rx + "|" + sanitizeField(ry) + "|" + p.rz + "|" + p.mode;
    }

    public static void setZ(NpcDialogueGraph.Node node, String rz) {
        Parsed p = parsedOrDefault(node);
        if (node == null) return;
        node.action = ACTION_PREFIX + p.blockSpec + "|" + p.dimension + "|"
                + p.rx + "|" + p.ry + "|" + sanitizeField(rz) + "|" + p.mode;
    }

    public static void setMode(NpcDialogueGraph.Node node, String mode) {
        Parsed p = parsedOrDefault(node);
        write(node, p.blockSpec, p.dimension, p.rx, p.ry, p.rz, mode);
    }

    public static void resetCoords(NpcDialogueGraph.Node node) {
        Parsed p = parsedOrDefault(node);
        write(node, p.blockSpec, "", DEFAULT_X, DEFAULT_Y, DEFAULT_Z, p.mode);
    }

    public static String rawBlockSpec(NpcDialogueGraph.Node node) {
        return parsedOrDefault(node).blockSpec;
    }

    public static String rawDimension(NpcDialogueGraph.Node node) {
        return parsedOrDefault(node).dimension;
    }

    public static String rawX(NpcDialogueGraph.Node node) {
        return rawCoordField(node, 2, DEFAULT_X);
    }

    public static String rawY(NpcDialogueGraph.Node node) {
        return rawCoordField(node, 3, DEFAULT_Y);
    }

    public static String rawZ(NpcDialogueGraph.Node node) {
        return rawCoordField(node, 4, DEFAULT_Z);
    }

    private static String rawCoordField(NpcDialogueGraph.Node node, int idx, String fallback) {
        if (node == null || node.action == null) return fallback;
        String t = node.action.trim();
        String lower = t.toLowerCase(Locale.ROOT);
        String body;
        if (lower.startsWith(ACTION_PREFIX)) body = t.substring(ACTION_PREFIX.length());
        else if (lower.startsWith(STRIPPED_PREFIX)) body = t.substring(STRIPPED_PREFIX.length());
        else return fallback;
        String[] parts = body.split("\\|", -1);
        return idx < parts.length ? parts[idx] : fallback;
    }

    /**
     * Resolves a coordinate token against {@code origin}:
     * <ul>
     *   <li>{@code ""} or {@code "~"} -&gt; {@code origin}</li>
     *   <li>{@code "~1"} / {@code "~-2.5"} -&gt; {@code origin + (int) Math.floor(offset)}</li>
     *   <li>{@code "10"} / {@code "-5.2"} -&gt; {@code (int) Math.floor(abs)}</li>
     * </ul>
     */
    public static int resolveCoord(String raw, int origin) {
        if (raw == null) return origin;
        String s = raw.trim();
        if (s.isEmpty() || "~".equals(s)) return origin;
        if (s.startsWith("~")) {
            String off = s.substring(1).trim();
            if (off.isEmpty()) return origin;
            try {
                double d = Double.parseDouble(off);
                if (!Double.isFinite(d)) return origin;
                return origin + (int) Math.floor(d);
            } catch (NumberFormatException ignored) {
                return origin;
            }
        }
        try {
            double d = Double.parseDouble(s);
            if (!Double.isFinite(d)) return origin;
            return (int) Math.floor(d);
        } catch (NumberFormatException ignored) {
            return origin;
        }
    }

    public static boolean isCoordInputValid(String text) {
        if (text == null || text.isEmpty()) return true;
        if (text.length() > MAX_COORD_LEN) return false;
        if (text.indexOf('|') >= 0 || text.indexOf('\n') >= 0 || text.indexOf('\r') >= 0) {
            return false;
        }
        if (text.indexOf('%') >= 0) {
            return true;
        }
        String t = text.trim();
        if (t.isEmpty() || "~".equals(t) || "-".equals(t) || "+".equals(t)) return true;
        if (t.startsWith("~")) {
            String rest = t.substring(1).trim();
            if (rest.isEmpty() || "-".equals(rest) || "+".equals(rest)) return true;
            t = rest;
        }
        try {
            Double.parseDouble(t);
            return true;
        } catch (NumberFormatException ignored) {
            return false;
        }
    }

    public static boolean isBlockInputValid(String text) {
        if (text == null) return true;
        if (text.length() > MAX_BLOCK_LEN) return false;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '|' || c == '\r' || c == '\n' || c < 0x20) return false;
        }
        return true;
    }

    public static String normalizeMode(String raw) {
        if (raw == null) return DEFAULT_MODE;
        String m = raw.trim().toLowerCase(Locale.ROOT);
        if (MODE_KEEP.equals(m)) return MODE_KEEP;
        if (MODE_DESTROY.equals(m)) return MODE_DESTROY;
        return MODE_REPLACE;
    }

    public static int modeIndex(String mode) {
        String norm = normalizeMode(mode);
        if (MODE_KEEP.equals(norm)) return 1;
        if (MODE_DESTROY.equals(norm)) return 2;
        return 0;
    }

    public static String modeByIndex(int index) {
        if (index == 1) return MODE_KEEP;
        if (index == 2) return MODE_DESTROY;
        return MODE_REPLACE;
    }

    public static String modeKey(String mode) {
        return "gui.settledlands.createblock.mode." + normalizeMode(mode);
    }

    public static int dimensionIndex(String dim) {
        if (dim == null || dim.isBlank()) return 0;
        int tpIdx = TeleportNode424.worldIndexForId(dim);
        return tpIdx >= 0 ? (tpIdx + 1) : (TeleportNode424.worldCount() + 1);
    }

    public static String normalizeBlockIdOnly(String blockSpec) {
        if (blockSpec == null) return DEFAULT_BLOCK;
        String s = sanitizeField(blockSpec);
        int br = s.indexOf('[');
        String raw = (br >= 0 ? s.substring(0, br) : s).trim();
        if (raw.isEmpty()) return DEFAULT_BLOCK;
        if (raw.indexOf(':') < 0 && raw.indexOf('%') < 0) {
            return "minecraft:" + raw.toLowerCase(Locale.ROOT);
        }
        return raw;
    }

    public static String shortBlockDisplay(String blockSpec) {
        if (blockSpec == null || blockSpec.isBlank()) return "stone";
        String s = blockSpec.trim();
        if (s.startsWith("minecraft:")) {
            s = s.substring("minecraft:".length());
        }
        return s;
    }

    public static String summaryCoords(Parsed p) {
        if (p == null) return "~  ~1  ~";
        return p.rx + "  " + p.ry + "  " + p.rz;
    }

    private static String cleanBlockSpec(String raw) {
        String s = sanitizeField(raw);
        if (s.isEmpty()) return DEFAULT_BLOCK;
        return s.length() > MAX_BLOCK_LEN ? s.substring(0, MAX_BLOCK_LEN) : s;
    }

    private static String cleanCoord(String raw, String fallback) {
        String s = sanitizeField(raw);
        if (s.isEmpty()) return fallback;
        return s.length() > MAX_COORD_LEN ? s.substring(0, MAX_COORD_LEN) : s;
    }

    public static String sanitizeField(String raw) {
        if (raw == null) return "";
        StringBuilder sb = new StringBuilder(raw.length());
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (c == '|' || c == '\r' || c == '\n') continue;
            sb.append(c);
        }
        return sb.toString().trim();
    }
}
