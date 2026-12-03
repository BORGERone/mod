package net.minecraft.nbt;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.DataOutput;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;

/**
 * Compile-time mirror (Build 425): {@code NbtIo.readCompressed(InputStream, NbtAccounter)} and
 * {@link #write(CompoundTag, DataOutput)}. Includes real gzipped NBT decoding so JVM probes load
 * the bundled {@code start.slbp} directly.
 */
public class NbtIo {

    /**
     * Build 476: a real writer, so the anchor's blueprint copy can be round-tripped in a probe.
     * Vanilla writes an unnamed root compound ({@code TAG_Compound}, empty name, contents), which is
     * exactly what {@link #readCompressed} above reads back.
     */
    public static void write(CompoundTag tag, DataOutput output) throws IOException {
        output.writeByte(10);
        output.writeUTF("");
        writeCompound(tag, output);
    }

    private static void writeCompound(CompoundTag tag, DataOutput out) throws IOException {
        for (String key : tag.getAllKeys()) {
            byte type = tag.getTagType(key);
            out.writeByte(type);
            out.writeUTF(key);
            writePayload(tag, key, type, out);
        }
        out.writeByte(0);
    }

    private static void writePayload(CompoundTag tag, String key, byte type, DataOutput out)
            throws IOException {
        switch (type) {
            case 1 -> out.writeByte(tag.getByte(key));
            case 2 -> out.writeShort(tag.getShort(key));
            case 3 -> out.writeInt(tag.getInt(key));
            case 4 -> out.writeLong(tag.getLong(key));
            case 5 -> out.writeFloat(tag.getFloat(key));
            case 6 -> out.writeDouble(tag.getDouble(key));
            case 7 -> {
                byte[] bytes = tag.getByteArray(key);
                out.writeInt(bytes.length);
                out.write(bytes);
            }
            case 8 -> out.writeUTF(tag.getString(key));
            case 9 -> {
                ListTag list = tag.getList(key, 10);
                out.writeByte(10);
                out.writeInt(list.size());
                for (int i = 0; i < list.size(); i++) {
                    writeCompound(list.getCompound(i), out);
                }
            }
            case 10 -> writeCompound(tag.getCompound(key), out);
            case 11 -> {
                int[] arr = tag.getIntArray(key);
                out.writeInt(arr.length);
                for (int value : arr) out.writeInt(value);
            }
            case 12 -> {
                long[] arr = tag.getLongArray(key);
                out.writeInt(arr.length);
                for (long value : arr) out.writeLong(value);
            }
            default -> throw new IOException("Unsupported NBT tag type: " + type);
        }
    }

    public static CompoundTag readCompressed(InputStream stream, NbtAccounter accounter) throws IOException {
        try (DataInputStream in = new DataInputStream(new BufferedInputStream(new GZIPInputStream(stream)))) {
            int rootType = in.readUnsignedByte();
            if (rootType != 10) {
                throw new IOException("Expected root TAG_Compound (10), got " + rootType);
            }
            readString(in);
            return readCompound(in);
        }
    }

    private static String readString(DataInputStream in) throws IOException {
        int len = in.readUnsignedShort();
        byte[] buf = in.readNBytes(len);
        if (buf.length != len) {
            throw new IOException("Unexpected EOF in NBT string");
        }
        return new String(buf, StandardCharsets.UTF_8);
    }

    private static CompoundTag readCompound(DataInputStream in) throws IOException {
        CompoundTag out = new CompoundTag();
        while (true) {
            int type = in.readUnsignedByte();
            if (type == 0) {
                return out;
            }
            String key = readString(in);
            readEntryInto(out, key, type, in);
        }
    }

    private static void readEntryInto(CompoundTag out, String key, int type, DataInputStream in)
            throws IOException {
        switch (type) {
            case 1 -> out.putByte(key, in.readByte());
            case 2 -> out.putShort(key, in.readShort());
            case 3 -> out.putInt(key, in.readInt());
            case 4 -> out.putLong(key, in.readLong());
            case 5 -> out.putFloat(key, in.readFloat());
            case 6 -> out.putDouble(key, in.readDouble());
            case 7 -> {
                int len = in.readInt();
                out.putByteArray(key, in.readNBytes(len));
            }
            case 8 -> out.putString(key, readString(in));
            case 9 -> {
                int itemType = in.readUnsignedByte();
                int len = in.readInt();
                ListTag list = new ListTag();
                for (int i = 0; i < len; i++) {
                    if (itemType == 10) {
                        list.add(readCompound(in));
                    } else {
                        skipPayload(itemType, in);
                    }
                }
                out.put(key, list);
            }
            case 10 -> out.put(key, readCompound(in));
            case 11 -> {
                int len = in.readInt();
                int[] arr = new int[len];
                for (int i = 0; i < len; i++) arr[i] = in.readInt();
                out.putIntArray(key, arr);
            }
            case 12 -> {
                int len = in.readInt();
                long[] arr = new long[len];
                for (int i = 0; i < len; i++) arr[i] = in.readLong();
                out.putLongArray(key, arr);
            }
            default -> throw new IOException("Unsupported NBT tag type: " + type);
        }
    }

    private static void skipPayload(int type, DataInputStream in) throws IOException {
        switch (type) {
            case 0 -> {}
            case 1 -> in.readByte();
            case 2 -> in.readShort();
            case 3 -> in.readInt();
            case 4 -> in.readLong();
            case 5 -> in.readFloat();
            case 6 -> in.readDouble();
            case 7 -> {
                int len = in.readInt();
                in.readNBytes(len);
            }
            case 8 -> readString(in);
            case 9 -> {
                int itemType = in.readUnsignedByte();
                int len = in.readInt();
                for (int i = 0; i < len; i++) skipPayload(itemType, in);
            }
            case 10 -> readCompound(in);
            case 11 -> {
                int len = in.readInt();
                for (int i = 0; i < len; i++) in.readInt();
            }
            case 12 -> {
                int len = in.readInt();
                for (int i = 0; i < len; i++) in.readLong();
            }
            default -> throw new IOException("Unsupported NBT tag type in list: " + type);
        }
    }
}
