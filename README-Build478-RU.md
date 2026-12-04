# Settled Lands 0.8.0 — Build 478

## Команда `inspect` была сломана моим кодом. Плюс диагностика, которой не хватало трём билдам

**Файл:** `settledlands-0.8.0-build478-anchor-command-and-diagnostics.jar`
**Версия в `neoforge.mods.toml`:** `0.8.0-build478-anchor-command-and-diagnostics`
**База:** Build 477 (механизм 477 не изменён).
**Размер:** 4 713 283 Б, 939 записей.
**SHA-256:** `ba8a44be14aa3a183c13c8ff731ef8859c85483e4b9bc4447ffd1c3056d11c9d`

---

## 1. Вы были правы, и это был мой баг

> «ничего не работает, еще и команды `/settledlands anchor inspect` не существует»

Я нашёл причину. В билде 477 команда была зарегистрирована так:

```java
.then(Commands.literal("inspect")
        .then(Commands.argument("file", StringArgumentType.string())
                .executes(NpcGraphAnchorCommand420::inspect)))
```

**Литерал, у которого единственный ребёнок — обязательный аргумент, не является командой.**
У голого `inspect` нет тела, которое можно выполнить, поэтому Brigadier отвечает
«Unknown or incomplete command» — это выглядит ровно как «команды не существует».

Все остальные подкоманды этого мода (и `DungeonCommand425`) ставят `.executes(...)` на сам литерал.
`inspect` был единственным, где я этого не сделал.

### Почему гейты это пропустили

Стабы Brigadier (`stubs420-src`) — пустышки:

```java
public T then(ArgumentBuilder<S, ?> argument) { return self(); }   // ничего не запоминает
public T executes(Command<S> command)       { return self(); }   // ничего не запоминает
```

Дерево команд никогда не строилось, поэтому ни один тест не мог увидеть его форму.
**Это дыра в моей проверке, а не в вашей игре.** В 478 я написал настоящие двойники Brigadier
(билдеры запоминают детей и тело, диспетчер строит дерево, проба идёт по нему как игра) и проверил
новый гейт на старом JAR:

```
build477.jar → inspect executable bare = false  → CAUGHT: bare inspect is not a usable command
build478.jar → inspect executable bare = true   → NEG_OK=true
```

Гейт **ловит именно этот баг**, а не просто «проходит».

---

## 2. Что исправлено

### 2.1. Голый `inspect` работает

```
/settledlands anchor inspect
```

Теперь это рабочая команда: она печатает папку, которую просматривает, и список `.nbt`, которые
реально видит — с именами владельцев для загруженных пушкой файлов. Имя больше не нужно угадывать.

```
якорь: папка схематик - /path/to/game/schematics
якорь: найдено 2 файл(ов) - inspect <имя без .nbt>:
  keep.nbt
  wave-hall.nbt  (uploaded/Steve)
```

`/settledlands anchor inspect <имя>` работает как раньше, и если файл не найден — тоже печатает
список доступных.

### 2.2. Папка схематик ищется в правильном месте

`find()` искал `schematics` относительно **рабочего каталога процесса**. Лаунчер может запустить JVM
откуда угодно, а на выделенном сервере рабочий каталог — не папка игры. Тогда любой поиск говорил
«файл не найден» для файла, который на самом деле есть.

Теперь путь берётся через `FMLPaths.GAMEDIR` (база уже вызывает этот API), с откатом на старый
относительный путь. Проба это доказывает: она создаёт **разные** файлы в каталоге игры и в рабочем
каталоге и проверяет, что находится именно первый, а второй — нет.

### 2.3. Потеря команды больше не будет молчаливой

Регистрация падала в `BlockTrigger351.fail`, который дедуплицирует, обрезает после 16 сообщений и
пишет на уровне WARN. Потерять всё дерево команд можно было незаметно. Теперь — `LOG.error` со
стектрейсом.

---

## 3. Новое: `/settledlands anchor status`

Три билда подряд я чинил симптом, внутрь которого никто не мог заглянуть. Больше так делать нельзя.
Эта команда печатает факты:

```
=== якорь: диагностика ===
версия мода: 0.8.0-build478-anchor-command-and-diagnostics
Create: загружен, Trial Tuner: загружен
Create хранит NBT графов (SafeNbtWriter): ДА, ответов писателя: 3
Create ставит маркер бесплатно (ItemRequirement): ДА
измерение: minecraft:overworld
графов в сторах: trial=4, chest=2 (chest - по всем измерениям)
рядом (±2 чанка): носителей=5 (спаунеров=2, сундуков=3), из них с графом в самом блоке=4
sync отправит 4 блок(ов) - сохраняйте схематику после sync
папка схематик: /path/to/game/schematics
дальше: /settledlands anchor sync, затем сохраните схематику, затем /settledlands anchor inspect <имя>
```

Что это позволяет различить:

| Что видно | Что это значит |
|---|---|
| `версия мода` — не 478 | в памяти старый JAR; игра не подхватила новый файл |
| `Trial Tuner: НЕТ` | спаунера `trialtuner:trial_spawner` в мире нет — графы trial носить нечему |
| `SafeNbtWriter: НЕТ` | Create не принял писателя; NBT по-прежнему будет выброшен |
| `носителей=0` | вы стоите слишком далеко от постройки (дальше 2 чанков) |
| `носителей>0, с графом=0` | графы есть только в сторе → нужен `seal`, потом `sync` |
| `графов в сторах: trial=0` | графов нет вообще; дело не в экспорте |

Команда **только читает**: она намеренно не вызывает backfill, поэтому числа — то, что мир уже
держит, а не то, что команда только что записала.

---

## 4. Порядок действий

1. Поставьте JAR, перезапустите игру.
2. **`/settledlands anchor status`** — убедитесь, что версия **478**, и посмотрите числа.
3. Встаньте вплотную к постройке, выполните **`/settledlands anchor sync`**.
4. Сохраните схематику (Schematic & Quill).
5. **`/settledlands anchor inspect`** — увидите список файлов; затем `inspect <имя>`.
6. Печатайте **в воздух**.

Если на шаге 2 версия не 478 — дальше идти бессмысленно, игра держит старый файл.
Если `status` показывает ненулевые графы, а `inspect` — нулевые, пришлите мне оба вывода: это
однозначно укажет на сторону экспорта, и я буду чинить её, а не угадывать.

---

## 5. Ограничение печати Create (не баг этого мода)

`SchematicPrinter.shouldPlaceBlock` отвечает `false`, если в мире **уже стоит точно такое же**
состояние блока, а блок-энтити не `IMergeableBE`:

```java
if (toReplace == state && !mergeTEs) return false;
```

Печать поверх идентичной постройки пропускает позиции. Печатайте в воздух или снесите старые блоки.

---

## 6. Проверки

Полный гейт `tools/build478_check.py` — **EXIT = 0**:

* `verify_jar` PASS (dangling references: 0);
* `invoke_kind_check` — **7902** целевых вызова сверены с базой;
* весь набор 450/452/455/457/459/462/463/464 + Probe465–477 **без изменений**;
* **Probe478 — 49 проверок**;
* `pursuit_check`, `block_trigger_check`, `dropdown_check` — OK.

Что доказывает Probe478:

1. **Дерево команд строится по-настоящему.** Каждый из `seal`, `here`, `list`, `sync`, `status`,
   `inspect` существует **и выполняется голым**. Обобщённое правило: ни один литерал в дереве не
   является тупиком (невыполним и без выполнимых детей) — так этот класс бага не пройдёт и в будущем.
2. `inspect <file>` принимает `string()`, а не `word()` — имя с пробелами доезжает целиком.
3. `null`-событие и `null`-диспетчер не роняют регистрацию.
4. Версия читается **через `ModList`**, а не зашита: отсутствие мода, отсутствие Create, отсутствие
   Trial Tuner — каждое состояние проверено отдельно.
5. `report(null)` отвечает и не бросает.
6. Папка схематик берётся из `GAMEDIR`; файл-приманка в рабочем каталоге **не** используется;
   `../`, разделители, `null` и пустое имя отвергаются; `uploaded/<владелец>/` находится.

**Отрицательный контроль:** тот же гейт на JAR 477 падает с
`CAUGHT: bare inspect is not a usable command`. Проверка ловит баг, а не просто зелёная.

---

## 7. Новые внешние вызовы

Ни одного нового API. `ModList.get()/getModContainerById/isLoaded`, `ModContainer.getModInfo`,
`IModInfo.getVersion`, `FMLPaths.GAMEDIR.get()` — **всё это база уже вызывает** тем же видом вызова.
Добавлены только compile-time зеркала (`stubs478-src`), потому что соответствующие исходники базы не
перекомпилируются. `Logger.error` добавлен в зеркало slf4j — в игре он есть с 1.x.

---

## 8. Файлы билда

| Путь | Что |
|---|---|
| `build303-src/src/dev/settledlands/npc/AnchorDiagnostics478.java` | диагностика (новое) |
| `build303-src/src/dev/settledlands/npc/NpcGraphAnchorCommand420.java` | голый `inspect`, `status`, ERROR-лог |
| `build303-src/src/dev/settledlands/npc/AnchorSchematicInspect477.java` | `GAMEDIR`, `available()` |
| `build303-src/stubs478-src/` | зеркала `ModList`/`ModContainer`/`IModInfo`/`ArtifactVersion`, `Logger.error` |
| `tools/patch_build478.py` | сборка |
| `tools/build478_check.py` | гейт + Probe478 + настоящие двойники Brigadier |

Механизм 477 (`safe_nbt` тег, `SafeNbtWriter`, синк графов блоков, backfill из сторов) **не изменён** —
гейт отдельно проверяет, что все три его части остались в JAR.

---

## 9. Сборка и гейт

```bash
JAVA_HOME=/tmp/venv/lib/python3.11/site-packages/jdk4py/java-runtime \
  /tmp/venv/bin/python3 tools/patch_build478.py \
  settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar \
  --out . --classes /tmp/out478

JAVA_HOME=/tmp/venv/lib/python3.11/site-packages/jdk4py/java-runtime \
  /tmp/venv/bin/python3 tools/build478_check.py \
  settledlands-0.8.0-build478-anchor-command-and-diagnostics.jar
```

---

## 10. Ссылки

- **JAR:** [settledlands-0.8.0-build478-anchor-command-and-diagnostics.jar](https://drive.google.com/file/d/1qRTBQYJ2ZNx2QpDUPCnPsrFG0uB0xUxJ/view?usp=sharing) (4 713 283 Б)
- **Исходники:** [SettledLands-Build478-AnchorCommandDiagnostics-Source.zip](https://drive.google.com/file/d/1eCr0z3OuLS_X57BoNdj0__p1D8Jkk04Y/view?usp=sharing) (1054 записи, 6 110 334 Б)
- **README:** [README-Build478-RU.md](https://drive.google.com/file/d/1uHBqYeHGI58tvpzviJgQaenUak-m02pf/view?usp=sharing)

Прямые ссылки на скачивание:

```
https://drive.google.com/uc?export=download&id=1qRTBQYJ2ZNx2QpDUPCnPsrFG0uB0xUxJ
https://drive.google.com/uc?export=download&id=1eCr0z3OuLS_X57BoNdj0__p1D8Jkk04Y
```

---

## 11. Подтверждено в игре (лог автора, 04.12.2026)

Впервые за четыре билда есть доказательство из игры, а не только из гейта.

**Загружено именно то, что нужно:**

```
версия мода: 0.8.0-build478-anchor-command-and-diagnostics
Create: загружен, Trial Tuner: загружен
Create хранит NBT графов (SafeNbtWriter): ДА
Create ставит маркер бесплатно (ItemRequirement): ДА
графов в сторах: trial=18, chest=61
```

Оба хука Create зарегистрированы на старте:

```
[SettledLands/AnchorRequirement476]: anchor: Create's schematicannon now places
    settledlands:guide_trigger for free - a blueprint's anchor is no longer skipped
[SettledLands/SafeNbt477]: blueprint: Create now keeps the NBT of graph-carrying blocks
    - a saved or printed spawner/chest keeps its graph
```

**Цепочка отработала целиком, по времени:**

| Время | Событие |
|---|---|
| 04:27:19 | `sync` → «клиенту отправлено 5 маркер(ов) и **15 блок(ов) с графами**» |
| 04:28:03 | Create: `New Schematic Uploaded: BORGER/nuje.nbt` |
| 04:28:27 | `anchor: a marker was placed at BlockPos{x=2178, y=293, z=15}` |

Последняя строка — ключевая. `ensureAnchors` ставит маркер **только если стор реально держит графы**
в этом месте (`graphPlaces` пуст → выход без записи). Координаты **новые**, не исходные
`3150 248 -36`. Значит графы доехали до вставленной постройки, импортировались в стор, и якорь
материализовался сам — ровно та цепочка, которую билд и должен был замкнуть.

Скриншоты автора подтверждают содержимое: «Модули: **8/8**», пул наград `trial_key x1 (32%)`,
`gen dust x1-2 (100%)`, тайминги, защита и самоснос. Это восстановленный граф, а не дефолт.

Исключений из классов мода в логе нет. Ошибок загрузки тега `create:safe_nbt` нет.

### Что осталось непроверенным

* **`ответов писателя: 0`.** Все запуски `status` были **до** печати, поэтому Create ещё не спрашивал
  писателя — это ожидаемо, а не поломка. Спаунер прошёл по **тегу** `create:safe_nbt` (ветка тега в
  `prepareBlockEntityData` идёт раньше писателя). Но в теге только спаунер: **сундуки** полагаются на
  писателя, и этот путь данным логом не подтверждён.
* **`inspect` не запускался.** Содержимое самого `.nbt` не измерено. Команда
  `/settledlands anchor inspect nuje` покажет, сколько носителей в файле и сколько из них с графом —
  это окончательно разделит сторону экспорта и сторону печати для сундуков.
