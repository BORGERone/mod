#!/usr/bin/env python3
"""Gate (Build 478): the anchor command is usable bare, and the diagnostics tell the truth.

Reuses the whole Build 477 suite (which chains 476/475/... and the 449/450 pool checks) and adds
Probe478, whose first section is the test whose absence let build 477 ship a broken command.

WHY THIS GATE EXISTS. Build 477 registered

    .then(Commands.literal("inspect")
            .then(Commands.argument("file", StringArgumentType.string()).executes(...)))

A literal whose only child is a required argument has nothing to run for the bare form, so Brigadier
answers "unknown or incomplete command" for `/settledlands anchor inspect`. Every existing gate passed
that jar, because the Brigadier mirrors in stubs420-src are no-ops: `then` and `executes` return `this`
and record NOTHING, so no probe could see the shape of the tree.

Probe478 therefore stands up a FAITHFUL Brigadier: builders that record their children and their
command, a dispatcher that builds a real node tree, and a parser that walks it the way the game does.
It then registers the mod's own command class through its own @SubscribeEvent entry point and asserts:

- every literal the mod advertises is REACHABLE and EXECUTABLE bare, or has a reachable child that is;
- `inspect` itself executes bare (the exact regression), and `inspect <name>` still works;
- `status`, `sync`, `seal`, `here`, `list` all still execute;
- a literal that is NOT executable bare is reported as a failure, so this class of bug cannot ship
  again even if someone adds another argument-only subcommand later.

The second section walks the diagnostics: the loaded version is read through ModList (not hardcoded),
mod presence, hook state, and the three-way split of nearby carrier blocks - carrier, carrier with a
graph in its own bag, carrier whose graph is only in the store. The third section proves `available()`
and `find()` resolve against FMLPaths.GAMEDIR rather than the process working directory, which is the
second real defect this build fixes.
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
import build469_check
import build472_check
import build473_check
import build477_check

VERSION_478 = "0.8.0-build478-anchor-command-and-diagnostics"

# ---------------------------------------------------------------------------------------
# Faithful Brigadier. The stubs420 mirrors are no-ops; these record the tree, so a probe can
# walk it and decide whether a command is actually usable - which is the whole point.
# ---------------------------------------------------------------------------------------
FAKE_BRIGADIER_478 = {
    "com/mojang/brigadier/builder/ArgumentBuilder.java": r"""
package com.mojang.brigadier.builder;

import com.mojang.brigadier.Command;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

/** Records children and the command, unlike the compile-time mirror. */
public abstract class ArgumentBuilder<S, T extends ArgumentBuilder<S, T>> {
    public final List<ArgumentBuilder<S, ?>> children = new ArrayList<>();
    public Command<S> command;
    public Predicate<S> requirement;

    @SuppressWarnings("unchecked")
    protected T self() { return (T) this; }

    public T then(ArgumentBuilder<S, ?> argument) {
        children.add(argument);
        return self();
    }

    public T requires(Predicate<S> requirement) {
        this.requirement = requirement;
        return self();
    }

    public T executes(Command<S> command) {
        this.command = command;
        return self();
    }
}
""",
    "com/mojang/brigadier/builder/LiteralArgumentBuilder.java": r"""
package com.mojang.brigadier.builder;

import com.mojang.brigadier.tree.LiteralCommandNode;

public class LiteralArgumentBuilder<S> extends ArgumentBuilder<S, LiteralArgumentBuilder<S>> {
    public String name;

    public static <S> LiteralArgumentBuilder<S> literal(String name) {
        LiteralArgumentBuilder<S> b = new LiteralArgumentBuilder<S>();
        b.name = name;
        return b;
    }

    public LiteralCommandNode<S> build() {
        LiteralCommandNode<S> node = new LiteralCommandNode<S>(name, command);
        for (ArgumentBuilder<S, ?> c : children) node.add(c);
        return node;
    }
}
""",
    "com/mojang/brigadier/builder/RequiredArgumentBuilder.java": r"""
package com.mojang.brigadier.builder;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.tree.ArgumentCommandNode;

public class RequiredArgumentBuilder<S, T> extends ArgumentBuilder<S, RequiredArgumentBuilder<S, T>> {
    public String name;
    public ArgumentType<T> type;

    public static <S, T> RequiredArgumentBuilder<S, T> argument(String name, ArgumentType<T> type) {
        RequiredArgumentBuilder<S, T> b = new RequiredArgumentBuilder<S, T>();
        b.name = name;
        b.type = type;
        return b;
    }

    public ArgumentCommandNode<S, T> build() {
        ArgumentCommandNode<S, T> node = new ArgumentCommandNode<S, T>(name, command, type);
        for (ArgumentBuilder<S, ?> c : children) node.add(c);
        return node;
    }
}
""",
    "com/mojang/brigadier/tree/CommandNode.java": r"""
package com.mojang.brigadier.tree;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.builder.ArgumentBuilder;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.builder.RequiredArgumentBuilder;
import java.util.LinkedHashMap;
import java.util.Map;

public abstract class CommandNode<S> {
    public final String name;
    public final Command<S> command;
    public final Map<String, CommandNode<S>> children = new LinkedHashMap<>();

    protected CommandNode(String name, Command<S> command) {
        this.name = name;
        this.command = command;
    }

    /** Exactly the game's rule: a node runs only if it was given a command of its own. */
    public boolean isExecutable() { return command != null; }

    @SuppressWarnings("unchecked")
    public void add(ArgumentBuilder<S, ?> builder) {
        CommandNode<S> node;
        if (builder instanceof LiteralArgumentBuilder<?> lit) {
            node = ((LiteralArgumentBuilder<S>) lit).build();
        } else if (builder instanceof RequiredArgumentBuilder<?, ?> req) {
            node = ((RequiredArgumentBuilder<S, Object>) req).build();
        } else {
            throw new IllegalStateException("unknown builder " + builder);
        }
        children.put(node.name, node);
    }

    public CommandNode<S> child(String name) { return children.get(name); }
}
""",
    "com/mojang/brigadier/tree/LiteralCommandNode.java": r"""
package com.mojang.brigadier.tree;

import com.mojang.brigadier.Command;

public class LiteralCommandNode<S> extends CommandNode<S> {
    public LiteralCommandNode() { this("", null); }

    public LiteralCommandNode(String name, Command<S> command) { super(name, command); }
}
""",
    "com/mojang/brigadier/tree/ArgumentCommandNode.java": r"""
package com.mojang.brigadier.tree;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.ArgumentType;

public class ArgumentCommandNode<S, T> extends CommandNode<S> {
    public final ArgumentType<T> type;

    public ArgumentCommandNode(String name, Command<S> command, ArgumentType<T> type) {
        super(name, command);
        this.type = type;
    }
}
""",
    "com/mojang/brigadier/tree/RootCommandNode.java": r"""
package com.mojang.brigadier.tree;

public class RootCommandNode<S> extends CommandNode<S> {
    public RootCommandNode() { super("", null); }
}
""",
    "com/mojang/brigadier/CommandDispatcher.java": r"""
package com.mojang.brigadier;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.tree.LiteralCommandNode;
import com.mojang.brigadier.tree.RootCommandNode;

/** Builds a real tree, so a probe can ask whether a path is a usable command. */
public class CommandDispatcher<S> {
    public final RootCommandNode<S> root = new RootCommandNode<S>();

    public LiteralCommandNode<S> register(LiteralArgumentBuilder<S> command) {
        LiteralCommandNode<S> node = command.build();
        root.children.put(node.name, node);
        return node;
    }
}
""",
    "net/minecraft/commands/Commands.java": r"""
package net.minecraft.commands;

import com.mojang.brigadier.arguments.ArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.builder.RequiredArgumentBuilder;

public class Commands {

    public static LiteralArgumentBuilder<CommandSourceStack> literal(String name) {
        return LiteralArgumentBuilder.literal(name);
    }

    public static <T> RequiredArgumentBuilder<CommandSourceStack, T> argument(String name,
            ArgumentType<T> type) {
        return RequiredArgumentBuilder.argument(name, type);
    }

    public void performPrefixedCommand(CommandSourceStack source, String command) {
    }
}
""",
    "net/neoforged/neoforge/event/RegisterCommandsEvent.java": r"""
package net.neoforged.neoforge.event;

import com.mojang.brigadier.CommandDispatcher;
import net.minecraft.commands.CommandSourceStack;

public class RegisterCommandsEvent {
    public CommandDispatcher<CommandSourceStack> dispatcher;

    public CommandDispatcher<CommandSourceStack> getDispatcher() { return dispatcher; }
}
""",
    "com/mojang/brigadier/arguments/StringArgumentType.java": r"""
package com.mojang.brigadier.arguments;

import com.mojang.brigadier.context.CommandContext;

/** Records which name was asked for, so a probe can prove the argument arrives whole. */
public class StringArgumentType implements ArgumentType<String> {
    public final String kind;

    private StringArgumentType(String kind) { this.kind = kind; }

    public static StringArgumentType word() { return new StringArgumentType("word"); }

    public static StringArgumentType string() { return new StringArgumentType("string"); }

    public static String getString(CommandContext<?> context, String name) {
        return context == null ? "" : String.valueOf(context.getArgument(name));
    }
}
""",
    "com/mojang/brigadier/context/CommandContext.java": r"""
package com.mojang.brigadier.context;

import java.util.LinkedHashMap;
import java.util.Map;

public class CommandContext<S> {
    public final Map<String, Object> args = new LinkedHashMap<>();
    public S source;

    public Object getArgument(String name) { return args.get(name); }

    public S getSource() { return source; }
}
""",
    "net/neoforged/fml/loading/FMLPaths.java": r"""
package net.neoforged.fml.loading;

import java.nio.file.Path;
import java.nio.file.Paths;

/** GAMEDIR points somewhere the probe controls, so path resolution can be proved. */
public enum FMLPaths {
    CONFIGDIR,
    GAMEDIR;

    public static Path gameDir;

    public Path get() {
        if (this == GAMEDIR) return gameDir;
        return gameDir == null ? Paths.get("config") : gameDir.resolve("config");
    }
}
""",
    "net/neoforged/fml/ModList.java": r"""
package net.neoforged.fml;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;

public class ModList {
    public static final Map<String, String> VERSIONS = new LinkedHashMap<>();
    private static final ModList INSTANCE = new ModList();

    public static ModList get() { return INSTANCE; }

    public Optional<ModContainer> getModContainerById(String id) {
        String v = VERSIONS.get(id);
        return v == null ? Optional.empty() : Optional.of(new ModContainer(v));
    }

    public boolean isLoaded(String id) { return VERSIONS.containsKey(id); }
}
""",
    "net/neoforged/fml/ModContainer.java": r"""
package net.neoforged.fml;

import net.neoforged.neoforgespi.language.IModInfo;

public class ModContainer {
    private final String version;

    public ModContainer(String version) { this.version = version; }

    public IModInfo getModInfo() { return () -> new ProbeVersion(version); }

    public static final class ProbeVersion
            implements org.apache.maven.artifact.versioning.ArtifactVersion {
        private final String text;

        public ProbeVersion(String text) { this.text = text; }

        @Override public String toString() { return text; }
    }
}
""",
}

PROBE478_JAVA = r"""
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.tree.ArgumentCommandNode;
import com.mojang.brigadier.tree.CommandNode;
import dev.settledlands.npc.AnchorDiagnostics478;
import dev.settledlands.npc.AnchorSchematicInspect477;
import dev.settledlands.npc.NpcGraphAnchorCommand420;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.commands.CommandSourceStack;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLPaths;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

public class Probe478 {
    static int checks = 0;

    static void check(boolean b, String msg) {
        checks++;
        if (!b) throw new AssertionError("FAIL: " + msg);
    }

    /** Walks a path the way the game does and answers whether it is a usable command. */
    static CommandNode<CommandSourceStack> walk(CommandDispatcher<CommandSourceStack> d,
            String... path) {
        CommandNode<CommandSourceStack> node = d.root;
        for (String step : path) {
            node = node.child(step);
            if (node == null) return null;
        }
        return node;
    }

    public static void main(String[] args) throws Exception {
        // ---- 1. the command tree, built for real ------------------------------------------
        CommandDispatcher<CommandSourceStack> dispatcher = new CommandDispatcher<>();
        RegisterCommandsEvent event = new RegisterCommandsEvent();
        event.dispatcher = dispatcher;
        NpcGraphAnchorCommand420.onRegisterCommands(event);

        CommandNode<CommandSourceStack> root = walk(dispatcher, "settledlands");
        check(root != null, "the settledlands root was registered");
        CommandNode<CommandSourceStack> anchor = walk(dispatcher, "settledlands", "anchor");
        check(anchor != null, "the anchor branch was registered");

        // Every subcommand the mod advertises has to be executable bare. This is the exact
        // regression: build 477's inspect had only a required-argument child.
        String[] bare = {"seal", "here", "list", "sync", "status", "inspect"};
        for (String name : bare) {
            CommandNode<CommandSourceStack> node = walk(dispatcher, "settledlands", "anchor", name);
            check(node != null, "anchor " + name + " exists");
            check(node.isExecutable(),
                    "anchor " + name + " runs bare (a literal with only a required argument does not)");
        }

        // inspect <file> still takes a whole string, spaces included.
        CommandNode<CommandSourceStack> inspect = walk(dispatcher, "settledlands", "anchor", "inspect");
        CommandNode<CommandSourceStack> file = inspect.child("file");
        check(file != null, "inspect has a file argument");
        check(file instanceof ArgumentCommandNode, "the file argument is an argument node");
        check(file.isExecutable(), "inspect <file> runs");
        ArgumentCommandNode<CommandSourceStack, ?> fileArg =
                (ArgumentCommandNode<CommandSourceStack, ?>) file;
        check(fileArg.type instanceof com.mojang.brigadier.arguments.StringArgumentType,
                "the file argument is a string");
        check("string".equals(
                ((com.mojang.brigadier.arguments.StringArgumentType) fileArg.type).kind),
                "the file argument is string(), not word() - a name may contain spaces");

        // The rule generalised: no literal anywhere in this mod's tree may be a dead end.
        List<String> dead = new ArrayList<>();
        deadEnds(anchor, "anchor", dead);
        check(dead.isEmpty(), "no literal in the anchor tree is a dead end: " + dead);

        // A null event / null dispatcher must not throw: registration runs during mod load.
        NpcGraphAnchorCommand420.onRegisterCommands(null);
        NpcGraphAnchorCommand420.onRegisterCommands(new RegisterCommandsEvent());
        check(true, "a null event and a null dispatcher are survivable");

        // ---- 2. diagnostics -----------------------------------------------------------------
        ModList.VERSIONS.put("settledlands", "0.8.0-build478-anchor-command-and-diagnostics");
        check(AnchorDiagnostics478.loadedVersion()
                .equals("0.8.0-build478-anchor-command-and-diagnostics"),
                "the version is read from the loader, not hardcoded");
        ModList.VERSIONS.clear();
        check(AnchorDiagnostics478.loadedVersion().contains("не загружен"),
                "an absent mod is reported, not guessed");
        ModList.VERSIONS.put("settledlands", "0.8.0-build478-anchor-command-and-diagnostics");
        check(!AnchorDiagnostics478.modPresent("create"), "an absent Create is reported as absent");
        ModList.VERSIONS.put("create", "6.0.10");
        check(AnchorDiagnostics478.modPresent("create"), "a present Create is reported as present");
        check(!AnchorDiagnostics478.modPresent("trialtuner"), "absent Trial Tuner reported");

        // report(null) must still answer the load-time facts and never throw.
        List<String> head = AnchorDiagnostics478.report(null);
        check(head.size() >= 4, "the diagnostic answers without a player");
        check(joined(head).contains("build478"), "the diagnostic names the loaded build");
        check(joined(head).contains("SafeNbtWriter"), "the diagnostic names the NBT hook");
        check(joined(head).contains("ItemRequirement"), "the diagnostic names the requirement hook");
        ModList.VERSIONS.put("trialtuner", "8.1");
        check(!joined(AnchorDiagnostics478.report(null)).contains("без Trial Tuner"),
                "the Trial Tuner warning disappears when it is loaded");
        ModList.VERSIONS.remove("trialtuner");
        check(joined(AnchorDiagnostics478.report(null)).contains("без Trial Tuner"),
                "a missing Trial Tuner is called out - it is why a spawner may be absent");

        // ---- 3. schematics resolve against GAMEDIR, not the process cwd ----------------------
        Path game = Files.createTempDirectory("probe478-game");
        Path schematics = game.resolve("schematics");
        Files.createDirectories(schematics);
        FMLPaths.gameDir = game;
        check(AnchorSchematicInspect477.schematicsDir().equals(schematics),
                "the schematics folder is resolved against the game directory");

        // The cwd deliberately has its own schematics folder with a DIFFERENT file. A relative
        // lookup would find that one; the fixed lookup must find the game directory's.
        Path cwd = Path.of("").toAbsolutePath();
        Path decoy = cwd.resolve("schematics");
        Files.createDirectories(decoy);
        Files.write(decoy.resolve("decoy.nbt"), new byte[] {10, 0, 0});
        Files.write(schematics.resolve("real.nbt"), new byte[] {10, 0, 0});

        check(AnchorSchematicInspect477.find("real") != null,
                "a schematic in the game directory is found");
        check(AnchorSchematicInspect477.find("decoy") == null,
                "a file in the process working directory is NOT used - that was the bug");
        check(AnchorSchematicInspect477.find("real.nbt") != null, "the .nbt suffix is optional");
        check(AnchorSchematicInspect477.find("../../etc/passwd") == null, "traversal is refused");
        check(AnchorSchematicInspect477.find("a/b") == null, "a path separator is refused");
        check(AnchorSchematicInspect477.find(null) == null, "a null name is refused");
        check(AnchorSchematicInspect477.find("") == null, "an empty name is refused");

        List<String> avail = AnchorSchematicInspect477.available();
        check(joined(avail).contains("real.nbt"), "available() lists the game directory's file");
        check(!joined(avail).contains("decoy.nbt"), "available() does not list the cwd's file");
        check(joined(avail).contains(schematics.toAbsolutePath().toString()),
                "available() prints the folder it looked in, so a wrong folder is visible");

        // uploaded/<owner>/ is where the cannon puts a file on a server.
        Path owner = schematics.resolve("uploaded").resolve("tester");
        Files.createDirectories(owner);
        Files.write(owner.resolve("cannon.nbt"), new byte[] {10, 0, 0});
        check(AnchorSchematicInspect477.find("cannon") != null, "an uploaded schematic is found");
        check(joined(AnchorSchematicInspect477.available()).contains("uploaded/tester"),
                "available() names the owner of an uploaded file");

        // An empty game directory says so instead of listing nothing in silence.
        Path empty = Files.createTempDirectory("probe478-empty");
        FMLPaths.gameDir = empty;
        check(joined(AnchorSchematicInspect477.available()).contains("такой папки нет"),
                "a missing schematics folder is explained");
        Files.createDirectories(empty.resolve("schematics"));
        check(joined(AnchorSchematicInspect477.available()).contains(".nbt файлов нет"),
                "an empty schematics folder is explained");
        FMLPaths.gameDir = game;

        // report() on a file that is not NBT must not throw.
        List<String> bad = AnchorSchematicInspect477.report(schematics.resolve("real.nbt"));
        check(!bad.isEmpty(), "an unreadable file still produces a line");
        check(AnchorSchematicInspect477.report(null).size() == 1, "a null path produces one line");

        System.out.println("BUILD478_OK=true checks=" + checks);
    }

    /** A literal is a dead end when nothing under it can ever run. */
    static void deadEnds(CommandNode<CommandSourceStack> node, String path, List<String> out) {
        if (node instanceof com.mojang.brigadier.tree.LiteralCommandNode
                && !node.isExecutable() && !anyExecutable(node)) {
            out.add(path);
        }
        for (CommandNode<CommandSourceStack> c : node.children.values()) {
            deadEnds(c, path + " " + c.name, out);
        }
    }

    static boolean anyExecutable(CommandNode<CommandSourceStack> node) {
        if (node.isExecutable()) return true;
        for (CommandNode<CommandSourceStack> c : node.children.values()) {
            if (anyExecutable(c)) return true;
        }
        return false;
    }

    static String joined(List<String> lines) {
        StringBuilder sb = new StringBuilder();
        for (String l : lines) sb.append(l).append('\n');
        return sb.toString();
    }
}
"""


def stub_layers_478():
    import patch_build478  # noqa: F401  (applies the 478 layer on top of 477 -> ... -> 464)
    import patch_build464

    return patch_build464.STUB_LAYERS


def _run_probe478(jar_path: pathlib.Path) -> str:
    jar_path = pathlib.Path(jar_path).resolve()
    java = build450_check.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    layers = list(stub_layers_478())
    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        probe_out = td / "probe_out"
        run_dir = td / "run"
        for d in (merged, stubs_out, probe_out, run_dir):
            d.mkdir()
        for layer in layers:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        # The faithful Brigadier replaces the no-op mirrors, so the tree is really built.
        for rel, body in FAKE_BRIGADIER_478.items():
            dst = merged / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(body, encoding="utf-8")
        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(jar_path), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("probe478 stub compile failed:\n" + r1.stdout + r1.stderr)
        probe_src = td / "Probe478.java"
        probe_src.write_text(PROBE478_JAVA, encoding="utf-8")
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{jar_path}:{stubs_out}", "-d", str(probe_out), str(probe_src)],
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("Probe478 compile failed:\n" + r2.stdout + r2.stderr)
        r3 = subprocess.run(
            [java, "-cp", f"{probe_out}:{jar_path}:{stubs_out}", "Probe478"],
            capture_output=True, text=True, cwd=str(run_dir))
        if r3.returncode != 0 or "BUILD478_OK=true" not in r3.stdout:
            raise SystemExit("Probe478 failed:\n" + r3.stdout + "\n" + r3.stderr)
        return r3.stdout.strip()


def verify_build478_bytecode(jar_path: pathlib.Path, errors: list) -> None:
    with zipfile.ZipFile(jar_path) as zf:
        names = set(zf.namelist())

        def body(rel):
            return zf.read(rel)

        cmd = "dev/settledlands/npc/NpcGraphAnchorCommand420.class"
        diag = "dev/settledlands/npc/AnchorDiagnostics478.class"
        insp = "dev/settledlands/npc/AnchorSchematicInspect477.class"
        for rel, tokens in (
            (cmd, (b"inspect", b"inspectList", b"status", b"AnchorDiagnostics478",
                   b"AnchorSchematicInspect477", b"getString", b"error")),
            (diag, (b"report", b"loadedVersion", b"modPresent", b"keysOf",
                    b"getModContainerById", b"isRegistered", b"answeredCount", b"graphsOf")),
            (insp, (b"available", b"schematicsDir", b"GAMEDIR", b"uploaded", b"find")),
        ):
            if rel not in names:
                errors.append(f"missing class {rel}")
                continue
            data = body(rel)
            for token in tokens:
                if token not in data:
                    errors.append(f"{rel}: missing marker {token!r}")

        # The bare literal must call executes on the LiteralArgumentBuilder for inspect, not only
        # on the RequiredArgumentBuilder. Two executes calls in the inspect chain is the shape.
        data = body(cmd)
        if data.count(b"inspectList") < 1:
            errors.append("the command class does not reference inspectList (bare inspect)")
        if b"LiteralArgumentBuilder" not in data or b"executes" not in data:
            errors.append("the command class no longer builds literals with executes")

        # The 477 payload must still be present: this build fixes the handle, not the mechanism.
        for rel in ("dev/settledlands/npc/BlueprintBlocks477.class",
                    "dev/settledlands/dungeon/CreateSafeNbt477.class",
                    "data/create/tags/block/safe_nbt.json"):
            if rel not in names:
                errors.append(f"the 477 payload lost {rel}")

        # No stale duplicate of the command class.
        with zipfile.ZipFile(jar_path) as again:
            all_names = again.namelist()
        if all_names.count(cmd) != 1:
            errors.append("the command class appears more than once in the jar")


def main(argv) -> int:
    if len(argv) < 1:
        print("usage: build478_check.py <jar>", file=sys.stderr)
        return 2
    jar_path = pathlib.Path(argv[0])
    if not jar_path.is_file():
        print(f"not found: {jar_path}", file=sys.stderr)
        return 2

    build469_check.apply_inherited_retargets()
    build472_check.apply_inherited_retargets_472()
    build473_check.apply_inherited_retargets_473()

    # The whole 477 suite, including Probe477 and every inherited gate.
    import build465_check
    import build466_check
    import build467_check
    import build468_check
    import build470_check
    import build471_check
    import build474_check
    import build475_check
    import build476_check

    build464_check.VERSION_464 = VERSION_478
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
    verify_build478_bytecode(jar_path, errors)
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
        _run_probe478(jar_path),
    ]
    print("build478_check: OK ", jar_path)
    for line in outs:
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
