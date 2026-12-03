#!/usr/bin/env python3
"""Gate (Build 474): a chain runs THROUGH a «Триггер», and a plain right click opens no editor.

Reuses the full Build 473 suite (which chains 472/471/470/469/... and the 449/450 pool checks) and adds
Probe474, which measures the two things the author reported:

- the spawner is ASKED for its block entity when the chain reaches it, so a wire made the way the stock
  ``connect`` makes it - redstone -> «Триггер» -> hub, where the trigger sits in ``Node#triggers`` -
  now starts the wave. Build 473 asked zero times on that wiring and once on the direct one;
- a plain right click denies the BLOCK use and cancels nothing, so TrialTuner's screen stays shut and
  a block can still be placed against the spawner; the wand still cancels and still opens the editor.

The chain rule is deliberately in the walk (``nextStep``), not in ``fireTriggers``: two mixins shadow
and redirect ``fireTriggers`` by its exact descriptor, so its signature must not move.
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
import build470_check
import build471_check
import build472_check
import build473_check
import disasm

VERSION_474 = "0.8.0-build474-chain-through-trigger-and-no-plain-rmb-editor"

PROBE474_JAVA = r"""
import dev.settledlands.npc.BlockTalk358;
import dev.settledlands.npc.BlockTrigger351;
import dev.settledlands.npc.NpcContent;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.RadiusPass354;
import dev.settledlands.npc.RedstoneNode469;
import dev.settledlands.trial.TrialGraph446;
import dev.settledlands.trial.TrialSpawnerEvents446;
import java.lang.reflect.Field;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.common.util.TriState;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;

public class Probe474 {
    static int checks = 0;
    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    static final BlockPos POS = new BlockPos(2178, 63, -16);

    /** A world that counts how often the chain asks for the spawner - i.e. reaches the hub. */
    static final class World extends ServerLevel {
        int asked = 0;
        int timeReads = 0;
        @Override public BlockEntity getBlockEntity(BlockPos p) { asked++; return null; }
        @Override public long getGameTime() { timeReads++; return 1000L; }
    }

    static NpcDialogueGraph.Node redstone(NpcDialogueGraph g) {
        NpcDialogueGraph.Node n = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        RedstoneNode469.applyDefaults(n);
        return n;
    }

    /** Wires from -> to the way the STOCK connect does when the target is a «Триггер». */
    static void stockConnect(NpcDialogueGraph.Node from, NpcDialogueGraph.Node to) {
        if (to.type == NpcDialogueGraph.TRIGGER) {
            from.triggers.add(Integer.valueOf(to.id));
        } else {
            from.next = to.id;
        }
    }

    // ---- right click ------------------------------------------------------------------------
    static final class SpawnerState extends BlockState {
        final Block block = new Block();
        @Override public Block getBlock() { return block; }
        @Override public boolean isAir() { return false; }
    }

    static final class ClickWorld extends ServerLevel {
        final SpawnerState state = new SpawnerState();
        int timeReads = 0;
        @Override public BlockState getBlockState(BlockPos p) { return state; }
        @Override public long getGameTime() { timeReads++; return 1000L; }
    }

    static final class Click extends PlayerInteractEvent.RightClickBlock {
        final ClickWorld world;
        final ItemStack held;
        TriState useBlock = TriState.DEFAULT;
        boolean canceled = false;
        int resultSets = 0;
        Click(ClickWorld w, ItemStack held) { this.world = w; this.held = held; }
        @Override public net.minecraft.world.level.Level getLevel() { return world; }
        @Override public BlockPos getPos() { return POS; }
        @Override public ItemStack getItemStack() { return held; }
        @Override public net.minecraft.world.entity.player.Player getEntity() { return null; }
        @Override public void setUseBlock(TriState value) { useBlock = value; }
        @Override public TriState getUseBlock() { return useBlock; }
        @Override public void setCanceled(boolean value) { canceled = value; }
        @Override public boolean isCanceled() { return canceled; }
        @Override public void setCancellationResult(InteractionResult r) { resultSets++; }
    }

    public static void main(String[] args) throws Exception {
        // ---- 1. the author's wiring: redstone -> Trigger -> spawner ------------------------
        NpcDialogueGraph g = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node hub = TrialGraph446.trialNode(g);
        check(hub != null, "trial hub exists");
        NpcDialogueGraph.Node rs = redstone(g);
        NpcDialogueGraph.Node mid = g.add(NpcDialogueGraph.TRIGGER, 0, 0);
        stockConnect(rs, mid);
        stockConnect(mid, hub);
        check(rs.next == -1, "the stock connect left the signal with no next of its own");
        check(rs.triggers.size() == 1, "the trigger is attached, not chained by next");
        check(mid.next == hub.id, "the spawner hangs off the trigger's own output");
        check(RadiusPass354.hasFiringEvent(g), "the graph is still a firing graph (473)");

        World viaTrigger = new World();
        BlockTalk358.Where where = new BlockTalk358.Where(viaTrigger, "k", 2178, 63, -16);
        // fire() is the entry every event node uses in game - RadiusPass354 calls it for redstone.
        check(BlockTrigger351.fire(null, g, rs, where), "the signal fired");
        check(viaTrigger.asked >= 1,
                "BUG 474: redstone -> Trigger -> spawner reaches the spawner, asked=" + viaTrigger.asked);

        // ---- 2. the direct wire keeps working exactly as before ----------------------------
        NpcDialogueGraph dg = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node dhub = TrialGraph446.trialNode(dg);
        NpcDialogueGraph.Node drs = redstone(dg);
        stockConnect(drs, dhub);
        World direct = new World();
        check(BlockTrigger351.fire(null, dg, drs,
                new BlockTalk358.Where(direct, "k", 2178, 63, -16)), "the direct signal fired");
        check(direct.asked >= 1, "the direct wire still reaches the spawner");

        // ---- 3. two triggers in a row -------------------------------------------------------
        NpcDialogueGraph tg = TrialGraph446.defaultGraph(null);
        NpcDialogueGraph.Node thub = TrialGraph446.trialNode(tg);
        NpcDialogueGraph.Node trs = redstone(tg);
        NpcDialogueGraph.Node t1 = tg.add(NpcDialogueGraph.TRIGGER, 0, 0);
        NpcDialogueGraph.Node t2 = tg.add(NpcDialogueGraph.TRIGGER, 0, 0);
        stockConnect(trs, t1);
        stockConnect(t1, t2);
        stockConnect(t2, thub);
        World two = new World();
        BlockTrigger351.fire(null, tg, trs, new BlockTalk358.Where(two, "k", 2178, 63, -16));
        check(two.asked >= 1, "two triggers in a row still reach the spawner");

        // ---- 4. a trigger with no output changes nothing -------------------------------------
        NpcDialogueGraph ng = TrialGraph446.defaultGraph(null);
        TrialGraph446.trialNode(ng);
        NpcDialogueGraph.Node nrs = redstone(ng);
        NpcDialogueGraph.Node idle = ng.add(NpcDialogueGraph.TRIGGER, 0, 0);
        idle.action = "say hi";
        stockConnect(nrs, idle);
        World none = new World();
        check(BlockTrigger351.fire(null, ng, nrs,
                new BlockTalk358.Where(none, "k", 2178, 63, -16)), "the idle chain fired");
        check(none.asked == 0, "an output-less trigger invents no spawner visit");

        // ---- 5. a cycle terminates ------------------------------------------------------------
        NpcDialogueGraph cg = TrialGraph446.defaultGraph(null);
        TrialGraph446.trialNode(cg);
        NpcDialogueGraph.Node crs = redstone(cg);
        NpcDialogueGraph.Node loop = cg.add(NpcDialogueGraph.TRIGGER, 0, 0);
        stockConnect(crs, loop);
        loop.next = crs.id;
        World cyc = new World();
        check(BlockTrigger351.fire(null, cg, crs,
                new BlockTalk358.Where(cyc, "k", 2178, 63, -16)), "the cyclic chain fired");
        check(cyc.asked == 0, "a trigger pointing back at the signal does not reach the spawner");

        // ---- 6. the server-only walk uses the same rule ---------------------------------------
        World solo = new World();
        int ssteps = BlockTrigger351.startServerOnly(solo, g, rs.id,
                new BlockTalk358.Where(solo, "k", 2178, 63, -16));
        check(ssteps >= 2, "the server-only walk follows the trigger too, got " + ssteps);

        // ---- 7. a plain right click opens nothing, but still lets a block be placed ------------
        Block spawner = new Block();
        BuiltInRegistries.BLOCK_STORE.register(
                ResourceLocation.fromNamespaceAndPath("trialtuner", "trial_spawner"), spawner, true);
        ClickWorld cw = new ClickWorld();
        Field f = SpawnerState.class.getDeclaredField("block");
        f.setAccessible(true);
        f.set(cw.state, spawner);

        Click plain = new Click(cw, ItemStack.EMPTY);
        TrialSpawnerEvents446.onRightClickBlock(plain);
        check(plain.useBlock == TriState.FALSE,
                "BUG 474: a plain right click denies the block use (no TrialTuner screen)");
        check(!plain.canceled, "the event is NOT cancelled, so placing a block still works");
        check(plain.resultSets == 0, "no interaction result is forced on a plain click");
        check(cw.timeReads == 0, "the plain click never reaches the editor path");

        // an empty hand and a torch behave the same way
        Click hand = new Click(cw, new ItemStack(new Item()));
        TrialSpawnerEvents446.onRightClickBlock(hand);
        check(hand.useBlock == TriState.FALSE && !hand.canceled, "a held item is denied the same way");

        // ---- 8. the wand still opens the graph editor ------------------------------------------
        Item wand = new Item();
        Field wf = NpcContent.class.getDeclaredField("wand");
        wf.setAccessible(true);
        wf.set(null, wand);
        Click withWand = new Click(cw, new ItemStack(wand));
        TrialSpawnerEvents446.onRightClickBlock(withWand);
        check(withWand.canceled, "the wand click is still cancelled (TrialTuner must not open)");
        check(withWand.resultSets == 1, "the wand click still answers the interaction");
        check(withWand.useBlock == TriState.DEFAULT,
                "the wand path is untouched by the new block-use denial");

        // ---- 9. a click somewhere else is left completely alone ---------------------------------
        ClickWorld other = new ClickWorld();
        Click elsewhere = new Click(other, ItemStack.EMPTY);
        TrialSpawnerEvents446.onRightClickBlock(elsewhere);
        check(elsewhere.useBlock == TriState.DEFAULT && !elsewhere.canceled,
                "a non-spawner block is not touched at all");

        System.out.println("BUILD474_OK=true checks=" + checks);
    }
}
"""


def stub_layers_474():
    import patch_build474  # noqa: F401  (applies the 474 layer on top of 473 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe474(jar_path: pathlib.Path) -> str:
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_474())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        merged.mkdir()
        stubs_out.mkdir()
        probe_out.mkdir()
        for layer in layers:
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
        # NpcContent is loaded by reflection below (to hand the probe a wand), and resolving its
        # fields pulls in the NeoForge spawn-egg item class. Test-only shape.
        egg = merged / "net/neoforged/neoforge/common/DeferredSpawnEggItem.java"
        egg.parent.mkdir(parents=True, exist_ok=True)
        egg.write_text(
            "package net.neoforged.neoforge.common;\n"
            "public class DeferredSpawnEggItem extends net.minecraft.world.item.Item {\n"
            "    public DeferredSpawnEggItem() {}\n"
            "}\n", encoding="utf-8")
        block_item = merged / "net/minecraft/world/item/BlockItem.java"
        block_item.parent.mkdir(parents=True, exist_ok=True)
        block_item.write_text(
            "package net.minecraft.world.item;\n"
            "public class BlockItem extends Item {\n"
            "    public BlockItem(net.minecraft.world.level.block.Block b, Properties p) {}\n"
            "}\n", encoding="utf-8")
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
            raise SystemExit("probe474 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe474.java"
        probe_src.write_text(PROBE474_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe474 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe474"],
            capture_output=True, text=True)
        if r3.returncode != 0 or "BUILD474_OK=true" not in r3.stdout:
            raise SystemExit("Probe474 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build474_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        def body(rel):
            return zf.read(rel)

        expectations = {
            "dev/settledlands/npc/BlockTrigger351.class": (
                b"nextStep", b"attachedNext", b"fireTriggers", b"startWaveFromChain"),
            "dev/settledlands/trial/TrialSpawnerEvents446.class": (
                b"setUseBlock", b"TriState", b"isWand", b"isSpawnerAt"),
        }
        for rel, markers in expectations.items():
            data = body(rel)
            for marker in markers:
                if marker not in data:
                    errors.append(f"{rel} is missing {marker!r}")

        # fireTriggers must keep the exact descriptor two mixins hook by name and signature.
        cf = disasm.parse_class(body("dev/settledlands/npc/BlockTrigger351.class"))
        cp = cf["cp"]
        wanted = ("(Lnet/minecraft/server/level/ServerPlayer;"
                  "Ldev/settledlands/npc/NpcDialogueGraph;"
                  "Ldev/settledlands/npc/NpcDialogueGraph$Node;Ljava/util/Set;)V")
        found = False
        for _acc, n, d, _attrs in cf["methods"]:
            try:
                if cp[n][1] == "fireTriggers" and cp[d][1] == wanted:
                    found = True
            except Exception:
                continue
        if not found:
            errors.append("BlockTrigger351.fireTriggers moved its descriptor; "
                          "TrialModuleSignalMixin452 and BlueLineBlockMixin459 hook it")

        # The plain-click denial must be the TriState overload, on RightClickBlock, before the wand
        # branch cancels anything - and the item use must NOT be denied.
        ev = disasm.parse_class(body("dev/settledlands/trial/TrialSpawnerEvents446.class"))
        ecp = ev["cp"]
        for acc, n, _d, attrs in ev["methods"]:
            try:
                name = ecp[n][1]
            except Exception:
                continue
            if name != "onRightClickBlock":
                continue
            code = disasm.code_of(attrs, ecp)
            text, _targets = disasm.disasm(code["code"], ecp)
            if ("PlayerInteractEvent$RightClickBlock.setUseBlock("
                    "Lnet/neoforged/neoforge/common/util/TriState;)V") not in text:
                errors.append("onRightClickBlock does not deny the block use with the TriState overload")
            if "TriState.FALSE" not in text:
                errors.append("onRightClickBlock does not use TriState.FALSE")
            if "setUseItem" in text:
                errors.append("onRightClickBlock denies the ITEM use too; placing blocks would break")
            i_wand = text.find("DoorGraph382Events.isWand")
            i_deny = text.find("setUseBlock")
            i_cancel = text.find("setCanceled")
            if not (0 <= i_wand < i_deny < i_cancel):
                errors.append("the plain-click denial must sit between the wand test and the cancel")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build474_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    build464_check.VERSION_464 = VERSION_474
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
    verify_build474_bytecode(jar_path, errors)
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        return 1
    out465 = build465_check.run_probe465(jar_path)
    out466 = build466_check._run_probe466(jar_path)
    out467 = build467_check._run_probe467(jar_path)
    out468 = build468_check._run_probe468(jar_path)
    out469 = build469_check._run_probe469(jar_path)
    out470 = build470_check._run_probe470(jar_path)
    out471 = build471_check._run_probe471(jar_path)
    out472 = build472_check._run_probe472(jar_path)
    out473 = build473_check._run_probe473(jar_path)
    out474 = _run_probe474(jar_path)
    print("build474_check: OK ", jar_path)
    print("  " + out465)
    print("  " + out466)
    print("  " + out467)
    print("  " + out468)
    print("  " + out469)
    print("  " + out470)
    print("  " + out471)
    print("  " + out472)
    print("  " + out473)
    print("  " + out474)
    print("  verified: full Build 464 suite (version 474) + Build 465-473 bytecode "
          "+ Probe465-473 + Probe474 (a chain runs through a Trigger; a plain right click opens nothing)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
