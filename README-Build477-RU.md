# Settled Lands 0.8.0 — Build 477

## Графы уезжают внутри самих блоков, и Create больше не выбрасывает их NBT

**Файл:** `settledlands-0.8.0-build477-blueprint-blocks-keep-their-graphs.jar`
**Версия в `neoforge.mods.toml`:** `0.8.0-build477-blueprint-blocks-keep-their-graphs`
**База:** Build 476 (все фиксы 453–476 сохранены).
**Размер:** 4 706 591 Б, 938 записей.
**SHA-256:** `4418e7c911a9af313f9a1252f51582ade8ba190bc6fa35b408b65b909a054e42`

---

## 1. Что вы увидели

> «`sync` даёт 5 маркеров, но в мире 0 якорей и 0 графов.»

Build 476 закрыл две дыры (клиентская сумка маркера и цена маркера для пушки) — и вы проверили:
**не помогло**. Значит, дело было не в маркере. Дальше я прочитал исходники Create
`mc1.21.1-6.0.10` и патчи NeoForge `1.21.1` и нашёл **ещё две**, более ранние по потоку данных.
Обе закрыты в этом билде.

### Дыра 3 (главная) — Create ВЫБРАСЫВАЕТ NBT чужого блок-энтити целиком

`BlockHelper.prepareBlockEntityData` — единственный метод, через который проходят **обе** дороги
печати. Вот он целиком:

```java
public static CompoundTag prepareBlockEntityData(Level level, BlockState blockState, BlockEntity blockEntity) {
    CompoundTag data = null;                                   // <-- начинается с NULL
    if (blockEntity == null) return null;
    RegistryAccess access = level.registryAccess();
    SafeNbtWriter writer = SafeNbtWriterRegistry.REGISTRY.get(blockEntity.getType());
    if (AllBlockTags.SAFE_NBT.matches(blockState)) {
        data = blockEntity.saveWithFullMetadata(access);        // вариант 1: тег create:safe_nbt
    } else if (writer != null) {
        data = new CompoundTag();
        writer.writeSafe(blockEntity, data, access);            // вариант 2: SafeNbtWriter
    } else if (blockEntity instanceof PartialSafeNBT safeNbtBE) {
        data = new CompoundTag();
        safeNbtBE.writeSafe(data, access);                      // вариант 3: интерфейс Create
    } else if (Mods.FRAMEDBLOCKS.contains(blockState.getBlock())) {
        data = FramedBlocksInSchematics.prepareBlockEntityData(blockState, blockEntity);
    }
    return NBTProcessors.process(blockState, blockEntity, data, true);
}
```

`trialtuner:trial_spawner` — **ни один** из четырёх вариантов. Сгенерированный тег Create
`src/generated/resources/data/create/tags/block/safe_nbt.json` содержит только его own машины
плюс `#minecraft:banners` и `#minecraft:all_signs`. Ни спаунера TrialTuner, ни сундука там нет.

Значит `data` остаётся `null`, и `NBTProcessors.process` первым же оператором возвращает `null`:

```java
if (compound == null) return null;
```

Кто это вызывает:

| Дорога | Место | Что происходит |
|---|---|---|
| Творческая вставка | `SchematicPlacePacket:55` | `data = prepareBlockEntityData(...)` → `placeSchematicBlock(..., null)` |
| Схематикан | `SchematicPrinter.getCurrentRequirement:256` | `if (blockEntity != null && data != null)` → **не загружает NBT** |

А `BlockHelper.placeSchematicBlock` при `data == null` просто ставит блок **без данных**:

```java
if (data != null) { ... blockEntity.loadWithComponents(data, world.registryAccess()); }
```

**Итог:** спаунер приезжал вообще без NBT. Не «с пустым графом» — без всего. Поэтому ни граф,
ни конфиг волн, ни якорь не восстанавливались, сколько бы маркеров вы ни отправили.

### Дыра 4 — на клиенте сумка блок-энтити тоже пуста

Даже с исправленным тегом экспорт был бы пустым. Create пишет схематику **из клиентского мира**
(это доказано ещё в 476), а `StructureTemplate.fillFromWorld` спрашивает у блок-энтити
`saveWithId` → `saveAdditional`. Патч NeoForge `patches/.../BlockEntity.java.patch`:

```java
 protected void saveAdditional(CompoundTag p_187471_, HolderLookup.Provider p_323635_) {
+    if (this.customPersistentData != null) p_187471_.put("NeoForgeData", this.customPersistentData.copy());
```

То есть сумка **пишется** при сохранении, но **не синхронизируется**: ванильный
`BlockEntity.getUpdateTag(HolderLookup.Provider)` (MC 1.21.1, `BlockEntity.java:198`) возвращает
**пустой** `CompoundTag`. Граф, который сервер держит в `SettledLandsTrialGraph` /
`SettledLandsChestGraph`, на клиенте отсутствовал в момент экспорта.

---

## 2. Что делает Build 477

### 2.1. Датапак-тег `create:safe_nbt` (документированный путь)

Внутри JAR добавлен файл `data/create/tags/block/safe_nbt.json`:

```json
{"replace": false, "values": [{"id": "trialtuner:trial_spawner", "required": false}]}
```

* `replace: false` — **дописывает**, а не затирает список Create;
* `required: false` — тег спокойно грузится, если TrialTuner не установлен.

Это ровно тот механизм, который Create предлагает мододелам.

### 2.2. `SafeNbtWriter` (второй, независимый путь)

`dev/settledlands/dungeon/CreateSafeNbt477.java` регистрирует **один провайдер** в
`SafeNbtWriterRegistry.REGISTRY` — через рефлексию, как `CreateAnchorRequirement476`, без
compile-time зависимости от Create и с чистым no-op, если Create нет.

Почему провайдер, а не список типов: провайдер спрашивают для **каждого** типа, у которого ещё нет
писателя, поэтому он покрывает и типы, зарегистрированные позже, и никогда не спорит с чужой
регистрацией (`register` бросает исключение, если ключ занят).

Почему `onRegister` важен: `SimpleRegistryImpl.SingleImpl` кэширует **и отрицательный ответ**
(`nullMarker`). Всё, о чём спросили до нас, навсегда осталось бы «писателя нет». Поэтому провайдер
сразу вызывает переданный ему `invalidate()`.

Что именно пишет писатель — `saveWithFullMetadata`, то же самое, что делает ветка тега. Но
**не для всех подряд**:

* спаунер TrialTuner — всегда (его конфиг волн — часть постройки);
* сундук/бочка/лектерн/резная полка — **только если на нём есть граф**. Обычный сундук с алмазами
  по-прежнему не тащит инвентарь в каждую схематику.

Тип определяется двумя независимыми способами (id блок-энтити может не совпадать с id блока):
по id в реестре и по `BlockEntityType#isValid(defaultBlockState)`.

### 2.3. Сервер → клиент: графы блоков

`dev/settledlands/npc/BlueprintBlocks477.java` — канал `settledlands:blueprint_block`, тот же
протокол частей, что у маркера (`x,y,z|index|total|base64`, ≤24 000 символов на часть, ≤256 частей).

* Обход ±2 чанка вокруг игрока (`CHUNK_REACH = 2`) — тот же радиус, что у импорта графов.
* **Backfill:** если граф живёт только в `TrialGraph446Store` / `ChestGraph396Store` (так бывает у
  графов, созданных до билда 438), он сначала дописывается в сам блок — «только если пусто»,
  поэтому чанк не перезаписывается зря.
* Копируются **только два ключа**: `SettledLandsTrialGraph` и `SettledLandsChestGraph`. Чужие ключи
  не уезжают.
* Защита по содержимому (`Seen`): неизменившийся блок не отправляется каждые две секунды.

`dev/settledlands/npc/client/BlueprintBlocksClient477.java` пишет их в `getPersistentData()` того
самого блока на клиенте и вызывает `setChanged()`. Больше ничего: клиент по-прежнему ничего не
рисует, и сервер остаётся единственной стороной, которая решает, какие у постройки графы.

Подключено в трёх местах: периодический пасс `NpcGraphAnchor420.passLevel`, команда `sync` и
`syncBlueprints`.

### 2.4. Новая команда `/settledlands anchor inspect <файл>`

Читает сохранённый `.nbt` (gzip, как его пишет Create) и говорит в чат:

```
якорь: keep.nbt (1234 байт)
блоков: 4, палитра: 3, носителей графов: 3, из них с графом: 2
сущностей: 2, маркеров: 1, из них с графами: 1
  сущность: settledlands:guide_trigger - графы есть
  сущность: minecraft:armor_stand
якорь: графы в файле ЕСТЬ - если после вставки их нет, дело в печати; этот билд добавляет блоки в create:safe_nbt
```

Если графов в файле нет:

```
якорь: графов в файле НЕТ - выполните /settledlands anchor sync ПЕРЕД сохранением схематики
```

Ищет файл так же, как загрузчик Create: сначала `schematics/uploaded/<имя>/`, потом `schematics/`.
Только чтение — мир и файлы не меняются. Имя можно с пробелами: `/settledlands anchor inspect "my build"`.

### 2.5. `sync` теперь сообщает и блоки

```
якорь: клиенту отправлено 5 маркер(ов) и 12 блок(ов) с графами - сохраняйте схематику сейчас
```

---

## 3. Порядок действий (важен)

1. Поставьте JAR, перезапустите игру/сервер.
2. Встаньте у постройки, выполните **`/settledlands anchor sync`**.
   Дождитесь строки с **ненулевым числом блоков**. Если блоков 0 — выполните
   `/settledlands anchor seal`, потом снова `sync`.
3. **Только теперь** сохраняйте схематику (Schematic & Quill).
4. Проверьте файл: **`/settledlands anchor inspect <имя>`**. Должно быть «из них с графом: N», N > 0.
5. Печатайте **в воздух**. См. ограничение ниже.
6. После вставки подождите ~2 секунды: пасс импортирует графы из блоков в сторы
   (`TrialGraph446/ChestGraph396.syncEmbeddedGraphsNear`), а `NpcGraphAnchor420.ensureAnchors`
   сам поставит маркер рядом с постройкой. Якорь вернётся, даже если сущность-маркер не доехала.

---

## 4. Ограничение печати Create (не баг этого мода)

`SchematicPrinter.shouldPlaceBlock` отвечает `false`, если в мире **уже стоит точно такое же
состояние блока**, а блок-энтити не `IMergeableBE`:

```java
if (toReplace == state && !mergeTEs) return false;
```

Поэтому печать **поверх идентичной постройки** пропускает позиции, и NBT не обновляется.
Печатайте в воздух или сначала снесите старые блоки. Это поведение Create, мод его не меняет.

---

## 5. Проверки

Полный гейт `tools/build477_check.py` — **EXIT = 0** (~58 с):

* `verify_jar` — 5 гейтов: структура, JVM-верификация, `check_mixin_class` (192 миксина,
  1499 внешних ссылок, **новых 0**), `dangling_refs` (0 висячих);
* `mixin_clash_check` — 579 хелперов в 152 миксинах, 1 документированное исключение;
* `invoke_kind_check` — **7891** целевой вызов сверен с базой;
* весь набор 450/452/455/457/459/462/463/464 + Probe465–476;
* **Probe477 — 134 проверки**;
* `pursuit_check`, `block_trigger_check`, `dropdown_check` — OK.

Что именно доказывает Probe477 (без игры, на стендах):

1. Правила слота: `x,y,z` парсится, `12,64` / `a,b,c` / `1,2,3,4` — нет; линия маркера не путается
   с линией блока; части собираются в любом порядке.
2. `graphsOf` берёт **ровно** два ключа; чужой ключ не копируется.
3. Настоящий обход чанков: 2 блока с графами отправлены, пустой — нет; ровно 25 запросов чанков
   (±2). Большой граф (>24 000 символов) идёт частями, собирается обратно **байт в байт**,
   применяется **один раз**, а не по разу на часть.
4. Неизменившийся блок не пересылается; изменившийся — пересылается; `force` и `forget` работают.
5. Клиентская запись узкая: ключ `Evil` **не** пишется, существующий ключ не тронут, отсутствующий
   блок не выдумывается.
6. **Решение Create до и после:** `prepareBlockEntityData` для чужого спаунера возвращает `null`
   (NBT нет вообще) → после регистрации возвращает NBT **с графом и с конфигом волн**.
   Сундук **без** графа остаётся пустым; сундук **с** графом — несёт его. Печь не затронута.
   Путь тега и путь писателя дают один результат.
7. `inspect` на **настоящем gzipped `.nbt`**, найденном по имени в `schematics/uploaded/tester/`:
   считает носителей, различает «графы есть» / «графов нет», называет пустой маркер, отказывает
   `../../etc/passwd`.
8. Граф, который живёт **только в сторе**, дописывается в блок, доезжает до клиента и **не**
   помечает блок грязным повторно.

Два настоящих бага найдены и исправлены самим гейтом:

* при `force = true` короткое замыкание `&&` пропускало `TOLD.changed(...)`, поэтому следующий
  пасс пересылал всё заново;
* провайдер обязан вызвать `invalidate()` из `onRegister`, иначе закэшированный отрицательный
  ответ Create навсегда скрывал бы писателя.

---

## 6. Новые внешние вызовы

Ровно один, и он доказан по исходникам, а не по стабу:

```
net/minecraft/world/level/Level.getBlockEntity(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/entity/BlockEntity;
```

MC 1.21.1 `Level.java:79` — `public abstract class Level`, `:704` — `public BlockEntity getBlockEntity(BlockPos)`.
Обычный публичный метод класса → `invokevirtual`. База вызывает то же имя и дескриптор на
`ServerLevel` (наследник), так что отличается только владелец. Вызов сделан на `Level`, потому что
клиентский мир — `ClientLevel`, а не `ServerLevel`. Записан в `KNOWN_NEW`, `CONFIRMED_EXTERNAL`.

Всё остальное (`Commands.argument`, `StringArgumentType.string()/getString`,
`IBlockEntityExtension.getPersistentData`, `BlockEntity.setChanged`, `LevelChunk.getBlockEntities`,
`ServerChunkCache.getChunkNow`, `Files.*`) база уже вызывает тем же видом вызова.

Классы Create берутся **только рефлексией** — гейт отдельно проверяет, что в байткоде
`CreateSafeNbt477` нет ни одной жёсткой ссылки `com/simibubi/create`.

---

## 7. Файлы билда

| Путь | Что |
|---|---|
| `build303-src/src/dev/settledlands/npc/BlueprintBlocks477.java` | сервер: обход, backfill, части, приём |
| `build303-src/src/dev/settledlands/npc/client/BlueprintBlocksClient477.java` | клиент: запись двух ключей |
| `build303-src/src/dev/settledlands/dungeon/CreateSafeNbt477.java` | провайдер `SafeNbtWriter` |
| `build303-src/src/dev/settledlands/npc/AnchorSchematicInspect477.java` | чтение `.nbt`, отчёт |
| `build303-src/data477/create/tags/block/safe_nbt.json` | датапак-тег |
| `build303-src/stubs477-src/` | `StringArgumentType.string()`, `CompoundTag.merge` |
| `tools/patch_build477.py` | сборка |
| `tools/build477_check.py` | гейт + Probe477 |

Правки в существующих классах: `AnchorBlueprint476` (слот-протокол), `AnchorBlueprintNet476`
(регистрация писателя), `NpcGraphAnchor420` (пасс + sync), `NpcGraphAnchorCommand420` (`inspect`).

**Не менялись:** `RadiusZone456`, тюнер v8.1, сигнатура `BlockTrigger351.fireTriggers`, legacy-сейвы.
Новых миксинов нет.

---

## 8. Сборка и гейт

```bash
JAVA_HOME=/tmp/venv/lib/python3.11/site-packages/jdk4py/java-runtime \
  /tmp/venv/bin/python3 tools/patch_build477.py \
  settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar \
  --out . --classes /tmp/out477

JAVA_HOME=/tmp/venv/lib/python3.11/site-packages/jdk4py/java-runtime \
  /tmp/venv/bin/python3 tools/build477_check.py \
  settledlands-0.8.0-build477-blueprint-blocks-keep-their-graphs.jar
```

---

## 9. Ссылки

- **JAR:** [settledlands-0.8.0-build477-blueprint-blocks-keep-their-graphs.jar](https://drive.google.com/file/d/14dX7B-Y5AwPD5jy5RgQSo3ENIcDzg7KW/view?usp=sharing) (4 706 591 Б)
- **Исходники:** [SettledLands-Build477-BlueprintBlocks-Source.zip](https://drive.google.com/file/d/1M0A6XljqMrumN6ehlM-0stzegM-tYRT8/view?usp=sharing) (1045 записей, 6 093 355 Б)
- **README:** [README-Build477-RU.md](https://drive.google.com/file/d/10gMzBi3qVOMz2U_U6BfmqMCkiOWGowVm/view?usp=sharing)

Прямые ссылки на скачивание:

```
https://drive.google.com/uc?export=download&id=14dX7B-Y5AwPD5jy5RgQSo3ENIcDzg7KW
https://drive.google.com/uc?export=download&id=1M0A6XljqMrumN6ehlM-0stzegM-tYRT8
```

| Файл | sha256 |
|------|--------|
| `settledlands-0.8.0-build477-blueprint-blocks-keep-their-graphs.jar` | `4418e7c911a9af313f9a1252f51582ade8ba190bc6fa35b408b65b909a054e42` |
| `SettledLands-Build477-BlueprintBlocks-Source.zip` | `a88642bcaf70625eb381f4c2c9e174376a54e48ff4ad75a6229e41c3277a2e5c` |
| `README-Build477-RU.md` (опубликованная копия) | `a2760cfcab2149983b13b10020d6056708482731f2d9bf5f6c9b520a4d810ac1` |
