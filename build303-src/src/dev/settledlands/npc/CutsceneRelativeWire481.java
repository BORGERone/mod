package dev.settledlands.npc;

import java.util.Locale;

/**
 * Build 481: the wire form of a scene's «от блока» settings.
 *
 * <p>Kept in a class with <b>no Minecraft import at all</b>, so the round trip can be exercised on its own
 * (Probe481 runs it with nothing on the classpath). The mod's {@code StreamCodec} mirror only has the
 * one-component {@code composite}, which is why {@code AnchorBlueprintNet476} sends a single string too -
 * one string field is the shape every payload here takes.</p>
 *
 * <p><b>The name goes last on purpose.</b> {@code CutsceneStorage.isValidName} rejects {@code % * / \} and
 * lengths over 32, but it does <b>not</b> reject {@code |}. Splitting with a limit of {@link #FIELDS} keeps
 * any {@code |} inside the name in the final field instead of silently truncating it.</p>
 *
 * <p>Layout: {@code kind|on|anchor|offX|offY|offZ|keyCount|anchorX|anchorY|anchorZ|name}. The last three
 * coordinates and the count are the server's answer for the studio: they let it show which recorded point
 * the anchor is, without shipping the whole track to the client.</p>
 *
 * <p><b>The kind is not decoration.</b> "Ask what this scene is set to" and "store these settings" are the
 * same shape, and without a kind a request would overwrite the very settings it was asking for. A request
 * carries {@link #KIND_ASK} and the server answers it without storing anything.</p>
 */
public final class CutsceneRelativeWire481 {

    /** Ten fixed fields, then the name - which may itself contain the separator. */
    public static final int FIELDS = 11;

    /** The studio asks; nothing is stored. */
    public static final String KIND_ASK = "A";
    /** The studio saves what the author set. */
    public static final String KIND_SET = "S";
    /** The server reports the settings and where the anchor sits. */
    public static final String KIND_VIEW = "V";

    private CutsceneRelativeWire481() {
    }

    /** What the studio needs to show: the settings, plus where the anchor sits in the recording. */
    public static final class View {
        public final String name;
        public final CutsceneRelative481.Settings settings;
        public final int keyCount;
        public final double anchorX;
        public final double anchorY;
        public final double anchorZ;

        public View(String name, CutsceneRelative481.Settings settings, int keyCount,
                double anchorX, double anchorY, double anchorZ) {
            this.name = name == null ? "" : name;
            this.settings = settings == null ? CutsceneRelative481.Settings.absolute() : settings;
            this.keyCount = Math.max(0, keyCount);
            this.anchorX = anchorX;
            this.anchorY = anchorY;
            this.anchorZ = anchorZ;
        }
    }

    public static String encode(String kind, View view) {
        if (view == null || kind == null || kind.isEmpty()) return "";
        CutsceneRelative481.Settings s = view.settings;
        StringBuilder out = new StringBuilder(96);
        out.append(kind).append('|');
        out.append(s.relative ? '1' : '0').append('|');
        out.append(s.anchor).append('|');
        out.append(num(s.offX)).append('|');
        out.append(num(s.offY)).append('|');
        out.append(num(s.offZ)).append('|');
        out.append(view.keyCount).append('|');
        out.append(num(view.anchorX)).append('|');
        out.append(num(view.anchorY)).append('|');
        out.append(num(view.anchorZ)).append('|');
        out.append(view.name);
        return out.toString();
    }

    /** The kind field of a wire, or {@code ""} when it has none. */
    public static String kindOf(String wire) {
        if (wire == null) return "";
        int bar = wire.indexOf('|');
        return bar <= 0 ? "" : wire.substring(0, bar);
    }

    /** The decoded view, or {@code null} when the wire is not one of ours. Never throws. */
    public static View decode(String wire) {
        if (wire == null || wire.isEmpty()) return null;
        String[] parts = wire.split("\\|", FIELDS);
        if (parts.length < FIELDS) return null;
        try {
            boolean on = "1".equals(parts[1].trim());
            int anchor = Integer.parseInt(parts[2].trim());
            double ox = Double.parseDouble(parts[3].trim());
            double oy = Double.parseDouble(parts[4].trim());
            double oz = Double.parseDouble(parts[5].trim());
            int count = Integer.parseInt(parts[6].trim());
            double ax = Double.parseDouble(parts[7].trim());
            double ay = Double.parseDouble(parts[8].trim());
            double az = Double.parseDouble(parts[9].trim());
            return new View(parts[10], new CutsceneRelative481.Settings(on, anchor, ox, oy, oz),
                    count, ax, ay, az);
        } catch (NumberFormatException ignored) {
            return null;
        }
    }

    /**
     * What the client sends back: only what the author can set. The count and the anchor's recorded
     * position are the server's to report, so a client cannot invent them.
     */
    public static String encodeSettings(String name, CutsceneRelative481.Settings settings) {
        return encode(KIND_SET, new View(name, settings, 0, 0.0D, 0.0D, 0.0D));
    }

    /** A question carries no settings the server would act on. */
    public static String encodeAsk(String name) {
        return encode(KIND_ASK, new View(name, CutsceneRelative481.Settings.absolute(),
                0, 0.0D, 0.0D, 0.0D));
    }

    private static String num(double v) {
        if (!Double.isFinite(v)) return "0";
        if (v == Math.rint(v) && Math.abs(v) < 1.0E7D) {
            return Long.toString((long) v);
        }
        return String.format(Locale.ROOT, "%.4f", Double.valueOf(v));
    }
}
