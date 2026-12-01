package dev.settledlands.npc;

import dev.settledlands.trial.TrialControlActions446;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.phys.AABB;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 461: Server-side placement engine for {@link CreateBlockNode461} ({@code Создать блок}).
 *
 * <p>Supports NPC, common, block, door, chest, and trial spawner graphs across both player-driven
 * and autonomous server-only ({@code Timer} / {@code Time} / {@code Trial}) runs, relative
 * {@code ~offset} coordinates, cross-dimension placement, {@code [prop=val]} blockstate parsing,
 * {@code replace} / {@code keep} / {@code destroy} modes, {@code %var%} / template substitutions,
 * and blue entity-wire anchoring.</p>
 */
public final class CreateBlockActions461 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/CreateBlock461");

    private CreateBlockActions461() {}

    public static boolean execute(ServerPlayer player, GuideNpc npc, String action) {
        return executeFull(player, null, npc, null, null, action);
    }

    public static boolean executeForEntity(Entity entity, GuideNpc npc, String action) {
        ServerPlayer sp = entity instanceof ServerPlayer p ? p : null;
        return executeFull(sp, entity, npc, null, null, action);
    }

    public static boolean executeNode(ServerPlayer player, Entity entity, GuideNpc npc,
            NpcDialogueGraph.Node node) {
        if (node == null || node.action == null) return false;
        return executeFull(player, entity, npc, null, node, node.action);
    }

    public static boolean executeServerOnlyNode(MinecraftServer server, NpcDialogueGraph.Node node) {
        if (node == null || node.action == null) return false;
        return executeFull(null, null, null, server, node, node.action);
    }

    private static boolean executeFull(
            ServerPlayer player,
            Entity entity,
            GuideNpc npc,
            MinecraftServer explicitServer,
            NpcDialogueGraph.Node explicitNode,
            String rawAction) {
        if (rawAction == null || !CreateBlockNode461.isCreateBlockAction(rawAction)
                && !CreateBlockNode461.isStrippedCreateBlockAction(rawAction)) {
            return false;
        }

        VarScopeStore453.TextVarContext ctx = VarScopeStore453.peekTextContext();
        VarScopeStore453.NpcResolveFrame rf = VarScopeStore453.peekResolveFrame();
        VarScopeStore453.BlockWalkFrame bf = VarScopeStore453.peekBlockWalkFrame();

        NpcDialogueGraph graph = ctx != null && ctx.graph != null ? ctx.graph
                : (rf != null && rf.graph != null ? rf.graph
                : (bf != null ? bf.graph : null));
        NpcDialogueGraph.Node node = explicitNode != null ? explicitNode
                : (ctx != null && ctx.node != null ? ctx.node
                : (rf != null ? rf.activeNode : null));
        BlockTalk358.Where where = ctx != null && ctx.where != null ? ctx.where
                : (bf != null ? bf.where : null);
        GuideNpc effNpc = npc != null ? npc
                : (ctx != null && ctx.npc != null ? ctx.npc
                : (rf != null ? rf.npc : null));
        if (graph == null && effNpc != null && node != null) {
            graph = findOwningGraph(effNpc, node);
        }
        ServerPlayer effPlayer = player != null ? player
                : (ctx != null && ctx.player != null ? ctx.player
                : (rf != null ? rf.player : null));
        Entity effEntity = entity != null ? entity
                : (rf != null ? rf.contextEntity : null);
        MinecraftServer server = explicitServer != null ? explicitServer
                : (ctx != null && ctx.server != null ? ctx.server
                : (bf != null && bf.server != null ? bf.server
                : (effPlayer != null ? effPlayer.getServer()
                : (effNpc != null && effNpc.level() != null ? effNpc.level().getServer() : null))));

        if (server == null && where != null && where.level() != null) {
            server = where.level().getServer();
        }
        if (server == null && TrialControlActions446.currentOriginLevel() != null) {
            server = TrialControlActions446.currentOriginLevel().getServer();
        }
        if (server == null) return false;

        // Parse '|' fields BEFORE substituting %var% placeholders so pipes inside values cannot split fields
        CreateBlockNode461.Parsed parsed = CreateBlockNode461.parse(rawAction);
        if (parsed == null) return false;

        String blockSpec = substField(parsed.blockSpec, server, effPlayer, effNpc, where, graph, node);
        String dimStr = substField(parsed.dimension, server, effPlayer, effNpc, where, graph, node);
        String rx = substField(parsed.rx, server, effPlayer, effNpc, where, graph, node);
        String ry = substField(parsed.ry, server, effPlayer, effNpc, where, graph, node);
        String rz = substField(parsed.rz, server, effPlayer, effNpc, where, graph, node);
        String mode = CreateBlockNode461.normalizeMode(
                substField(parsed.mode, server, effPlayer, effNpc, where, graph, node));

        CreateBlockNode461.Parsed resolved = new CreateBlockNode461.Parsed(
                blockSpec, dimStr, rx, ry, rz, mode);

        // Origin resolution:
        // 1. Explicit blue entity wire connected to this node (anchors '~' to target entity)
        // 2. Active execution entity (e.g. RadiusPass / runForEntity) when entity != null & not NPC self
        // 3. TrialControlActions446 origin (trial spawner)
        // 4. Block / Door / Chest graph origin (where)
        // 5. Host NPC
        // 6. Triggering player
        // 7. Overworld (0, 64, 0)
        ServerLevel baseLevel = null;
        BlockPos basePos = null;

        if (node != null && graph != null && BlueLineTarget459.hasBlueEntityWire(graph, node)) {
            Entity blueEnt = resolveBlueEntityOrigin(server, effNpc, effPlayer, graph, node, where);
            if (blueEnt != null && blueEnt.level() instanceof ServerLevel sl) {
                baseLevel = sl;
                basePos = blueEnt.blockPosition();
            } else {
                // Blue entity source is attached, but currently resolved no live target entity:
                // if relative coordinates are used on a gated blue target, skip silently.
                if (hasRelativeCoord(resolved.rx) || hasRelativeCoord(resolved.ry)
                        || hasRelativeCoord(resolved.rz)) {
                    return false;
                }
            }
        }

        if (baseLevel == null && effEntity != null && effEntity.level() instanceof ServerLevel sl) {
            baseLevel = sl;
            basePos = effEntity.blockPosition();
        }
        if (baseLevel == null && TrialControlActions446.currentOriginLevel() != null) {
            baseLevel = TrialControlActions446.currentOriginLevel();
            basePos = TrialControlActions446.currentOriginPos();
        }
        if (baseLevel == null && where != null && where.level() != null) {
            baseLevel = where.level();
            basePos = new BlockPos(where.x(), where.y(), where.z());
        }
        if (baseLevel == null && effNpc != null && effNpc.level() instanceof ServerLevel sl) {
            baseLevel = sl;
            basePos = effNpc.blockPosition();
        }
        if (baseLevel == null && effPlayer != null && effPlayer.level() instanceof ServerLevel sl) {
            baseLevel = sl;
            basePos = effPlayer.blockPosition();
        }
        if (baseLevel == null) {
            baseLevel = server.overworld();
            if (baseLevel == null) return false;
            basePos = new BlockPos(0, 64, 0);
        } else if (basePos == null) {
            basePos = new BlockPos(0, 64, 0);
        }

        ServerLevel targetLevel = resolveLevel(baseLevel, resolved.dimension);
        if (targetLevel == null) return false;

        int tx = resolved.resolveX(basePos.getX());
        int ty = resolved.resolveY(basePos.getY());
        int tz = resolved.resolveZ(basePos.getZ());
        if (ty < targetLevel.getMinBuildHeight() || ty >= targetLevel.getMaxBuildHeight()) {
            LOG.warn("createblock skipped: y={} outside build height [{}, {})",
                    ty, targetLevel.getMinBuildHeight(), targetLevel.getMaxBuildHeight());
            return false;
        }
        BlockPos targetPos = new BlockPos(tx, ty, tz);
        if (!targetLevel.hasChunkAt(targetPos) || !targetLevel.isLoaded(targetPos)) {
            LOG.warn("createblock skipped: chunk at {} in {} is not loaded",
                    targetPos, resolved.dimension);
            return false;
        }

        BlockState state = resolveBlockState(resolved.blockSpec);
        if (state == null) {
            LOG.warn("createblock skipped: unknown block spec '{}'", resolved.blockSpec);
            return false;
        }

        if (CreateBlockNode461.MODE_KEEP.equals(resolved.mode)) {
            BlockState existing = targetLevel.getBlockState(targetPos);
            if (!existing.isAir()) {
                return false;
            }
            return ((Level) targetLevel).setBlock(targetPos, state, 3);
        }
        if (CreateBlockNode461.MODE_DESTROY.equals(resolved.mode)) {
            BlockState existing = targetLevel.getBlockState(targetPos);
            if (!existing.isAir()) {
                targetLevel.destroyBlock(targetPos, true, null);
            }
            return ((Level) targetLevel).setBlock(targetPos, state, 3);
        }
        return ((Level) targetLevel).setBlock(targetPos, state, 3);
    }

    public static BlockState resolveBlockState(String blockSpec) {
        if (blockSpec == null || blockSpec.isBlank()) return null;
        String trimmed = blockSpec.trim();
        int br = trimmed.indexOf('[');
        String rawId = (br >= 0 ? trimmed.substring(0, br) : trimmed).trim().toLowerCase(Locale.ROOT);
        if (rawId.isEmpty()) return null;
        if (rawId.indexOf(':') < 0) {
            rawId = "minecraft:" + rawId;
        }
        ResourceLocation rl = ResourceLocation.tryParse(rawId);
        if (rl == null) {
            return null;
        }
        Block block = BuiltInRegistries.BLOCK.get(rl);
        ResourceLocation actual = block != null ? BuiltInRegistries.BLOCK.getKey(block) : null;
        if (block == null || !rl.equals(actual)) {
            return null;
        }
        BlockState state = block.defaultBlockState();
        if (state == null) return null;

        if (br >= 0) {
            int close = trimmed.lastIndexOf(']');
            String propBody = close > br ? trimmed.substring(br + 1, close) : trimmed.substring(br + 1);
            if (!propBody.isBlank()) {
                var def = block.getStateDefinition();
                if (def != null) {
                    for (String pair : propBody.split(",")) {
                        int eq = pair.indexOf('=');
                        if (eq <= 0) continue;
                        String k = pair.substring(0, eq).trim();
                        String v = pair.substring(eq + 1).trim();
                        if (k.isEmpty() || v.isEmpty()) continue;
                        Property<?> prop = def.getProperty(k);
                        if (prop != null) {
                            state = applyProperty(state, prop, v);
                        }
                    }
                }
            }
        }
        return state;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private static BlockState applyProperty(BlockState state, Property prop, String rawVal) {
        Optional<?> parsed = prop.getValue(rawVal);
        if (parsed != null && parsed.isPresent()) {
            Object updated = state.setValue(prop, (Comparable) parsed.get());
            if (updated instanceof BlockState bs) {
                return bs;
            }
        }
        return state;
    }

    private static Entity resolveBlueEntityOrigin(
            MinecraftServer server,
            GuideNpc npc,
            ServerPlayer player,
            NpcDialogueGraph graph,
            NpcDialogueGraph.Node node,
            BlockTalk358.Where where) {
        if (npc != null) {
            return VarScopeStore453.resolveNpcBlueEntity(npc, graph, node);
        }
        if (where != null && where.level() != null) {
            ServerPlayer sp = BlueLineTarget459.resolveBlockLineBluePlayer(player, graph, node, where);
            if (sp != null) return sp;
            int srcId = VarDataNode453.entityInput(graph, node);
            NpcDialogueGraph.Node src = srcId >= 0 ? graph.get(srcId) : null;
            if (src != null && src.type == NpcDialogueGraph.CHECK) {
                double r = Math.max(1.0D, Math.min(128.0D,
                        src.checkRadius > 0 ? src.checkRadius : 8.0D));
                double cx = where.x() + 0.5D;
                double cy = where.y() + 0.5D;
                double cz = where.z() + 0.5D;
                AABB box = new AABB(cx - r, cy - r, cz - r, cx + r, cy + r, cz + r);
                List<Entity> list = where.level().getEntitiesOfClass(Entity.class, box,
                        e -> e != null && e.isAlive() && !e.isRemoved());
                boolean square = RadiusZone456.isSquare(src);
                Entity best = null;
                double bestD2 = Double.MAX_VALUE;
                for (int i = 0; i < list.size(); i++) {
                    Entity cand = list.get(i);
                    if (src.checkTarget == NpcDialogueGraph.TARGET_PLAYER
                            && !(cand instanceof ServerPlayer)) {
                        continue;
                    }
                    if (square) {
                        if (!RadiusZone456.isInsideBox(cx, cy, cz,
                                cand.getX(), cand.getY(), cand.getZ(), r)) {
                            continue;
                        }
                    } else if (cand.distanceToSqr(cx, cy, cz) > r * r) {
                        continue;
                    }
                    double d2 = cand.distanceToSqr(cx, cy, cz);
                    if (d2 < bestD2) {
                        bestD2 = d2;
                        best = cand;
                    }
                }
                return best;
            }
        }
        return null;
    }

    private static NpcDialogueGraph findOwningGraph(GuideNpc npc, NpcDialogueGraph.Node node) {
        if (npc == null || node == null) return null;
        NpcProfile prof = npc.profile();
        if (prof == null) return null;
        if (prof.dialogueGraph != null && prof.dialogueGraph.get(node.id) == node) {
            return prof.dialogueGraph;
        }
        if (prof.walkGraph != null && prof.walkGraph.get(node.id) == node) {
            return prof.walkGraph;
        }
        if (prof.animGraph != null && prof.animGraph.get(node.id) == node) {
            return prof.animGraph;
        }
        return null;
    }

    private static ServerLevel resolveLevel(ServerLevel baseLevel, String dimensionId) {
        if (baseLevel == null) return null;
        if (dimensionId == null || dimensionId.isBlank()) return baseLevel;
        ResourceLocation rl = ResourceLocation.tryParse(dimensionId.trim());
        if (rl == null) return null;
        MinecraftServer server = baseLevel.getServer();
        if (server == null) return baseLevel;
        ResourceKey<Level> key = ResourceKey.create(Registries.DIMENSION, rl);
        return server.getLevel(key);
    }

    private static String substField(String raw, MinecraftServer server, ServerPlayer player,
            GuideNpc npc, BlockTalk358.Where where, NpcDialogueGraph graph,
            NpcDialogueGraph.Node node) {
        if (raw == null || raw.indexOf('%') < 0) return raw;
        return VarScopeStore453.substituteVarTokens(raw, server, player, npc, where, graph, node);
    }

    private static boolean hasRelativeCoord(String raw) {
        return raw != null && raw.trim().startsWith("~");
    }
}
