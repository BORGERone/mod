package dev.settledlands.dungeon;

import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 477: asks Create to keep the NBT of the blocks that carry this mod's graphs.
 *
 * <p><b>The hole.</b> {@code BlockHelper.prepareBlockEntityData} answers {@code null} - no data at all -
 * for a block entity that has not opted in:</p>
 *
 * <pre>
 *   CompoundTag data = null;
 *   SafeNbtWriter writer = SafeNbtWriterRegistry.REGISTRY.get(blockEntity.getType());
 *   if (AllBlockTags.SAFE_NBT.matches(blockState)) data = blockEntity.saveWithFullMetadata(access);
 *   else if (writer != null) { data = new CompoundTag(); writer.writeSafe(blockEntity, data, access); }
 *   else if (blockEntity instanceof PartialSafeNBT safe) { ... }
 *   return NBTProcessors.process(blockState, blockEntity, data, true);
 * </pre>
 *
 * <p>Both print paths go through it - {@code SchematicPlacePacket} (a creative print) and
 * {@code SchematicPrinter.getCurrentRequirement} / {@code SchematicannonBlockEntity} (the cannon) - so a
 * spawner printed either way arrived with no NBT, and a spawner with no NBT has no graph. The same call
 * is what Create's exporter uses, so an unregistered block loses its graph on the way INTO the file too.</p>
 *
 * <p>This build ships {@code data/create/tags/block/safe_nbt.json}, which is the documented way in. This
 * class is the second, independent way: one {@code SafeNbtWriter} provider that answers for the same
 * block entity types, so the graphs survive even when a datapack replaces that tag, and even for a type
 * registered after us. The writer copies the block entity's own save - exactly what the tag branch does.</p>
 *
 * <p>Reached by reflection, the way {@link CreateAnchorRequirement476} reaches Create's requirement
 * registry: no compile-time dependency, and a clean no-op when Create is absent.</p>
 */
public final class CreateSafeNbt477 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/SafeNbt477");

    private static final String REGISTRY_CLASS =
            "com.simibubi.create.api.schematic.nbt.SafeNbtWriterRegistry";
    private static final String SIMPLE_REGISTRY = "com.simibubi.create.api.registry.SimpleRegistry";
    private static final String PROVIDER = SIMPLE_REGISTRY + "$Provider";
    private static final String WRITER = REGISTRY_CLASS + "$SafeNbtWriter";

    /** The blocks whose graphs must survive a print, by block registry id. */
    public static final String[] CARRIER_IDS = {
        "trialtuner:trial_spawner",
        "minecraft:chest",
        "minecraft:trapped_chest",
        "minecraft:barrel",
        "minecraft:lectern",
        "minecraft:chiseled_bookshelf",
    };

    /** Suffixes of the other mods' containers this mod hangs chest graphs on. */
    private static final String[] CARRIER_SUFFIXES = {
        "_cooler", "_storage_cabinet", "_fridge", "_mail_box", "_storage_jar",
    };

    private static boolean attempted;
    private static boolean registered;
    private static int answered;

    private CreateSafeNbt477() {
    }

    /** True for a block id this mod can hang a graph on. Pure, so a gate can walk every case. */
    public static boolean isCarrierId(String id) {
        if (id == null || id.isEmpty()) return false;
        for (String known : CARRIER_IDS) {
            if (known.equals(id)) return true;
        }
        for (String suffix : CARRIER_SUFFIXES) {
            if (id.endsWith(suffix) && id.indexOf(':') > 0) return true;
        }
        return false;
    }

    /**
     * Once per game. Registers one provider rather than a list of types: a provider is asked for every
     * type Create has not already been given a writer for, so it covers types registered later and
     * never fights an existing registration ({@code register} throws when the key is taken).
     */
    public static synchronized boolean ensureRegistered() {
        if (attempted) return registered;
        attempted = true;
        try {
            ClassLoader loader = CreateSafeNbt477.class.getClassLoader();
            Class<?> holder = Class.forName(REGISTRY_CLASS, true, loader);
            Class<?> simple = Class.forName(SIMPLE_REGISTRY, true, loader);
            Class<?> provider = Class.forName(PROVIDER, true, loader);
            Object registry = holder.getField("REGISTRY").get(null);
            if (registry == null) return false;
            Object handler = Proxy.newProxyInstance(loader, new Class<?>[] {provider}, new CarrierProvider());
            // The declaring interface, not SimpleRegistryImpl: the implementation class is internal.
            Method add = simple.getMethod("registerProvider", provider);
            add.invoke(registry, handler);
            registered = true;
            LOG.info("blueprint: Create now keeps the NBT of graph-carrying blocks"
                    + " - a saved or printed spawner/chest keeps its graph");
        } catch (ClassNotFoundException absent) {
            registered = false;                 // no Create in this instance: nothing to tell
        } catch (Throwable failure) {
            Throwable cause = failure.getCause() == null ? failure : failure.getCause();
            if (cause instanceof IllegalArgumentException) {
                registered = true;              // already registered by an earlier call in this game
            } else {
                LOG.warn("blueprint: Create's safe-NBT registry could not be reached: " + cause);
                registered = false;
            }
        }
        return registered;
    }

    /** Whether the provider is in place. */
    public static synchronized boolean isRegistered() {
        return registered;
    }

    /** How many types the provider has answered for - what a chat line can report. */
    public static synchronized int answeredCount() {
        return answered;
    }

    /**
     * {@code SimpleRegistry.Provider<BlockEntityType<?>, SafeNbtWriter>}. Answers the shared writer for a
     * type that belongs to one of our carrier blocks, and {@code null} for everything else - a null
     * answer leaves Create's own behaviour exactly as it was.
     */
    private static final class CarrierProvider implements InvocationHandler {

        private final Object writer = Proxy.newProxyInstance(CreateSafeNbt477.class.getClassLoader(),
                new Class<?>[] {writerInterface()}, new FullCopy());

        @Override
        public Object invoke(Object proxy, Method method, Object[] args) {
            String name = method == null ? "" : method.getName();
            if ("get".equals(name)) {
                Object type = args == null || args.length == 0 ? null : args[0];
                if (type == null || !belongs(type)) return null;
                synchronized (CreateSafeNbt477.class) {
                    answered++;
                }
                return writer;
            }
            if ("onRegister".equals(name)) {
                // Create caches a "no writer for this type" answer (SimpleRegistryImpl.SingleImpl
                // stores a nullMarker). Anything asked before this provider existed would stay
                // answered "no" forever, so drop the cache the moment we are registered. The registry
                // hands us its own invalidate hook for exactly this.
                if (args != null && args.length > 0 && args[0] instanceof Runnable invalidate) {
                    try {
                        invalidate.run();
                    } catch (Throwable failure) {
                        // a registry that cannot invalidate still answers correctly from now on
                    }
                }
                return null;
            }
            if ("toString".equals(name)) return "settledlands:carrier_safe_nbt";
            if ("hashCode".equals(name)) return Integer.valueOf(System.identityHashCode(proxy));
            if ("equals".equals(name)) {
                return Boolean.valueOf(proxy == (args == null || args.length == 0 ? null : args[0]));
            }
            return null;
        }
    }

    private static Class<?> writerInterface() {
        try {
            return Class.forName(WRITER, true, CreateSafeNbt477.class.getClassLoader());
        } catch (Throwable failure) {
            throw new IllegalStateException("Create's SafeNbtWriter is missing", failure);
        }
    }

    /**
     * True when this block entity type belongs to a carrier block. Two independent answers, because a
     * mod's block entity id need not match its block id:
     *
     * <ol>
     *   <li>the type's own registry id is a carrier id (true for vanilla chests and for TrialTuner);</li>
     *   <li>the type accepts a carrier block's default state - {@code BlockEntityType#isValid}.</li>
     * </ol>
     */
    static boolean belongs(Object type) {
        if (type == null) return false;
        try {
            ClassLoader loader = CreateSafeNbt477.class.getClassLoader();
            Class<?> registries = Class.forName("net.minecraft.core.registries.BuiltInRegistries", true, loader);
            Class<?> registry = Class.forName("net.minecraft.core.Registry", true, loader);
            Class<?> rl = Class.forName("net.minecraft.resources.ResourceLocation", true, loader);
            Method parse = rl.getMethod("tryParse", String.class);
            // Every lookup is made on the DECLARING type, never on the runtime class: a registry
            // implementation that is not itself public would make Method#invoke fail on access.
            Object beTypes = registries.getField("BLOCK_ENTITY_TYPE").get(null);
            if (beTypes != null) {
                Object key = registry.getMethod("getKey", Object.class).invoke(beTypes, type);
                if (key != null && isCarrierId(key.toString())) return true;
            }
            Object blocks = registries.getField("BLOCK").get(null);
            if (blocks == null) return false;
            Method blockById = registry.getMethod("get", rl);
            Method defaultState = Class.forName("net.minecraft.world.level.block.Block", true, loader)
                    .getMethod("defaultBlockState");
            Method isValid = Class.forName("net.minecraft.world.level.block.entity.BlockEntityType",
                    true, loader).getMethod("isValid",
                    Class.forName("net.minecraft.world.level.block.state.BlockState", true, loader));
            List<Object> states = new ArrayList<Object>();
            for (String id : CARRIER_IDS) {
                try {
                    Object block = blockById.invoke(blocks, parse.invoke(null, id));
                    if (block == null) continue;
                    Object state = defaultState.invoke(block);
                    if (state != null) states.add(state);
                } catch (Throwable missing) {
                    // a block this instance does not have: skip it
                }
            }
            for (Object state : states) {
                try {
                    if (Boolean.TRUE.equals(isValid.invoke(type, state))) return true;
                } catch (Throwable failure) {
                    return false;
                }
            }
        } catch (Throwable failure) {
            return false;
        }
        return false;
    }

    /**
     * {@code SafeNbtWriter#writeSafe(BlockEntity, CompoundTag, HolderLookup.Provider)} - copies the block
     * entity's own {@code saveWithFullMetadata}, which is exactly what the {@code create:safe_nbt} branch
     * of {@code prepareBlockEntityData} does. The two methods are found by name and arity so this class
     * needs no Minecraft type at compile time and can be proved against stand-ins.
     */
    static final class FullCopy implements InvocationHandler {

        @Override
        public Object invoke(Object proxy, Method method, Object[] args) {
            String name = method == null ? "" : method.getName();
            if ("writeSafe".equals(name)) {
                write(args);
                return null;
            }
            if ("toString".equals(name)) return "settledlands:full_copy";
            if ("hashCode".equals(name)) return Integer.valueOf(System.identityHashCode(proxy));
            if ("equals".equals(name)) {
                return Boolean.valueOf(proxy == (args == null || args.length == 0 ? null : args[0]));
            }
            return null;
        }

        /** The copy itself, split out so a gate can call it with a stand-in block entity and tag. */
        static void write(Object[] args) {
            if (args == null || args.length < 3 || args[0] == null || args[1] == null) return;
            try {
                Method save = publicMethod(args[0], "saveWithFullMetadata", 1);
                if (save == null) return;
                Object saved = save.invoke(args[0], args[2]);
                if (saved == null) return;
                if (!alwaysCopy(args[0]) && !carriesGraph(saved)) return;
                Method merge = publicMethod(args[1], "merge", 1);
                if (merge == null) return;
                merge.invoke(args[1], saved);
            } catch (Throwable failure) {
                // A block that cannot be saved keeps whatever it had; never break the print.
            }
        }

        /**
         * True when this block's whole save must travel whatever it holds: the Trial Tuner spawner's
         * own wave configuration is part of the build, not only the graph hung on it.
         */
        static boolean alwaysCopy(Object be) {
            try {
                Method getType = publicMethod(be, "getType", 0);
                if (getType == null) return false;
                Object type = getType.invoke(be);
                if (type == null) return false;
                ClassLoader loader = CreateSafeNbt477.class.getClassLoader();
                Class<?> registries = Class.forName("net.minecraft.core.registries.BuiltInRegistries",
                        true, loader);
                Class<?> registry = Class.forName("net.minecraft.core.Registry", true, loader);
                Class<?> rl = Class.forName("net.minecraft.resources.ResourceLocation", true, loader);
                Object blocks = registries.getField("BLOCK").get(null);
                if (blocks == null) return false;
                Object block = registry.getMethod("get", rl).invoke(blocks,
                        rl.getMethod("tryParse", String.class).invoke(null, CARRIER_IDS[0]));
                if (block == null) return false;
                Object state = Class.forName("net.minecraft.world.level.block.Block", true, loader)
                        .getMethod("defaultBlockState").invoke(block);
                if (state == null) return false;
                Method isValid = Class.forName("net.minecraft.world.level.block.entity.BlockEntityType",
                        true, loader).getMethod("isValid",
                        Class.forName("net.minecraft.world.level.block.state.BlockState", true, loader));
                return Boolean.TRUE.equals(isValid.invoke(type, state));
            } catch (Throwable failure) {
                return false;
            }
        }

        /**
         * True when a saved block carries one of this mod's graphs. An ordinary chest with no graph is
         * left exactly as Create found it - this build must not start copying every chest's inventory
         * into every schematic.
         */
        static boolean carriesGraph(Object saved) {
            try {
                Method getCompound = publicMethod(saved, "getCompound", 1);
                if (getCompound == null) return false;
                Object pd = getCompound.invoke(saved, "NeoForgeData");
                if (pd == null) return false;
                Method contains = publicMethod(pd, "contains", 1);
                if (contains == null) return false;
                return Boolean.TRUE.equals(contains.invoke(pd,
                        dev.settledlands.trial.TrialGraph446.BE_GRAPH_TAG))
                        || Boolean.TRUE.equals(contains.invoke(pd,
                        dev.settledlands.chest.ChestGraph396.BE_GRAPH_TAG));
            } catch (Throwable failure) {
                return false;
            }
        }

        /**
         * The nearest <b>public</b> class up the hierarchy that declares this method. A mod's block
         * entity class need not be public, and {@code Method#invoke} checks the declaring class's
         * access - going straight to {@code getClass().getMethod(...)} would throw
         * {@code IllegalAccessException} on exactly the third-party blocks this build is for.
         */
        static Method publicMethod(Object target, String name, int count) {
            if (target == null) return null;
            Class<?> owner = target.getClass();
            while (owner != null) {
                if (java.lang.reflect.Modifier.isPublic(owner.getModifiers())) {
                    for (Method candidate : owner.getDeclaredMethods()) {
                        if (candidate.getName().equals(name)
                                && candidate.getParameterCount() == count
                                && java.lang.reflect.Modifier.isPublic(candidate.getModifiers())) {
                            return candidate;
                        }
                    }
                }
                owner = owner.getSuperclass();
            }
            return null;
        }
    }
}
