# Settled Lands — Build 460 (`0.8.0-build460-blue-wire-copy-fix`)

Исправление пропажи синей линии после закрытия и повторного открытия редактора графов для одно-входовых синих потребителей (`Реплика / LINE`, `Кнопка / BUTTON`, `Триггер / TRIGGER`, `Телепорт`, `Катсцена / CUTSCENE`). Собрано на чистой базе **Build 452**, со всеми проверками `build460_check` (`642 + 45 + 12 + 62 + 70 + 40 = 871` проба, zero-lambda по `47` миксинам и `BlueLineTarget459`, проверка отсутствия конфликтующих `@Redirect` и видимости аннотаций), `verify_jar`, `mixin_clash_check` (`525` хелперов, `0` конфликтов), `invoke_kind_check` (`7520` вызовов OK), `jvm_verify` (`823` класса OK), `check_mixin_class` (`174` миксина / `0` новых внешних API / `0` висячих ссылок), а также сплетением всех общих и клиентских миксинов `dev.settledlands.*` (`34` целевых класса, `0` ошибок) через SpongePowered Mixin `0.8.7` и сквозными прогонами `WovenVerify460` (`38/38`) и `WovenUi460`.

- **Файл мода**: `settledlands-0.8.0-build460-blue-wire-copy-fix.jar` (`4 551 650` байт, `878` записей / `823` классов)
- **SHA-256**: `dfbe2a066b99fd33a7df9b4c560f0cb78deca7c09e75a341839b1d35a8cee353`
- **Архив исходников**: `SettledLands-Build460-BlueWireCopyFix-Source.zip`

---

## Что исправлено в Build 460

### 1. Коренная причина пропажи синего провода после закрытия/открытия графа (`VarNodeEntityInputMixin453`)
- **Почему синяя линия пропадала**:
  - Узлы `Реплика (LINE)`, `Кнопка (BUTTON)`, `Триггер (TRIGGER)`, `Телепорт (TeleportNode424)` и `Катсцена (CUTSCENE)` хранят свой синий вход в штатном поле `Node.varInputNode`, а не в дополнительном поле `settledlands$entityInput453` (оно всегда равно `-1` у не-двойных узлов, т. к. отдельный слот используется только для `IF`, `VARIABLE` и `VarDataNode453`, у которых оранжевый и синий входы разделены).
  - При каждом копировании узла (`NpcDialogueGraph.Node.copy()` — вызываемом при `NpcDialogueGraphScreen.onClose()`, `NpcDialogueGraphScreen.<init>()`, `NpcConfigScreen.openDialogue()`, `NpcProfile.sanitized()`, `NpcProfile.load()`, `NpcProfile.copy()`, `NpcCommonDialogue335.merge()`, а также обёртках дверей/сундуков/испытаний) миксин `VarNodeEntityInputMixin453.settledlands$copyEntityInput453` на `@At("RETURN")` вызывал `VarDataNode453.setEntityInput(copy, this.settledlands$entityInput453)`.
  - Поскольку для `LINE` / `BUTTON` / `TRIGGER` / `CUTSCENE` `this.settledlands$entityInput453 == -1`, ветка `else` в `VarDataNode453.setEntityInput` перезаписывала `copy.varInputNode = -1`, стирая только что скопированный синий провод (в т. ч. при закрытии экрана графа, при санитизации профиля на клиенте и при повторном открытии графа).
- **Исправление (`VarNodeEntityInputMixin453.java`)**:
  - При `copy instanceof VarDataNode453.EntityInputHost host` копируется только выделенное поле `host.settledlands$setEntityInput453(this.settledlands$entityInput453)`, **не затрагивая** `copy.varInputNode` для `LINE`, `BUTTON`, `TRIGGER`, `Teleport` и `CUTSCENE`, но полностью сохраняя оба входа (оранжевый `varInputNode` и синий `entityInput453`) для `IF`, `VARIABLE` и `VarDataNode453`.
  - В резервной ветке без `EntityInputHost` вызов `VarDataNode453.setEntityInput` выполняется только при `this.settledlands$entityInput453 >= 0`.

### 2. Буфер обмена и слияние «Общего графа» (`NpcGraphClipboard318`, `NpcCommonDialogue335`)
- **`NpcGraphClipboard318.applyLinks`**: исправлена аналогичная перезапись — при вставке фрагмента `SLGRAPH318` (включая старые сниппеты без `entityInput453` или с `entityInput453=-1`) `entityInput453` больше не обнуляет `node.varInputNode` у одно-входовых синих потребителей (`LINE`, `BUTTON`, `TRIGGER`, `CUTSCENE`), сохраняя раздельное восстановление обоих входов для `IF` / `VARIABLE` / `VarDataNode453`.
- **`NpcCommonDialogue335` (`roots`, `reachable`, `merge`)**: учтены и перемаппируются при слиянии диалога также синие входы `VarDataNode453.entityInput` у узлов `IF`, `VARIABLE` и `VarDataNode453` в «Общем графе».

### 3. Мелкий UI-фикс подсказки токена (`VarDataInspector453`)
- Устранён дубль `"%var%, %var%"` в панели свойств подключённой `Реплики` / `Кнопки` / `Триггера`, если подключённая нода `Переменная` носит стандартное имя `"var"`.

---

## Сохранены все функции Build 453–459
- Полностью сохранены все фиксы **Build 459** (строгая фильтрация/перенаправление адресата `LINE`/`BUTTON`/`CUTSCENE` по синему проводу от `Таймера`/`Времени`/не-игроков, `@Redirect`/`@Unique` retention для Mixin 0.8.7, `%var%` + `%pursuit%`, `CUTSCENE` blue pin, `RADIUS` fan-out, FIFO для `afterCutscene`), **Build 458** (полировка экрана каталога переменных), **Build 457** (каталог переменных мира, правый синий выход переменной, `%var%` в телепорте/тексте/действиях, локальная область по умолчанию) и **Build 453–456** (квадратные/круглые зоны, 14-оп математика, unified wire hover, скроллируемое описание).
