package dev.settledlands.npc;

import java.util.Collections;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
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

    private static final double RING_LIFT = 0.12D;

    public interface ZoneShapeHost {
        boolean settledlands$isSquareZone456();

        void settledlands$setSquareZone456(boolean square);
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

    private RadiusZone456() {}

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
     * Build 467: renders the square zone border as a ring of particles that <b>travel around the
     * perimeter</b>, exactly like the circular ring travels around the circle. Previously the square
     * only had a few slow edge sparks that read as static; now a dense ring of points steps around
     * the four edges every visual tick, so the motion is clearly visible in square mode too.
     *
     * <p>The travel phase uses the same {@code (gameTime / VISUAL_PERIOD) * RING_STEP} clock as the
     * circle, so both shapes animate at the same speed. Point density scales with the perimeter
     * (~1 point per block, minimum 12) so the square footprint stays readable at any size.</p>
     */
    public static void drawSquareOutline(ServerLevel level, double cx, double y, double cz,
            int r, long gameTime) {
        if (level == null) return;
        int clamped = Math.max(1, Math.min(96, r));
        double py = y + RING_LIFT;
        double minX = cx - clamped;
        double minZ = cz - clamped;
        double side = clamped * 2.0D;
        double perimeter = side * 4.0D;
        int points = Math.max(12, (int) Math.round(perimeter));
        double phaseFrac = travelPhase(gameTime);
        for (int i = 0; i < points; i++) {
            double t = (phaseFrac + (double) i / (double) points) % 1.0D;
            double[] xz = squareOutlinePoint(minX, minZ, side, t);
            spark(level, xz[0], py, xz[1]);
        }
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
