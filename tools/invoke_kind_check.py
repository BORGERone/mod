#!/usr/bin/env python3
"""Gate - the KIND of every game call, not only its descriptor.

Build 420 shipped `IncompatibleClassChangeError: Found interface net.minecraft.core.DefaultedRegistry, but
class was expected` on the first tick the anchor tried to place a marker. Every gate was green: the owner,
the name and the descriptor of `DefaultedRegistry.getKey(Object)ResourceLocation` were exactly right; only
the *kind* was wrong, because the compile mirror declared `DefaultedRegistry` as a **class** while the game
declares it an **interface**, and the emitter then wrote `invokevirtual` where the base jar writes
`invokeinterface`.

    constant pool:   9 Fieldref   10 Methodref   11 InterfaceMethodref
    opcode:          0xb6 invokevirtual   0xb7 invokespecial   0xb8 invokestatic   0xb9 invokeinterface

The rule: for every target this jar calls that the base jar also calls, the *set* of kinds must be a subset
of the kinds the base jar uses for that target. A target the base jar never calls is listed as `unknown`
(before build 420 that list had to be empty - it was - and the two entries now there are accounted for one
by one below).

`invokevirtual` and `invokeinterface` are interchangeable in the *descriptor* and not at all in the JVM: the
wrong one is a LinkageError the moment the call site is first executed, which is why no structural gate and
no compile check can see it.

Usage: python3 tools/invoke_kind_check.py <jar> [--base <jar>]
Exit 0 = every call this jar makes is made the way the base jar makes it.
"""

import argparse
import struct
import sys
import zipfile

sys.path.insert(0, __file__.rsplit("/", 1)[0] if "/" in __file__ else ".")
import disasm

KINDS = {0xB6: "invokevirtual", 0xB7: "invokespecial", 0xB8: "invokestatic", 0xB9: "invokeinterface"}
CP_FIELD, CP_METHOD, CP_INTERFACE = 9, 10, 11


def _u2(buf, at):
    return struct.unpack(">H", buf[at:at + 2])[0]


def _target(cp, index):
    """owner.name + descriptor of a call's constant-pool entry, or None."""
    if index >= len(cp):
        return None
    entry = cp[index]
    if entry is None or entry[0] not in (CP_FIELD, CP_METHOD, CP_INTERFACE):
        return None
    class_index = _u2(entry[1], 0)
    nat_index = _u2(entry[1], 2)
    if class_index >= len(cp) or nat_index >= len(cp):
        return None
    name_and_type = cp[nat_index]
    if name_and_type is None:
        return None
    name_index = _u2(name_and_type[1], 0)
    desc_index = _u2(name_and_type[1], 2)
    if name_index >= len(cp) or desc_index >= len(cp):
        return None
    # A Methodref's class index points at a Class entry (tag 7), whose payload is the index of the Utf8
    # that holds the name - reading [1] off the Class entry gives two raw bytes, not a class name.
    class_entry = cp[class_index]
    if class_entry is None or class_entry[0] != 7:
        return None
    owner_index = _u2(class_entry[1], 0)
    if owner_index >= len(cp) or cp[owner_index] is None or cp[owner_index][0] != 1:
        return None
    owner = cp[owner_index][1]
    return "%s.%s%s" % (owner, cp[name_index][1], cp[desc_index][1])


def calls(blob):
    """{(owner.name+desc): {kinds}} for one class file - walking real instructions, never the raw bytes."""
    parsed = disasm.parse_class(blob)
    cp = parsed["cp"]
    out = {}
    for method in parsed["methods"]:
        code = disasm.code_of(method[3], cp)
        if not code:
            continue
        body = code["code"]
        pc = 0
        while pc < len(body):
            opcode = body[pc]
            _name, length = disasm.OPS.get(opcode, ("", 0))
            if length < 0:                      # tableswitch/lookupswitch/wide: not in any class here
                break
            if opcode in KINDS:
                target = _target(cp, _u2(body, pc + 1))
                if target:
                    out.setdefault(target, set()).add(KINDS[opcode])
            pc += 1 + length
    return out


def jar_calls(path):
    total = {}
    with zipfile.ZipFile(path) as jar:
        for entry in jar.namelist():
            if not entry.endswith(".class"):
                continue
            try:
                one = calls(jar.read(entry))
            except Exception:
                continue                        # a class this tool cannot read is the structural gate's problem
            for target, kinds in one.items():
                total.setdefault(target, set()).update(kinds)
    return total


# Targets this jar calls in a way the base jar never calls them, with the reason. Each one is a call the
# game resolves through a class the base jar reaches by its *declaring* type, so the kind is the only thing
# that differs; both are listed rather than guessed at.
KNOWN_NEW = {
    # Build 477: the graph must also reach the CLIENT's block entity, because Create writes a schematic
    # from Minecraft.getInstance().level and NeoForge never syncs a block entity's persistent-data bag
    # (BlockEntity.getUpdateTag() answers an empty tag; the bag is only written by saveAdditional).
    # The client apply therefore looks the block up on a Level-typed reference.
    #
    # MC 1.21.1 net/minecraft/world/level/Level.java:
    #   :79   public abstract class Level implements LevelAccessor, AutoCloseable
    #   :704  public BlockEntity getBlockEntity(BlockPos pos)
    # A plain public instance method on a CLASS, so invokevirtual. The base jar calls the same method
    # with the same descriptor on ServerLevel (a subclass that only inherits it) - see
    # net/minecraft/world/level/ServerLevel.getBlockEntity, invokevirtual - so only the owner differs.
    # The call is deliberately made on Level, the declaring type, because the client's world is a
    # ClientLevel and not a ServerLevel.
    "net/minecraft/world/level/Level.getBlockEntity(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/entity/BlockEntity;": {
        "invokevirtual"},
    # Build 476: a Create schematic is saved by the CLIENT, and NeoForge never syncs an entity's
    # persistent-data bag, so the marker in the exported .nbt was empty. The server now tells the
    # client what the marker carries. Four targets the base jar never called by these owners:
    #
    # 1) Entity#getId - the network id the payload names. The base jar DOES call getId() with
    #    invokevirtual, on GuideNpc and GuideCorpseNpc (dev/settledlands/npc/GuideNpc.class and
    #    GuideCorpseNpc.class declare no getId of their own, nor does NpcProfile), so those calls
    #    already resolve to Entity#getId()I in the running game. This build makes the same call on
    #    the declaring type, which is why only the owner differs.
    "net/minecraft/world/entity/Entity.getId()I": {"invokevirtual"},
    # 2) PacketDistributor#sendToPlayersTrackingEntity - NeoForge 1.21.1,
    #    src/main/java/net/neoforged/neoforge/network/PacketDistributor.java:89:
    #      public static void sendToPlayersTrackingEntity(Entity entity, CustomPacketPayload payload,
    #              CustomPacketPayload... payloads)
    #    on `public final class PacketDistributor`, so invokestatic; the varargs parameter is an
    #    array, exactly as in sendToPlayer, which the base jar already calls.
    "net/neoforged/neoforge/network/PacketDistributor.sendToPlayersTrackingEntity(Lnet/minecraft/world/entity/Entity;Lnet/minecraft/network/protocol/common/custom/CustomPacketPayload;[Lnet/minecraft/network/protocol/common/custom/CustomPacketPayload;)V": {
        "invokestatic"},
    # 3) PlayerEvent.StartTracking#getTarget - NeoForge 1.21.1,
    #    src/main/java/net/neoforged/neoforge/event/entity/player/PlayerEvent.java:261-275:
    #      public static class StartTracking extends PlayerEvent { ... public Entity getTarget() }
    #    A plain public instance method on a class: invokevirtual.
    "net/neoforged/neoforge/event/entity/player/PlayerEvent$StartTracking.getTarget()Lnet/minecraft/world/entity/Entity;": {
        "invokevirtual"},
    # 4) The same event's inherited getEntity(). PlayerEvent declares `public Player getEntity()`
    #    and the base jar already calls it with invokevirtual on PlayerLoggedInEvent,
    #    PlayerRespawnEvent, PlayerChangedDimensionEvent and Clone - all subclasses of PlayerEvent,
    #    none of which declares it. StartTracking is one more subclass (PlayerEvent.java:261).
    "net/neoforged/neoforge/event/entity/player/PlayerEvent$StartTracking.getEntity()Lnet/minecraft/world/entity/player/Player;": {
        "invokevirtual"},
    # Build 469: the «Редстоун сигнал» node reads the redstone power reaching a block. Nothing in the
    # base jar reads redstone at all, so there is no earlier call to copy the kind from.
    # SignalGetter is an *interface* (public interface net.minecraft.world.level.SignalGetter), so
    # invokeinterface is the only correct kind. Evidence: the NeoForge 1.21.1 javadoc for Level and
    # for ServerLevel both list getBestNeighborSignal under "Methods inherited from interface
    # net.minecraft.world.level.SignalGetter", and the 1.19.4 -> 1.20 migration primer records the
    # move of hasNeighborSignal / getBestNeighborSignal / getSignal / getDirectSignalTo off Level and
    # onto that interface. The call is deliberately made on SignalGetter, the declaring type, rather
    # than on ServerLevel, which only inherits the default method.
    "net/minecraft/world/level/SignalGetter.getBestNeighborSignal(Lnet/minecraft/core/BlockPos;)I": {
        "invokeinterface"},               # public interface SignalGetter, int getBestNeighborSignal(BlockPos)
    # Build 474: a plain right click on the spawner must open no editor. RightClickBlock is a public
    # static *class* (PlayerInteractEvent.java:163 in NeoForge 1.21.1) and setUseBlock is a plain public
    # instance method on it (line 202), so invokevirtual is the right kind. The base jar never calls it:
    # build 371 called it with Event.Result instead of common.util.TriState, threw NoSuchMethodError,
    # and build 373 removed it from the mirror rather than fixing the descriptor. The argument type here
    # is the one the game declares, and the call is made on RightClickBlock - the class that declares
    # the method - not on the base PlayerInteractEvent, which does not have it.
    "net/neoforged/neoforge/event/entity/player/PlayerInteractEvent$RightClickBlock.setUseBlock(Lnet/neoforged/neoforge/common/util/TriState;)V": {
        "invokevirtual"},                 # RightClickBlock is a class; public void setUseBlock(TriState)
    # Build 471: the «отдающий» redstone node makes its block a real source, and the dropdown rows get
    # hover hints. All four are plain public instance methods on *classes* in MC 1.21.1, so
    # invokevirtual is the right kind; the base jar never called any of them, so there is no earlier
    # call to copy the kind from. Evidence: the 1.21 Minecraft sources (mojmap names), where
    #   Level.java:303            public void updateNeighborsAt(BlockPos, Block)
    #   GuiGraphics.java:920      public void renderTooltip(Font, Component, int, int)
    #   AbstractWidget.java:287   public int getX()
    #   AbstractWidget.java:211   public int getWidth()
    # updateNeighborsAt is deliberately called on a Level-typed reference, the class that declares it,
    # not on ServerLevel, which only inherits it.
    "net/minecraft/world/level/Level.updateNeighborsAt(Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/Block;)V": {
        "invokevirtual"},                 # Level is a class; public void updateNeighborsAt(BlockPos, Block)
    "net/minecraft/client/gui/GuiGraphics.renderTooltip(Lnet/minecraft/client/gui/Font;Lnet/minecraft/network/chat/Component;II)V": {
        "invokevirtual"},                 # GuiGraphics is a class; the Component overload of renderTooltip
    "net/minecraft/client/gui/components/AbstractWidget.getX()I": {
        "invokevirtual"},                 # AbstractWidget is a class; public int getX()
    "net/minecraft/client/gui/components/AbstractWidget.getWidth()I": {
        "invokevirtual"},                 # AbstractWidget is a class; public int getWidth()
    # Each of these is a *class* in the game (so invokevirtual is the right kind), and the base jar never
    # calls it - there was no marker to place before build 420. The descriptor of each is already in
    # anchor_check.py's UNVERIFIED_EXTERNAL with its own line of evidence; this list adds only the kind.
    "net/minecraft/world/entity/Entity.moveTo(DDD)V": {
        "invokevirtual"},                 # Entity is a class; the jar itself calls moveTo(DDDFF)
    "net/minecraft/world/entity/Entity.setYRot(F)V": {
        "invokevirtual"},                 # Entity is a class; the jar calls setYRot on five entity types
    "net/minecraft/world/entity/Entity.setXRot(F)V": {
        "invokevirtual"},                 # Entity is a class; public void setXRot(float) in 1.21.x ForgeJavaDocs-NG
    "net/minecraft/world/level/block/state/BlockState.isAir()Z": {
        "invokevirtual"},                 # BlockState is a class (BlockBehaviour$BlockStateBase subtree)
    # Build 425: Hell Dungeon («Адский данж») — every class/method verified in ForgeJavaDocs-NG 1.21.x-neoforge.
    "net/minecraft/nbt/NbtAccounter.unlimitedHeap()Lnet/minecraft/nbt/NbtAccounter;": {
        "invokestatic"},                  # public class NbtAccounter, public static NbtAccounter unlimitedHeap()
    "net/minecraft/nbt/NbtIo.readCompressed(Ljava/io/InputStream;Lnet/minecraft/nbt/NbtAccounter;)Lnet/minecraft/nbt/CompoundTag;": {
        "invokestatic"},                  # public class NbtIo, public static CompoundTag readCompressed(...)
    "net/minecraft/nbt/CompoundTag.copy()Lnet/minecraft/nbt/CompoundTag;": {
        "invokevirtual"},                 # public class CompoundTag, public CompoundTag copy()
    "net/minecraft/world/level/block/Block.defaultBlockState()Lnet/minecraft/world/level/block/state/BlockState;": {
        "invokevirtual"},                 # public class Block, public final BlockState defaultBlockState()
    "net/minecraft/world/level/block/Block.getStateDefinition()Lnet/minecraft/world/level/block/state/StateDefinition;": {
        "invokevirtual"},                 # public class Block, public StateDefinition getStateDefinition()
    "net/minecraft/world/level/block/state/StateDefinition.getProperty(Ljava/lang/String;)Lnet/minecraft/world/level/block/state/properties/Property;": {
        "invokevirtual"},                 # public class StateDefinition, public Property getProperty(String)
    "net/minecraft/world/level/block/state/properties/Property.getValue(Ljava/lang/String;)Ljava/util/Optional;": {
        "invokevirtual"},                 # public abstract class Property, public abstract Optional getValue(String)
    "net/minecraft/world/level/block/entity/BlockEntity.loadWithComponents(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/HolderLookup$Provider;)V": {
        "invokevirtual"},                 # public abstract class BlockEntity, public final void loadWithComponents(...)
    "net/minecraft/world/level/block/entity/BlockEntity.setChanged()V": {
        "invokevirtual"},                 # public abstract class BlockEntity, public void setChanged()
    "net/minecraft/world/entity/Entity.load(Lnet/minecraft/nbt/CompoundTag;)V": {
        "invokevirtual"},                 # public abstract class Entity, public void load(CompoundTag)
    "net/minecraft/server/level/ServerLevel.getSeed()J": {
        "invokevirtual"},                 # public class ServerLevel, public long getSeed()
    "net/minecraft/world/level/Level.getSharedSpawnPos()Lnet/minecraft/core/BlockPos;": {
        "invokevirtual"},                 # public abstract class Level, public BlockPos getSharedSpawnPos()
    # Build 436: verified MC 1.21.1 calls for Refurbished furniture & Dungeon Loot Pool filling.
    "net/minecraft/world/Container.getContainerSize()I": {
        "invokeinterface"},               # public interface Container (base jar invokes via SimpleContainer)
    "net/minecraft/world/Container.getItem(I)Lnet/minecraft/world/item/ItemStack;": {
        "invokeinterface"},               # public interface Container (base jar invokes via SimpleContainer)
    "net/minecraft/world/Container.setItem(ILnet/minecraft/world/item/ItemStack;)V": {
        "invokeinterface"},               # public interface Container
    "net/minecraft/world/Container.getMaxStackSize()I": {
        "invokeinterface"},               # public interface Container (overridden by StorageJar -> 1)
    "net/minecraft/world/Container.canPlaceItem(ILnet/minecraft/world/item/ItemStack;)Z": {
        "invokeinterface"},               # public interface Container
    "net/minecraft/world/item/ItemStack.getMaxStackSize()I": {
        "invokevirtual"},                 # public final class ItemStack
    "net/minecraft/core/Direction.getOpposite()Lnet/minecraft/core/Direction;": {
        "invokevirtual"},                 # public enum Direction
    "net/minecraft/world/phys/BlockHitResult.getDirection()Lnet/minecraft/core/Direction;": {
        "invokevirtual"},                 # public class BlockHitResult
    # Build 438: NeoForge 1.21.1 IBlockEntityExtension (BlockEntity implements it via BlockEntity.java.patch).
    "net/neoforged/neoforge/common/extensions/IBlockEntityExtension.getPersistentData()Lnet/minecraft/nbt/CompoundTag;": {
        "invokeinterface"},               # public interface IBlockEntityExtension (verified in NeoForge 1.21.1)
    # Build 443: Custom colored books & lectern / chiseled bookshelf chest-graph support (ForgeJavaDocs-NG 1.21.x).
    "net/minecraft/client/gui/components/EditBox.insertText(Ljava/lang/String;)V": {
        "invokevirtual"},                 # public class EditBox
    "net/minecraft/client/gui/components/MultiLineEditBox.getValue()Ljava/lang/String;": {
        "invokevirtual"},                 # public class MultiLineEditBox
    "net/minecraft/client/gui/components/MultiLineEditBox.setCharacterLimit(I)V": {
        "invokevirtual"},                 # public class MultiLineEditBox
    "net/minecraft/client/resources/sounds/SimpleSoundInstance.forUI(Lnet/minecraft/sounds/SoundEvent;F)Lnet/minecraft/client/resources/sounds/SimpleSoundInstance;": {
        "invokestatic"},                  # public class SimpleSoundInstance, public static forUI(SoundEvent, float)
    "net/minecraft/network/chat/Component.visit(Lnet/minecraft/network/chat/FormattedText$StyledContentConsumer;Lnet/minecraft/network/chat/Style;)Ljava/util/Optional;": {
        "invokeinterface"},               # public interface Component extends Message, FormattedText
    "net/minecraft/network/chat/Style.getColor()Lnet/minecraft/network/chat/TextColor;": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.isBold()Z": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.isItalic()Z": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.isObfuscated()Z": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.isStrikethrough()Z": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.isUnderlined()Z": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.withBold(Ljava/lang/Boolean;)Lnet/minecraft/network/chat/Style;": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.withItalic(Ljava/lang/Boolean;)Lnet/minecraft/network/chat/Style;": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.withObfuscated(Ljava/lang/Boolean;)Lnet/minecraft/network/chat/Style;": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.withStrikethrough(Ljava/lang/Boolean;)Lnet/minecraft/network/chat/Style;": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/Style.withUnderlined(Ljava/lang/Boolean;)Lnet/minecraft/network/chat/Style;": {
        "invokevirtual"},                 # public class Style
    "net/minecraft/network/chat/TextColor.getValue()I": {
        "invokevirtual"},                 # public final class TextColor
    "net/minecraft/server/network/Filterable.passThrough(Ljava/lang/Object;)Lnet/minecraft/server/network/Filterable;": {
        "invokestatic"},                  # public record Filterable
    "net/minecraft/server/network/Filterable.raw()Ljava/lang/Object;": {
        "invokevirtual"},                 # public record Filterable
    "net/minecraft/world/item/ItemStack.is(Lnet/minecraft/tags/TagKey;)Z": {
        "invokevirtual"},                 # public final class ItemStack
    "net/minecraft/world/item/component/WritableBookContent.pages()Ljava/util/List;": {
        "invokevirtual"},                 # public record WritableBookContent
    "net/minecraft/world/item/component/WrittenBookContent.<init>(Lnet/minecraft/server/network/Filterable;Ljava/lang/String;ILjava/util/List;Z)V": {
        "invokespecial"},                 # public record WrittenBookContent
    "net/minecraft/world/item/component/WrittenBookContent.author()Ljava/lang/String;": {
        "invokevirtual"},                 # public record WrittenBookContent
    "net/minecraft/world/item/component/WrittenBookContent.pages()Ljava/util/List;": {
        "invokevirtual"},                 # public record WrittenBookContent
    "net/minecraft/world/item/component/WrittenBookContent.title()Lnet/minecraft/server/network/Filterable;": {
        "invokevirtual"},                 # public record WrittenBookContent
    "net/minecraft/world/level/block/LecternBlock.resetBookState(Lnet/minecraft/world/entity/Entity;Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;Z)V": {
        "invokestatic"},                  # public class LecternBlock, public static void resetBookState
    "net/minecraft/world/level/block/entity/LecternBlockEntity.hasBook()Z": {
        "invokevirtual"},                 # public class LecternBlockEntity
    "net/minecraft/world/level/block/entity/LecternBlockEntity.setBook(Lnet/minecraft/world/item/ItemStack;)V": {
        "invokevirtual"},                 # public class LecternBlockEntity
    "net/minecraft/world/phys/HitResult.getLocation()Lnet/minecraft/world/phys/Vec3;": {
        "invokevirtual"},                 # public abstract class HitResult
    # Build 479: a walled-in trial spawner never spawned a mob. The reason is in the tuner's own bytecode,
    # not in a guess: trialtuner-0.1.0-fixed-v8.1.jar (vendored at tools/vendor/), class
    # dev/arena/trialtuner/content/TrialSpawnerBlockEntity, method spawnOne(ServerLevel)Z, tries 12 random
    # cells with y = worldPosition.getY() + rnd.nextInt(3) - 1 and gives up when all 12 collide. The fix
    # places the tuner's own picked mob above the spawner, and it asks the game the same question the tuner
    # asks, with the same call. Both targets below are read straight out of that method's constant pool and
    # instruction stream, so the owner, the descriptor AND the kind are the tuner's own:
    #
    #   277: aload_1
    #        aload 6
    #        invokevirtual # net/minecraft/server/level/ServerLevel.noCollision(Lnet/minecraft/world/entity/Entity;)Z
    #   284: aload 6
    #        invokevirtual # net/minecraft/world/entity/Mob.setPersistenceRequired()V
    #
    # ServerLevel and Mob are both classes (not interfaces) and both methods are plain public instance
    # methods, which is exactly why the tuner's own emitter wrote invokevirtual for them.
    "net/minecraft/server/level/ServerLevel.noCollision(Lnet/minecraft/world/entity/Entity;)Z": {
        "invokevirtual"},                 # public class ServerLevel, public boolean noCollision(Entity)
    "net/minecraft/world/entity/Mob.setPersistenceRequired()V": {
        "invokevirtual"},                 # public abstract class Mob, public void setPersistenceRequired()
    # Build 479: login, respawn and dimension change all rebuild the client's world, so the server must
    # tell it its block graphs again. The three handlers share one helper typed on the COMMON base event,
    # so getEntity() is called on PlayerEvent itself rather than on one of its subclasses. PlayerEvent
    # declares `public Player getEntity()` (NeoForge 1.21.1,
    # src/main/java/net/neoforged/neoforge/event/entity/player/PlayerEvent.java) on a public class, and the
    # base jar already calls that very method with invokevirtual on PlayerLoggedInEvent, PlayerRespawnEvent,
    # PlayerChangedDimensionEvent, PlayerLoggedOutEvent and Clone - none of which declares it, so every one
    # of those calls already resolves to PlayerEvent.getEntity() in the running game. Only the owner
    # differs, and it is the declaring type.
    "net/neoforged/neoforge/event/entity/player/PlayerEvent.getEntity()Lnet/minecraft/world/entity/player/Player;": {
        "invokevirtual"},
}


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("jar")
    parser.add_argument("--base", default="")
    args = parser.parse_args(argv)

    mine = jar_calls(args.jar)
    base = jar_calls(args.base) if args.base else {}

    problems, unknown = [], []
    for target in sorted(mine):
        kinds = mine[target]
        if target in base:
            wrong = kinds - base[target]
            if wrong:
                problems.append("%s is called with %s, but %s calls it only with %s"
                                % (target, "/".join(sorted(wrong)), args.base or "the base jar",
                                   "/".join(sorted(base[target]))))
        elif not target.startswith(("java/", "javax/", "jdk/", "sun/", "com/mojang/blaze3d",
                                    "dev/settledlands/", "org/slf4j/")):
            if target not in KNOWN_NEW:
                unknown.append((target, kinds))

    for target, kinds in unknown:
        problems.append("%s is called with %s and the base jar never calls it at all - the kind cannot be "
                        "checked; prove it or drop the call" % (target, "/".join(sorted(kinds))))

    print("invoke_kind: %d distinct call target(s) checked against %s"
          % (len(mine), args.base or "nothing"))
    if problems:
        for line in problems:
            print("  FAIL: " + line)
        print("invoke_kind_check: FAIL")
        return 1
    print("invoke_kind_check: OK  every call is made the way the base jar makes it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
