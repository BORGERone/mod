#!/usr/bin/env python3
"""Gate (Build 481): a cutscene starts at the block that triggered it.

The lesson of 476/477 is that a green structural gate proves nothing about behaviour, so Probe481 runs the
rebase rather than looking at shapes:

1. THE ANCHOR LANDS ON THE BLOCK. For every turn 0..3 (and the mirror bit), a track whose anchor is NOT the
   first keyframe is rebased and the anchor keyframe must sit exactly at block + turned offset. Every other
   keyframe must keep its recorded displacement from the anchor, turned by the same rule.

2. IT TURNS WITH THE ROOM. turnXZ is pinned against NpcGraphAnchorCore420.turn - the rule the room's own
   blocks are turned by - over a grid of offsets and all eight turn values. Yaw must advance +90 per
   quarter and negate under a mirror; pitch must never change. A quarter-turned room must not produce the
   same camera path as an unturned one.

3. NOTHING ELSE MOVES. A scene with the flag off is returned as the SAME list object, and outside a block
   context the recorded list is returned untouched. The stored track is never edited: rebase returns new
   arrays, and the input arrays are compared byte for byte afterwards.

4. THE TURN SURVIVES PLACEMENT. GraphRotation479 stamps a «Катсцена» node when a graph is turned, on both
   roads into a dungeon, and CutsceneRelative481.turnOf reads the same number back. The stamp writer and
   the reader are run over the same inputs and must agree. A Create Block node in the same graph must
   still have its coordinates turned (build 479 must not regress), and a node carrying a real action must
   never be overwritten by a stamp.

5. THE WIRE ROUND TRIPS. encode/decode over names that contain the separator, negative and fractional
   offsets, and the ask/set/view kinds - an "ask" must never be mistaken for a "set", which would reset the
   scene every time the studio opens.

The negative control runs the same probe against the build 480 jar and requires it to FAIL: on 480 there is
no rebase at all and a turned graph leaves a cutscene node untouched.
"""

import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build464_check
import build469_check
import build472_check
import build473_check
import build480_check

VERSION_481 = "0.8.0-build481-relative-cutscenes"

PROBE481_JAVA = r"""
import dev.settledlands.npc.CutsceneRelative481;
import dev.settledlands.npc.CutsceneRelativeWire481;
import dev.settledlands.npc.GraphRotation479;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.NpcGraphAnchorCore420;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.nbt.CompoundTag;

public class Probe481 {
    static int checks = 0;

    static void check(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError("FAILED: " + what);
        System.out.println("ok: " + what);
    }

    static boolean near(double a, double b) {
        return Math.abs(a - b) < 1.0E-9D;
    }

    static List<double[]> track() {
        List<double[]> keys = new ArrayList<double[]>();
        // A fly-in: the anchor is key 2, not key 0.
        keys.add(new double[] { 100.0D, 70.0D, 200.0D, 0.0D, 10.0D });
        keys.add(new double[] { 102.0D, 71.5D, 203.0D, 30.0D, 5.0D });
        keys.add(new double[] { 105.0D, 72.0D, 207.0D, 90.0D, 0.0D });
        keys.add(new double[] { 105.0D, 74.0D, 212.0D, 180.0D, -20.0D });
        return keys;
    }

    static String snapshot(List<double[]> keys) {
        StringBuilder out = new StringBuilder();
        for (double[] k : keys) {
            for (int i = 0; i < k.length; i++) out.append(k[i]).append(',');
            out.append(';');
        }
        return out.toString();
    }

    public static void main(String[] args) throws Exception {
        // ---- 1. turnXZ agrees with the rule the room's blocks are turned by -------------------------
        int[] grid = { -7, -1, 0, 1, 5 };
        for (int turn = 0; turn < 8; turn++) {
            for (int x : grid) {
                for (int z : grid) {
                    int[] want = NpcGraphAnchorCore420.turn(new int[] { x, 9, z }, turn);
                    double[] got = CutsceneRelative481.turnXZ(x, z, turn);
                    check(near(got[0], want[0]) && near(got[1], want[2]),
                            "turnXZ matches the room rule at turn=" + turn + " (" + x + "," + z + ")");
                }
            }
        }
        // A fractional offset must NOT be rounded - half a block of camera drift is visible.
        double[] half = CutsceneRelative481.turnXZ(0.5D, 0.0D, 1);
        check(near(half[0], 0.0D) && near(half[1], 0.5D), "a fractional offset keeps its fraction");

        // ---- 2. yaw turns with the room, pitch never does ------------------------------------------
        check(near(CutsceneRelative481.turnYaw(0.0D, 1), 90.0D), "one quarter turn is +90 of yaw");
        check(near(CutsceneRelative481.turnYaw(10.0D, 2), 190.0D), "two quarter turns are +180");
        check(near(CutsceneRelative481.turnYaw(10.0D, 3), 280.0D), "three quarter turns are +270");
        check(near(CutsceneRelative481.turnYaw(10.0D, 0), 10.0D), "no turn leaves yaw alone");
        check(near(CutsceneRelative481.turnYaw(30.0D, 4), -30.0D), "a mirror negates yaw");
        check(near(CutsceneRelative481.turnYaw(30.0D, 5), 60.0D), "mirror then one quarter = -30+90");

        // The direction a yaw points at must turn the same way the position does.
        for (int turn = 0; turn < 4; turn++) {
            double yaw = 37.0D;
            double dx = -Math.sin(Math.toRadians(yaw));
            double dz = Math.cos(Math.toRadians(yaw));
            double[] turnedPos = CutsceneRelative481.turnXZ(dx, dz, turn);
            double turnedYaw = CutsceneRelative481.turnYaw(yaw, turn);
            double wantDx = -Math.sin(Math.toRadians(turnedYaw));
            double wantDz = Math.cos(Math.toRadians(turnedYaw));
            check(near(turnedPos[0], wantDx) && near(turnedPos[1], wantDz),
                    "yaw and position turn together at turn=" + turn);
        }

        // ---- 3. the anchor lands on the block, every other key keeps its displacement --------------
        double bx = -300.0D, by = 64.0D, bz = 1200.0D;
        for (int turn = 0; turn < 8; turn++) {
            List<double[]> keys = track();
            String before = snapshot(keys);
            CutsceneRelative481.Settings s =
                    new CutsceneRelative481.Settings(true, 2, 0.5D, 1.62D, 0.5D);
            List<double[]> out = CutsceneRelative481.rebase(keys, s, bx, by, bz, turn);

            check(out != keys, "rebase returns a new list at turn=" + turn);
            check(snapshot(keys).equals(before), "the stored track is not edited at turn=" + turn);

            double[] off = CutsceneRelative481.turnXZ(0.5D, 0.5D, turn);
            double wantX = bx + off[0], wantY = by + 1.62D, wantZ = bz + off[1];
            double[] anchor = out.get(2);
            check(near(anchor[0], wantX) && near(anchor[1], wantY) && near(anchor[2], wantZ),
                    "the ANCHOR keyframe sits at block + turned offset at turn=" + turn);

            double[] origin = keys.get(2);
            for (int i = 0; i < keys.size(); i++) {
                double[] k = keys.get(i);
                double[] d = CutsceneRelative481.turnXZ(k[0] - origin[0], k[2] - origin[2], turn);
                double[] got = out.get(i);
                check(near(got[0], wantX + d[0]) && near(got[1], wantY + (k[1] - origin[1]))
                        && near(got[2], wantZ + d[1]),
                        "key " + i + " keeps its turned displacement at turn=" + turn);
                check(near(got[3], CutsceneRelative481.turnYaw(k[3], turn)),
                        "key " + i + " yaw turned at turn=" + turn);
                check(near(got[4], k[4]), "key " + i + " pitch unchanged at turn=" + turn);
            }
        }

        // A turned room must not give the same path as an unturned one.
        List<double[]> flat = CutsceneRelative481.rebase(track(),
                new CutsceneRelative481.Settings(true, 2, 0.5D, 1.62D, 0.5D), bx, by, bz, 0);
        List<double[]> turned = CutsceneRelative481.rebase(track(),
                new CutsceneRelative481.Settings(true, 2, 0.5D, 1.62D, 0.5D), bx, by, bz, 1);
        check(!snapshot(flat).equals(snapshot(turned)), "a quarter-turned room moves the camera path");

        // The first keyframe is NOT the anchor here, so it must not land on the block.
        check(!near(flat.get(0)[0], bx + 0.5D) || !near(flat.get(0)[2], bz + 0.5D),
                "the first keyframe is not dragged onto the block when the anchor is later");

        // ---- 4. off means off, and an out-of-range anchor is clamped -------------------------------
        List<double[]> keys = track();
        List<double[]> same = CutsceneRelative481.rebase(keys,
                CutsceneRelative481.Settings.absolute(), bx, by, bz, 1);
        check(same == keys, "a scene with the flag off is returned as the SAME list");

        List<double[]> clamped = CutsceneRelative481.rebase(keys,
                new CutsceneRelative481.Settings(true, 99, 0.0D, 0.0D, 0.0D), bx, by, bz, 0);
        check(near(clamped.get(3)[0], bx) && near(clamped.get(3)[2], bz),
                "an anchor past the end is clamped to the last keyframe");

        check(CutsceneRelative481.rebase(null, CutsceneRelative481.Settings.absolute(), 0, 0, 0, 0) == null,
                "a null track is passed through");
        check(CutsceneRelative481.rebase(new ArrayList<double[]>(),
                new CutsceneRelative481.Settings(true, 0, 0, 0, 0), 0, 0, 0, 0).isEmpty(),
                "an empty track stays empty");

        // Outside a block context nothing is rebased, whatever the scene is set to.
        check(!CutsceneRelative481.inBlockContext(), "no block context is active by default");
        List<double[]> untouched = CutsceneRelative481.rebasedForContext(null, "s", keys);
        check(untouched == keys, "outside a block context the recorded list is returned untouched");

        // ---- 5. the settings survive NBT ----------------------------------------------------------
        CutsceneRelative481.Settings s =
                new CutsceneRelative481.Settings(true, 3, -2.5D, 1.62D, 12.25D);
        CutsceneRelative481.Settings back = CutsceneRelative481.Settings.fromTag(s.toTag());
        check(back.relative && back.anchor == 3 && near(back.offX, -2.5D)
                && near(back.offY, 1.62D) && near(back.offZ, 12.25D), "settings round trip through NBT");
        check(!CutsceneRelative481.Settings.fromTag(new CompoundTag()).relative,
                "an old world with no settings reads back as ABSOLUTE");
        check(!CutsceneRelative481.Settings.absolute().relative, "the default is absolute");

        // ---- 6. the turn stamp: writer and reader agree, and 479 does not regress ------------------
        check(GraphRotation479.CUTSCENE_TYPE == NpcDialogueGraph.CUTSCENE,
                "the stamped type number is really NpcDialogueGraph.CUTSCENE");
        check(GraphRotation479.CUTSCENE_TURN_PREFIX.equals(CutsceneRelative481.TURN_PREFIX),
                "the stamp prefix is the same on both sides");

        String[] inputs = { null, "", "   ", "settledlands:cutscene_turn:2",
                "trigger:createblock:minecraft:air||~|~1|~-5|replace" };
        for (int turn = 0; turn < 8; turn++) {
            for (String in : inputs) {
                String a = GraphRotation479.stampCutsceneTurn(in, turn);
                String b = CutsceneRelative481.stampTurn(in, turn);
                check(a == null ? b == null : a.equals(b),
                        "the stamp writer and the reader's own writer agree (turn=" + turn + ")");
                check(CutsceneRelative481.turnOf(a) == (turn & 7)
                        || (in != null && in.startsWith("trigger:")),
                        "the stamped turn reads back as " + turn);
            }
        }
        check(CutsceneRelative481.turnOf("trigger:createblock:minecraft:air||~|~1|~-5|replace") == 0,
                "a real action is never read as a turn");
        check("trigger:createblock:x".equals(
                CutsceneRelative481.stampTurn("trigger:createblock:x", 3)),
                "a real action is never overwritten by a stamp");
        check(CutsceneRelative481.turnOf(null) == 0 && CutsceneRelative481.turnOf("") == 0,
                "no stamp means turn 0");

        // A graph with BOTH a cutscene node and a Create Block node, turned on the anchor road.
        CompoundTag graph = new CompoundTag();
        net.minecraft.nbt.ListTag nodes = new net.minecraft.nbt.ListTag();
        CompoundTag cut = new CompoundTag();
        cut.putInt("Id", 5);
        cut.putInt("Type", NpcDialogueGraph.CUTSCENE);
        cut.putString("Action", "");
        nodes.add(cut);
        CompoundTag create = new CompoundTag();
        create.putInt("Id", 6);
        create.putInt("Type", NpcDialogueGraph.TRIGGER);
        create.putString("Action", "trigger:createblock:minecraft:air||~|~1|~-5|replace");
        nodes.add(create);
        graph.put("Nodes", nodes);

        String original = graph.toString();
        CompoundTag turnedTag = GraphRotation479.rotatedGraph(graph, 1);
        check(graph.toString().equals(original), "the anchor's own stored graph is never edited");
        net.minecraft.nbt.ListTag outNodes = turnedTag.getList("Nodes", 10);
        String cutAction = outNodes.getCompound(0).getString("Action");
        String createAction = outNodes.getCompound(1).getString("Action");
        check(CutsceneRelative481.turnOf(cutAction) == 1, "the cutscene node carries turn 1");
        // Original X=~ Z=~-5 -> offset (0,-5); one quarter turn maps (x,z) to (-z,x) = (5,0),
        // so the turned action must read X=~5, Y=~1 (height never turns), Z=~.
        String[] fields = createAction.split("\\|", -1);
        check(fields.length == 6 && "~5".equals(fields[2]) && "~1".equals(fields[3])
                && "~".equals(fields[4]),
                "the Create Block node still has its coordinates turned (479 not regressed): "
                        + createAction);

        // Turn 0 leaves no stamp, so a graph pasted unturned reports 0.
        CompoundTag flatTag = GraphRotation479.rotatedGraph(graph, 0);
        check(flatTag == graph, "turn 0 does not even copy the graph");

        // The block-entity road must stamp too.
        CompoundTag be = new CompoundTag();
        CompoundTag bag = new CompoundTag();
        bag.put(GraphRotation479.CHEST_GRAPH_TAG, graph.copy());
        be.put("NeoForgeData", bag);
        GraphRotation479.rotateBeTag(be, 3);
        CompoundTag viaBe = be.getCompound("NeoForgeData")
                .getCompound(GraphRotation479.CHEST_GRAPH_TAG);
        check(CutsceneRelative481.turnOf(
                viaBe.getList("Nodes", 10).getCompound(0).getString("Action")) == 3,
                "the block-entity road stamps the turn as well");

        // ---- 7. the wire --------------------------------------------------------------------------
        String[] names = { "scene", "with|bar", "a|b|c", "spaces in name" };
        for (String name : names) {
            CutsceneRelative481.Settings ws =
                    new CutsceneRelative481.Settings(true, 4, -1.5D, 2.0D, 0.25D);
            String wire = CutsceneRelativeWire481.encode(CutsceneRelativeWire481.KIND_VIEW,
                    new CutsceneRelativeWire481.View(name, ws, 9, 1.0D, 2.0D, 3.0D));
            CutsceneRelativeWire481.View got = CutsceneRelativeWire481.decode(wire);
            check(got != null && name.equals(got.name), "a name with the separator survives: " + name);
            check(got.settings.relative && got.settings.anchor == 4
                    && near(got.settings.offX, -1.5D) && near(got.settings.offZ, 0.25D),
                    "the settings survive the wire");
            check(got.keyCount == 9 && near(got.anchorY, 2.0D), "the server's answer survives the wire");
            check(CutsceneRelativeWire481.KIND_VIEW.equals(CutsceneRelativeWire481.kindOf(wire)),
                    "the kind survives the wire");
        }
        String ask = CutsceneRelativeWire481.encodeAsk("scene");
        String set = CutsceneRelativeWire481.encodeSettings("scene",
                new CutsceneRelative481.Settings(true, 1, 0, 0, 0));
        check(CutsceneRelativeWire481.KIND_ASK.equals(CutsceneRelativeWire481.kindOf(ask)),
                "a question is marked as a question");
        check(CutsceneRelativeWire481.KIND_SET.equals(CutsceneRelativeWire481.kindOf(set)),
                "a save is marked as a save");
        check(!CutsceneRelativeWire481.kindOf(ask).equals(CutsceneRelativeWire481.kindOf(set)),
                "opening the studio cannot be mistaken for saving it");
        check(CutsceneRelativeWire481.decode("garbage") == null, "a malformed wire is rejected");
        check(CutsceneRelativeWire481.decode("") == null, "an empty wire is rejected");
        check(CutsceneRelativeWire481.decode(null) == null, "a null wire is rejected");

        System.out.println("BUILD481_OK=true checks=" + checks);
    }
}
"""

NEG481_JAVA = r"""
import dev.settledlands.npc.GraphRotation479;
import dev.settledlands.npc.NpcDialogueGraph;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;

/**
 * One probe, two jars. It asks whether a turned graph tells its cutscene node anything, and whether a
 * rebase exists at all. On 480 both answers must be "no".
 */
public class Neg481 {
    public static void main(String[] args) throws Exception {
        boolean hasRelative = false;
        try {
            Class.forName("dev.settledlands.npc.CutsceneRelative481");
            hasRelative = true;
        } catch (Throwable ignored) {
            hasRelative = false;
        }

        CompoundTag graph = new CompoundTag();
        ListTag nodes = new ListTag();
        CompoundTag cut = new CompoundTag();
        cut.putInt("Id", 5);
        cut.putInt("Type", 14); // NpcDialogueGraph.CUTSCENE
        cut.putString("Action", "");
        nodes.add(cut);
        graph.put("Nodes", nodes);
        CompoundTag turned = GraphRotation479.rotatedGraph(graph, 1);
        String action = turned.getList("Nodes", 10).getCompound(0).getString("Action");
        boolean stamps = action != null && action.contains("cutscene_turn");

        System.out.println("NEG481 hasRelative=" + hasRelative + " stampsTurn=" + stamps
                + " action='" + action + "'");
        System.out.println((hasRelative || stamps) ? "NEG481_PRESENT=true" : "NEG481_CAUGHT=true");
    }
}
"""


def stub_layers_481():
    import patch_build481  # noqa: F401  (applies the 481 layer on top of 480 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _compile_and_run(jar_path, source_name, source_body, layers=None):
    return build480_check._compile_and_run(jar_path, source_name, source_body, layers=layers)


def _run_probe481(jar_path: pathlib.Path) -> str:
    r = _compile_and_run(pathlib.Path(jar_path).resolve(), "Probe481.java", PROBE481_JAVA)
    if r.returncode != 0 or "BUILD481_OK=true" not in r.stdout:
        raise SystemExit("Probe481 failed:\n" + r.stdout + "\n" + r.stderr)
    return r.stdout.strip().splitlines()[-1]


def _negative_control_481(jar_path: pathlib.Path) -> str:
    """One probe, two jars. On 480 a turned graph says nothing to its cutscene nodes."""
    old = ROOT / "settledlands-0.8.0-build480-loot-node-save-and-test-limits.jar"
    here = _compile_and_run(pathlib.Path(jar_path).resolve(), "Neg481.java", NEG481_JAVA)
    if "NEG481_PRESENT=true" not in here.stdout:
        raise SystemExit("the new jar lacks the 481 payload:\n" + here.stdout + "\n" + here.stderr)
    if not old.is_file():
        return "negative control: this build anchors cutscenes (build 480 jar not in the workspace)"
    import patch_build480  # noqa: F401
    import patch_build464
    there = _compile_and_run(old.resolve(), "Neg481.java", NEG481_JAVA,
                             layers=patch_build464.STUB_LAYERS)
    if "NEG481_CAUGHT=true" not in there.stdout:
        raise SystemExit("negative control did not catch the 480 gap:\n" + there.stdout + "\n" + there.stderr)

    def line(out):
        got = [l for l in out.splitlines() if l.startswith("NEG481 hasRelative")]
        return got[0] if got else out.strip()

    return "negative control: 480 " + line(there.stdout) + " | 481 " + line(here.stdout)


def verify_build481_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    import json

    import disasm

    rel481 = "dev/settledlands/npc/CutsceneRelative481.class"
    wire = "dev/settledlands/npc/CutsceneRelativeWire481.class"
    net = "dev/settledlands/npc/CutsceneRelativeNet481.class"
    screen = "dev/settledlands/npc/client/CutsceneRelativeScreen481.class"
    storage_mx = "dev/settledlands/mixin/CutsceneStorageRelMixin481.class"
    camera_mx = "dev/settledlands/mixin/CutsceneCameraRelMixin481.class"
    studio_mx = "dev/settledlands/mixin/CutsceneStudioRelMixin481.class"
    rot = "dev/settledlands/npc/GraphRotation479.class"
    trigger = "dev/settledlands/npc/BlockTrigger351.class"

    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())
        needed = (rel481, wire, net, screen, storage_mx, camera_mx, studio_mx, rot, trigger)
        for rel in needed:
            if rel not in names:
                errors.append(f"missing class {rel}")
        if errors:
            return
        blobs = {rel: zf.read(rel) for rel in needed}

        # A mixin that is not listed does nothing at all - the build 477 failure.
        doc = json.loads(zf.read("settledlands.mixins.json").decode("utf-8"))
        common = list(doc.get("mixins", []))
        client = list(doc.get("client", []))
        for m in ("CutsceneStorageRelMixin481", "CutsceneCameraRelMixin481"):
            if m not in common:
                errors.append(f"{m} is not in settledlands.mixins.json mixins - it would never apply")
        if "CutsceneStudioRelMixin481" not in client:
            errors.append("CutsceneStudioRelMixin481 is not in the client mixin list")
        if not client or client[0] != "NpcDropdownFirst333":
            errors.append("NpcDropdownFirst333 must stay first in the client mixin list")
        if not client or client[-1] != "GraphHover448Mixin":
            errors.append("GraphHover448Mixin must stay last in the client mixin list")

        def bodies(rel):
            return build480_check.methods_of(blobs[rel], disasm)

        # The block's play call must go through the anchor wrapper, and the wrapper must reach the stock
        # play - otherwise the scene would be rebased but never played, or played but never rebased.
        bt = bodies(trigger)
        key = [k for k in bt if k.startswith("playCutscene(")]
        if not key:
            errors.append("BlockTrigger351 lost playCutscene")
        else:
            body = bt[key[0]]
            if "CutsceneRelative481.playFromBlock" not in body:
                errors.append("playCutscene does not anchor the scene to the block")
            if "CutsceneRelative481.turnOf" not in body:
                errors.append("playCutscene does not read the node's room turn")
            if "afterCutscene" not in body:
                errors.append("playCutscene no longer resumes the chain after the scene")

        rel_bodies = bodies(rel481)
        pfb = [k for k in rel_bodies if k.startswith("playFromBlock(")]
        if not pfb:
            errors.append("CutsceneRelative481 has no playFromBlock")
        else:
            body = rel_bodies[pfb[0]]
            if "CutsceneCamera.play" not in body:
                errors.append("playFromBlock does not reach the stock CutsceneCamera.play")
            if "ThreadLocal.set" not in body:
                errors.append("playFromBlock does not set the block context")
        rbc = [k for k in rel_bodies if k.startswith("rebasedForContext(")]
        if not rbc:
            errors.append("CutsceneRelative481 has no rebasedForContext")
        elif "rebase" not in rel_bodies[rbc[0]]:
            errors.append("rebasedForContext does not call rebase")

        # Both play paths must redirect the storage read.
        cam = bodies(camera_mx)
        for name in ("settledlands$rebasePlay481", "settledlands$rebaseChained481"):
            found = [k for k in cam if k.startswith(name + "(")]
            if not found:
                errors.append(f"{camera_mx}: no {name}")
                continue
            body = cam[found[0]]
            if "CutsceneStorage.scene" not in body:
                errors.append(f"{name} does not read the recorded scene")
            if "rebasedForContext" not in body:
                errors.append(f"{name} does not rebase it")

        # The settings must be written and read by the stock save/load, and follow rename/delete/clear.
        st = bodies(storage_mx)
        for name, want in (
            ("settledlands$writeRel481", "putBoolean"),
            ("settledlands$readRel481", "fromTag"),
            ("settledlands$dropRel481", "remove"),
            ("settledlands$moveRel481", "put"),
            ("settledlands$clearRel481", "clear"),
        ):
            found = [k for k in st if k.startswith(name + "(")]
            if not found:
                errors.append(f"{storage_mx}: no {name}")
                continue
            if want not in st[found[0]] and name != "settledlands$writeRel481":
                errors.append(f"{name} does not {want} the settings map")
        w = [k for k in st if k.startswith("settledlands$writeRel481(")]
        if w and "toTag" not in st[w[0]]:
            errors.append("the save injection does not serialise the settings")
        r = [k for k in st if k.startswith("settledlands$readRel481(")]
        if r and "getCompound" not in st[r[0]]:
            errors.append("the load injection does not read the settings child tag")

        # The studio button must open the new screen.
        su = bodies(studio_mx)
        op = [k for k in su if k.startswith("settledlands$openRel481(")]
        if not op:
            errors.append("the studio mixin has no open handler")
        elif "CutsceneRelativeScreen481" not in su[op[0]]:
            errors.append("the studio button does not open the relative-settings screen")

        # The rotation class must stamp cutscene nodes without dragging the graph class in.
        if b"NpcDialogueGraph" in blobs[rot]:
            errors.append("GraphRotation479 must stay free of NpcDialogueGraph (anchor probe purity)")
        rb = bodies(rot)
        ri = [k for k in rb if k.startswith("rotateInPlace(")]
        if not ri:
            errors.append("GraphRotation479 lost rotateInPlace")
        elif "stampCutsceneTurn" not in rb[ri[0]]:
            errors.append("rotateInPlace does not stamp cutscene nodes")

        # The ask path must not store: the server handler has to branch on the kind.
        nb = bodies(net)
        os_ = [k for k in nb if k.startswith("onServer(")]
        if not os_:
            errors.append("CutsceneRelativeNet481 has no server handler")
        else:
            body = nb[os_[0]]
            if "kindOf" not in body:
                errors.append("the server handler does not read the message kind - an ask would save")
            if "setSettings" not in body:
                errors.append("the server handler never stores the settings")
            if "hasPermissions" not in body:
                errors.append("the server handler does not check permissions")

        # New lang keys in both languages.
        for lang in ("ru_ru", "en_us"):
            d = json.loads(zf.read(f"assets/settledlands/lang/{lang}.json").decode("utf-8"))
            for k in ("gui.settledlands.cutscene_rel.open",
                      "gui.settledlands.cutscene_rel.title",
                      "gui.settledlands.cutscene_rel.mode_on",
                      "gui.settledlands.cutscene_rel.mode_off",
                      "gui.settledlands.cutscene_rel.anchor",
                      "gui.settledlands.cutscene_rel.save",
                      "gui.settledlands.cutscene_rel.hint_on"):
                if k not in d:
                    errors.append(f"{lang}: missing lang key {k}")
            if d.get("gui.settledlands.cutscene_rel.anchor", "").count("%s") != 2:
                errors.append(f"{lang}: the anchor label must take two arguments")

        # Earlier payloads must still be there.
        for rel in ("dev/settledlands/npc/client/LootPoolNodeSave480.class",
                    "dev/settledlands/trial/BuriedSpawner479.class",
                    "dev/settledlands/npc/AnchorDiagnostics478.class",
                    "dev/settledlands/dungeon/CreateSafeNbt477.class",
                    "data/create/tags/block/safe_nbt.json"):
            if rel not in names:
                errors.append(f"an earlier payload lost {rel}")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build481_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    import build465_check
    import build466_check
    import build467_check
    import build468_check
    import build470_check
    import build471_check
    import build474_check
    import build475_check
    import build476_check
    import build477_check
    import build478_check
    import build479_check

    build464_check.VERSION_464 = VERSION_481
    rc = build464_check.main([str(jar_path)])
    if rc != 0:
        return rc

    errors: list = []
    build465_check.verify_build465_bytecode(jar_path, errors)
    build466_check.verify_build466_bytecode(jar_path, errors)
    build467_check.verify_build467_bytecode(jar_path, errors)
    build468_check.verify_build468_bytecode(jar_path, errors)
    build469_check.verify_build469_bytecode(jar_path, errors)
    build470_check.verify_build470_bytecode(jar_path, errors)
    build471_check.verify_build471_bytecode(jar_path, errors)
    build472_check.verify_build472_bytecode(jar_path, errors)
    build473_check.verify_build473_bytecode(jar_path, errors)
    build474_check.verify_build474_bytecode(jar_path, errors)
    build475_check.verify_build475_bytecode(jar_path, errors)
    build476_check.verify_build476_bytecode(jar_path, errors)
    build477_check.verify_build477_bytecode(jar_path, errors)
    build478_check.verify_build478_bytecode(jar_path, errors)
    build479_check.verify_build479_bytecode(jar_path, errors)
    build480_check.verify_build480_bytecode(jar_path, errors)
    verify_build481_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1

    outs = [
        build465_check.run_probe465(jar_path),
        build466_check._run_probe466(jar_path),
        build467_check._run_probe467(jar_path),
        build468_check._run_probe468(jar_path),
        build469_check._run_probe469(jar_path),
        build470_check._run_probe470(jar_path),
        build471_check._run_probe471(jar_path),
        build472_check._run_probe472(jar_path),
        build473_check._run_probe473(jar_path),
        build474_check._run_probe474(jar_path),
        build475_check._run_probe475(jar_path),
        build476_check._run_probe476(jar_path),
        build477_check._run_probe477(jar_path),
        build478_check._run_probe478(jar_path),
        build479_check._run_probe479(jar_path),
        build479_check._negative_control_479(jar_path),
        build480_check._run_probe480(jar_path),
        build480_check._negative_control_480(jar_path),
        _run_probe481(jar_path),
        _negative_control_481(jar_path),
    ]
    print("build481_check: OK ", jar_path)
    for line in outs:
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
