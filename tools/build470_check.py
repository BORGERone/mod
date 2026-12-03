#!/usr/bin/env python3
"""Gate (Build 470): the radius ring is drawn where it can be seen, circle and square.

Reuses the full Build 469 suite (which chains 468/467/466/465/464/... and the 449/450 pool checks),
keeping the inherited Probe452 / Probe462 / Probe465 retargets, and adds Probe470: a fake terrain
level that records every particle the ring sends. It proves the regression of builds 468-469 is gone
- the ring is no longer inside the topmost block - and that a ceiling above the anchor no longer
wins the terrain scan.
"""

import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build450_check
import build464_check
import build465_check
import build466_check
import build467_check
import build468_check
import build469_check

VERSION_470 = "0.8.0-build470-radius-ring-visible"

PROBE470_JAVA = r"""
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusZone456;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.state.BlockState;

public class Probe470 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }
    static boolean near(double a, double b) { return Math.abs(a - b) < 1.0e-6D; }

    /** A block state that only answers isAir. */
    static final class St extends BlockState {
        final boolean air;
        St(boolean air) { this.air = air; }
        @Override public boolean isAir() { return air; }
    }

    /**
     * Flat ground whose topmost solid block is {@code ground}, plus a solid ceiling far above the
     * anchor, plus an optional pillar column. Records every particle the ring sends.
     */
    static final class Terrain extends ServerLevel {
        final int ground;
        final int ceiling;
        final int pillarX;
        final int pillarTop;
        final List<double[]> points = new ArrayList<double[]>();
        Terrain(int ground, int ceiling, int pillarX, int pillarTop) {
            this.ground = ground; this.ceiling = ceiling;
            this.pillarX = pillarX; this.pillarTop = pillarTop;
        }
        @Override public BlockState getBlockState(BlockPos p) {
            int y = p.getY();
            boolean solid = y <= ground || y == ceiling
                    || (pillarTop > ground && p.getX() == pillarX && y <= pillarTop);
            return new St(!solid);
        }
        boolean airAt(double x, double y, double z) {
            return getBlockState(new BlockPos((int) Math.floor(x), (int) Math.floor(y),
                    (int) Math.floor(z))).isAir();
        }
        @Override public int sendParticles(ParticleOptions t, double x, double y, double z,
                int count, double dx, double dy, double dz, double speed) {
            points.add(new double[] { x, y, z });
            return 1;
        }
    }

    public static void main(String[] args) {
        // Ground top face = 63 (topmost solid block 62). Anchor = 63, the plane the old, visible
        // ring used. The ceiling at 70 sits inside the window builds 468-469 scanned (anchor+16),
        // so it would have won there and put the ring in the roof; it must NOT win now.
        Terrain flat = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        check(near(RadiusZone456.surfaceY(flat, 10.5D, 20.5D, 63.0D), 62.0D),
                "surfaceY finds the floor, not the ceiling");
        double y1 = RadiusZone456.ringY(flat, 10.5D, 20.5D, 63.0D, 1);
        check(near(y1, 63.12D), "default height puts the ring on the surface (63.12)");
        check(y1 > 63.0D, "ring is above the topmost block, not inside it");
        check(flat.airAt(10.5D, y1, 20.5D), "the ring point is in air");
        check(!near(y1, 62.12D), "not the buried 468/469 position");

        // Height raises it one block per step.
        check(near(RadiusZone456.ringY(flat, 10.5D, 20.5D, 63.0D, 2), 64.12D), "height 2 -> 64.12");
        check(near(RadiusZone456.ringY(flat, 10.5D, 20.5D, 63.0D, 5), 67.12D), "height 5 -> 67.12");
        check(near(RadiusZone456.ringY(flat, 10.5D, 20.5D, 63.0D, 0), 63.12D), "height 0 clamps to 1");
        check(near(RadiusZone456.ringY(null, 10.5D, 20.5D, 63.0D, 1), 64.12D),
                "no level: still above the anchor plane");

        // A pillar the ring crosses: the point is lifted out of it instead of being buried.
        Terrain wall = new Terrain(62, 70, 10, 70);
        double wy = RadiusZone456.ringY(wall, 10.5D, 20.5D, 63.0D, 1);
        check(wy > 70.0D, "a wall column lifts the ring above the wall");
        check(wall.airAt(10.5D, wy, 20.5D), "the lifted point is in air");

        // ---- the circle really sends visible particles -----------------------------------
        Terrain circle = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        RadiusZone456.drawCircleOutline(circle, 100.5D, 63.0D, 100.5D, 8, 0L, 1);
        check(circle.points.size() == 12, "circle sends 12 sparse points");
        for (int i = 0; i < circle.points.size(); i++) {
            double[] p = circle.points.get(i);
            check(near(p[1], 63.12D), "circle point " + i + " is on the surface");
            check(circle.airAt(p[0], p[1], p[2]), "circle point " + i + " is in air");
        }

        // ---- the square does too, and it travels ------------------------------------------
        Terrain square = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        RadiusZone456.drawSquareOutline(square, 100.5D, 63.0D, 100.5D, 8, 0L, 1);
        check(square.points.size() == 12, "square sends 12 sparse points");
        for (int i = 0; i < square.points.size(); i++) {
            double[] p = square.points.get(i);
            check(near(p[1], 63.12D), "square point " + i + " is on the surface");
            check(square.airAt(p[0], p[1], p[2]), "square point " + i + " is in air");
        }
        Terrain moved = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        RadiusZone456.drawSquareOutline(moved, 100.5D, 63.0D, 100.5D, 8, 40L, 1);
        boolean anyMoved = false;
        for (int i = 0; i < square.points.size(); i++) {
            double[] a = square.points.get(i);
            double[] b = moved.points.get(i);
            if (!near(a[0], b[0]) || !near(a[2], b[2])) anyMoved = true;
        }
        check(anyMoved, "the square ring travels around the perimeter");
        Terrain circleMoved = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        RadiusZone456.drawCircleOutline(circleMoved, 100.5D, 63.0D, 100.5D, 8, 40L, 1);
        boolean circleAnyMoved = false;
        for (int i = 0; i < circle.points.size(); i++) {
            double[] a = circle.points.get(i);
            double[] b = circleMoved.points.get(i);
            if (!near(a[0], b[0]) || !near(a[2], b[2])) circleAnyMoved = true;
        }
        check(circleAnyMoved, "the circle ring travels too");

        // A raised node height reaches the particles of both shapes.
        Terrain raised = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        RadiusZone456.drawCircleOutline(raised, 100.5D, 63.0D, 100.5D, 8, 0L, 3);
        for (int i = 0; i < raised.points.size(); i++) {
            check(near(raised.points.get(i)[1], 65.12D), "raised circle point " + i);
        }
        Terrain raisedSq = new Terrain(62, 70, Integer.MIN_VALUE, -1);
        RadiusZone456.drawSquareOutline(raisedSq, 100.5D, 63.0D, 100.5D, 8, 0L, 3);
        for (int i = 0; i < raisedSq.points.size(); i++) {
            check(near(raisedSq.points.get(i)[1], 65.12D), "raised square point " + i);
        }

        // Over a void the ring keeps the anchor plane instead of disappearing.
        Terrain voidLevel = new Terrain(-1000, -1000, Integer.MIN_VALUE, -1);
        double vy = RadiusZone456.ringY(voidLevel, 10.5D, 20.5D, 63.0D, 1);
        check(near(vy, 64.12D), "over a void the ring stays at the anchor plane");

        System.out.println("BUILD470_OK=true checks=" + checks);
    }
}
"""


def _run_probe470(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    stub_layers = list(build469_check.build464_check_stub_layers())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        merged.mkdir()
        stubs_out.mkdir()
        probe_out.mkdir()
        for layer in stub_layers:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        (merged / "net/minecraft/core/registries/BuiltInRegistries.java").write_text(
            build464_check.TEST_BUILT_IN_REGISTRIES_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/item/ItemStack.java").write_text(
            build464_check.TEST_ITEM_STACK_JAVA, encoding="utf-8")
        (merged / "net/minecraft/client/Minecraft.java").write_text(
            build464_check.TEST_MINECRAFT_JAVA, encoding="utf-8")
        (merged / "com/mojang/blaze3d/vertex/PoseStack.java").write_text(
            build464_check.TEST_POSE_STACK_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/level/saveddata/SavedData.java").write_text(
            build464_check.TEST_SAVED_DATA_JAVA, encoding="utf-8")
        (merged / "net/minecraft/world/level/storage/DimensionDataStorage.java").write_text(
            build464_check.TEST_DIMENSION_DATA_STORAGE_JAVA, encoding="utf-8")
        for rel_stub, body_stub in build464_check.TEST_MINECRAFT_EXTRA_STUBS.items():
            dst_stub = merged / rel_stub
            dst_stub.parent.mkdir(parents=True, exist_ok=True)
            dst_stub.write_text(body_stub, encoding="utf-8")
        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(jar_path), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("probe470 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe470.java"
        probe_src.write_text(PROBE470_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe470 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe470"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD470_OK=true" not in r3.stdout:
            raise SystemExit("Probe470 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build470_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        zone = zf.read("dev/settledlands/npc/RadiusZone456.class")
        if b"ringY" not in zone:
            errors.append("RadiusZone456 has no ringY - the ring would still be drawn inside a block")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build470_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    # The same inherited retargets Build 469 needed: default budget 200, the radius slot takes an
    # activation input, and the palette carries one extra row.
    build469_check.apply_inherited_retargets()

    build464_check.VERSION_464 = VERSION_470
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    build467_check.verify_build467_bytecode(jar_path, errors)
    build468_check.verify_build468_bytecode(jar_path, errors)
    build469_check.verify_build469_bytecode(jar_path, errors)
    verify_build470_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = build467_check._run_probe467(jar_path)
    out468 = build468_check._run_probe468(jar_path)
    out469 = build469_check._run_probe469(jar_path)
    out470 = _run_probe470(jar_path)
    print("build470_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  " + out470)
    print("  verified: full Build 464 suite (version 470) + Build 465-469 bytecode "
          "+ Probe465-469 + Probe470 (ring drawn in air, circle and square)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
