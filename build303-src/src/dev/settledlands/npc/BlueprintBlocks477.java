package dev.settledlands.npc;

import dev.settledlands.chest.ChestGraph396;
import dev.settledlands.chest.ChestGraph396Store;
import dev.settledlands.npc.client.BlueprintBlocksClient477;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialGraph446Store;
import dev.settledlands.trial.TrialSpawnerBridge446;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerChunkCache;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.chunk.LevelChunk;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.common.extensions.IBlockEntityExtension;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.network.registration.PayloadRegistrar;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 477: the graph travels inside the block, not only inside the marker.
 *
 * <p><b>Why build 476 was not enough.</b> Two more seams sit between this mod and Create, and both were
 * proved in Create's own {@code mc1.21.1-6.0.10} sources.</p>
 *
 * <p><b>1. Create throws a third-party block entity's NBT away.</b>
 * {@code BlockHelper.prepareBlockEntityData} starts from {@code data = null} and only fills it when the
 * block opts in:</p>
 *
 * <pre>
 *   CompoundTag data = null;
 *   if (AllBlockTags.SAFE_NBT.matches(blockState)) data = blockEntity.saveWithFullMetadata(access);
 *   else if (writer != null) writer.writeSafe(blockEntity, data = new CompoundTag(), access);
 *   else if (blockEntity instanceof PartialSafeNBT safe) safe.writeSafe(data = new CompoundTag(), access);
 *   else if (Mods.FRAMEDBLOCKS.contains(...)) ...
 *   return NBTProcessors.process(blockState, blockEntity, data, true);
 * </pre>
 *
 * <p>{@code trialtuner:trial_spawner} is none of those - Create's generated
 * {@code data/create/tags/block/safe_nbt.json} lists only its own machines, banners and signs. So every
 * pasted spawner arrived with <b>no NBT at all</b>, and a spawner with no NBT has no graph. The same is
 * true of the chests and barrels that carry {@code SettledLandsChestGraph}. This build ships
 * {@code data/create/tags/block/safe_nbt.json} adding those blocks to that tag, which is the documented
 * way to ask Create to keep a block's data. Both print paths read it: the cannon
 * ({@code SchematicPrinter.getCurrentRequirement} / {@code SchematicannonBlockEntity}) and a creative
 * print ({@code SchematicPlacePacket}).</p>
 *
 * <p><b>2. The client's block entity does not hold the graph either.</b> A schematic is written by the
 * client ({@code SchematicAndQuillHandler.saveSchematic} passes {@code Minecraft.getInstance().level} to
 * {@code SchematicExport.saveSchematic}, which calls {@code StructureTemplate.fillFromWorld}). That
 * exporter asks each block entity for {@code saveWithId} - and NeoForge writes
 * {@code getPersistentData()} into {@code NeoForgeData} on save but <b>never syncs it</b>, exactly as
 * with an entity. {@code BlockEntity.getUpdateTag()} answers an empty tag. So even with the tag fixed,
 * the exported spawner would still be empty: the graph was never on that side to begin with.</p>
 *
 * <p>This class closes that second seam the same way {@link AnchorBlueprintNet476} closed the marker's:
 * the server tells the client what each graph-carrying block holds, and the client writes it into that
 * block's own bag. From there the ordinary vanilla export carries it, Create keeps it because of the
 * tag, and the existing {@link TrialGraph446#syncEmbeddedGraphsNear} /
 * {@link ChestGraph396#syncEmbeddedGraphsNear} put it back into the world stores on the next pass.</p>
 *
 * <p>Blocks are always printed - by the cannon and by a creative print alike - so this road does not
 * depend on an entity being priced, captured or placed. And once the graphs are back in the stores,
 * {@code NpcGraphAnchor420.ensureAnchors} puts a marker beside the build by itself: the anchor comes
 * back even if the marker entity never survived the trip.</p>
 */
@EventBusSubscriber(modid = "settledlands", bus = EventBusSubscriber.Bus.MOD)
public final class BlueprintBlocks477 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/BlueprintBlocks477");

    /** Chunks around a player walked for graph-carrying blocks - the reach the embedded import uses. */
    public static final int CHUNK_REACH = 2;

    private static final AnchorBlueprint476.Seen TOLD = new AnchorBlueprint476.Seen();
    private static final AnchorBlueprint476.Feed RECEIVED = new AnchorBlueprint476.Feed();

    /**
     * Build 479: how long a client is trusted to still hold what it was told.
     *
     * <p><b>Why a memory of "already sent" is not enough.</b> {@link #TOLD} lives on the server and keys on
     * player + dimension + block. The client's copy lives in a block entity, and a block entity is thrown
     * away whenever its chunk unloads - walk two hundred blocks away and back, die and respawn, change
     * dimension, or relog, and the client holds an empty bag while the server still remembers telling it.
     * Nothing ever told it again, because the content had not changed. That is exactly the state the author
     * had to repair by hand with {@code /settledlands anchor sync} before every export.</p>
     *
     * <p>So the memory now expires. Ten seconds after the last send the same block is sent again, whether
     * or not it changed. The pass runs every two seconds and only walks the chunks around a player, so this
     * costs a handful of small packets per player and makes the client's copy self-healing: no command, no
     * timing the export against a sync.</p>
     */
    public static final long RESEND_MS = 10000L;

    /** When each key was last actually sent, so an unchanged block is still re-sent once it goes stale. */
    private static final java.util.Map<String, Long> SENT_AT = new java.util.HashMap<String, Long>();

    private BlueprintBlocks477() {
    }

    /** One part of one block: {@code x,y,z|index|total|base64}. */
    public record BlockPart(String wire) implements CustomPacketPayload {

        public static final CustomPacketPayload.Type<BlockPart> TYPE =
                new CustomPacketPayload.Type<>(
                        ResourceLocation.fromNamespaceAndPath("settledlands", "blueprint_block"));

        public static final StreamCodec<RegistryFriendlyByteBuf, BlockPart> STREAM_CODEC =
                StreamCodec.composite(ByteBufCodecs.STRING_UTF8, BlockPart::wire, BlockPart::new);

        @Override
        public CustomPacketPayload.Type<BlockPart> type() {
            return TYPE;
        }
    }

    @SubscribeEvent
    public static void onRegisterPayloads(RegisterPayloadHandlersEvent event) {
        if (event == null) return;
        try {
            PayloadRegistrar registrar = event.registrar("1");
            registrar.playToClient(BlockPart.TYPE, BlockPart.STREAM_CODEC,
                    (payload, context) -> context.enqueueWork(() -> onPart(payload)));
        } catch (Throwable failure) {
            LOG.warn("blueprint: failed to register settledlands:blueprint_block: " + failure);
        }
    }

    // ---- server -> client ---------------------------------------------------

    /**
     * Tells one player about every graph-carrying block near him.
     *
     * @param force send even when this player was already told this content
     * @return how many blocks were sent
     */
    public static int syncNear(ServerPlayer player, boolean force) {
        if (player == null) return 0;
        ServerLevel level = player.serverLevel();
        if (level == null) return 0;
        ServerChunkCache cache = level.getChunkSource();
        if (cache == null) return 0;
        String dim = BlockTriggerStore351.dimensionOf(level);
        int sent = 0;
        Set<Long> visited = new HashSet<Long>();
        int pcx = ((int) Math.floor(player.getX())) >> 4;
        int pcz = ((int) Math.floor(player.getZ())) >> 4;
        for (int dcx = -CHUNK_REACH; dcx <= CHUNK_REACH; dcx++) {
            for (int dcz = -CHUNK_REACH; dcz <= CHUNK_REACH; dcz++) {
                int cx = pcx + dcx;
                int cz = pcz + dcz;
                long chunkKey = (((long) cx) << 32) ^ (cz & 0xFFFFFFFFL);
                if (!visited.add(Long.valueOf(chunkKey))) continue;
                LevelChunk chunk = cache.getChunkNow(cx, cz);
                if (chunk == null) continue;
                for (BlockPos pos : chunk.getBlockEntities().keySet()) {
                    if (pos == null) continue;
                    BlockEntity be = chunk.getBlockEntities().get(pos);
                    if (be == null) continue;
                    backfill(level, pos, be);
                    if (send(player, dim, pos, be, force)) sent++;
                }
            }
        }
        return sent;
    }

    /**
     * Makes sure the block's own bag holds what the world store knows, before anything is copied out
     * of it. A graph edited before build 438 can live in {@code TrialGraph446Store} /
     * {@code ChestGraph396Store} alone, and then the block itself has nothing to export - the same
     * empty spawner, one seam earlier. Both writes are "only if missing", so a block that already
     * carries its graph is never marked dirty and a chunk is never re-saved for nothing.
     */
    private static void backfill(ServerLevel level, BlockPos pos, BlockEntity be) {
        if (level == null || pos == null || be == null) return;
        try {
            CompoundTag pd = ((IBlockEntityExtension) be).getPersistentData();
            if (pd == null) return;
            MinecraftServer server = level.getServer();
            if (server == null) return;
            if (!pd.contains(TrialGraph446.BE_GRAPH_TAG, 10)
                    && TrialSpawnerBridge446.isSpawnerAt(level, pos)) {
                TrialGraph446Store store = TrialGraph446Store.get(server);
                NpcDialogueGraph graph = store == null ? null
                        : store.graph(TrialGraph446Store.key(level, pos));
                if (graph != null) TrialGraph446.ensureBlockEntityGraph(level, pos, graph);
            }
            if (!pd.contains(ChestGraph396.BE_GRAPH_TAG, 10) && ChestGraph396.isChestAt(level, pos)) {
                ChestGraph396Store store = ChestGraph396Store.get(server);
                NpcDialogueGraph graph = store == null ? null
                        : store.graph(ChestGraph396Store.key(level, pos));
                if (graph != null) ChestGraph396.ensureBlockEntityGraph(level, pos, graph);
            }
        } catch (Throwable failure) {
            // A block that cannot be backfilled is simply sent as it is - never a broken tick.
        }
    }

    /** The graph tags this block carries, or null when it carries none. */
    public static CompoundTag graphsOf(BlockEntity be) {
        if (be == null) return null;
        try {
            CompoundTag pd = ((IBlockEntityExtension) be).getPersistentData();
            if (pd == null) return null;
            CompoundTag out = new CompoundTag();
            if (pd.contains(TrialGraph446.BE_GRAPH_TAG, 10)) {
                CompoundTag inner = pd.getCompound(TrialGraph446.BE_GRAPH_TAG);
                if (inner != null && !inner.isEmpty()) out.put(TrialGraph446.BE_GRAPH_TAG, inner);
            }
            if (pd.contains(ChestGraph396.BE_GRAPH_TAG, 10)) {
                CompoundTag inner = pd.getCompound(ChestGraph396.BE_GRAPH_TAG);
                if (inner != null && !inner.isEmpty()) out.put(ChestGraph396.BE_GRAPH_TAG, inner);
            }
            return out.isEmpty() ? null : out;
        } catch (Throwable failure) {
            return null;
        }
    }

    private static boolean send(ServerPlayer player, String dim, BlockPos pos, BlockEntity be,
            boolean force) {
        try {
            CompoundTag graphs = graphsOf(be);
            if (graphs == null) return false;
            String body = AnchorBlueprint476.encode(graphs);
            if (body.isEmpty()) return false;
            String slot = pos.getX() + "," + pos.getY() + "," + pos.getZ();
            String key = player.getUUID() + "@" + dim + "#" + slot;
            // Remember the content even on a forced send: a forced copy is still the copy this client
            // holds, so the next periodic pass must not send the very same bytes again.
            boolean fresh = TOLD.changed(key, AnchorBlueprint476.fingerprintOf(body));
            // Build 479: an unchanged block is still re-sent once the client's copy may have been thrown
            // away with its chunk. Without this the server remembered telling a client that no longer
            // existed, and the author had to run anchor sync by hand before every export.
            long now = System.currentTimeMillis();
            Long sentAt = SENT_AT.get(key);
            boolean stale = sentAt == null || now - sentAt.longValue() >= RESEND_MS;
            if (!force && !fresh && !stale) return false;
            List<String> parts = AnchorBlueprint476.split(body);
            if (parts.isEmpty() || parts.size() > AnchorBlueprint476.MAX_PARTS) return false;
            for (int i = 0; i < parts.size(); i++) {
                PacketDistributor.sendToPlayer(player, new BlockPart(
                        AnchorBlueprint476.wireSlot(slot, i, parts.size(), parts.get(i))));
            }
            if (SENT_AT.size() > 8192) SENT_AT.clear();
            SENT_AT.put(key, Long.valueOf(now));
            return true;
        } catch (Throwable failure) {
            LOG.warn("blueprint: a block's graphs could not be sent: " + failure);
            return false;
        }
    }

    /**
     * Forgets what players were told, so the next pass tells them again.
     *
     * <p>Build 479: this is now actually called - on login, respawn and dimension change, the three
     * moments a client's world is rebuilt from nothing. Before this build the method existed and nothing
     * ever called it.</p>
     */
    public static void forget() {
        TOLD.clear();
        SENT_AT.clear();
    }

    // ---- client -------------------------------------------------------------

    private static void onPart(BlockPart payload) {
        if (payload == null) return;
        handleWire(payload.wire());
    }

    /**
     * One received line, all the way into the client block entity's own NBT. Kept apart from the payload
     * handler so the whole road - part, join, decode, write - can be walked without a network.
     */
    public static boolean handleWire(String line) {
        AnchorBlueprint476.SlotPart part = AnchorBlueprint476.parseSlot(line);
        if (part == null) return false;
        String whole = RECEIVED.accept(part);
        if (whole == null) return false;
        CompoundTag tag = AnchorBlueprint476.decode(whole);
        if (tag == null) return false;
        int[] at = AnchorBlueprint476.coordinatesOf(part.slot);
        if (at == null) return false;
        return BlueprintBlocksClient477.apply(at[0], at[1], at[2], tag);
    }
}
