package net.minecraft.nbt;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Compile-time mirror (Build 477): the Build 476 tag plus {@code merge}.
 *
 * <p>{@code CompoundTag.merge(CompoundTag)} is vanilla (MC 1.21.1 CompoundTag.java:516): compound
 * children merge recursively, everything else is replaced by a copy. Build 477's safe-NBT writer
 * reaches it by reflection, so no new call site appears in the jar - but the mirror has to have it
 * for the gate to walk the writer against a real tag.</p>
 *
 * <p>Build 476 added {@code getByteArray} / {@code getLongArray}.
 * Build 461 extended Build 425 {@code CompoundTag} with accurate
 * type-checked {@link #contains(String, int)} (types 1..12 and 99), {@link #getTagType(String)},
 * {@link #getByte(String)}, {@link #getShort(String)}, and {@link #hasUUID(String)}.
 */
public class CompoundTag implements Tag {
    private final Map<String, Object> values = new LinkedHashMap<>();

    public boolean isEmpty() { return values.isEmpty(); }
    public boolean contains(String key) { return values.containsKey(key); }

    public boolean contains(String key, int type) {
        if (!values.containsKey(key)) return false;
        byte actual = getTagType(key);
        if (type == actual) return true;
        if (type == 99) {
            return actual == 1 || actual == 2 || actual == 3 || actual == 4
                    || actual == 5 || actual == 6;
        }
        return false;
    }

    public byte getTagType(String key) {
        Object v = values.get(key);
        if (v == null) return 0;
        if (v instanceof Boolean || v instanceof Byte) return 1;
        if (v instanceof Short) return 2;
        if (v instanceof Integer) return 3;
        if (v instanceof Long) return 4;
        if (v instanceof Float) return 5;
        if (v instanceof Double) return 6;
        if (v instanceof byte[]) return 7;
        if (v instanceof String) return 8;
        if (v instanceof ListTag) return 9;
        if (v instanceof CompoundTag) return 10;
        if (v instanceof int[] || v instanceof UUID) return 11;
        if (v instanceof long[]) return 12;
        return 0;
    }

    public Set<String> getAllKeys() { return values.keySet(); }

    public ListTag getList(String key, int elementType) {
        Object value = values.get(key);
        return value instanceof ListTag list ? list : new ListTag();
    }

    public byte getByte(String key) {
        Object value = values.get(key);
        if (value instanceof Boolean b) return (byte) (b ? 1 : 0);
        return value instanceof Number number ? number.byteValue() : 0;
    }

    public short getShort(String key) {
        Object value = values.get(key);
        return value instanceof Number number ? number.shortValue() : 0;
    }

    public int getInt(String key) {
        Object value = values.get(key);
        return value instanceof Number number ? number.intValue() : 0;
    }

    public long getLong(String key) {
        Object value = values.get(key);
        return value instanceof Number number ? number.longValue() : 0L;
    }

    public CompoundTag getCompound(String key) {
        Object value = values.get(key);
        return value instanceof CompoundTag tag ? tag : new CompoundTag();
    }

    public String getString(String key) {
        Object value = values.get(key);
        return value instanceof String text ? text : "";
    }

    public void putString(String key, String value) { values.put(key, value); }
    public void remove(String key) { values.remove(key); }

    public boolean getBoolean(String key) {
        Object v = values.get(key);
        if (v instanceof Boolean b) return b;
        if (v instanceof Number n) return n.byteValue() != 0;
        return false;
    }

    public void putBoolean(String key, boolean value) { values.put(key, value); }
    public void putByte(String key, byte value) { values.put(key, value); }
    public void putShort(String key, short value) { values.put(key, value); }
    public void putInt(String key, int value) { values.put(key, value); }
    public void putLong(String key, long value) { values.put(key, value); }
    public void putIntArray(String key, int[] value) { values.put(key, value); }
    public int[] getIntArray(String key) { Object v = values.get(key); return v instanceof int[] a ? a : new int[0]; }
    /** Build 476: the two array getters the NBT writer needs, both declared by vanilla CompoundTag. */
    public byte[] getByteArray(String key) { Object v = values.get(key); return v instanceof byte[] a ? a : new byte[0]; }
    public long[] getLongArray(String key) { Object v = values.get(key); return v instanceof long[] a ? a : new long[0]; }
    public void putByteArray(String key, byte[] value) { values.put(key, value); }
    public void putLongArray(String key, long[] value) { values.put(key, value); }
    public void putFloat(String key, float value) { values.put(key, value); }

    public double getDouble(String key) {
        Object value = values.get(key);
        return value instanceof Number number ? number.doubleValue() : 0.0D;
    }

    public float getFloat(String key) {
        Object value = values.get(key);
        return value instanceof Number number ? number.floatValue() : 0.0F;
    }

    public void putDouble(String key, double value) { values.put(key, value); }

    public boolean hasUUID(String key) { return values.get(key) instanceof UUID; }
    public void putUUID(String key, UUID value) { values.put(key, value); }
    public UUID getUUID(String key) { Object v = values.get(key); return v instanceof UUID u ? u : new UUID(0L, 0L); }

    public Tag put(String key, Tag value) {
        values.put(key, value);
        return value;
    }

    /**
     * Build 477: vanilla's recursive merge. A compound child is merged into the existing child; any
     * other value is replaced by a copy, so the source tag is never aliased into this one.
     */
    public CompoundTag merge(CompoundTag other) {
        if (other == null) return this;
        CompoundTag source = other.copy();
        for (String key : source.getAllKeys()) {
            if (source.contains(key, 10) && contains(key, 10)) {
                getCompound(key).merge(source.getCompound(key));
            } else {
                values.put(key, source.values.get(key));
            }
        }
        return this;
    }

    public CompoundTag copy() {
        CompoundTag clone = new CompoundTag();
        for (Map.Entry<String, Object> e : values.entrySet()) {
            clone.values.put(e.getKey(), copyVal(e.getValue()));
        }
        return clone;
    }

    private static Object copyVal(Object v) {
        if (v instanceof CompoundTag ct) return ct.copy();
        if (v instanceof ListTag lt) {
            ListTag nl = new ListTag();
            for (int i = 0; i < lt.size(); i++) {
                CompoundTag item = lt.get(i);
                nl.add(item == null ? null : item.copy());
            }
            return nl;
        }
        if (v instanceof int[] a) return a.clone();
        if (v instanceof byte[] a) return a.clone();
        if (v instanceof long[] a) return a.clone();
        return v;
    }
}
