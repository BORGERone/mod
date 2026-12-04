package dev.settledlands.npc;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.dungeon.DungeonNbt431;
import dev.settledlands.trial.TrialGraph446;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

/**
 * Build 477: says what a saved schematic actually carries, so a paste that comes back empty can be
 * blamed on the right side.
 *
 * <p>Until now the only way to find out whether a {@code .nbt} held the graphs was to print it and look.
 * This reads the file the way Create does - {@code NbtIo.read} over a gzip stream - and answers three
 * questions in chat:</p>
 *
 * <ul>
 *   <li>how many blocks, and how many of them are graph-carrying blocks (spawner, chest, barrel...);</li>
 *   <li>how many of those blocks carry a {@code SettledLandsTrialGraph} / {@code SettledLandsChestGraph}
 *       inside their {@code NeoForgeData} - the tag the exporter writes and the printer reads;</li>
 *   <li>which entities are in the file, and whether the anchor marker among them carries its list.</li>
 * </ul>
 *
 * <p>Zero graphs in the file means the export side lost them (the client did not hold them yet - run
 * {@code /settledlands anchor sync} before saving). Graphs present in the file but missing in the world
 * means the print side dropped them, which is what {@code create:safe_nbt} and
 * {@link dev.settledlands.dungeon.CreateSafeNbt477} are for.</p>
 *
 * <p>Read-only: it never writes a file and never touches the world.</p>
 */
public final class AnchorSchematicInspect477 {

    /** How many entity lines to print before cutting the list short. */
    public static final int MAX_ENTITY_LINES = 12;

    private AnchorSchematicInspect477() {
    }

    /**
     * The schematics folder, resolved against the game directory rather than the process working
     * directory. A launcher may start the JVM anywhere, and on a dedicated server the working directory
     * is not the game folder - a relative "schematics" then points at nothing and every lookup says
     * "file not found" for a file that is really there.
     */
    public static Path schematicsDir() {
        try {
            Path game = net.neoforged.fml.loading.FMLPaths.GAMEDIR.get();
            if (game != null) return game.resolve("schematics");
        } catch (Throwable failure) {
            // fall through to the working directory
        }
        return Paths.get("schematics");
    }

    /**
     * Finds a schematic by name, the way Create's own loader looks: the uploaded folder of any owner
     * first (that is what the cannon and a creative print read on a server), then the plain folder.
     */
    public static Path find(String name) {
        if (name == null || name.isEmpty()) return null;
        String file = name.endsWith(".nbt") ? name : name + ".nbt";
        if (file.contains("..") || file.contains("/") || file.contains("\\")) return null;
        Path root = schematicsDir();
        Path uploaded = root.resolve("uploaded");
        if (Files.isDirectory(uploaded)) {
            try (Stream<Path> owners = Files.list(uploaded)) {
                List<Path> hits = new ArrayList<Path>();
                owners.forEach(owner -> {
                    if (owner == null || !Files.isDirectory(owner)) return;
                    Path candidate = owner.resolve(file);
                    if (Files.isRegularFile(candidate)) hits.add(candidate);
                });
                if (!hits.isEmpty()) return hits.get(0);
            } catch (Throwable failure) {
                // fall through to the plain folder
            }
        }
        Path plain = root.resolve(file);
        return Files.isRegularFile(plain) ? plain : null;
    }

    /**
     * The names a player can pass to {@code inspect}, so the file name is never a guess. Both folders
     * Create reads are walked; a name found under an owner is printed with that owner, because the
     * cannon uploads into {@code schematics/uploaded/<player>/}.
     */
    public static List<String> available() {
        List<String> out = new ArrayList<String>();
        Path root = schematicsDir();
        out.add("якорь: папка схематик - " + root.toAbsolutePath());
        if (!Files.isDirectory(root)) {
            out.add("якорь: такой папки нет - сохраните схематику через Schematic & Quill,"
                    + " она появится сама");
            return out;
        }
        List<String> names = new ArrayList<String>();
        try (Stream<Path> files = Files.list(root)) {
            files.forEach(p -> {
                if (p != null && Files.isRegularFile(p) && p.getFileName().toString().endsWith(".nbt")) {
                    names.add(p.getFileName().toString());
                }
            });
        } catch (Throwable failure) {
            // a folder that cannot be listed is reported as empty below
        }
        Path uploaded = root.resolve("uploaded");
        if (Files.isDirectory(uploaded)) {
            try (Stream<Path> owners = Files.list(uploaded)) {
                owners.forEach(owner -> {
                    if (owner == null || !Files.isDirectory(owner)) return;
                    try (Stream<Path> files = Files.list(owner)) {
                        files.forEach(p -> {
                            if (p == null || !Files.isRegularFile(p)) return;
                            String n = p.getFileName().toString();
                            if (n.endsWith(".nbt")) {
                                names.add(n + "  (uploaded/" + owner.getFileName() + ")");
                            }
                        });
                    } catch (Throwable ignored) {
                        // one unreadable owner does not hide the rest
                    }
                });
            } catch (Throwable ignored) {
                // as above
            }
        }
        if (names.isEmpty()) {
            out.add("якорь: .nbt файлов нет - сначала сохраните схематику (Schematic & Quill)");
            return out;
        }
        java.util.Collections.sort(names);
        out.add("якорь: найдено " + names.size() + " файл(ов) - inspect <имя без .nbt>:");
        for (int i = 0; i < names.size() && i < MAX_ENTITY_LINES; i++) {
            out.add("  " + names.get(i));
        }
        if (names.size() > MAX_ENTITY_LINES) {
            out.add("  ... и ещё " + (names.size() - MAX_ENTITY_LINES));
        }
        return out;
    }

    /** The report for one file, one line per fact. Never throws. */
    public static List<String> report(Path path) {
        List<String> out = new ArrayList<String>();
        if (path == null) {
            out.add("якорь: файл не найден - положите .nbt в schematics/ или schematics/uploaded/<имя>/");
            return out;
        }
        try {
            byte[] raw = Files.readAllBytes(path);
            DungeonNbt431.NbtCompound root = DungeonNbt431.readRootCompound(raw, path.toString());
            out.add("якорь: " + path.getFileName() + " (" + raw.length + " байт)");
            out.addAll(reportRoot(root));
        } catch (Throwable failure) {
            out.add("якорь: файл не читается как .nbt: " + failure);
        }
        return out;
    }

    /** The same report over an already-parsed structure - the part a gate can walk without a file. */
    public static List<String> reportRoot(DungeonNbt431.NbtCompound root) {
        List<String> out = new ArrayList<String>();
        if (root == null) {
            out.add("якорь: пустой NBT");
            return out;
        }
        List<DungeonNbt431.NbtValue> palette = root.getList("palette");
        List<String> names = new ArrayList<String>();
        for (DungeonNbt431.NbtValue pv : palette) {
            names.add(pv != null && pv.val instanceof DungeonNbt431.NbtCompound st
                    ? st.getString("Name") : "");
        }
        List<DungeonNbt431.NbtValue> blocks = root.getList("blocks");
        int carriers = 0;
        int withGraph = 0;
        for (DungeonNbt431.NbtValue bv : blocks) {
            if (bv == null || !(bv.val instanceof DungeonNbt431.NbtCompound bTag)) continue;
            int state = bTag.getInt("state");
            String name = state >= 0 && state < names.size() ? names.get(state) : "";
            if (!isCarrier(name)) continue;
            carriers++;
            DungeonNbt431.NbtCompound nbt = bTag.getCompound("nbt");
            if (hasGraph(nbt)) withGraph++;
        }
        out.add("блоков: " + blocks.size() + ", палитра: " + palette.size()
                + ", носителей графов: " + carriers + ", из них с графом: " + withGraph);

        List<DungeonNbt431.NbtValue> entities = root.getList("entities");
        int markers = 0;
        int markersWithGraphs = 0;
        List<String> lines = new ArrayList<String>();
        for (DungeonNbt431.NbtValue ev : entities) {
            if (ev == null || !(ev.val instanceof DungeonNbt431.NbtCompound wrapper)) continue;
            DungeonNbt431.NbtCompound nbt = wrapper.getCompound("nbt");
            String id = nbt == null ? "" : nbt.getString("id");
            if (id.isEmpty()) id = wrapper.getString("id");
            boolean marker = "settledlands:guide_trigger".equals(id);
            boolean carries = marker && hasAnchorList(nbt);
            if (marker) {
                markers++;
                if (carries) markersWithGraphs++;
            }
            if (lines.size() < MAX_ENTITY_LINES) {
                lines.add("  сущность: " + (id.isEmpty() ? "(без id)" : id)
                        + (marker ? (carries ? " - графы есть" : " - ПУСТОЙ") : ""));
            }
        }
        out.add("сущностей: " + entities.size() + ", маркеров: " + markers
                + ", из них с графами: " + markersWithGraphs);
        out.addAll(lines);
        if (entities.size() > lines.size()) {
            out.add("  ... и ещё " + (entities.size() - lines.size()));
        }
        if (carriers > 0 && withGraph == 0) {
            out.add("якорь: графов в файле НЕТ - выполните /settledlands anchor sync ПЕРЕД сохранением"
                    + " схематики (клиент должен держать графы в момент экспорта)");
        } else if (withGraph > 0) {
            out.add("якорь: графы в файле ЕСТЬ - если после вставки их нет, дело в печати;"
                    + " этот билд добавляет блоки в create:safe_nbt");
        }
        return out;
    }

    /** A block this mod can hang a graph on. */
    public static boolean isCarrier(String blockId) {
        if (blockId == null || blockId.isEmpty()) return false;
        if ("trialtuner:trial_spawner".equals(blockId)) return true;
        if ("minecraft:chest".equals(blockId) || "minecraft:trapped_chest".equals(blockId)) return true;
        if ("minecraft:barrel".equals(blockId) || "minecraft:lectern".equals(blockId)) return true;
        if ("minecraft:chiseled_bookshelf".equals(blockId)) return true;
        return blockId.endsWith("_cooler") || blockId.endsWith("_storage_cabinet")
                || blockId.endsWith("_fridge") || blockId.endsWith("_mail_box")
                || blockId.endsWith("_storage_jar");
    }

    /** True when a block's saved NBT holds one of this mod's graph tags under {@code NeoForgeData}. */
    public static boolean hasGraph(DungeonNbt431.NbtCompound nbt) {
        if (nbt == null) return false;
        DungeonNbt431.NbtCompound pd = nbt.getCompound("NeoForgeData");
        if (pd == null) return false;
        return notEmpty(pd.getCompound(TrialGraph446.BE_GRAPH_TAG))
                || notEmpty(pd.getCompound(ChestGraph396.BE_GRAPH_TAG));
    }

    /**
     * True when a marker's saved NBT holds the anchor's own list. {@code Graphs} is a list of compounds
     * and {@code SettledLandsAnchor} the layout number, exactly as {@code NpcGraphAnchorCore420.write}
     * leaves them.
     */
    public static boolean hasAnchorList(DungeonNbt431.NbtCompound nbt) {
        if (nbt == null) return false;
        DungeonNbt431.NbtCompound pd = nbt.getCompound("NeoForgeData");
        if (pd == null) return false;
        if (!pd.getList(NpcGraphAnchorCore420.GRAPHS).isEmpty()) return true;
        return pd.contains(NpcGraphAnchorCore420.MARK)
                && pd.getInt(NpcGraphAnchorCore420.MARK) == NpcGraphAnchorCore420.LAYOUT;
    }

    private static boolean notEmpty(DungeonNbt431.NbtCompound tag) {
        return tag != null && !tag.isEmpty();
    }
}
