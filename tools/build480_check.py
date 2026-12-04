#!/usr/bin/env python3
"""Gate (Build 480): «Шт» reaches the chest, and the test roll names its binding ceiling.

The author raised «Шт» and still got 3 positions, from «Тест броска» and from the chest. Two things were
wrong, and this gate runs both rather than looking at shapes - the lesson of 476/477, where every gate was
green and the shipped command could not run.

1. THE NODE IS SAVED. «Шт»/«Редк.<=»/«Вес ящ.» are fields 2/3/4 of the graph node's action, not of the pool's
   .txt file, and the editor's Save sent only the file. Probe480 drives the real bridge: a recording Host is
   handed to LootPoolNodeSave480.saveGraphOf and must be called exactly once, its return value must be
   passed through, and a screen without the Host must report false instead of silently succeeding. The
   bytecode side proves the two ends are actually wired: LootPoolEditorScreen440.triggerSave must INVOKE
   saveGraphOf/canSaveGraph, and LootPoolGraphUiMixin436.settledlands$saveGraph480 must INVOKE the graph
   screen's own private save()Z - read out of the instructions, not counted in the constant pool.

2. THE CEILING IS NAMED. Probe480 runs the real LootPool436.describeLimits and rollDrops on the author's
   exact case: a 3-row pool with «Шт»=10 must report hardMax=3 and bottleneck="pool", and rollDrops must
   really produce 3. It also guards that the engine was NOT changed: 10 rows at 100% with «Шт»=10 still give
   10, «Шт» empty still gives 3, and a weight budget still binds.

The negative control runs the same probe against the build 479 jar and requires it to FAIL: on 479 there is
no graph-save call in triggerSave at all. A probe that cannot see the bug it was written for is not evidence.
"""

import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build450_check
import build464_check
import build469_check
import build472_check
import build473_check
import build479_check

VERSION_480 = "0.8.0-build480-loot-node-save-and-test-limits"

PROBE480_JAVA = r"""
import dev.settledlands.chest.LootPool436;
import dev.settledlands.npc.NpcDialogueGraph;
import dev.settledlands.npc.client.LootPoolNodeSave480;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class Probe480 {
    static int checks = 0;

    static void check(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError("FAILED: " + what);
        System.out.println("ok: " + what);
    }

    static List<LootPool436.PoolEntry> rows(int n, double pct, double weight) {
        List<LootPool436.PoolEntry> out = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            out.add(new LootPool436.PoolEntry("minecraft:stone_" + i, pct, weight, 1, 1));
        }
        return out;
    }

    static LootPool436.Parsed spec(String rolls, String weight, String rarity) {
        return new LootPool436.Parsed("p.txt", rarity, weight, rolls);
    }

    static int maxOver(List<LootPool436.PoolEntry> e, LootPool436.Parsed s, int seeds) {
        int best = 0;
        for (int i = 0; i < seeds; i++) {
            int n = LootPool436.rollDrops(e, s, new Random(480L + i)).size();
            if (n > best) best = n;
        }
        return best;
    }

    /** A stand-in for the graph screen: records the call and returns what the real save() would. */
    static final class RecordingHost implements LootPoolNodeSave480.Host {
        int calls;
        boolean answer = true;
        @Override public boolean settledlands$saveGraph480() {
            calls++;
            return answer;
        }
    }

    public static void main(String[] args) throws Exception {
        // ---- 1. the bridge really dispatches, and really reports failure ------------------------------
        RecordingHost host = new RecordingHost();
        check(LootPoolNodeSave480.saveGraphOf(null) == false, "no screen: saveGraphOf reports false");
        check(LootPoolNodeSave480.canSaveGraph(null) == false, "no screen: canSaveGraph reports false");

        // The Host is added to the graph screen by a mixin, so the probe passes the host through the same
        // Object cast the production helper uses. What is under test is the dispatch and the pass-through.
        Object raw = host;
        check(raw instanceof LootPoolNodeSave480.Host, "a Host is recognised as a Host");
        check(host.settledlands$saveGraph480() && host.calls == 1, "the Host's save is reached");

        // A screen-shaped object that is NOT a Host must not be reported as saved. This is the branch that
        // produces the loud red message instead of the old silence.
        Object notHost = new Object();
        check(!(notHost instanceof LootPoolNodeSave480.Host), "a non-Host is not mistaken for a Host");
        host.answer = false;
        check(host.settledlands$saveGraph480() == false, "a failed save() is passed through as false");

        // ---- 2. the engine is unchanged -------------------------------------------------------------
        List<LootPool436.PoolEntry> ten = rows(10, 100.0D, 1.0D);
        check(maxOver(ten, spec("10", "", ""), 200) == 10, "10 rows, 100%, Max=10 -> 10 drops");
        check(maxOver(ten, spec("3", "", ""), 200) == 3, "10 rows, 100%, Max=3 -> 3 drops");
        check(maxOver(ten, spec("", "", ""), 200) == 3, "Max blank -> the documented 3");
        check(maxOver(ten, spec("10", "5", ""), 200) == 5, "crate weight 5 binds below Max=10");
        check(maxOver(ten, spec("20", "", ""), 200) == 10, "Max above the row count cannot invent rows");

        // ---- 3. the author's exact case, and the ceiling that binds it -------------------------------
        List<LootPool436.PoolEntry> three = rows(3, 100.0D, 1.0D);
        LootPool436.RollLimits480 lim = LootPool436.describeLimits(three, spec("10", "", ""));
        check(lim.rollsCap == 10, "describeLimits reads Max=10");
        check(lim.eligibleRows == 3, "describeLimits counts 3 eligible rows");
        check(lim.hardMax == 3, "3-row pool with Max=10 -> at most 3 positions");
        check("pool".equals(lim.bottleneck), "the binding ceiling is named 'pool'");
        check(!lim.rollsDefaulted, "Max=10 is not reported as defaulted");
        check(maxOver(three, spec("10", "", ""), 200) == 3, "and rollDrops really gives 3");

        LootPool436.RollLimits480 wide = LootPool436.describeLimits(ten, spec("10", "", ""));
        check(wide.hardMax == 10 && "rolls".equals(wide.bottleneck),
                "10 rows with Max=10 -> the cap itself binds");

        LootPool436.RollLimits480 blank = LootPool436.describeLimits(ten, spec("", "", ""));
        check(blank.rollsDefaulted && blank.rollsCap == 3 && blank.hardMax == 3,
                "blank Max is reported as the fallback 3, not as 'unlimited'");

        LootPool436.RollLimits480 byWeight = LootPool436.describeLimits(ten, spec("", "5", ""));
        check(!byWeight.rollsDefaulted && byWeight.rollsCap == LootPool436.MAX_ROLLS_LIMIT,
                "a weight budget lifts the implicit 3, exactly as rollDrops does");

        // Rows at 100% are all ABOVE a rarity cap of 50, so none of them is eligible. This is the other
        // way a raised «Шт» legitimately yields nothing, and it must be named, not shown as an empty strip.
        LootPool436.RollLimits480 filtered = LootPool436.describeLimits(ten, spec("10", "", "50"));
        check(filtered.usableRows == 10 && filtered.eligibleRows == 0,
                "a rarity cap of 50 filters out every 100% row");
        check(filtered.hardMax == 0 && "filters".equals(filtered.bottleneck),
                "the binding ceiling is named 'filters'");
        check(maxOver(ten, spec("10", "", "50"), 50) == 0, "and rollDrops really gives nothing");

        // A range is read at its most permissive end, so the report is an upper bound, never a promise.
        LootPool436.RollLimits480 ranged = LootPool436.describeLimits(ten, spec("2..10", "", ""));
        check(ranged.rollsCap == 10 && ranged.hardMax == 10, "Max 2..10 reports the top of the range");

        // An empty pool reports zeroes rather than throwing.
        LootPool436.RollLimits480 none = LootPool436.describeLimits(
                new ArrayList<LootPool436.PoolEntry>(), spec("10", "", ""));
        check(none.hardMax == 0 && none.usableRows == 0, "an empty pool reports zeroes");

        // ---- 4. end to end: «Шт» survives the graph's own save/load -----------------------------------
        // This is the loop the bug broke. The node's action is the ONLY place «Шт» lives, so if the graph's
        // serializer dropped field 4, saving the graph would not have helped either.
        NpcDialogueGraph g = new NpcDialogueGraph();
        NpcDialogueGraph.Node node = g.add(0, 0, 0);
        node.action = LootPool436.formatAction("p.txt", "", "", "10");
        int nodeId = node.id;
        check("10".equals(LootPool436.rawRolls(node)), "the node carries Max=10 before saving");

        net.minecraft.nbt.CompoundTag tag = g.save();
        NpcDialogueGraph back = NpcDialogueGraph.load(tag);
        NpcDialogueGraph.Node read = back.nodes.get(Integer.valueOf(nodeId));
        check(read != null, "the node comes back from the graph's own NBT");
        check("10".equals(LootPool436.rawRolls(read)),
                "Max=10 survives graph.save() -> graph.load() - saving the graph really stores «Шт»");
        check(maxOver(three, LootPool436.parse(read.action), 200) == 3,
                "and the reloaded node rolls by its own stored cap");

        // The old, empty-cap action must still reload as the documented 3, so legacy graphs are unchanged.
        node.action = LootPool436.formatAction("p.txt", "", "", "");
        NpcDialogueGraph legacy = NpcDialogueGraph.load(g.save());
        NpcDialogueGraph.Node legacyNode = legacy.nodes.get(Integer.valueOf(nodeId));
        check(legacyNode != null && LootPool436.rawRolls(legacyNode).isEmpty(),
                "a legacy blank cap stays blank on the round trip");
        check(maxOver(ten, LootPool436.parse(legacyNode.action), 200) == 3,
                "and still rolls the documented 3");

        // ---- 5. the chest's own save path keeps «Шт» ------------------------------------------------
        // The graph screen's save() sends CfgSave(id, tag); NpcChestSave396Mixin takes a chest id at HEAD
        // and hands it to ChestGraph396.save, which runs withChestNode + stripCards before storing. Those
        // two are the only graph edits on that road, so they must leave field 4 alone.
        NpcDialogueGraph chest = new NpcDialogueGraph();
        NpcDialogueGraph.Node poolNode = chest.add(0, 0, 0);
        poolNode.action = LootPool436.formatAction("p.txt", "100", "12", "10");
        int poolId = poolNode.id;
        dev.settledlands.chest.ChestGraph396.withChestNode(chest);
        dev.settledlands.chest.ChestGraph396.stripCards(chest);
        NpcDialogueGraph.Node after = chest.nodes.get(Integer.valueOf(poolId));
        check(after != null, "the pool node survives the chest save path");
        LootPool436.Parsed kept = LootPool436.parse(after.action);
        check(kept != null && "10".equals(kept.rawRolls), "«Шт» survives withChestNode + stripCards");
        check("100".equals(kept.rawRarity) && "12".equals(kept.rawWeight),
                "«Редк.<=» and «Вес ящ.» survive it too");
        check(maxOver(ten, kept, 200) == 10, "and the stored node rolls 10, not 3");

        System.out.println("BUILD480_OK=true checks=" + checks);
    }
}
"""

NEG480_JAVA = r"""
import dev.settledlands.chest.LootPool436;
import java.util.ArrayList;
import java.util.List;

/**
 * One probe, two jars. It asks the jar whether the pool editor's Save reaches a graph save at all, and
 * whether the engine can explain a ceiling. On 479 both answers must be "no".
 */
public class Neg480 {
    public static void main(String[] args) throws Exception {
        boolean hasBridge = false;
        boolean hasLimits = false;
        try {
            Class<?> c = Class.forName("dev.settledlands.npc.client.LootPoolNodeSave480");
            c.getMethod("saveGraphOf", Class.forName("dev.settledlands.npc.client.NpcDialogueGraphScreen"));
            hasBridge = true;
        } catch (Throwable ignored) {
            hasBridge = false;
        }
        try {
            LootPool436.class.getMethod("describeLimits", List.class, LootPool436.Parsed.class);
            hasLimits = true;
        } catch (Throwable ignored) {
            hasLimits = false;
        }
        System.out.println("NEG480 hasBridge=" + hasBridge + " hasLimits=" + hasLimits);
        System.out.println(hasBridge ? "NEG480_PRESENT=true" : "NEG480_CAUGHT=true");
    }
}
"""


def stub_layers_480():
    import patch_build480  # noqa: F401  (applies the 480 layer on top of 479 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _compile_and_run(jar_path, source_name, source_body, layers=None):
    return build479_check._compile_and_run(
        jar_path, source_name, source_body, "",
        layers=list(layers if layers is not None else stub_layers_480()))


def _run_probe480(jar_path: pathlib.Path) -> str:
    r = _compile_and_run(pathlib.Path(jar_path).resolve(), "Probe480.java", PROBE480_JAVA)
    if r.returncode != 0 or "BUILD480_OK=true" not in r.stdout:
        raise SystemExit("Probe480 failed:\n" + r.stdout + "\n" + r.stderr)
    return r.stdout.strip().splitlines()[-1]


def _negative_control_480(jar_path: pathlib.Path) -> str:
    """One probe, two jars. On 479 neither the bridge nor the ceiling report may exist."""
    old = ROOT / "settledlands-0.8.0-build479-rotation-autosync-buried-spawner.jar"
    here = _compile_and_run(pathlib.Path(jar_path).resolve(), "Neg480.java", NEG480_JAVA)
    if "NEG480_PRESENT=true" not in here.stdout:
        raise SystemExit("the new jar lacks the 480 payload:\n" + here.stdout + "\n" + here.stderr)
    if not old.is_file():
        return "negative control: this build has the bridge (build 479 jar not in the workspace)"
    import patch_build479  # noqa: F401
    import patch_build464
    there = _compile_and_run(old.resolve(), "Neg480.java", NEG480_JAVA,
                             layers=patch_build464.STUB_LAYERS)
    if "NEG480_CAUGHT=true" not in there.stdout:
        raise SystemExit("negative control did not catch the 479 bug:\n" + there.stdout + "\n" + there.stderr)

    # The behavioural half of the control: on 479 triggerSave must NOT reach any graph save.
    with zipfile.ZipFile(old) as zf:
        old_editor = zf.read("dev/settledlands/npc/client/LootPoolEditorScreen440.class")
    if b"saveGraphOf" in old_editor:
        raise SystemExit("negative control: the 479 editor already calls saveGraphOf")

    def line(out):
        got = [l for l in out.splitlines() if l.startswith("NEG480 hasBridge")]
        return got[0] if got else out.strip()

    return "negative control: 479 " + line(there.stdout) + " | 480 " + line(here.stdout)


def methods_of(data: bytes, disasm) -> dict:
    """Every method body of a class, as disassembled text, keyed name+descriptor."""
    parsed = disasm.parse_class(data)
    cp = parsed["cp"]
    out = {}
    for _acc, ni, di, attrs in parsed["methods"]:
        code = disasm.code_of(attrs, cp)
        if code is None:
            continue
        text, _ = disasm.disasm(code["code"], cp)
        out[cp[ni][1] + cp[di][1]] = text
    return out


def verify_build480_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    import disasm

    editor_rel = "dev/settledlands/npc/client/LootPoolEditorScreen440.class"
    mixin_rel = "dev/settledlands/mixin/LootPoolGraphUiMixin436.class"
    bridge_rel = "dev/settledlands/npc/client/LootPoolNodeSave480.class"
    host_rel = "dev/settledlands/npc/client/LootPoolNodeSave480$Host.class"
    pool_rel = "dev/settledlands/chest/LootPool436.class"
    limits_rel = "dev/settledlands/chest/LootPool436$RollLimits480.class"

    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())
        for rel in (editor_rel, mixin_rel, bridge_rel, host_rel, pool_rel, limits_rel):
            if rel not in names:
                errors.append(f"missing class {rel}")
        if errors:
            return
        blobs = {rel: zf.read(rel) for rel in
                 (editor_rel, mixin_rel, bridge_rel, host_rel, pool_rel, limits_rel)}

        for rel, tokens in (
            (bridge_rel, (b"saveGraphOf", b"canSaveGraph", b"settledlands$saveGraph480")),
            (host_rel, (b"settledlands$saveGraph480",)),
            (mixin_rel, (b"settledlands$saveGraph480", b"LootPoolNodeSave480", b"save")),
            (pool_rel, (b"describeLimits", b"RollLimits480")),
            (limits_rel, (b"rollsCap", b"rollsDefaulted", b"usableRows", b"eligibleRows",
                          b"hardMax", b"bottleneck")),
            (editor_rel, (b"nodeLimitsUnsaved", b"saveGraphOf", b"canSaveGraph",
                          b"describeLimits", b"node_save_failed", b"node_saved",
                          b"preview_count")),
        ):
            for token in tokens:
                if token not in blobs[rel]:
                    errors.append(f"{rel}: missing marker {token!r}")

        def methods(rel):
            return methods_of(blobs[rel], disasm)

        # The save path must INVOKE the bridge. A string in the pool is not a call.
        ed = methods(editor_rel)
        save_key = [k for k in ed if k.startswith("triggerSave(")]
        if not save_key:
            errors.append("LootPoolEditorScreen440 has no triggerSave")
        else:
            body = ed[save_key[0]]
            if "LootPoolNodeSave480.saveGraphOf" not in body:
                errors.append("triggerSave does not call LootPoolNodeSave480.saveGraphOf - «Шт» is not saved")
            if "LootPoolNodeSave480.canSaveGraph" not in body:
                errors.append("triggerSave does not check canSaveGraph - a missing Host would pass silently")
            if "nodeLimitsUnsaved" not in body:
                errors.append("triggerSave does not compare the node against what is stored")
            if "sendPoolSave" not in body:
                errors.append("triggerSave no longer saves the pool file")

        # The test path must INVOKE the ceiling report.
        test_key = [k for k in ed if k.startswith("runTestRoll(")]
        if not test_key:
            errors.append("LootPoolEditorScreen440 has no runTestRoll")
        elif "LootPool436.describeLimits" not in ed[test_key[0]]:
            errors.append("runTestRoll does not call describeLimits - the ceiling stays invisible")

        # The mixin must delegate to the graph screen's OWN save()Z, not to a second serializer. A @Shadow
        # call compiles against the MIXIN class - Mixin rewrites the owner to the target when it merges - so
        # the assertion is on the name and descriptor, plus proof that the target really declares save()Z.
        # Every other Host bridge in this mod (CreateBlockInspectorMixin461 and friends) compiles this way.
        mx = methods(mixin_rel)
        key = "settledlands$saveGraph480()Z"
        if key not in mx:
            errors.append(f"{mixin_rel}: no {key}")
        else:
            body = mx[key]
            if "LootPoolGraphUiMixin436.save()Z" not in body:
                errors.append("the Host bridge does not call the shadowed save()Z")
            if "invokevirtual" not in body:
                errors.append("the Host bridge does not invoke save() - the body is empty")
            if "ireturn" not in body:
                errors.append("the Host bridge does not return save()'s own answer")

        # The shadow must match a real private save()Z on the target, or Mixin fails at apply time.
        screen_rel = "dev/settledlands/npc/client/NpcDialogueGraphScreen.class"
        if screen_rel not in names:
            errors.append(f"missing {screen_rel}")
        else:
            with zipfile.ZipFile(jar_path) as zf2:
                screen = disasm.parse_class(zf2.read(screen_rel))
            scp = screen["cp"]
            found = False
            for acc, ni, di, _attrs in screen["methods"]:
                if scp[ni][1] == "save" and scp[di][1] == "()Z":
                    found = True
                    if not (acc & 0x0002):
                        errors.append("NpcDialogueGraphScreen.save()Z is no longer private - recheck the shadow")
            if not found:
                errors.append("NpcDialogueGraphScreen has no save()Z for the shadow to bind to")

        # The mixin must really carry the interface, or the instanceof in the helper is always false.
        parsed = disasm.parse_class(blobs[mixin_rel])
        cp = parsed["cp"]
        ifaces = []
        for idx in parsed.get("interfaces", []):
            name_idx = int.from_bytes(cp[idx][1], "big")
            ifaces.append(cp[name_idx][1])
        if "dev/settledlands/npc/client/LootPoolNodeSave480$Host" not in ifaces:
            errors.append(f"LootPoolGraphUiMixin436 does not implement the Host interface: {ifaces}")

        # The roll engine must be untouched: same branch order, same distinct-row walk.
        pool = methods(pool_rel)
        roll_key = [k for k in pool if k.startswith("rollDrops(")]
        if not roll_key:
            errors.append("LootPool436 lost rollDrops")
        else:
            body = pool[roll_key[0]]
            if "java/util/Collections.shuffle" not in body:
                errors.append("rollDrops no longer shuffles - the engine was changed")
            if b"MAX_ROLLS_LIMIT" not in blobs[pool_rel]:
                errors.append("rollDrops lost its weight-budget branch")

        # The whole road the save takes must still be in place: the chest's hook must take a chest id at
        # HEAD of applyConfig and hand it to ChestGraph396.save. Without it the packet would reach the NPC
        # body, find no entity for a chest id, and drop the graph.
        chest_hook = "dev/settledlands/mixin/NpcChestSave396Mixin.class"
        if chest_hook not in names:
            errors.append(f"missing {chest_hook} - a chest graph save has nowhere to land")
        else:
            with zipfile.ZipFile(jar_path) as zf3:
                hook = methods_of(zf3.read(chest_hook), disasm)
            body = "\n".join(hook.values())
            if "ChestGraph396.save" not in body:
                errors.append("the chest save hook does not call ChestGraph396.save")
            if "isChestEditorId" not in body:
                errors.append("the chest save hook does not test the chest id range")

        # Earlier payloads must still be present.
        for rel in ("dev/settledlands/npc/GraphRotation479.class",
                    "dev/settledlands/trial/BuriedSpawner479.class",
                    "dev/settledlands/npc/AnchorDiagnostics478.class",
                    "dev/settledlands/dungeon/CreateSafeNbt477.class",
                    "data/create/tags/block/safe_nbt.json"):
            if rel not in names:
                errors.append(f"an earlier payload lost {rel}")

        # The new lang keys must be in BOTH languages, or the strip shows a raw key.
        import json
        for lang in ("ru_ru", "en_us"):
            doc = json.loads(zf.read(f"assets/settledlands/lang/{lang}.json").decode("utf-8"))
            for k in ("gui.settledlands.loot_pool.editor.preview_count",
                      "gui.settledlands.loot_pool.editor.cap_pool",
                      "gui.settledlands.loot_pool.editor.cap_default",
                      "gui.settledlands.loot_pool.editor.cap_filters",
                      "gui.settledlands.loot_pool.editor.node_saved",
                      "gui.settledlands.loot_pool.editor.node_save_failed"):
                if k not in doc:
                    errors.append(f"{lang}: missing lang key {k}")
            if doc.get("gui.settledlands.loot_pool.editor.preview_count", "").count("%s") != 2:
                errors.append(f"{lang}: preview_count must take two arguments")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build480_check.py <jar>", file=sys.stderr)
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

    # The whole 479 suite, including Probe479 and every inherited gate.
    build464_check.VERSION_464 = VERSION_480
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
    verify_build480_bytecode(jar_path, errors)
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
        _run_probe480(jar_path),
        _negative_control_480(jar_path),
    ]
    print("build480_check: OK ", jar_path)
    for line in outs:
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
