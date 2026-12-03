# Settled Lands 0.8.0 — Build 476

## Схематика Create увозит якорь, а схематикан его ставит

**Файл:** `settledlands-0.8.0-build476-create-schematics-carry-the-anchor.jar`
**Версия в `neoforge.mods.toml`:** `0.8.0-build476-create-schematics-carry-the-anchor`
**База:** Build 475 (все фиксы 453–475 сохранены).

---

## 1. Что вы увидели

> «В моей постройке 2 якоря, и они точно попали при выделении, но всё равно при спавне…
> Я перепроверил и вручную разместил схематику, и якорей там нет.»

Вы были правы: якоря действительно были в выделении. Проблема не в выделении и не в редстоуне —
в связке **якорь ↔ Create** было **две независимые дыры**, и обе закрыты.

### Дыра 1 — схематику пишет КЛИЕНТ, а графы живут только на сервере

Create сохраняет схематику так (`SchematicAndQuillHandler.saveSchematic`, ветка `mc1.21.1/dev`):

```java
SchematicExportResult result = SchematicExport.saveSchematic(
        CreatePaths.SCHEMATICS_DIR, string, false,
        Minecraft.getInstance().level, firstPos, secondPos);   // <-- КЛИЕНТСКИЙ мир
```

а внутри `SchematicExport.saveSchematic`:

```java
StructureTemplate structure = new StructureTemplate();
structure.fillFromWorld(level, origin, bounds, true, Blocks.AIR);   // true = сущности включены
```

Сущность-маркер `settledlands:guide_trigger` в файл попадает. **Но её графы — нет.**
Они лежат в `IEntityExtension#getPersistentData` — в «сумке» `NeoForgeData`, которую NeoForge
пишет при сохранении (`Entity.java.patch`: `if (persistentData != null) p_20241_.put("NeoForgeData", persistentData.copy())`)
и **никогда не синхронизирует с клиентом**. На клиенте эта сумка пуста — поэтому в `.nbt` уезжал
пустой маркер-пустышка, и вставленные спаунеры получали стандартные графы.

Именно так работают и собственные блоки Create: `SmartBlockEntity` специально шлёт свои данные
клиенту, иначе его схематики тоже были бы пустыми.

### Дыра 2 — схематикан молча пропускает сущность, которой не знает цены

Create печатает в три стадии: блоки → отложенные блоки → **сущности**. Для каждой сущности он
спрашивает цену (`ItemRequirement.of(Entity)`):

```java
SchematicRequirementRegistries.EntityRequirement requirement = ...ENTITIES.get(entity.getType());
if (requirement != null) return requirement.getRequiredItems(entity);
...
if (entity instanceof ItemFrame) { ... }
if (entity instanceof ArmorStand) { ... }
return INVALID;                     // <-- всё остальное
```

А `SchematicannonBlockEntity.tickPrinter` делает так:

```java
ItemRequirement requirement = printer.getCurrentRequirement();
if (requirement.isInvalid() || !printer.shouldPlaceCurrent(level, this::shouldPlace)) {
    statusMsg = "searching";
    blockSkipped = true;
    return;                         // <-- сущность НЕ ставится
}
```

То есть маркер был в файле, был в списке печати — и **пропускался**, а пушка показывала «поиск».
Поэтому после вставки якорей не было вовсе.

---

## 2. Что сделано

| # | Изменение | Класс |
|---|-----------|-------|
| 1 | Сервер рассказывает клиенту, что несёт маркер: при начале слежения (`PlayerEvent.StartTracking`) и при каждом **реальном** изменении списка | `AnchorBlueprintNet476`, `NpcGraphAnchorEvents420` |
| 2 | Клиент кладёт полученное в ту же сумку `NeoForgeData` — и обычный ванильный экспорт уносит графы в `.nbt` | `AnchorBlueprintClient476`, `NpcGraphAnchor420.applyBlueprintCopy` |
| 3 | Провод: NBT → gzip → base64 → куски по 24 000 символов, сборка в любом порядке, защита от повторов и от незакрытых буферов | `AnchorBlueprint476` |
| 4 | Create узнаёт, что маркер печатается **бесплатно**: `ItemRequirement.NONE` для `settledlands:guide_trigger` в `SchematicRequirementRegistries.ENTITIES` (рефлексия, без зависимости от Create при компиляции) | `CreateAnchorRequirement476` |
| 5 | Команда `/settledlands anchor sync` — принудительно отдать копии вашему клиенту сейчас | `NpcGraphAnchorCommand420` |

Отправка защищена по содержимому: неизменённая постройка **не** шлётся каждые две секунды.
Ничего не изменилось в самом якоре: сервер по-прежнему единственный, кто решает, какие у постройки графы,
а вставка по-прежнему материализует их правилом `materialiseIfMoved` (с поиском поворота по отпечатку блоков).

Побочная польза: так как данные теперь есть на клиенте, их увозит **любой** клиентский экспорт —
ванильный структурный блок тоже.

---

## 3. Как пользоваться

1. Поставьте Build 476 **и на сервер, и на клиент** (это один и тот же JAR).
2. Зайдите в мир, встаньте у постройки. Якорь создаётся/обновляется сам при сохранении графа;
   можно ускорить: `/settledlands anchor seal`.
3. `/settledlands anchor here` — где маркер и сколько в нём записей.
   `/settledlands anchor list` — сами записи (должны быть ваши спаунеры).
4. **Перед сохранением схематики:** `/settledlands anchor sync`
   → «якорь: N маркер(ов) отправлено клиенту…». Это гарантия, что клиент держит свежий список.
5. Сохраните схематику пером Create **заново** (старые `.nbt`, сохранённые до 476, пусты — их надо перезаписать).
6. Печатайте схематиканом. Маркер ставится последним, когда все блоки уже на месте, бесплатно,
   и графы материализуются на новом месте. Проверка: `/settledlands anchor here` у вставленной постройки.

Если постройку правили после вставки — снова `seal` перед новым снимком.

---

## 4. Проверка (авторитетный гейт)

```
tools/build476_check.py <jar>          EXIT=0
  verify_jar                           PASS
  mixin_clash_check                    OK   (579 хелперов в 152 миксинах)
  invoke_kind_check                    OK   (7852 цели вызовов)
  build464_check + Probe450…464        OK
  Probe465 148 / 466 2039 / 467 123 / 468 38 / 469 59 / 470 88
  Probe471 129 / 472 77 / 473 99 / 474 24 / 475 142
  Probe476 71
tools/pursuit_check.py <jar>           EXIT=0
tools/block_trigger_check.py <jar>     EXIT=0
tools/dropdown_check.py <jar>          EXIT=0
```

**Probe476** проходит весь путь без игры: сумка серверного маркера → копия → кодирование → куски →
записанные пакеты → сборка в перепутанном порядке с дубликатом → сумка клиентского маркера,
и сверяет JSON графа байт в байт. Отдельно проверены: защита от повторной отправки, большой
билд в несколько кусков, границы формата, вытеснение незакрытых буферов, замена (а не слияние)
устаревшей копии. Реестр Create поднят точной копией его форм (`SimpleRegistry`,
`EntityRequirement`, `ItemRequirement.NONE`/`INVALID`) и доказано решение пушки:
**INVALID до фикса → NONE после**, без «коврового» провайдера для чужих сущностей.

Новые внешние вызовы (их не было в базовом JAR) подтверждены по исходникам NeoForge 1.21.1,
а не по стабам, и внесены в whitelist с обоснованием:
`PacketDistributor.sendToPlayersTrackingEntity` (`PacketDistributor.java:89`),
`PlayerEvent$StartTracking.getTarget` (`PlayerEvent.java:272`),
унаследованный `StartTracking.getEntity`, `Entity.getId` (базовый JAR уже зовёт его
через `GuideNpc`, который своего `getId` не объявляет).

---

## 5. Что не тронуто

- Тюнер v8.1 и `RadiusZone456` — без изменений.
- Геометрия пинов/портов из Build 475 — без изменений.
- Миксинов не добавлено ни одного: Build 476 — это четыре новых класса и три отредактированных.
- Правило якоря (`NpcGraphAnchorCore420`), отпечаток, поворот, замки, данжен-пастер — без изменений.

---

## 6. Файлы и контрольные суммы

| Файл | sha256 |
|------|--------|
| `settledlands-0.8.0-build476-create-schematics-carry-the-anchor.jar` | `cd0016ae050b48dd4917dfdcd7ae654f35f264180ecc64c54514f7bd40a577a0` |
| `SettledLands-Build476-CreateAnchorSchematics-Source.zip` | `91388942d84ccd4184d4ab04de2f22e85f46baf8f00ad06a0a0baeecad0ddfad` |
| `README-Build476-RU.md` (опубликованная копия) | `674255daced0b3dc8fbda64f794a39dc6c20c8dc8eeda1d665683b0f826426c5` |

---

## 7. Ссылки

- **JAR:** [settledlands-0.8.0-build476-create-schematics-carry-the-anchor.jar](https://drive.google.com/file/d/1Am2AOLl2Fn8YFxqbriffhnabuJiNmVxV/view?usp=sharing) (4 685 085 Б)
- **Исходники:** [SettledLands-Build476-CreateAnchorSchematics-Source.zip](https://drive.google.com/file/d/1_BSm72R1R9j4DXrjpa-qGpPwI_zphplj/view?usp=sharing) (1036 записей, 6 052 906 Б)
- **README:** [README-Build476-RU.md](https://drive.google.com/file/d/1WDhbMMLk4h-0vSjQjdbg-t98afUp8zGy/view?usp=sharing)
