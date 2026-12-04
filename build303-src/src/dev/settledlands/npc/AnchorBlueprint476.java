package dev.settledlands.npc;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPOutputStream;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;

/**
 * Build 476: the anchor's own NBT, on the way to the client that saves a blueprint.
 *
 * <p><b>The hole this closes.</b> A Create schematic is written by the <i>client</i>:
 * {@code SchematicAndQuillHandler.saveSchematic} hands {@code Minecraft.getInstance().level} to
 * {@code SchematicExport.saveSchematic}, which fills a {@code StructureTemplate} from that level with
 * entities included. The marker entity is there - but its graphs are not. They live in
 * {@code IEntityExtension#getPersistentData}, which NeoForge writes into {@code NeoForgeData} on save
 * and <b>never syncs</b>: on a client that bag is empty, so the exported marker was an empty shell and
 * the pasted spawners came back with stock graphs.</p>
 *
 * <p>So the server tells the client what the marker carries, the way Create's own block entities tell
 * the client what they carry. The client writes it into the same bag, and from there the ordinary
 * vanilla export carries it into the {@code .nbt} - no Create hook, no new file format, and a vanilla
 * structure block or any other client-side exporter gets the same gift.</p>
 *
 * <p>This class is the wire: NBT -> gzip -> base64 -> parts of {@link #MAX_PART_CHARS} characters, and
 * the same road back. It is deliberately free of any world, player or client type, so the whole rule
 * can be run - and gated - without a game.</p>
 */
public final class AnchorBlueprint476 {

    /** One part of a marker's NBT. Kept well under the custom-payload ceiling. */
    public static final int MAX_PART_CHARS = 24_000;

    /** The most parts one marker may take: 256 * 24k characters of base64 is far more than a build. */
    public static final int MAX_PARTS = 256;

    /** How many half-received markers a client keeps at once. */
    public static final int MAX_OPEN = 16;

    private AnchorBlueprint476() {
    }

    // ---- the bytes ----------------------------------------------------------

    /** The marker's NBT as gzipped, base64'd bytes - or an empty string when it cannot be written. */
    public static String encode(CompoundTag tag) {
        if (tag == null) return "";
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            GZIPOutputStream gz = new GZIPOutputStream(bytes);
            DataOutputStream out = new DataOutputStream(gz);
            NbtIo.write(tag, out);
            out.flush();
            gz.finish();
            gz.close();
            return Base64.getEncoder().encodeToString(bytes.toByteArray());
        } catch (Throwable failure) {
            return "";
        }
    }

    /** The road back, or null when the wire is not a marker's NBT. */
    public static CompoundTag decode(String body) {
        if (body == null || body.isEmpty()) return null;
        try {
            byte[] raw = Base64.getDecoder().decode(body);
            return NbtIo.readCompressed(new ByteArrayInputStream(raw), NbtAccounter.unlimitedHeap());
        } catch (Throwable failure) {
            return null;
        }
    }

    /** The same content always gives the same number, so an unchanged marker is never sent twice. */
    public static int fingerprintOf(String body) {
        return body == null ? 0 : body.hashCode();
    }

    // ---- the parts ----------------------------------------------------------

    public static List<String> split(String body) {
        List<String> out = new ArrayList<String>();
        if (body == null || body.isEmpty()) return out;
        for (int at = 0; at < body.length(); at += MAX_PART_CHARS) {
            out.add(body.substring(at, Math.min(body.length(), at + MAX_PART_CHARS)));
        }
        return out;
    }

    /** {@code entityId|index|total|base64} - one string, the shape the mod's other payloads use. */
    public static String wire(int entityId, int index, int total, String part) {
        return entityId + "|" + index + "|" + total + "|" + (part == null ? "" : part);
    }

    /** {@code x,y,z|index|total|base64} - the same joining rule, for a place instead of an entity. */
    public static String wireSlot(String slot, int index, int total, String part) {
        return slot + "|" + index + "|" + total + "|" + (part == null ? "" : part);
    }

    /** One received part, or null when the line is not one. */
    public static Part parse(String line) {
        if (line == null || line.isEmpty()) return null;
        int a = line.indexOf('|');
        int b = a < 0 ? -1 : line.indexOf('|', a + 1);
        int c = b < 0 ? -1 : line.indexOf('|', b + 1);
        if (a <= 0 || b <= a || c <= b) return null;
        try {
            int id = Integer.parseInt(line.substring(0, a));
            int index = Integer.parseInt(line.substring(a + 1, b));
            int total = Integer.parseInt(line.substring(b + 1, c));
            String body = line.substring(c + 1);
            if (total < 1 || total > MAX_PARTS) return null;
            if (index < 0 || index >= total) return null;
            if (body.length() > MAX_PART_CHARS) return null;
            return new Part(id, index, total, body);
        } catch (Throwable failure) {
            return null;
        }
    }

    /** One part of one marker. */
    public static final class Part {
        public final int entityId;
        public final int index;
        public final int total;
        public final String body;

        Part(int entityId, int index, int total, String body) {
            this.entityId = entityId;
            this.index = index;
            this.total = total;
            this.body = body;
        }
    }

    /**
     * Build 477: one part of one <b>place</b>. A block is named by three coordinates, not by a network
     * id, so its slot travels as the text {@code x,y,z} and the same joining rule serves both roads.
     */
    public static final class SlotPart {
        public final String slot;
        public final int index;
        public final int total;
        public final String body;

        SlotPart(String slot, int index, int total, String body) {
            this.slot = slot;
            this.index = index;
            this.total = total;
            this.body = body;
        }
    }

    /** {@code x,y,z|index|total|base64} - the block road's line, or null when it is not one. */
    public static SlotPart parseSlot(String line) {
        if (line == null || line.isEmpty()) return null;
        int a = line.indexOf('|');
        int b = a < 0 ? -1 : line.indexOf('|', a + 1);
        int c = b < 0 ? -1 : line.indexOf('|', b + 1);
        if (a <= 0 || b <= a || c <= b) return null;
        String slot = line.substring(0, a);
        if (!isSlot(slot)) return null;
        try {
            int index = Integer.parseInt(line.substring(a + 1, b));
            int total = Integer.parseInt(line.substring(b + 1, c));
            String body = line.substring(c + 1);
            if (total < 1 || total > MAX_PARTS) return null;
            if (index < 0 || index >= total) return null;
            if (body.length() > MAX_PART_CHARS) return null;
            return new SlotPart(slot, index, total, body);
        } catch (Throwable failure) {
            return null;
        }
    }

    /** True for exactly three comma-separated integers - a block's coordinates. */
    public static boolean isSlot(String slot) {
        return coordinatesOf(slot) != null;
    }

    /** The three coordinates of a slot, or null. */
    public static int[] coordinatesOf(String slot) {
        if (slot == null || slot.isEmpty() || slot.length() > 64) return null;
        String[] bits = slot.split(",");
        if (bits.length != 3) return null;
        try {
            return new int[] {Integer.parseInt(bits[0].trim()), Integer.parseInt(bits[1].trim()),
                    Integer.parseInt(bits[2].trim())};
        } catch (Throwable failure) {
            return null;
        }
    }

    /**
     * Puts the parts of one thing back together. Parts may arrive in any order and twice; a thing that
     * never finishes costs one buffer, and the oldest buffer is dropped when more than
     * {@link #MAX_OPEN} are half-received.
     */
    public static final class Feed {
        private final Map<String, String[]> open = new HashMap<String, String[]>();
        private final Map<String, Integer> got = new HashMap<String, Integer>();
        private final List<String> order = new ArrayList<String>();

        /** The whole body once the last part is in, otherwise null. */
        public String accept(Part part) {
            if (part == null) return null;
            return accept(String.valueOf(part.entityId), part.index, part.total, part.body);
        }

        /** The same, for a place. */
        public String accept(SlotPart part) {
            if (part == null) return null;
            return accept(part.slot, part.index, part.total, part.body);
        }

        public String accept(String key, int index, int total, String body) {
            if (key == null || key.isEmpty() || body == null) return null;
            if (total < 1 || total > MAX_PARTS || index < 0 || index >= total) return null;
            if (body.length() > MAX_PART_CHARS) return null;
            String[] slots = open.get(key);
            if (slots == null || slots.length != total) {
                if (slots == null && open.size() >= MAX_OPEN) {
                    String oldest = order.isEmpty() ? null : order.remove(0);
                    if (oldest != null) {
                        open.remove(oldest);
                        got.remove(oldest);
                    }
                }
                slots = new String[total];
                open.put(key, slots);
                got.put(key, Integer.valueOf(0));
                order.remove(key);
                order.add(key);
            }
            if (slots[index] == null) {
                slots[index] = body;
                got.put(key, Integer.valueOf(got.get(key).intValue() + 1));
            }
            if (got.get(key).intValue() < total) return null;
            StringBuilder whole = new StringBuilder();
            for (String slot : slots) {
                if (slot == null) return null;
                whole.append(slot);
            }
            forget(key);
            return whole.toString();
        }

        public void forget(int entityId) {
            forget(String.valueOf(entityId));
        }

        public void forget(String key) {
            if (key == null) return;
            open.remove(key);
            got.remove(key);
            order.remove(key);
        }

        public int openCount() {
            return open.size();
        }
    }

    // ---- what was already told ----------------------------------------------

    /**
     * Which marker a client was last told about, and with what content. The anchor pass refreshes every
     * marker near a player every two seconds; without this the same list would go down the wire twenty
     * times a minute for a build nobody touched.
     */
    public static final class Seen {
        private final Map<String, Integer> last = new HashMap<String, Integer>();

        /** True when this key has not been told this content yet - and remembers it. */
        public boolean changed(String key, int hash) {
            if (key == null) return false;
            Integer was = last.get(key);
            if (was != null && was.intValue() == hash) return false;
            if (last.size() > 4096) last.clear();
            last.put(key, Integer.valueOf(hash));
            return true;
        }

        public void forget(String key) {
            if (key != null) last.remove(key);
        }

        public void clear() {
            last.clear();
        }

        public int size() {
            return last.size();
        }
    }
}
