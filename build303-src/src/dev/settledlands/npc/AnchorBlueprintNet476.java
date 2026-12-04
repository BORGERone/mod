package dev.settledlands.npc;

import dev.settledlands.dungeon.CreateAnchorRequirement476;
import dev.settledlands.npc.client.AnchorBlueprintClient476;
import java.util.List;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.network.registration.PayloadRegistrar;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 476: tells the client what an anchor carries, so a blueprint saved on that client carries it too.
 *
 * <p>Sent when a player starts seeing a marker, and again whenever the marker's list actually changes
 * (the anchor pass refreshes every two seconds; {@link AnchorBlueprint476.Seen} keeps an unchanged list
 * off the wire). The client puts it in the marker's own NBT bag, which is exactly the bag vanilla writes
 * into a schematic - see {@link AnchorBlueprint476} for why that bag is empty on a client otherwise.</p>
 *
 * <p>The same registration also tells Create that the marker costs nothing to print. Without that the
 * schematicannon skips it in silence: {@code ItemRequirement.of(Entity)} answers {@code INVALID} for
 * every entity it has no requirement for, and the cannon's {@code tickPrinter} drops an INVALID target
 * with the status "searching". That is why a pasted build had no anchor at all.</p>
 */
@EventBusSubscriber(modid = "settledlands", bus = EventBusSubscriber.Bus.MOD)
public final class AnchorBlueprintNet476 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/AnchorBlueprint476");

    private static final AnchorBlueprint476.Seen TOLD = new AnchorBlueprint476.Seen();
    private static final AnchorBlueprint476.Feed RECEIVED = new AnchorBlueprint476.Feed();

    private AnchorBlueprintNet476() {
    }

    /** One part of one marker: {@code entityId|index|total|base64}. */
    public record AnchorPart(String wire) implements CustomPacketPayload {

        public static final CustomPacketPayload.Type<AnchorPart> TYPE =
                new CustomPacketPayload.Type<>(
                        ResourceLocation.fromNamespaceAndPath("settledlands", "anchor_blueprint"));

        public static final StreamCodec<RegistryFriendlyByteBuf, AnchorPart> STREAM_CODEC =
                StreamCodec.composite(ByteBufCodecs.STRING_UTF8, AnchorPart::wire, AnchorPart::new);

        @Override
        public CustomPacketPayload.Type<AnchorPart> type() {
            return TYPE;
        }
    }

    @SubscribeEvent
    public static void onRegisterPayloads(RegisterPayloadHandlersEvent event) {
        if (event == null) return;
        try {
            PayloadRegistrar registrar = event.registrar("1");
            registrar.playToClient(AnchorPart.TYPE, AnchorPart.STREAM_CODEC,
                    (payload, context) -> context.enqueueWork(() -> onPart(payload)));
        } catch (Throwable failure) {
            LOG.warn("anchor: failed to register settledlands:anchor_blueprint: " + failure);
        }
        // Both sides, once, while the mods are loading: Create's requirement registries are plain
        // static maps and exist by now, and the cannon asks for a requirement long after this.
        CreateAnchorRequirement476.ensureRegistered();
        // Build 477: and tell Create to KEEP the NBT of the blocks that carry a graph. Without this a
        // printed spawner arrives with no data at all, whatever the anchor carried.
        dev.settledlands.dungeon.CreateSafeNbt477.ensureRegistered();
    }

    // ---- server -> client ---------------------------------------------------

    /** Tells every player who can see this marker what it carries, unless they were told already. */
    public static int syncToTrackers(Entity marker) {
        if (marker == null || marker.isRemoved()) return 0;
        try {
            CompoundTag copy = NpcGraphAnchor420.blueprintCopy(marker);
            String body = AnchorBlueprint476.encode(copy);
            if (body.isEmpty()) return 0;
            String key = "*:" + marker.getUUID();
            if (!TOLD.changed(key, AnchorBlueprint476.fingerprintOf(body))) return 0;
            List<String> parts = AnchorBlueprint476.split(body);
            if (parts.isEmpty() || parts.size() > AnchorBlueprint476.MAX_PARTS) {
                LOG.warn("anchor: a marker's list is too big for a blueprint copy (" + parts.size()
                        + " parts) - it was not sent");
                return 0;
            }
            for (int i = 0; i < parts.size(); i++) {
                PacketDistributor.sendToPlayersTrackingEntity(marker,
                        new AnchorPart(AnchorBlueprint476.wire(marker.getId(), i, parts.size(), parts.get(i))));
            }
            return parts.size();
        } catch (Throwable failure) {
            LOG.warn("anchor: a marker's blueprint copy could not be sent: " + failure);
            return 0;
        }
    }

    /** Tells one player, always - a client that just started seeing the marker has nothing yet. */
    public static int syncToPlayer(ServerPlayer player, Entity marker) {
        if (player == null || marker == null || marker.isRemoved()) return 0;
        try {
            String body = AnchorBlueprint476.encode(NpcGraphAnchor420.blueprintCopy(marker));
            if (body.isEmpty()) return 0;
            List<String> parts = AnchorBlueprint476.split(body);
            if (parts.isEmpty() || parts.size() > AnchorBlueprint476.MAX_PARTS) return 0;
            for (int i = 0; i < parts.size(); i++) {
                PacketDistributor.sendToPlayer(player,
                        new AnchorPart(AnchorBlueprint476.wire(marker.getId(), i, parts.size(), parts.get(i))));
            }
            return parts.size();
        } catch (Throwable failure) {
            LOG.warn("anchor: a marker's blueprint copy could not be sent to a player: " + failure);
            return 0;
        }
    }

    /** Forgets what a player was told, so the next pass tells him again. */
    public static void forget(Entity marker) {
        if (marker != null) TOLD.forget("*:" + marker.getUUID());
    }

    // ---- client -------------------------------------------------------------

    private static void onPart(AnchorPart payload) {
        if (payload == null) return;
        handleWire(payload.wire());
    }

    /**
     * One received line, all the way to the marker's own NBT. Kept apart from the payload handler so the
     * whole road - part, join, decode, write - can be walked without a network.
     */
    public static boolean handleWire(String line) {
        AnchorBlueprint476.Part part = AnchorBlueprint476.parse(line);
        if (part == null) return false;
        String whole = RECEIVED.accept(part);
        if (whole == null) return false;
        CompoundTag tag = AnchorBlueprint476.decode(whole);
        if (tag == null) return false;
        return AnchorBlueprintClient476.apply(part.entityId, tag);
    }
}
