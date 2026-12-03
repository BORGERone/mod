package dev.settledlands.npc;

import java.util.Collections;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/**
 * Build 456: Square vs Circular zone shape for radius nodes ({@link NpcDialogueGraph#CHECK} "В радиусе"
 * and {@link NpcDialogueGraph#RADIUS} "Цель") across NPC, block, door, chest, and trial graphs.
 *
 * <p>Stores the boolean zone-shape flag directly on {@link NpcDialogueGraph.Node} via
 * {@link ZoneShapeHost} (with WeakHashMap fallback), evaluates exact Chebyshev box containment
 * {@code |dx| <= r && |dy| <= r && |dz| <= r} matching the square particle outline rendered in
 * the world, and provides lightweight frame/context holders kept outside {@code dev.settledlands.mixin}.</p>
 */
public final class RadiusZone456 {

    public static final String NBT_SQUARE_ZONE = "SquareZone456";
    /**
     * Build 468: per-node radius-ring height, in blocks above the terrain surface. Build 470 fixed
     * what that surface means: the ring sits on the top face of the topmost block, not inside it.
     */
    public static final String NBT_RADIUS_HEIGHT = "RadiusHeight468";
    public static final int DEFAULT_HEIGHT = 1;
    public static final int MAX_HEIGHT = 64;

    private static final double RING_LIFT = 0.12D;

    public interface ZoneShapeHost {
        boolean settledlands$isSquareZone456();

        void settledlands$setSquareZone456(boolean square);
    }

    /** Build 468: stores the ring height directly on the node (mirrors {@link ZoneShapeHost}). */
    public interface ZoneHeightHost {
        int settledlands$radiusHeight468();

        void settledlands$setRadiusHeight468(int height);
    }

    /** Lightweight pass context for {@code RadiusPass354} &amp; {@code GuideDialogue} radius checks. */
    public static final class CheckZoneCtx {
        public final boolean square;
        public final double radius;

        public CheckZoneCtx(boolean square, double radius) {
            this.square = square;
            this.radius = radius;
        }
    }

    /** Lightweight state carrier for {@code GuideDialogue.expandRadiusAttachments} / {@code initiatorExecutesWithRadiusGate}. */
    public static final class AttachZoneState {
        public NpcDialogueGraph.Node currentNode;
        public double radius;
    }

    private static final Map<NpcDialogueGraph.Node, Boolean> FALLBACK_SQUARE =
            Collections.synchronizedMap(new WeakHashMap<>());
    private static final Map<NpcDialogueGraph.Node, Integer> FALLBACK_HEIGHT =
            Collections.synchronizedMap(new WeakHashMap<>());

    private RadiusZone456() {}

    /** Clamps a ring height to {@code [1, MAX_HEIGHT]}; an unset node field (0) reads as the default 1. */
    public static int clampHeight(int height) {
        return Math.max(DEFAULT_HEIGHT, Math.min(MAX_HEIGHT, height));
    }

    /** Build 468: the ring height of a radius node (default {@link #DEFAULT_HEIGHT}). */
    public static int getHeight(NpcDialogueGraph.Node node) {
        if (node == null) return DEFAULT_HEIGHT;
        Object raw = node;
        if (raw instanceof ZoneHeightHost host) {
            return clampHeight(host.settledlands$radiusHeight468());
        }
        Integer v = FALLBACK_HEIGHT.get(node);
        return v == null ? DEFAULT_HEIGHT : clampHeight(v);
    }

    public static void setHeight(NpcDialogueGraph.Node node, int height) {
        if (node == null) return;
        int v = clampHeight(height);
        Object raw = node;
        if (raw instanceof ZoneHeightHost host) {
            host.settledlands$setRadiusHeight468(v);
        } else if (v != DEFAULT_HEIGHT) {
            FALLBACK_HEIGHT.put(node, v);
        } else {
            FALLBACK_HEIGHT.remove(node);
        }
    }

    public static boolean isSquare(NpcDialogueGraph.Node node) {
        if (node == null || !RadiusPass354.isRadiusNode(node)) return false;
        Object raw = node;
        if (raw instanceof ZoneShapeHost host) {
            return host.settledlands$isSquareZone456();
        }
        return Boolean.TRUE.equals(FALLBACK_SQUARE.get(node));
    }

    public static void setSquare(NpcDialogueGraph.Node node, boolean square) {
        if (node == null) return;
        Object raw = node;
        if (raw instanceof ZoneShapeHost host) {
            host.settledlands$setSquareZone456(square);
        } else if (square) {
            FALLBACK_SQUARE.put(node, Boolean.TRUE);
        } else {
            FALLBACK_SQUARE.remove(node);
        }
    }

    public static boolean isInsideBox(double ox, double oy, double oz,
            double px, double py, double pz, double radius) {
        return Math.abs(px - ox) <= radius
                && Math.abs(py - oy) <= radius
                && Math.abs(pz - oz) <= radius;
    }

    public static boolean isWithinNpcZone(Entity origin, Entity target, double radius,
            boolean square) {
        if (origin == null || target == null) return false;
        if (!square) {
            return origin.distanceToSqr(target) <= radius * radius;
        }
        return isInsideBox(origin.getX(), origin.getY(), origin.getZ(),
                target.getX(), target.getY(), target.getZ(), radius);
    }

    public static boolean isWithinVecZone(Vec3 origin, Entity target, double radius,
            boolean square) {
        if (origin == null || target == null) return false;
        if (!square) {
            return target.distanceToSqr(origin.x, origin.y, origin.z) <= radius * radius;
        }
        return isInsideBox(origin.x, origin.y, origin.z,
                target.getX(), target.getY(), target.getZ(), radius);
    }

    /** Visual tick period and angular step, mirrored from {@code RadiusPass354}'s circle ring. */
    private static final long VISUAL_PERIOD = 2L;
    private static final double RING_STEP = Math.PI / 20.0D;
    private static final double TAU = Math.PI * 2.0D;
    /**
     * Build 468: the square ring uses the SAME sparse point count as the circle (12). A dense ring
     * (~1 point per block) reads as a static outline because a uniform band shifting under itself
     * shows no gaps to track; a handful of discrete points travelling around the perimeter makes the
     * motion obvious, exactly like the circular ring.
     */
    private static final int SQUARE_RING_POINTS = 12;

    /**
     * Build 467: renders the square zone border as a ring of particles that <b>travel around the
     * perimeter</b>, exactly like the circular ring travels around the circle. Previously the square
     * only had a few slow edge sparks that read as static; now a dense ring of points steps around
     * the four edges every visual tick, so the motion is clearly visible in square mode too.
     *
     * <p>The travel phase uses the same {@code (gameTime / VISUAL_PERIOD) * RING_STEP} clock as the
     * circle, so both shapes animate at the same speed. Build 468: the ring is a sparse set of
     * {@link #SQUARE_RING_POINTS} discrete points (like the circle's 12), not a dense per-block band,
     * so the travel is clearly visible instead of reading as a static outline.</p>
     */
    public static void drawSquareOutline(ServerLevel level, double cx, double y, double cz,
            int r, long gameTime, int height) {
        if (level == null) return;
        int clamped = Math.max(1, Math.min(96, r));
        int h = clampHeight(height);
        double minX = cx - clamped;
        double minZ = cz - clamped;
        double side = clamped * 2.0D;
        double phaseFrac = travelPhase(gameTime);
        for (int i = 0; i < SQUARE_RING_POINTS; i++) {
            double t = (phaseFrac + (double) i / (double) SQUARE_RING_POINTS) % 1.0D;
            double[] xz = squareOutlinePoint(minX, minZ, side, t);
            double py = ringY(level, xz[0], xz[1], y, h);
            spark(level, xz[0], py, xz[1]);
        }
    }

    /**
     * Build 468: the circular ring, drawn with the same sparse travelling points as
     * {@code RadiusPass354.ring} but draping over the terrain and lifted by the node's ring height,
     * so a circle and a square share one look. Each point sits on the surface of the topmost solid
     * block at its column, raised by {@code height - 1} blocks (default 1 = on the surface itself),
     * through {@link #ringY} so it is never buried inside a block.
     */
    public static void drawCircleOutline(ServerLevel level, double cx, double y, double cz,
            int r, long gameTime, int height) {
        if (level == null) return;
        int clamped = Math.max(1, Math.min(64, r));
        int h = clampHeight(height);
        double phase = ((double) (gameTime / VISUAL_PERIOD) * RING_STEP) % TAU;
        double step = TAU / SQUARE_RING_POINTS;
        for (int i = 0; i < SQUARE_RING_POINTS; i++) {
            double angle = phase + i * step;
            double px = cx + Math.cos(angle) * clamped;
            double pz = cz + Math.sin(angle) * clamped;
            double py = ringY(level, px, pz, y, h);
            spark(level, px, py, pz);
        }
    }

    /**
     * The Y of the bottom face of the topmost solid block at column {@code (x, z)}, found by scanning
     * down from the anchor's own plane. Falls back to {@code anchorY} when no solid block is found
     * (or the level is null), so the ring never disappears over a void.
     *
     * <p>Build 470: the scan starts <b>at</b> {@code anchorY}, not 16 above it. Starting above it let
     * a dungeon ceiling win the scan, which put the ring in the roof instead of on the floor the
     * author is standing on.</p>
     */
    public static double surfaceY(ServerLevel level, double x, double z, double anchorY) {
        if (level == null) return anchorY;
        int bx = (int) Math.floor(x);
        int bz = (int) Math.floor(z);
        int startY = (int) Math.floor(anchorY);
        int minY = startY - 40;
        for (int yy = startY; yy >= minY; yy--) {
            BlockState state = level.getBlockState(new BlockPos(bx, yy, bz));
            if (state != null && !state.isAir()) {
                return yy;
            }
        }
        return anchorY;
    }

    /**
     * Build 470: the Y a ring point is actually drawn at - <b>on top of</b> the terrain, raised by
     * {@code height - 1} blocks.
     *
     * <p>This is the fix for the ring vanishing in builds 468-469. Those builds drew the ring at the
     * <em>bottom</em> face of the topmost block, which is a point <em>inside</em> that solid block:
     * the block's own faces hid every particle, so both the circle and the square disappeared. The
     * ring now sits on the block's top face (the walkable surface), where the point is in air.</p>
     *
     * <p>A second guard makes that promise hold even when the ring crosses a wall or a low ceiling:
     * if the chosen point is still inside a block, it is lifted to the first free cell above it.</p>
     */
    public static double ringY(ServerLevel level, double x, double z, double anchorY, int height) {
        int h = clampHeight(height);
        double top = surfaceY(level, x, z, anchorY) + 1.0D;
        double y = top + (h - 1) + RING_LIFT;
        if (level == null) return y;
        int bx = (int) Math.floor(x);
        int bz = (int) Math.floor(z);
        int by = (int) Math.floor(y);
        for (int i = 0; i < 8; i++) {
            BlockState state = level.getBlockState(new BlockPos(bx, by + i, bz));
            if (state == null || state.isAir()) {
                return (by + i) + RING_LIFT;
            }
        }
        return y;
    }

    /**
     * Normalized travel fraction {@code [0,1)} of the ring at a given game time, on the same clock as
     * the circular ring ({@code (gameTime / VISUAL_PERIOD) * RING_STEP} radians, wrapped to a turn).
     */
    public static double travelPhase(long gameTime) {
        double phase = ((double) (gameTime / VISUAL_PERIOD) * RING_STEP) % TAU;
        return phase / TAU;
    }

    /**
     * Pure geometry: the {@code (x, z)} point at fraction {@code t} (wrapped to {@code [0,1)}) around a
     * square perimeter of side {@code side}, starting at the {@code (minX, minZ)} corner and travelling
     * east → south → west → north back to the start. Headless-testable so the travel can be verified
     * without a live {@code ServerLevel}.
     */
    public static double[] squareOutlinePoint(double minX, double minZ, double side, double t) {
        double perimeter = side * 4.0D;
        double frac = ((t % 1.0D) + 1.0D) % 1.0D;
        double d = frac * perimeter;
        double x;
        double z;
        if (d < side) {
            x = minX + d;
            z = minZ;
        } else if (d < 2.0D * side) {
            x = minX + side;
            z = minZ + (d - side);
        } else if (d < 3.0D * side) {
            x = minX + side - (d - 2.0D * side);
            z = minZ + side;
        } else {
            x = minX;
            z = minZ + side - (d - 3.0D * side);
        }
        return new double[] {x, z};
    }

    private static void spark(ServerLevel level, double x, double y, double z) {
        level.sendParticles(ParticleTypes.ENCHANT, x, y, z, 1, 0.0D, 0.0D, 0.0D, 0.0D);
    }

    public static String shapeName(NpcDialogueGraph.Node node) {
        return Component.translatable(isSquare(node)
                ? "gui.settledlands.radius_shape_square_short"
                : "gui.settledlands.radius_shape_circle_short").getString();
    }
}
