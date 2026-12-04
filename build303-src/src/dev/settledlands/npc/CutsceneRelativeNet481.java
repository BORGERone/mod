package dev.settledlands.npc;

import dev.settledlands.npc.client.CutsceneRelativeScreen481;
import java.util.List;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import net.neoforged.neoforge.network.registration.PayloadRegistrar;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 481: carries a scene's «от блока» settings between the studio and the server.
 *
 * <p>Two directions on one payload type, the shape {@code AnchorBlueprintNet476} uses: a single string
 * field, because that is the one {@code StreamCodec.composite} overload the mod's mirrors carry. The
 * encoding lives in {@link CutsceneRelativeWire481}, which has no Minecraft import and is probed on its
 * own.</p>
 *
 * <p>Server to client: the settings plus the keyframe count and the anchor's recorded position, so the
 * studio can say which point of the recording is the anchor without the whole track crossing the wire.
 * Client to server: only what the author can set - the count and the anchor position the client sends are
 * ignored, and the server answers with its own.</p>
 */
@EventBusSubscriber(modid = "settledlands", bus = EventBusSubscriber.Bus.MOD)
public final class CutsceneRelativeNet481 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/CutsceneRelative481");

    /** The longest wire this accepts; a scene name is at most 32 chars and the numbers are bounded. */
    private static final int MAX_WIRE = 512;

    private CutsceneRelativeNet481() {
    }

    public record Rel(String wire) implements CustomPacketPayload {

        public static final CustomPacketPayload.Type<Rel> TYPE =
                new CustomPacketPayload.Type<>(
                        ResourceLocation.fromNamespaceAndPath("settledlands", "cutscene_relative"));

        public static final StreamCodec<RegistryFriendlyByteBuf, Rel> STREAM_CODEC =
                StreamCodec.composite(ByteBufCodecs.STRING_UTF8, Rel::wire, Rel::new);

        @Override
        public CustomPacketPayload.Type<Rel> type() {
            return TYPE;
        }
    }

    @SubscribeEvent
    public static void onRegisterPayloads(RegisterPayloadHandlersEvent event) {
        if (event == null) return;
        try {
            PayloadRegistrar registrar = event.registrar("1");
            registrar.playToClient(Rel.TYPE, Rel.STREAM_CODEC,
                    (payload, context) -> context.enqueueWork(() -> onClient(payload)));
            registrar.playToServer(Rel.TYPE, Rel.STREAM_CODEC,
                    (payload, context) -> context.enqueueWork(() -> onServer(payload, context)));
        } catch (Throwable failure) {
            LOG.warn("cutscene: failed to register settledlands:cutscene_relative: " + failure);
        }
    }

    // ---- server -> client ---------------------------------------------------

    /** Tells this player what the scene is set to, and where its anchor sits in the recording. */
    public static void sendTo(ServerPlayer player, String name) {
        if (player == null || name == null || name.isEmpty()) return;
        try {
            MinecraftServer server = player.getServer();
            if (server == null) return;
            CutsceneStorage storage = CutsceneStorage.get(server);
            CutsceneRelative481.Settings settings = CutsceneRelative481.settingsOf(storage, name);
            List<double[]> keys = storage.scene(name);
            int count = keys == null ? 0 : keys.size();
            int anchor = count == 0 ? 0 : Math.max(0, Math.min(count - 1, settings.anchor));
            double ax = 0.0D;
            double ay = 0.0D;
            double az = 0.0D;
            if (count > 0) {
                double[] key = keys.get(anchor);
                if (key != null && key.length >= CutsceneRelative481.KEY_LEN) {
                    ax = key[CutsceneRelative481.X];
                    ay = key[CutsceneRelative481.Y];
                    az = key[CutsceneRelative481.Z];
                }
            }
            String wire = CutsceneRelativeWire481.encode(CutsceneRelativeWire481.KIND_VIEW,
                    new CutsceneRelativeWire481.View(name, settings, count, ax, ay, az));
            if (wire.isEmpty() || wire.length() > MAX_WIRE) return;
            PacketDistributor.sendToPlayer(player, new Rel(wire));
        } catch (Throwable failure) {
            LOG.warn("cutscene: failed to send relative settings for '" + name + "': " + failure);
        }
    }

    private static void onClient(Rel payload) {
        if (payload == null) return;
        CutsceneRelativeWire481.View view = CutsceneRelativeWire481.decode(payload.wire());
        if (view == null) return;
        CutsceneRelativeScreen481.applyServerView(view);
    }

    // ---- client -> server ---------------------------------------------------

    private static void onServer(Rel payload,
            net.neoforged.neoforge.network.handling.IPayloadContext context) {
        if (payload == null || context == null) return;
        String wire = payload.wire();
        if (wire == null || wire.isEmpty() || wire.length() > MAX_WIRE) return;
        String kind = CutsceneRelativeWire481.kindOf(wire);
        boolean ask = CutsceneRelativeWire481.KIND_ASK.equals(kind);
        if (!ask && !CutsceneRelativeWire481.KIND_SET.equals(kind)) return;
        CutsceneRelativeWire481.View view = CutsceneRelativeWire481.decode(wire);
        if (view == null || view.name.isEmpty()) return;
        if (!(context.player() instanceof ServerPlayer player)) return;
        // The same permission the studio's own rename and delete ask for.
        if (!player.hasPermissions(2)) return;
        try {
            MinecraftServer server = player.getServer();
            if (server == null) return;
            CutsceneStorage storage = CutsceneStorage.get(server);
            if (storage.scene(view.name) == null) return;
            // A question is answered, never stored - otherwise opening the studio would reset the scene.
            if (!ask && !CutsceneRelative481.setSettings(storage, view.name, view.settings)) return;
            sendTo(player, view.name);
        } catch (Throwable failure) {
            LOG.warn("cutscene: failed to store relative settings for '" + view.name + "': " + failure);
        }
    }

    /** What the studio calls when the author presses «Сохранить». */
    public static void sendSettings(String name, CutsceneRelative481.Settings settings) {
        if (name == null || name.isEmpty() || settings == null) return;
        String wire = CutsceneRelativeWire481.encodeSettings(name, settings);
        if (wire.isEmpty() || wire.length() > MAX_WIRE) return;
        PacketDistributor.sendToServer(new Rel(wire));
    }

    /** What the studio calls when it opens, to ask for the scene's current settings. */
    public static void request(String name) {
        if (name == null || name.isEmpty()) return;
        PacketDistributor.sendToServer(new Rel(CutsceneRelativeWire481.encodeAsk(name)));
    }
}
