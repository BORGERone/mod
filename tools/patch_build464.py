"""Build 464:
Builds cleanly on top of Build 452 base JAR (incorporating Builds 453-463 + Build 464 fix):
-2. Trial Spawner Stale Cooldown Repair (the Build 464 fix):
   - A short configured cooldown (e.g. 4 ticks) could still be blocked by a stale cooldownUntil
     (now + 36000) persisted to NBT by a pre-fix build. TrialSpawnerBridge446.clampCooldownToConfig
     clamps the pending cooldown to now + config.cooldownTicks after every config application and on
     the spawner tick (TrialSpawnerEntityMixin446), so a loaded world recovers on its own. Recompiles
     TrialSpawnerBridge446 + TrialSpawnerEntityMixin446.
-1. Trial Spawner Cooldown Preserve (the Build 463 fix):
   - TrialModule447.compileConfig seeds from the hub's last effective config instead of defaults(),
     so a disconnected/absent timing module no longer resets cooldownTicks to 36000. Recompiles TrialModule447.
0. Block-Family Palette Pursuit Guard (the Build 462 fix):
   - `PursuitGraphNode272.creationAllowed(entityId)` restricts pursuit-node creation to NPC graphs.
   - `NpcPursuitGraphUiMixin272.settledlands$createPursuitNode` stands down for Block / Door / Chest /
     Trial Spawner editors, so a compact palette row that collides with PURSUIT_ROW (16) — e.g. the
     Trial Spawner «Переменная» row after Build 461 appended «Создать блок» — no longer creates a
     pursuit node; the palette creates the row's real node. Recompiles `NpcPursuitGraphUiMixin272`.
1. String & Template Variables in `VarDataNode453` + `VarCatalogStore457` + `VarPoolEditorScreen457`:
   - Stores string/template values (`"tv461:<value>"`) inside `Node.text` (<=220 chars) alongside
     numeric values, unlocking `GraphRangeUi450` scalar edits cleanly and supporting full sync,
     save/load, copy/paste, and `%var%` / `%<varName>%` template expansion (`%target%` etc.).
   - Adds explicit `bm=<auto|capture|owner>` blue-input mode on `VarDataNode453` and hooks
     `Check`, `Damage`, `DoorSignal388.hack`, `DoorSignal398.open`, `ChestGraph396`, and
     `TrialGraph446` (`TrialCaptureMixin461`, `DoorCaptureMixin461`, `DoorOpenCaptureMixin461`,
     `ChestCaptureMixin461`) so captured targets (player/mob name or UUID/entity) are retained
     and substituted without triggering validation caps (`MASK461` in `VarGraphIoMixin453`).
2. Cross-Graph `"Создать блок"` (`CreateBlockNode461` / `CreateBlockActions461`):
   - Stored as `NpcDialogueGraph.TRIGGER` (`"trigger:createblock:<blockSpec>|<dim>|<rx>|<ry>|<rz>|<mode>"`).
   - Available across NPC, Common, Block, Door, Chest, and Trial Spawner graphs (`CreateBlockMenuMixin461`,
     `BlockMenu363`, `Npc{BlockGraph351,DoorGraph382,ChestPalette396,TrialPalette446}Mixin`), wired
     sequentially (`CreateBlockWiringMixin461`), with full visual block picker (`CreateBlockPickerScreen461`),
     inspector (`CreateBlockInspector461` / `CreateBlockInspectorMixin461`), canvas card (`CreateBlockCard461`),
     blue `%var%` / entity-anchor input, `replace` / `keep` / `destroy` modes, `[prop=val]` states,
     relative `~offset` coords, and autonomous `BlockTrigger351.actServerOnly` execution (`CreateBlockServerActMixin461`).
"""

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

BASE_VERSION = "0.8.0-build452-conditional-pools-and-clean-catalog"
NEW_VERSION = "0.8.0-build464-trial-stale-cooldown-repair"
OUT_NAME = "settledlands-0.8.0-build464-trial-stale-cooldown-repair.jar"

STUB_LAYERS = [
    ROOT / "tools" / "api271",
    ROOT / "build303-src" / "stubs",
    ROOT / "build303-src" / "stubs396-src",
    ROOT / "build303-src" / "stubs420-src",
    ROOT / "build303-src" / "api-src",
    ROOT / "build303-src" / "api3-src",
    ROOT / "build303-src" / "api4-src",
    ROOT / "build303-src" / "api5-src",
    ROOT / "build303-src" / "api416-src",
    ROOT / "build303-src" / "stubs425-src",
    ROOT / "build303-src" / "stubs436-src",
    ROOT / "build303-src" / "stubs438-src",
    ROOT / "build303-src" / "stubs439-src",
    ROOT / "build303-src" / "stubs440-src",
    ROOT / "build303-src" / "stubs443-src",
    ROOT / "build303-src" / "stubs446-src",
    ROOT / "build303-src" / "stubs449-src",
    ROOT / "build303-src" / "stubs461-src",
]

# Data files a later build ships inside the jar: {path inside the jar: path on disk}. Empty for build
# 464 itself, so nothing changes for the builds that inherit this pipeline without adding any.
DATA_FILES = {}

SOURCE_FILES = [
    # Common & runtime
    "dev/settledlands/npc/VarDataNode453.java",
    "dev/settledlands/npc/VarScopeStore453.java",
    "dev/settledlands/npc/RadiusZone456.java",
    "dev/settledlands/npc/NpcWirePoints321.java",
    "dev/settledlands/npc/NpcWireJoin322.java",
    "dev/settledlands/npc/NpcGraphClipboard318.java",
    "dev/settledlands/npc/NpcCommonDialogue335.java",
    "dev/settledlands/npc/TeleportNode424.java",
    "dev/settledlands/npc/CreateBlockNode461.java",
    "dev/settledlands/npc/CreateBlockActions461.java",
    "dev/settledlands/trial/TrialControlNode446.java",
    "dev/settledlands/trial/TrialModule447.java",
    "dev/settledlands/trial/TrialSpawnerBridge446.java",
    "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.java",
    "dev/settledlands/npc/NpcPointsRemoveBridge457.java",
    "dev/settledlands/npc/VarCatalogStore457.java",
    "dev/settledlands/npc/BlueLineTarget459.java",
    # Common mixins
    "dev/settledlands/mixin/VarNodeEntityInputMixin453.java",
    "dev/settledlands/mixin/VarGraphIoMixin453.java",
    "dev/settledlands/mixin/VarExecutionNpcMixin453.java",
    "dev/settledlands/mixin/VarExecutionBlockMixin453.java",
    "dev/settledlands/mixin/VarActionsSilentMixin453.java",
    "dev/settledlands/mixin/VarValueSourceBridgeMixin453.java",
    "dev/settledlands/mixin/RadiusZoneNodeMixin456.java",
    "dev/settledlands/mixin/RadiusZonePassMixin456.java",
    "dev/settledlands/mixin/RadiusZoneLegacy320Mixin456.java",
    "dev/settledlands/mixin/RadiusZoneNpcCheckMixin456.java",
    "dev/settledlands/mixin/RadiusZoneNpcDialogueMixin456.java",
    "dev/settledlands/mixin/NpcPointsCatalogMixin457.java",
    "dev/settledlands/mixin/VarCatalogViewMixin457.java",
    "dev/settledlands/mixin/VarCatalogEditMixin457.java",
    "dev/settledlands/mixin/VarActionsSubstituteMixin457.java",
    "dev/settledlands/mixin/BlockTalkVarMixin457.java",
    "dev/settledlands/mixin/NpcPursuitOutputMixin280.java",
    "dev/settledlands/mixin/NpcProfileFillVarMixin457.java",
    "dev/settledlands/mixin/BlueLineNpcMixin459.java",
    "dev/settledlands/mixin/BlueLinePassMixin459.java",
    "dev/settledlands/mixin/BlueLineBlockMixin459.java",
    "dev/settledlands/mixin/TrialCaptureMixin461.java",
    "dev/settledlands/mixin/DoorCaptureMixin461.java",
    "dev/settledlands/mixin/DoorOpenCaptureMixin461.java",
    "dev/settledlands/mixin/ChestCaptureMixin461.java",
    "dev/settledlands/mixin/CreateBlockActionsMixin461.java",
    "dev/settledlands/mixin/CreateBlockServerActMixin461.java",
    "dev/settledlands/mixin/CreateBlockWiringMixin461.java",
    # Client helpers
    "dev/settledlands/npc/client/GraphInspectorDesc453.java",
    "dev/settledlands/npc/client/GraphCardDesc448.java",
    "dev/settledlands/npc/client/GraphRangeUi450.java",
    "dev/settledlands/npc/client/VarDataCard453.java",
    "dev/settledlands/npc/client/VarDataInspector453.java",
    "dev/settledlands/npc/client/WireHover453.java",
    "dev/settledlands/npc/client/PursuitGraphNode272.java",
    "dev/settledlands/npc/client/NpcWirePointsUi321.java",
    "dev/settledlands/npc/client/BlockMenu363.java",
    "dev/settledlands/npc/client/GraphTooltips448.java",
    "dev/settledlands/npc/client/RadiusZoneUi456.java",
    "dev/settledlands/npc/client/VarCatalogClient457.java",
    "dev/settledlands/npc/client/VarPoolEditorScreen457.java",
    "dev/settledlands/npc/client/CreateBlockCard461.java",
    "dev/settledlands/npc/client/CreateBlockPickerScreen461.java",
    "dev/settledlands/npc/client/CreateBlockInspector461.java",
    # Client mixins
    "dev/settledlands/mixin/GraphCardFooter448Mixin.java",
    "dev/settledlands/mixin/AutoAiFooter448Mixin.java",
    "dev/settledlands/mixin/NpcWirePointsMixin321.java",
    "dev/settledlands/mixin/NpcPursuitValuePinMixin290.java",
    "dev/settledlands/mixin/NpcPursuitGraphUiMixin272.java",
    "dev/settledlands/mixin/CardEventPin398Mixin.java",
    "dev/settledlands/mixin/NpcTrialSocket446Mixin.java",
    "dev/settledlands/mixin/TrialModuleSocket447Mixin.java",
    "dev/settledlands/mixin/NpcBlockGraph351Mixin.java",
    "dev/settledlands/mixin/NpcDoorGraph382Mixin.java",
    "dev/settledlands/mixin/NpcChestPalette396Mixin.java",
    "dev/settledlands/mixin/NpcTrialPalette446Mixin.java",
    "dev/settledlands/mixin/VarDataMenuMixin453.java",
    "dev/settledlands/mixin/VarDataGraphUi453Mixin.java",
    "dev/settledlands/mixin/NpcRadiusRow355Mixin.java",
    "dev/settledlands/mixin/GraphInspectorDescMixin453.java",
    "dev/settledlands/mixin/GraphClickDragMixin453.java",
    "dev/settledlands/mixin/VarCatalogConfigMixin457.java",
    "dev/settledlands/mixin/VarDropdownOverlayMixin457.java",
    "dev/settledlands/mixin/TeleportValuePinMixin457.java",
    "dev/settledlands/mixin/CreateBlockMenuMixin461.java",
    "dev/settledlands/mixin/CreateBlockGraphUiMixin461.java",
    "dev/settledlands/mixin/CreateBlockInspectorMixin461.java",
]

SESSION_STUB_MIXINS = (
    "dev/settledlands/mixin/VarExecutionNpcMixin453.java",
    "dev/settledlands/mixin/BlueLineNpcMixin459.java",
)

COMMON_MIXINS_461 = [
    "VarNodeEntityInputMixin453",
    "VarGraphIoMixin453",
    "VarExecutionNpcMixin453",
    "VarExecutionBlockMixin453",
    "VarActionsSilentMixin453",
    "VarValueSourceBridgeMixin453",
    "RadiusZoneNodeMixin456",
    "RadiusZonePassMixin456",
    "RadiusZoneLegacy320Mixin456",
    "RadiusZoneNpcCheckMixin456",
    "RadiusZoneNpcDialogueMixin456",
    "NpcPointsCatalogMixin457",
    "VarCatalogViewMixin457",
    "VarCatalogEditMixin457",
    "VarActionsSubstituteMixin457",
    "BlockTalkVarMixin457",
    "NpcProfileFillVarMixin457",
    "BlueLineNpcMixin459",
    "BlueLinePassMixin459",
    "BlueLineBlockMixin459",
    "TrialCaptureMixin461",
    "DoorCaptureMixin461",
    "DoorOpenCaptureMixin461",
    "ChestCaptureMixin461",
    "CreateBlockActionsMixin461",
    "CreateBlockServerActMixin461",
    "CreateBlockWiringMixin461",
]

CLIENT_INSERT_MIXINS_461 = (
    "NpcWirePointsMixin321",
    "GraphInspectorDescMixin453",
    "VarDataMenuMixin453",
    "CreateBlockMenuMixin461",
    "TeleportValuePinMixin457",
    "CreateBlockGraphUiMixin461",
    "CreateBlockInspectorMixin461",
    "VarDataGraphUi453Mixin",
    "VarCatalogConfigMixin457",
    "VarDropdownOverlayMixin457",
    "GraphClickDragMixin453",
)

MARKERS = {
    "dev/settledlands/npc/VarDataNode453.class": (
        "applyMathOp", "isVarDataNode", "isBlueCapableSource", "tv461:", "blueMode"
    ),
    "dev/settledlands/npc/VarScopeStore453.class": (
        "executeVariableForNpc",
        "executeVariableForBlock",
        "substituteVarTokens",
        "readIfRightValueForNpc",
    ),
    "dev/settledlands/npc/CreateBlockNode461.class": (
        "trigger:createblock:", "isCreateBlockNode", "resolveCoord"
    ),
    "dev/settledlands/npc/CreateBlockActions461.class": (
        "executeNode", "executeServerOnlyNode", "resolveBlockState"
    ),
    "dev/settledlands/npc/TeleportNode424.class": ("isCoordInput", "formatSummaryCoords"),
    "dev/settledlands/npc/VarCatalogStore457.class": ("settledlands_var_catalog457", "var457.save", "var457.delete"),
    "dev/settledlands/npc/BlueLineTarget459.class": ("resolveNpcLineBluePlayer", "resolveBlockLineBluePlayer"),
    "dev/settledlands/mixin/VarExecutionNpcMixin453.class": ("settledlands$evalIfResolve453", "BlueLineTarget459"),
    "dev/settledlands/mixin/VarExecutionBlockMixin453.class": ("settledlands457$evalBlockCondPlayer", "settledlands457$evalBlockCondServer"),
    "dev/settledlands/mixin/TrialCaptureMixin461.class": ("settledlands461$captureOnStartWaveIf",),
    "dev/settledlands/mixin/DoorCaptureMixin461.class": ("settledlands461$captureDoorHackOnOpener",),
    "dev/settledlands/mixin/DoorOpenCaptureMixin461.class": ("settledlands461$captureDoorOpen",),
    "dev/settledlands/mixin/ChestCaptureMixin461.class": ("settledlands461$captureChestOpen",),
    "dev/settledlands/mixin/CreateBlockActionsMixin461.class": ("settledlands$runCreateBlockSingle461",),
    "dev/settledlands/mixin/CreateBlockServerActMixin461.class": ("settledlands$actServerOnlyCreateBlock461",),
    "dev/settledlands/mixin/CreateBlockWiringMixin461.class": ("settledlands$connectCreateBlock461",),
    "dev/settledlands/mixin/CreateBlockMenuMixin461.class": ("settledlands$createBlockRowAt461",),
    "dev/settledlands/mixin/CreateBlockGraphUiMixin461.class": ("settledlands$drawCreateBlockCard461",),
    "dev/settledlands/mixin/CreateBlockInspectorMixin461.class": ("settledlands$buildCreateBlockInspector461",),
    "dev/settledlands/npc/client/CreateBlockCard461.class": ("resolvePreviewStack", "drawMenuRow"),
    "dev/settledlands/npc/client/CreateBlockPickerScreen461.class": ("rebuildCatalog", "rebuildInventory"),
    "dev/settledlands/npc/client/CreateBlockInspector461.class": ("modeDropdownEntries",),
    "dev/settledlands/npc/client/BlockMenu363.class": ("isCreateBlockRow",),
    "dev/settledlands/npc/client/PursuitGraphNode272.class": ("creationAllowed", "isBlockEditorId"),
    "dev/settledlands/mixin/NpcPursuitGraphUiMixin272.class": ("creationAllowed",),
    "dev/settledlands/npc/client/GraphCardDesc448.class": ("gui.settledlands.desc448.card.createblock",),
    "dev/settledlands/trial/TrialModule447.class": ("compileConfig", "onSignalTriggered", "trial_mod:"),
    "dev/settledlands/trial/TrialSpawnerBridge446.class": ("clampCooldownToConfig", "clampCooldownValue", "cooldownTicks"),
    "dev/settledlands/mixin/compat/TrialSpawnerEntityMixin446.class": ("settledlands$repairStaleCooldown464", "tickServer", "clampCooldownToConfig"),
}

import patch_build460

LANG_SET_RU = dict(patch_build460.LANG_SET_RU)
LANG_SET_RU.update({
    # Feature Set 1: String/template variables + capture/owner blue mode
    "gui.settledlands.var453.numbers_only": "Числа или %текст% по синему",
    "gui.settledlands.var453.text_or_numbers": "Число или шаблон (%target% / текст)",
    "gui.settledlands.var453.value_hint": "0 или %target% / текст",
    "gui.settledlands.var453.if_or_math_hint": "Число, 1..5 или %var% / текст",
    "gui.settledlands.var453.bm_auto": "Синий вход: Авто (по контексту)",
    "gui.settledlands.var453.bm_capture": "Синий вход: Захват (сохранить)",
    "gui.settledlands.var453.bm_owner": "Синий вход: Субъект (источник)",
    "gui.settledlands.var453.bm_state_capture": "Синий вход: захват в переменную (%s)",
    "gui.settledlands.var453.bm_state_owner": "Синий вход: субъект переменной (%s)",
    "gui.settledlands.var453.blue_capture_card": "захват: #%s",
    "gui.settledlands.var453.blue_owner_card": "субъект: #%s",
    "gui.settledlands.var_catalog.value_label": "Значение (число или текст)",
    # Feature Set 2: Create Block node + picker
    "gui.settledlands.createblock.menu": "+ Создать блок",
    "gui.settledlands.createblock.title": "Создать блок",
    "gui.settledlands.createblock.added": "Узел «Создать блок» добавлен",
    "gui.settledlands.createblock.block_id": "ID блока (или %var% / [свойства])",
    "gui.settledlands.createblock.btn_pick": "Выбрать...",
    "gui.settledlands.createblock.mode_label": "Режим установки",
    "gui.settledlands.createblock.mode.replace": "Заменить (replace)",
    "gui.settledlands.createblock.mode.keep": "Только воздух (keep)",
    "gui.settledlands.createblock.mode.destroy": "Разрушить (destroy)",
    "gui.settledlands.createblock.world": "Мир",
    "gui.settledlands.createblock.coords_hint": "Координаты (~ = от себя, %var%)",
    "gui.settledlands.createblock.btn_here": "Сбросить на ~ ~1 ~",
    "gui.settledlands.createblock.card_hint": "Ставит блок в мире",
    "gui.settledlands.createblock.blue_entity": "Синий якорь (~): сущность #%s",
    "gui.settledlands.createblock.picker.title": "Выбор блока",
    "gui.settledlands.createblock.picker.search": "Поиск по названию или ID...",
    "gui.settledlands.createblock.picker.mode_all": "Все блоки",
    "gui.settledlands.createblock.picker.mode_inv": "Инвентарь",
    "gui.settledlands.createblock.picker.pick_air": "Выбрать Воздух (air)",
    "gui.settledlands.createblock.picker.back": "Назад",
    "gui.settledlands.createblock.picker.empty": "Блоки не найдены",
    "gui.settledlands.desc448.card.createblock": "Создаёт или заменяет выбранный блок в мире по абсолютным или относительным (~) координатам с поддержкой %var%, свойств [prop=val] и синего якоря.",
    "gui.settledlands.tip448.menu.createblock": "Добавить узел установки блока в мире (поддерживает каталог блоков, ~ координаты и %var%).",
    "gui.settledlands.tip448.node.createblock": "Настройте блок, режим, измерение и координаты (~ или абсолютные) в инспекторе справа.",
    "gui.settledlands.tip448.createblock.block_id": "ID блока (например minecraft:stone или oak_stairs[facing=north]), либо шаблон %var% / %<имя>%.",
    "gui.settledlands.tip448.createblock.btn_pick": "Открыть визуальный каталог всех блоков игры и инвентаря с поиском.",
    "gui.settledlands.tip448.createblock.btn_here": "Сбросить координаты на ~ ~1 ~ и измерение на текущий мир.",
    "gui.settledlands.tip448.createblock.coords": "Поддерживаются: числа (100), относительные (~, ~1, ~-2) и переменные (%x%).",
    "gui.settledlands.tip448.createblock.mode.replace": "Всегда заменяет существующий блок в точке.",
    "gui.settledlands.tip448.createblock.mode.keep": "Ставит блок только если на месте сейчас воздух.",
    "gui.settledlands.tip448.createblock.mode.destroy": "Сначала ломает старый блок (с дропом и эффектом), затем ставит новый.",
    "gui.settledlands.tip448.createblock.unlink_blue": "Отвязать синий провод (переменная %var% или якорь относительных координат).",
})

LANG_SET_EN = dict(patch_build460.LANG_SET_EN)
LANG_SET_EN.update({
    # Feature Set 1
    "gui.settledlands.var453.numbers_only": "Numbers or %text% via blue pin",
    "gui.settledlands.var453.text_or_numbers": "Number or template (%target% / text)",
    "gui.settledlands.var453.value_hint": "0 or %target% / text",
    "gui.settledlands.var453.if_or_math_hint": "Number, 1..5 or %var% / text",
    "gui.settledlands.var453.bm_auto": "Blue input: Auto (contextual)",
    "gui.settledlands.var453.bm_capture": "Blue input: Capture (remember)",
    "gui.settledlands.var453.bm_owner": "Blue input: Subject (source)",
    "gui.settledlands.var453.bm_state_capture": "Blue input: capture into variable (%s)",
    "gui.settledlands.var453.bm_state_owner": "Blue input: variable owner (%s)",
    "gui.settledlands.var453.blue_capture_card": "capture: #%s",
    "gui.settledlands.var453.blue_owner_card": "subject: #%s",
    "gui.settledlands.var_catalog.value_label": "Value (number or text)",
    # Feature Set 2
    "gui.settledlands.createblock.menu": "+ Create Block",
    "gui.settledlands.createblock.title": "Create Block",
    "gui.settledlands.createblock.added": "Added Create Block node",
    "gui.settledlands.createblock.block_id": "Block ID (or %var% / [states])",
    "gui.settledlands.createblock.btn_pick": "Browse...",
    "gui.settledlands.createblock.mode_label": "Placement Mode",
    "gui.settledlands.createblock.mode.replace": "Replace",
    "gui.settledlands.createblock.mode.keep": "Keep (air only)",
    "gui.settledlands.createblock.mode.destroy": "Destroy existing",
    "gui.settledlands.createblock.world": "World",
    "gui.settledlands.createblock.coords_hint": "Coords (~ = origin, %var%)",
    "gui.settledlands.createblock.btn_here": "Reset to ~ ~1 ~",
    "gui.settledlands.createblock.card_hint": "Places a block in world",
    "gui.settledlands.createblock.blue_entity": "Blue ~ anchor: entity #%s",
    "gui.settledlands.createblock.picker.title": "Pick Block",
    "gui.settledlands.createblock.picker.search": "Search block name or ID...",
    "gui.settledlands.createblock.picker.mode_all": "All Blocks",
    "gui.settledlands.createblock.picker.mode_inv": "Inventory",
    "gui.settledlands.createblock.picker.pick_air": "Pick Air (minecraft:air)",
    "gui.settledlands.createblock.picker.back": "Back",
    "gui.settledlands.createblock.picker.empty": "No blocks found",
    "gui.settledlands.desc448.card.createblock": "Places or replaces a block in any dimension at absolute or relative (~) coordinates, with %var% templates, [prop=val] states, and blue target anchoring.",
    "gui.settledlands.tip448.menu.createblock": "Add a Create Block node (supports block browser, ~ relative offsets, and %var%).",
    "gui.settledlands.tip448.node.createblock": "Configure the block ID, mode, world, and coordinates (~ or absolute) in the inspector.",
    "gui.settledlands.tip448.createblock.block_id": "Block registry ID (e.g. minecraft:stone or oak_stairs[facing=north]) or %var% placeholder.",
    "gui.settledlands.tip448.createblock.btn_pick": "Open the searchable visual browser of all registered blocks and inventory.",
    "gui.settledlands.tip448.createblock.btn_here": "Reset coordinates to ~ ~1 ~ and dimension to the current world.",
    "gui.settledlands.tip448.createblock.coords": "Supports absolute integers (100), relative offsets (~, ~1, ~-2), and variables (%x%).",
    "gui.settledlands.tip448.createblock.mode.replace": "Always replaces the existing block at the target position.",
    "gui.settledlands.tip448.createblock.mode.keep": "Places the block only if the target cell is currently air.",
    "gui.settledlands.tip448.createblock.mode.destroy": "Destroys any non-air block (dropping items/particles) before placing the new block.",
    "gui.settledlands.tip448.createblock.unlink_blue": "Unlink the incoming blue wire (%var% variable or ~ relative anchor).",
})

CHANGELOG_EN = """\
Build 464 - Trial Spawner Stale Cooldown Repair (short cooldown no longer blocked by an old 36000-tick cooldown)
- Fix: after Build 463 the spawner config correctly kept cooldownTicks=4, but a cooldownUntil value
  persisted to NBT by an older (buggy) build (now + 36000 from a wave cleared while the timing module
  was clobbered to the default) still blocked new waves for up to 30 minutes. applyConfig never repairs
  the pending cooldown, so the spawner stayed stuck even with a correct config.
- TrialSpawnerBridge446.clampCooldownToConfig clamps the pending cooldownUntil to now + config.cooldownTicks
  (never lengthens it). It runs after every config application and on the spawner tick via
  TrialSpawnerEntityMixin446, so a world loaded with a stale cooldown recovers automatically. The clamp
  is a no-op mid-wave / when no cooldown is pending, keeping the spawner tick cheap.
- Note: like vanilla trial spawners, the tuner only starts waves for survival/adventure players nearby
  (not creative/spectator).
- Preserves all Build 453-463 fixes & features.

Build 463 - Trial Spawner Cooldown Preserve (4-tick cooldown no longer reverts to 36000)
- Fix: a Trial Spawner configured with a short cooldown (e.g. cooldownTicks=4) never started a new
  wave after the first one was cleared. TrialModule447.compileConfig(graph) seeded its result from
  TrialConfig446.defaults() (cooldownTicks=36000) and only overrode fields from CONNECTED modules.
  Whenever the timing module was disconnected / absent, every recompile (wave start, wave clear,
  conditional-pool signal via onSignalTriggered, save/open) silently reset the hub cooldown to the
  36000-tick default, so the tuner set cooldownUntil = now + 36000 and no new wave spawned.
- compileConfig now seeds from the hub's last effective config (legacy.copy()) instead of fresh
  defaults. Connected modules still override their own slot, but a disconnected / absent module keeps
  its previous value, so the configured cooldown (and other per-slot values) survive recompiles.
- Preserves all Build 453-462 fixes & features.

Build 462 - Block-Family Palette Pursuit Guard (Variable node no longer becomes Pursuit)
- Fix: in the Trial Spawner editor, clicking «+ Переменная» created a «Преследование» (Pursuit) node.
  Build 461 appended the «Создать блок» row to the compact block palette, pushing «Переменная» to
  compact row 16 in the trial-spawner menu (11 stock + Teleport + TrialControl + CreateBlock + 2 modules
  + VarData = 17 rows). The stock context-menu hit test reads scrollRow + localRow, so the bottom row
  resolved to row 16 == PURSUIT_ROW, and the pursuit creation hook (which runs before the palette hooks)
  intercepted the click and created a pursuit node instead of the variable node.
- Added PursuitGraphNode272.creationAllowed(entityId): pursuit nodes are only created from NPC graphs.
  NpcPursuitGraphUiMixin272 now stands down for Block / Door / Chest / Trial Spawner editors, letting
  each palette create the row's real node. NPC-editor pursuit creation is unchanged.
- Preserves all Build 453-461 fixes & features.

Build 461 - String/Template Variables, Target Capture, and «Создать блок» ("Create Block") Node
- Feature Set 1 (String & Template Variables + Target Capture):
  - `VarDataNode453`, `VarScopeStore453`, `VarCatalogStore457`, and `VarPoolEditorScreen457` now support
    arbitrary string and placeholder-template variable values (stored as `tv461:<value>` inside `Node.text`
    with <=220 char limit) alongside integer math & comparisons (`==`, `!=` for strings), while keeping
    scalar inspector text boxes cleanly unlocked in `GraphRangeUi450`.
  - Added configurable blue-input mode (`auto` / `capture` / `owner` stored via `bm=...`) and extended
    blue target capture hooks across `Check`, `Damage`, `DoorSignal388.hack`, `DoorSignal398.open`,
    `ChestGraph396`, and `TrialGraph446` (`TrialCaptureMixin461`, `DoorCaptureMixin461`,
    `DoorOpenCaptureMixin461`, `ChestCaptureMixin461`), plus `MASK461` validation shielding in `VarGraphIoMixin453`.
- Feature Set 2 («Создать блок» / `CreateBlockNode461` Cross-Graph Trigger Node):
  - Added `CreateBlockNode461` (`trigger:createblock:<blockSpec>|<dim>|<rx>|<ry>|<rz>|<mode>`) across
    NPC, Common, Block, Door, Chest, and Trial Spawner editors (`BlockMenu363`, `CreateBlockMenuMixin461`,
    and palette mixins) with sequential white wiring (`CreateBlockWiringMixin461`) and blue input support.
  - Added searchable visual block picker (`CreateBlockPickerScreen461`) over `BuiltInRegistries.BLOCK` &
    player inventory, full `[prop=val]` blockstate property application, `replace`/`keep`/`destroy` modes,
    relative `~offset` coordinates anchored at block/door/chest/trial/NPC/blue-entity origin, `%var%`
    substitution, and autonomous `BlockTrigger351.actServerOnly` execution (`CreateBlockServerActMixin461`).
- Preserves all Build 453-460 fixes & features.\n\n""" + patch_build460.CHANGELOG_EN

PATCHINFO = """\
Settled Lands 0.8.0 Build 464
- Fix: a short Trial Spawner cooldown (e.g. 4 ticks) was still blocked by a stale cooldownUntil (now + 36000) persisted to NBT by a pre-fix build. TrialSpawnerBridge446.clampCooldownToConfig now clamps the pending cooldown to now + config.cooldownTicks after every config application and on the spawner tick, so a loaded world recovers automatically and new waves spawn on time.
- Preserves all Build 453-463 fixes & features (cooldown preserve, pursuit block-menu guard, string/template variables, blue capture, cross-graph CreateBlock)
"""


def compile_build464(base_jar: pathlib.Path, out_dir: pathlib.Path) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    java = patch_build460.find_java()
    ecj = ROOT / "tools" / "vendor" / "ecj-3.46.100.jar"
    src_root = ROOT / "build303-src" / "src"
    session_stub_java = ROOT / "build303-src" / "stubs345-src" / "dev" / "settledlands" / "npc" / "GuideDialogue.java"

    with tempfile.TemporaryDirectory() as td_raw:
        td = pathlib.Path(td_raw)
        merged = td / "merged"
        stubs_out = td / "stubs_out"
        session_stub_out = td / "session_stub_out"
        merged.mkdir()
        stubs_out.mkdir()
        session_stub_out.mkdir()
        for layer in STUB_LAYERS:
            for src in layer.rglob("*.java"):
                dst = merged / src.relative_to(layer)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        stub_files = sorted(str(p) for p in merged.rglob("*.java"))
        r1 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", str(base_jar), "-d", str(stubs_out)] + stub_files,
            capture_output=True, text=True)
        if r1.returncode != 0:
            raise SystemExit("stub compile failed:\n" + r1.stdout + r1.stderr)

        r_sess = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{stubs_out}:{base_jar}", "-d", str(session_stub_out),
             str(session_stub_java)],
            capture_output=True, text=True)
        if r_sess.returncode != 0:
            raise SystemExit("GuideDialogue session stub compile failed:\n"
                             + r_sess.stdout + r_sess.stderr)

        main_targets = [str(src_root / rel) for rel in SOURCE_FILES if rel not in SESSION_STUB_MIXINS]
        r2 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{base_jar}:{stubs_out}", "-d", str(out_dir)] + main_targets,
            capture_output=True, text=True)
        if r2.returncode != 0:
            raise SystemExit("build464 compile failed (pass 1):\n" + r2.stdout + r2.stderr)

        session_targets = [str(src_root / rel) for rel in SESSION_STUB_MIXINS]
        r3 = subprocess.run(
            [java, "-jar", str(ecj), "-21", "-proc:none", "-nowarn",
             "-cp", f"{out_dir}:{session_stub_out}:{base_jar}:{stubs_out}",
             "-d", str(out_dir)] + session_targets,
            capture_output=True, text=True)
        if r3.returncode != 0:
            raise SystemExit("build464 compile failed (pass 2 - Session mixins):\n"
                             + r3.stdout + r3.stderr)


def patch_mixins_json(raw: bytes) -> bytes:
    doc = json.loads(raw.decode("utf-8"))

    mixins = list(doc.get("mixins", []))
    for m in COMMON_MIXINS_461:
        while m in mixins:
            mixins.remove(m)

    idx_pursuit_out = mixins.index("NpcPursuitOutputMixin280")
    mixins.insert(idx_pursuit_out, "NpcProfileFillVarMixin457")

    idx_tp_actions = mixins.index("TeleportActionsMixin424")
    mixins.insert(idx_tp_actions, "VarActionsSubstituteMixin457")

    idx_tp_wiring = mixins.index("TeleportWiringMixin424")
    mixins.insert(idx_tp_wiring + 1, "CreateBlockWiringMixin461")

    idx_guide_range = mixins.index("GuideRange450Mixin")
    mixins.insert(idx_guide_range, "VarExecutionNpcMixin453")
    mixins.insert(idx_guide_range + 1, "BlueLineNpcMixin459")

    handled = {
        "NpcProfileFillVarMixin457",
        "VarExecutionNpcMixin453",
        "BlueLineNpcMixin459",
        "VarActionsSubstituteMixin457",
        "CreateBlockWiringMixin461",
    }
    for m in COMMON_MIXINS_461:
        if m not in handled:
            mixins.append(m)
    doc["mixins"] = mixins

    client = list(doc.get("client", []))
    for m in CLIENT_INSERT_MIXINS_461:
        while m in client:
            client.remove(m)

    idx_pursuit_pin = client.index("NpcPursuitValuePinMixin290")
    client.insert(idx_pursuit_pin, "NpcWirePointsMixin321")

    idx_insp = client.index("NpcPursuitInspectorMixin277")
    client.insert(idx_insp, "GraphInspectorDescMixin453")

    idx_tp_menu = client.index("TeleportContextMenuMixin424") + 1
    client.insert(idx_tp_menu, "VarDataMenuMixin453")
    client.insert(idx_tp_menu + 1, "CreateBlockMenuMixin461")

    idx_tp_ui = client.index("TeleportGraphUiMixin424") + 1
    client.insert(idx_tp_ui, "TeleportValuePinMixin457")
    client.insert(idx_tp_ui + 1, "CreateBlockGraphUiMixin461")

    idx_tp_insp = client.index("TeleportInspectorMixin424") + 1
    client.insert(idx_tp_insp, "CreateBlockInspectorMixin461")

    idx_block_open = client.index("NpcBlockOpen351Mixin")
    client.insert(idx_block_open, "VarCatalogConfigMixin457")

    idx_ranges = client.index("GraphRangeInputs450Mixin")
    client.insert(idx_ranges, "VarDataGraphUi453Mixin")

    idx_dd_hover = client.index("GraphDropdownHover448Mixin")
    client.insert(idx_dd_hover, "VarDropdownOverlayMixin457")

    idx_hover = client.index("GraphHover448Mixin")
    client.insert(idx_hover, "GraphClickDragMixin453")

    if not client or client[0] != "NpcDropdownFirst333":
        raise SystemExit("NpcDropdownFirst333 must remain first in client mixins!")
    if client[-1] != "GraphHover448Mixin":
        raise SystemExit("GraphHover448Mixin must remain last in client mixins!")

    doc["client"] = client
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def main(argv):
    if set(LANG_SET_RU) != set(LANG_SET_EN):
        diff = set(LANG_SET_RU) ^ set(LANG_SET_EN)
        raise SystemExit("lang parity error in patch_build464.py: %s" % sorted(diff))

    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--out", default=".")
    ap.add_argument("--classes", default="/tmp/out464",
                    help="directory for compiled build 464 classes")
    ap.add_argument("--no-compile", action="store_true",
                    help="reuse existing --classes directory without running ECJ")
    args = ap.parse_args(argv)

    base = pathlib.Path(args.base)
    if not base.is_file():
        raise SystemExit("no such base jar: %s" % base)
    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    out_path = outdir / OUT_NAME

    srcroot = pathlib.Path(args.classes)
    if not args.no_compile:
        print("compiling Build 464 sources via ECJ (-21)...")
        compile_build464(base, srcroot)
    elif not srcroot.is_dir():
        raise SystemExit("no such compiled classes dir: %s" % srcroot)

    with zipfile.ZipFile(base) as zf:
        order = list(zf.namelist())
        blobs = {name: zf.read(name) for name in order}

    outer_stems = [rel[:-5] for rel in SOURCE_FILES]
    stale_removed = set()
    new_order = []
    for name in order:
        if any(name == stem + ".class" or name.startswith(stem + "$") for stem in outer_stems):
            stale_removed.add(name)
            blobs.pop(name, None)
        else:
            new_order.append(name)
    order = new_order

    compiled_map = {}
    for compiled in sorted(srcroot.rglob("*.class")):
        rel = compiled.relative_to(srcroot).as_posix()
        compiled_map[rel] = compiled.read_bytes()

    for rel, data in sorted(compiled_map.items()):
        for marker in MARKERS.get(rel, ()):
            if marker.encode("utf-8") not in data:
                raise SystemExit("%s does not contain marker %r" % (rel, marker))
        action = "replaced" if rel in stale_removed else "added   "
        print("  %s: %s (%d bytes)" % (action, rel, len(data)))
        order.append(rel)
        blobs[rel] = data

    blobs["settledlands.mixins.json"] = patch_mixins_json(blobs["settledlands.mixins.json"])
    print("  updated : settledlands.mixins.json")

    # A build may ship datapack files of its own (build 477 adds Create's safe_nbt block tag). They are
    # written after the classes so a stale copy in the base jar is replaced, not duplicated.
    for jar_path, disk_path in sorted(DATA_FILES.items()):
        src = pathlib.Path(disk_path)
        if not src.is_file():
            raise SystemExit("missing data file: %s" % src)
        raw = src.read_bytes()
        if jar_path in order:
            order.remove(jar_path)
        order.append(jar_path)
        blobs[jar_path] = raw
        print("  data    : %s (%d bytes)" % (jar_path, len(raw)))

    for lp, entries in (
        ("assets/settledlands/lang/ru_ru.json", LANG_SET_RU),
        ("assets/settledlands/lang/en_us.json", LANG_SET_EN),
    ):
        if lp not in blobs:
            raise SystemExit("base jar missing %s" % lp)
        blobs[lp] = patch_build460.patch_lang(blobs[lp], entries)
        print("  updated : %s (%d keys updated)" % (lp, len(entries)))

    toml = blobs["META-INF/neoforge.mods.toml"].decode("utf-8")
    if 'version="%s"' % BASE_VERSION not in toml:
        raise SystemExit("base toml does not declare %s" % BASE_VERSION)
    toml = toml.replace('version="%s"' % BASE_VERSION, 'version="%s"' % NEW_VERSION)
    stale = 'displayName="Settled Lands %s"' % BASE_VERSION
    if stale not in toml:
        raise SystemExit("base toml has no displayName to bump")
    toml = toml.replace(stale, 'displayName="Settled Lands %s"' % NEW_VERSION)
    marker = "description='''"
    toml = toml.replace(marker, marker + CHANGELOG_EN + "\n\n", 1)
    blobs["META-INF/neoforge.mods.toml"] = toml.encode("utf-8")
    print("  neoforge.mods.toml: version %s" % NEW_VERSION)

    if "settledlands-patch-info.txt" in blobs:
        blobs["settledlands-patch-info.txt"] = PATCHINFO.encode("utf-8")

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in order:
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, blobs[name])

    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    (outdir / (OUT_NAME + ".sha256")).write_text("%s  %s\n" % (digest, OUT_NAME))
    (outdir / (OUT_NAME + ".sha256sums.txt")).write_text("%s  %s\n" % (digest, OUT_NAME))
    print("wrote %s (%d bytes, %d entries, sha256=%s)"
          % (out_path, out_path.stat().st_size, len(order), digest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
