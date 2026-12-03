package dev.settledlands.dungeon;

import dev.settledlands.npc.NpcGraphAnchor420;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import net.minecraft.world.entity.EntityType;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Build 476: the schematicannon is told that an anchor marker costs nothing to print.
 *
 * <p><b>Why a pasted build had no anchor.</b> Create prints a schematic in three stages - blocks,
 * deferred blocks, entities - and asks {@code ItemRequirement.of(Entity)} what each entity costs. That
 * method answers {@code ItemRequirement.INVALID} for every entity type it has no registered requirement
 * for (it only knows item frames, armour stands, its own registry and {@code SpecialEntityItemRequirement}).
 * {@code SchematicannonBlockEntity.tickPrinter} then does:</p>
 *
 * <pre>
 *   ItemRequirement requirement = printer.getCurrentRequirement();
 *   if (requirement.isInvalid() || !printer.shouldPlaceCurrent(...)) {
 *       statusMsg = "searching"; blockSkipped = true; return;
 *   }
 * </pre>
 *
 * <p>So the marker was in the file, was in the printer's entity list, and was silently skipped - the
 * cannon said "searching" and moved on. Registering {@code ItemRequirement.NONE} for
 * {@code settledlands:guide_trigger} makes it a free placement, exactly like air or a torch's own
 * block entity: no item is consumed, and the marker lands with the graphs it carries.</p>
 *
 * <p>Reached by reflection, the way {@link CreateCompat431} reaches the rest of Create: no compile-time
 * dependency, and a clean no-op when Create is absent. {@link #registerType(Object)} takes the type as an
 * argument so the whole reflection path can be proved against a stand-in registry without the mod.</p>
 */
public final class CreateAnchorRequirement476 {

    private static final Logger LOG = LoggerFactory.getLogger("SettledLands/AnchorRequirement476");

    private static final String REGISTRIES =
            "com.simibubi.create.api.schematic.requirement.SchematicRequirementRegistries";
    private static final String SIMPLE_REGISTRY = "com.simibubi.create.api.registry.SimpleRegistry";
    private static final String ENTITY_REQUIREMENT = REGISTRIES + "$EntityRequirement";
    private static final String ITEM_REQUIREMENT =
            "com.simibubi.create.content.schematics.requirement.ItemRequirement";

    private static boolean attempted;
    private static boolean registered;

    private CreateAnchorRequirement476() {
    }

    /** Once per game: the marker type is registered by then, and Create's registries are plain maps. */
    public static synchronized boolean ensureRegistered() {
        if (attempted) return registered;
        attempted = true;
        try {
            EntityType type = NpcGraphAnchor420.markerType();
            if (type == null) {
                LOG.warn("anchor: settledlands:guide_trigger is not registered - the schematicannon"
                        + " would skip a blueprint's anchor");
                return false;
            }
            registered = registerType(type);
        } catch (Throwable failure) {
            registered = false;
        }
        return registered;
    }

    /** True when Create is present and the marker now has a requirement (or already had one). */
    public static boolean registerType(Object entityType) {
        if (entityType == null) return false;
        try {
            ClassLoader loader = CreateAnchorRequirement476.class.getClassLoader();
            Class<?> registries = Class.forName(REGISTRIES, true, loader);
            Class<?> simple = Class.forName(SIMPLE_REGISTRY, true, loader);
            Class<?> requirement = Class.forName(ENTITY_REQUIREMENT, true, loader);
            Class<?> items = Class.forName(ITEM_REQUIREMENT, true, loader);

            Field field = registries.getField("ENTITIES");
            Object registry = field.get(null);
            if (registry == null) return false;

            Method get = simple.getMethod("get", Object.class);
            if (get.invoke(registry, entityType) != null) return true;   // someone got there first

            final Object none = items.getField("NONE").get(null);
            if (none == null) return false;
            Object handler = Proxy.newProxyInstance(loader, new Class<?>[] {requirement},
                    new FreeRequirement(none));
            Method register = simple.getMethod("register", Object.class, Object.class);
            register.invoke(registry, entityType, handler);
            LOG.info("anchor: Create's schematicannon now places settledlands:guide_trigger for free"
                    + " - a blueprint's anchor is no longer skipped");
            return true;
        } catch (ClassNotFoundException absent) {
            return false;                       // no Create in this instance: nothing to tell
        } catch (Throwable failure) {
            LOG.warn("anchor: Create's entity requirement registry could not be reached: " + failure);
            return false;
        }
    }

    /** Whether the last attempt found Create and registered the marker. */
    public static synchronized boolean isRegistered() {
        return registered;
    }

    /**
     * {@code EntityRequirement#getRequiredItems(Entity)} answers NONE: the marker is not an item, so
     * printing one costs nothing. The three Object methods are answered too - a proxy that threw on
     * {@code toString} would break Create's own logging.
     */
    private static final class FreeRequirement implements InvocationHandler {
        private final Object none;

        FreeRequirement(Object none) {
            this.none = none;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args) {
            String name = method == null ? "" : method.getName();
            if ("getRequiredItems".equals(name)) return none;
            if ("toString".equals(name)) return "settledlands:anchor_free";
            if ("hashCode".equals(name)) return Integer.valueOf(System.identityHashCode(proxy));
            if ("equals".equals(name)) {
                return Boolean.valueOf(proxy == (args == null || args.length == 0 ? null : args[0]));
            }
            return none;
        }
    }
}
