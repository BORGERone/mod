package dev.settledlands.npc.client;

/**
 * Build 480: the «Пул предметов» editor's Save button now saves the NODE as well as the file.
 *
 * <p><b>The bug the author hit.</b> He raised «Шт» (the node's max item count) and still got exactly 3
 * positions, both in «Тест броска» and in the chest. The roll engine was never wrong: it honours «Шт»
 * (10 eligible rows at 100% with Шт=10 really do produce 10 drops). What was wrong is where «Шт» lives.</p>
 *
 * <p>The editor's rows are a text file, {@code config/settledlands/loot_pools/<name>.txt}. But «Шт»,
 * «Редк.<=» and «Вес ящ.» are not in that file at all - they are fields of the graph node's action string,
 * {@code trigger:loot_pool:<file>|<rarity>|<weight>|<rolls>}. The Save button sent only
 * {@code ChestLootNet436.sendPoolSave("SAVE", name, entries)}: the rows, and nothing else. The node was
 * marked dirty on the parent graph screen and never written. So the server kept the old action, the chest
 * kept rolling with the old cap, and reopening the editor re-read the old node - which is why «Тест»
 * showed 3 again too. Exactly 3 is the engine's documented fallback when «Шт» is empty.</p>
 *
 * <p><b>The fix.</b> When the node's action changed during the edit session, saving now also saves the
 * graph the node belongs to, through the graph screen's own {@code save()} - the same path its own save
 * button and Ctrl+S use, so there is no second serialization to keep in step. The graph screen exposes
 * that through {@link Host}, the same interface-plus-mixin shape every other inspector in this mod uses
 * ({@code CreateBlockInspector461.Host} and friends), because {@code save()} is private on a class that
 * ships in the base jar.</p>
 */
public final class LootPoolNodeSave480 {

    private LootPoolNodeSave480() {
    }

    /** Implemented by the graph screen through {@code LootPoolGraphUiMixin436}. */
    public interface Host {
        /** The graph screen's own save. True when it was sent. */
        boolean settledlands$saveGraph480();
    }

    /**
     * Saves the graph this screen is editing, if it can. Returns false when the screen does not carry the
     * host (an older jar, or a screen that is not the graph screen) - the caller then says so instead of
     * silently dropping the node's settings.
     */
    public static boolean saveGraphOf(NpcDialogueGraphScreen screen) {
        // Through Object on purpose: the interface is added to the graph screen by a mixin at runtime, so
        // the compiler cannot see it on the declared type. Every other Host bridge in this mod casts the
        // same way.
        Object raw = screen;
        if (raw instanceof Host host) {
            return host.settledlands$saveGraph480();
        }
        return false;
    }

    /** True when a screen can save its graph at all. */
    public static boolean canSaveGraph(NpcDialogueGraphScreen screen) {
        Object raw = screen;
        return raw instanceof Host;
    }
}
