package dev.settledlands.npc;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.chest.ChestGraph396Store;
import dev.settledlands.dungeon.CreateAnchorRequirement476;
import dev.settledlands.dungeon.CreateSafeNbt477;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialGraph446Store;
import dev.settledlands.trial.TrialSpawnerBridge446;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerChunkCache;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.chunk.LevelChunk;
import net.neoforged.fml.ModList;
import net.neoforged.neoforge.common.extensions.IBlockEntityExtension;

/**
 * Build 478: the inside of the feature, said in chat.
 *
 * <p>Builds 476 and 477 were both shipped against a symptom - "no anchors after a paste" - that nobody
 * could see the inside of, and both missed. The missing piece was not another fix, it was a way to read
 * the actual state: which jar the game loaded, whether Create is there and was told to keep the NBT,
 * how many graphs the stores hold, and how many nearby blocks carry a graph in the bag a schematic
 * exports. This prints all of it, so the next step is decided by a fact rather than a guess.</p>
 *
 * <p>Read-only. It changes no block, no store and no file; {@code backfill} is deliberately NOT called
 * here, so the numbers are what the world already holds, not what this command just wrote.</p>
 */
public final class AnchorDiagnostics478 {

    /** Same reach as the sync pass, so the numbers describe the same blocks it would send. */
    public static final int CHUNK_REACH = BlueprintBlocks477.CHUNK_REACH;

    private AnchorDiagnostics478() {
    }

    /** The version the game really loaded - not the version this file was compiled into. */
    public static String loadedVersion() {
        try {
            return ModList.get().getModContainerById("settledlands")
                    .map(c -> String.valueOf(c.getModInfo().getVersion()))
                    .orElse("(settledlands не загружен)");
        } catch (Throwable failure) {
            return "(версию не прочитать: " + failure + ")";
        }
    }

    /** True when a mod with this id is loaded. Never throws. */
    public static boolean modPresent(String id) {
        try {
            return ModList.get().isLoaded(id);
        } catch (Throwable failure) {
            return false;
        }
    }

    /** One screen of facts. Never throws: a diagnostic that can fail is worse than none. */
    public static List<String> report(ServerPlayer player) {
        List<String> out = new ArrayList<String>();
        out.add("=== якорь: диагностика ===");
        out.add("версия мода: " + loadedVersion());
        boolean create = modPresent("create");
        boolean tuner = modPresent("trialtuner");
        out.add("Create: " + (create ? "загружен" : "НЕТ")
                + ", Trial Tuner: " + (tuner ? "загружен" : "НЕТ"));
        out.add("Create хранит NBT графов (SafeNbtWriter): "
                + (CreateSafeNbt477.isRegistered() ? "ДА" : "НЕТ")
                + ", ответов писателя: " + CreateSafeNbt477.answeredCount());
        out.add("Create ставит маркер бесплатно (ItemRequirement): "
                + (CreateAnchorRequirement476.isRegistered() ? "ДА" : "НЕТ"));
        if (!tuner) {
            out.add("ВНИМАНИЕ: без Trial Tuner спаунер trialtuner:trial_spawner в мире отсутствует -"
                    + " графы trials носить нечему");
        }
        if (player == null) return out;
        ServerLevel level = player.serverLevel();
        if (level == null) return out;
        out.add("измерение: " + BlockTriggerStore351.dimensionOf(level));
        out.addAll(storeLines(level));
        out.addAll(nearbyLines(player, level));
        out.add("папка схематик: " + AnchorSchematicInspect477.schematicsDir());
        out.add("дальше: /settledlands anchor sync, затем сохраните схематику,"
                + " затем /settledlands anchor inspect <имя>");
        return out;
    }

    /** How many graphs the world stores hold - the server's own truth. */
    private static List<String> storeLines(ServerLevel level) {
        List<String> out = new ArrayList<String>();
        String dim = BlockTriggerStore351.dimensionOf(level);
        try {
            MinecraftServer server = level.getServer();
            TrialGraph446Store trials = server == null ? null : TrialGraph446Store.get(server);
            int trialCount = trials == null ? -1 : trials.keysOfDimension(dim).size();
            ChestGraph396Store chests = server == null ? null : ChestGraph396Store.get(server);
            int chestCount = chests == null ? -1 : chests.keys().size();
            out.add("графов в сторах: trial=" + (trialCount < 0 ? "?" : trialCount)
                    + ", chest=" + (chestCount < 0 ? "?" : chestCount)
                    + " (chest - по всем измерениям)");
        } catch (Throwable failure) {
            out.add("сторы не читаются: " + failure);
        }
        return out;
    }

    /**
     * The blocks around the player, split three ways: a carrier block, a carrier that holds a graph in
     * its own bag, and a carrier whose graph lives only in the store. The third number is the one that
     * decides whether {@code sync} has anything to send at all.
     */
    private static List<String> nearbyLines(ServerPlayer player, ServerLevel level) {
        List<String> out = new ArrayList<String>();
        try {
            ServerChunkCache cache = level.getChunkSource();
            if (cache == null) {
                out.add("чанки недоступны");
                return out;
            }
            int carriers = 0;
            int withGraph = 0;
            int spawners = 0;
            int chests = 0;
            String firstEmpty = null;
            int pcx = ((int) Math.floor(player.getX())) >> 4;
            int pcz = ((int) Math.floor(player.getZ())) >> 4;
            for (int dcx = -CHUNK_REACH; dcx <= CHUNK_REACH; dcx++) {
                for (int dcz = -CHUNK_REACH; dcz <= CHUNK_REACH; dcz++) {
                    LevelChunk chunk = cache.getChunkNow(pcx + dcx, pcz + dcz);
                    if (chunk == null) continue;
                    for (BlockPos pos : chunk.getBlockEntities().keySet()) {
                        if (pos == null) continue;
                        BlockEntity be = chunk.getBlockEntities().get(pos);
                        if (be == null) continue;
                        boolean spawner = TrialSpawnerBridge446.isSpawnerAt(level, pos);
                        boolean chest = ChestGraph396.isChestAt(level, pos);
                        if (!spawner && !chest) continue;
                        carriers++;
                        if (spawner) spawners++;
                        if (chest) chests++;
                        if (BlueprintBlocks477.graphsOf(be) != null) {
                            withGraph++;
                        } else if (firstEmpty == null) {
                            firstEmpty = pos.getX() + " " + pos.getY() + " " + pos.getZ();
                        }
                    }
                }
            }
            out.add("рядом (±" + CHUNK_REACH + " чанка): носителей=" + carriers
                    + " (спаунеров=" + spawners + ", сундуков=" + chests + ")"
                    + ", из них с графом в самом блоке=" + withGraph);
            if (carriers == 0) {
                out.add("рядом нет ни спаунера Trial Tuner, ни сундука этого мода -"
                        + " встаньте вплотную к постройке (в тот же чанк) и повторите");
            } else if (withGraph == 0) {
                out.add("носители есть, но граф в блоке пуст (первый: " + firstEmpty + ")"
                        + " - выполните /settledlands anchor seal, потом sync");
            } else {
                out.add("sync отправит " + withGraph + " блок(ов) - сохраняйте схематику после sync");
            }
        } catch (Throwable failure) {
            out.add("обход блоков не удался: " + failure);
        }
        return out;
    }

    /** The bag of one block, for a gate: which of the two graph keys it holds. Never throws. */
    public static String keysOf(BlockEntity be) {
        if (be == null) return "";
        try {
            CompoundTag pd = ((IBlockEntityExtension) be).getPersistentData();
            if (pd == null) return "";
            StringBuilder sb = new StringBuilder();
            if (pd.contains(TrialGraph446.BE_GRAPH_TAG, 10)) sb.append(TrialGraph446.BE_GRAPH_TAG);
            if (pd.contains(ChestGraph396.BE_GRAPH_TAG, 10)) {
                if (sb.length() > 0) sb.append(',');
                sb.append(ChestGraph396.BE_GRAPH_TAG);
            }
            return sb.toString();
        } catch (Throwable failure) {
            return "";
        }
    }
}
