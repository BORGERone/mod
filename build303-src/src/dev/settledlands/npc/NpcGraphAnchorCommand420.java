package dev.settledlands.npc;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

/**
 * Build 420: {@code /settledlands anchor} - the anchor, said in words.
 *
 * <p>The automatic pass is the feature; this command is the handle on it. An author who wants the graphs
 * of the build he is standing in written down <b>now</b> (before saving a blueprint, say) runs
 * {@code /settledlands anchor seal}. {@code list} says what an anchor near him carries, {@code here} says
 * where it is and whether this build has one at all.</p>
 *
 * <p>Registered the way the base jar registers its own commands ({@code NpcEscortCommands},
 * {@code CutsceneCommands}): {@code RegisterCommandsEvent}, the dispatcher, {@link Commands#literal}. No
 * new registration path, nothing to keep in step with the loader.</p>
 */
@EventBusSubscriber(modid = "settledlands")
public final class NpcGraphAnchorCommand420 {

    private static final org.slf4j.Logger LOG =
            org.slf4j.LoggerFactory.getLogger("SettledLands/AnchorCommand420");

    /** A command needs the player: the anchor of a console is a place, and a console has none. */
    private NpcGraphAnchorCommand420() {
    }

    @SubscribeEvent
    public static void onRegisterCommands(RegisterCommandsEvent event) {
        if (event == null || event.getDispatcher() == null) return;
        try {
            LiteralArgumentBuilder<CommandSourceStack> root = Commands.literal("settledlands")
                    .then(Commands.literal("anchor")
                            .then(Commands.literal("seal").executes(NpcGraphAnchorCommand420::seal))
                            .then(Commands.literal("here").executes(NpcGraphAnchorCommand420::here))
                            .then(Commands.literal("list").executes(NpcGraphAnchorCommand420::list))
                            .then(Commands.literal("sync").executes(NpcGraphAnchorCommand420::sync))
                            .then(Commands.literal("status").executes(NpcGraphAnchorCommand420::status))
                            // The bare literal MUST execute on its own. A literal whose only child is a
                            // required argument is not a usable command: Brigadier answers "unknown or
                            // incomplete command" for `/settledlands anchor inspect`, which is exactly
                            // what the author saw. Bare inspect lists the files it can read.
                            .then(Commands.literal("inspect")
                                    .executes(NpcGraphAnchorCommand420::inspectList)
                                    .then(Commands.argument("file",
                                            com.mojang.brigadier.arguments.StringArgumentType.string())
                                            .executes(NpcGraphAnchorCommand420::inspect))));
            event.getDispatcher().register(root);
        } catch (Throwable failure) {
            // Never swallow this in silence: without the command there is no way to reach the feature.
            LOG.error("anchor: the /settledlands anchor command could not be registered", failure);
            BlockTrigger351.fail(failure);
        }
    }

    private static int seal(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        BlockPos at = player.blockPosition();
        boolean done = NpcGraphAnchor420.sealHere(player.serverLevel(), at);
        NpcGraphAnchor420.tell(player, done
                ? "якорь: графы этой постройки записаны в маркер рядом с " + at.getX() + " " + at.getY()
                        + " " + at.getZ()
                : "якорь: рядом с " + at.getX() + " " + at.getY() + " " + at.getZ()
                        + " нет графов - записывать нечего");
        return done ? 1 : 0;
    }

    private static int here(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        BlockPos at = player.blockPosition();
        NpcGraphAnchor420.tell(player, "якорь: " + NpcGraphAnchor420.describe(player.serverLevel(), at));
        return 1;
    }

    private static int list(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        for (String line : NpcGraphAnchor420.contents(player.serverLevel(), player.blockPosition())) {
            NpcGraphAnchor420.tell(player, line);
        }
        return 1;
    }

    /**
     * Build 476: writes the anchors' lists into this player's own client, now.
     *
     * <p>A Create schematic is saved by the client, and an entity's persistent-data bag is never synced
     * by the loader - so the mod sends it. This is the handle to force that before saving a blueprint,
     * and the answer says how many markers went, which is the number the schematic will carry.</p>
     */
    private static int sync(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        int sent = NpcGraphAnchor420.syncBlueprints(player);
        int blocks = BlueprintBlocks477.syncNear(player, true);
        NpcGraphAnchor420.tell(player, "якорь: клиенту отправлено " + sent + " маркер(ов) и " + blocks
                + " блок(ов) с графами - сохраняйте схематику сейчас");
        if (sent == 0 && blocks == 0) {
            NpcGraphAnchor420.tell(player, "якорь: рядом нет графов - сначала /settledlands anchor seal");
        }
        return sent > 0 || blocks > 0 ? 1 : 0;
    }

    /**
     * Build 477: says what a saved {@code .nbt} really carries - the number of graph-carrying blocks,
     * how many of them hold a graph, and whether the marker among the entities is empty. This is the
     * difference between "the export lost it" and "the print dropped it", which until now could only
     * be guessed at.
     */
    private static int inspect(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        String name = com.mojang.brigadier.arguments.StringArgumentType.getString(context, "file");
        java.nio.file.Path path = AnchorSchematicInspect477.find(name);
        for (String line : AnchorSchematicInspect477.report(path)) {
            NpcGraphAnchor420.tell(player, line);
        }
        if (path == null) {
            for (String line : AnchorSchematicInspect477.available()) {
                NpcGraphAnchor420.tell(player, line);
            }
        }
        return path == null ? 0 : 1;
    }

    /** Bare {@code inspect}: the files it can actually see, so the name to pass is not a guess. */
    private static int inspectList(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        for (String line : AnchorSchematicInspect477.available()) {
            NpcGraphAnchor420.tell(player, line);
        }
        return 1;
    }

    /**
     * Build 478: says what is actually loaded and what actually holds a graph, in one screen.
     *
     * <p>Three builds were shipped against a symptom nobody could see the inside of. This answers the
     * questions that were being guessed at: which jar the game really loaded, whether Create is present
     * and was told to keep the NBT, how many graphs the world stores hold, and how many of the blocks
     * around the player carry a graph in their own bag - the bag a schematic exports.</p>
     */
    private static int status(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = player(context);
        if (player == null) return 0;
        for (String line : AnchorDiagnostics478.report(player)) {
            NpcGraphAnchor420.tell(player, line);
        }
        return 1;
    }

    private static ServerPlayer player(CommandContext<CommandSourceStack> context) {
        if (context == null || context.getSource() == null) return null;
        try {
            return context.getSource().getPlayerOrException();
        } catch (Throwable failure) {
            return null;
        }
    }

    /** Kept for the shape of the other commands: the source's level, when the game hands one out. */
    static ServerLevel level(CommandSourceStack source) {
        return source == null ? null : source.getLevel();
    }

    /** The one-line answer a console gets - no player, so no chat line to write into. */
    static Component line(String text) {
        return Component.literal(text);
    }
}
