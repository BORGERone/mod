"""Build 480: «Шт» finally reaches the chest, and «Тест броска» says which ceiling bound the roll.

The author raised «Шт» (the node's max item count) in the pool editor and still got exactly 3 positions -
both from «Тест броска» and from the chest itself - and asked whether the test is broken.

THE ENGINE WAS NEVER WRONG. Running the real LootPool436.rollDrops out of the shipped 479 jar: 10 eligible
rows at 100%, no caps, «Шт»=10 -> 10 drops; «Шт»=3 -> 3; «Шт» empty -> 3 (the documented fallback). So the
cap is honoured. Two separate things were actually wrong.

1. SAVE DID NOT SAVE THE NODE. «Шт», «Редк.<=» and «Вес ящ.» are not fields of the pool's .txt file. They
   are the 2nd/3rd/4th fields of the graph node's action string,
   `trigger:loot_pool:<file>|<rarity>|<weight>|<rolls>`. The editor's Save button called only
   ChestLootNet436.sendPoolSave("SAVE", name, entries) - the rows, and nothing else. The node was marked
   dirty on the parent graph screen (settledlands$changed) and never written; there was no graph-save call
   anywhere in that screen. So the server kept the OLD action, the chest kept rolling with the old cap, and
   reopening the editor re-read the old node - which is why the test showed 3 again too. The file saved
   fine, which made it look like the cap was ignored.

   LootPoolNodeSave480 exposes the graph screen's own private save() through a Host interface implemented
   by LootPoolGraphUiMixin436 - the same interface-plus-mixin shape every other inspector here uses
   (CreateBlockInspector461.Host and friends). When the node's action changed during the session, saving
   now saves the graph too, through the same path the graph screen's own save button and Ctrl+S use, so
   there is no second serialization to keep in step. Success and failure are both reported on the strip;
   an amber * marks the «Шт» label while the node's limits are not stored yet.

2. THE TEST NEVER SAID WHICH CEILING BOUND IT. rollDrops takes DISTINCT rows: it shuffles the eligible rows
   and walks them once, so a row never appears twice (the «Шт» tooltip has always said so). A pool of 3 rows
   therefore yields at most 3 positions however high «Шт» goes - and «Редк.<=», «Вес ящ.» and per-row
   chances cut it further. All of that looked identical to "the cap is ignored" because the strip showed
   items and no numbers. LootPool436.describeLimits reports every ceiling and names the binding one; the
   strip now reads «Тест: 3/10 (в пуле 3 запис.)» instead of just «Тест:».

The roll engine, the parser, the field wiring, the chest populate path and the trial-rewards path are NOT
changed. Builds 477, 478 and 479 payloads are unchanged.
"""

import sys

import patch_build479  # applies the Build 479 (-> 478 -> 477 -> ... -> 464) setup
import patch_build464

patch_build464.NEW_VERSION = "0.8.0-build480-loot-node-save-and-test-limits"
patch_build464.OUT_NAME = "settledlands-0.8.0-build480-loot-node-save-and-test-limits.jar"

NEW_SOURCES = [
    "dev/settledlands/npc/client/LootPoolNodeSave480.java",
    # Edited by this build.
    "dev/settledlands/npc/client/LootPoolEditorScreen440.java",
    "dev/settledlands/chest/LootPool436.java",
    "dev/settledlands/mixin/LootPoolGraphUiMixin436.java",
]
patch_build464.SOURCE_FILES = list(patch_build464.SOURCE_FILES) + [
    rel for rel in NEW_SOURCES if rel not in patch_build464.SOURCE_FILES
]

patch_build464.MARKERS = dict(patch_build464.MARKERS)
patch_build464.MARKERS["dev/settledlands/npc/client/LootPoolNodeSave480.class"] = (
    "saveGraphOf", "canSaveGraph", "settledlands$saveGraph480", "Host",
)
patch_build464.MARKERS["dev/settledlands/npc/client/LootPoolNodeSave480$Host.class"] = (
    "settledlands$saveGraph480",
)
patch_build464.MARKERS["dev/settledlands/mixin/LootPoolGraphUiMixin436.class"] = (
    "settledlands$saveGraph480", "save", "LootPoolNodeSave480",
)
patch_build464.MARKERS["dev/settledlands/npc/client/LootPoolEditorScreen440.class"] = (
    "nodeActionAtOpen", "nodeActionSaved", "nodeLimitsUnsaved", "nodeActionAtOpenSaved",
    "LootPoolNodeSave480", "saveGraphOf", "canSaveGraph",
    "node_saved", "node_save_failed", "describeLimits", "capNoteFor",
    "testCountText", "testCapNote", "preview_count",
)
# The ceiling fields live on the inner class; the outer class only names the factory and the type.
patch_build464.MARKERS["dev/settledlands/chest/LootPool436.class"] = (
    "describeLimits", "RollLimits480",
)
patch_build464.MARKERS["dev/settledlands/chest/LootPool436$RollLimits480.class"] = (
    "rollsCap", "rollsDefaulted", "usableRows", "eligibleRows", "hardMax", "bottleneck",
)

# --- lang --------------------------------------------------------------------------------------------
patch_build464.LANG_SET_RU = dict(patch_build464.LANG_SET_RU)
patch_build464.LANG_SET_RU.update({
    "gui.settledlands.loot_pool.editor.preview_count": "Тест: %s/%s",
    "gui.settledlands.loot_pool.editor.cap_pool": "(в пуле %s запис.)",
    "gui.settledlands.loot_pool.editor.cap_default": "(Шт пусто = 3)",
    "gui.settledlands.loot_pool.editor.cap_filters": "(все отсечены лимитами)",
    "gui.settledlands.loot_pool.editor.node_saved": "Сохранено: пул и настройки узла (Шт/Редк./Вес)",
    "gui.settledlands.loot_pool.editor.node_save_failed":
        "Пул сохранён, а узел НЕТ — сохраните граф NPC (Ctrl+S), иначе Шт/Редк./Вес потеряются",
    "gui.settledlands.loot_pool.editor.tip_node_rls":
        "Макс. выпавших записей на ящик/полку. Одна запись даёт максимум одну позицию (без дублей), "
        "поэтому Шт больше числа записей в пуле не увеличит выдачу. Пусто = 3. "
        "Хранится в графе NPC — «Сохранить» пишет и пул, и узел.",
})
patch_build464.LANG_SET_EN = dict(patch_build464.LANG_SET_EN)
patch_build464.LANG_SET_EN.update({
    "gui.settledlands.loot_pool.editor.preview_count": "Roll: %s/%s",
    "gui.settledlands.loot_pool.editor.cap_pool": "(pool has %s rows)",
    "gui.settledlands.loot_pool.editor.cap_default": "(Max blank = 3)",
    "gui.settledlands.loot_pool.editor.cap_filters": "(all rows filtered out)",
    "gui.settledlands.loot_pool.editor.node_saved": "Saved: pool file and node limits (Max/Rarity/Weight)",
    "gui.settledlands.loot_pool.editor.node_save_failed":
        "Pool saved, node NOT saved - save the NPC graph (Ctrl+S) or Max/Rarity/Weight will be lost",
    "gui.settledlands.loot_pool.editor.tip_node_rls":
        "Max dropped entries per container/shelf. One row gives at most one position (no duplicates), "
        "so Max above the number of rows in the pool cannot increase the yield. Blank = 3. "
        "Stored in the NPC graph - Save writes both the pool and the node.",
})

patch_build464.CHANGELOG_EN = (
    "Build 480: the pool editor's Save now saves the NODE, and the test roll names its binding ceiling.\\n"
    "- Max/Rarity/Weight are fields of the graph node's action, not of the pool's .txt file. Save sent only\\n"
    "  the rows, so raising Max never reached the server: the chest kept the old cap and reopening the\\n"
    "  editor re-read the old node. Saving now also saves the graph through the graph screen's own save().\\n"
    "  Both outcomes are reported, and an amber * marks unsaved node limits.\\n"
    "- rollDrops takes distinct rows, so a 3-row pool yields at most 3 positions however high Max goes.\\n"
    "  The preview now reads 'Roll: 3/10 (pool has 3 rows)' instead of hiding which ceiling bound it.\\n"
    "  The roll engine, parser, field wiring and chest populate path are unchanged.\\n\\n"
) + patch_build464.CHANGELOG_EN

patch_build464.PATCHINFO = (
    "Build 480: (1) LootPoolNodeSave480 + LootPoolGraphUiMixin436 expose the graph screen's private save()\\n"
    "so LootPoolEditorScreen440.triggerSave persists the node's Max/Rarity/Weight (action fields 2/3/4)\\n"
    "alongside the pool file; success/failure is shown and unsaved limits are marked. (2)\\n"
    "LootPool436.describeLimits reports every ceiling and the binding one; the test strip shows\\n"
    "'Roll: N/M' plus the reason. rollDrops/parse/populate are NOT changed. Builds 477-479 unchanged.\\n"
) + patch_build464.PATCHINFO


def main(argv):
    return patch_build464.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
