# Settled Lands — Build 462 (`0.8.0-build462-pursuit-block-menu-guard`)

Точечный фикс на чистой базе **Build 452** (с сохранением всех улучшений и фиксов **Build 453–461**):
**нода «Переменная» в редакторе спаунера испытаний больше не превращается в ноду «Преследование».**

Все проверки на итоговом JAR:
- **Файл мода**: `settledlands-0.8.0-build462-pursuit-block-menu-guard.jar` (`4 621 772` байт, `898` записей / `843` класса)
- **SHA-256**: `d2bf834f4fef924e823a757e026886d5a498a106ae01ecefa698e673b37eba9d`
- **Архив исходников**: `SettledLands-Build462-PursuitBlockMenuGuard-Source.zip`
- **Автопроверки**:
  - `verify_jar.py`: `PASS` (`validate_jar`, `jvm_verify` — `843` класса OK, `check_mixin_class` — `184` миксина / `1487` внешних API-ссылок / `0` новых внешних API относительно базы Build 452, `dangling_refs` — `0`).
  - `mixin_clash_check.py`: `OK` (`555` хелпер-методов в `143` миксинах, `0` конфликтов).
  - `invoke_kind_check.py`: `OK` (`7687` целевых вызовов против `build452` — `0` несоответствий).
  - `build462_check.py`: `OK` (`642 + 45 + 12 + 70 + 40 + 85 = 894` прогонные проверки по Build 450–462, `0` синтетических лямбд в `58` миксинах, `0` конфликтующих `@Redirect` по всем `77` перехватам всех `184` миксинов, `0` ошибок `Shadow`/`Inject`/`Redirect` и локализации `ru_ru` / `en_us`).
  - Профильные: `pursuit_check.py` `OK`, `block_trigger_check.py` `OK`, `dropdown_check.py` `PASS`.

---

## 1. Симптом

В редакторе графа **спаунера испытаний** клик по строке **«+ Переменная»** в контекстном меню создавал
ноду **«Преследование»** вместо ноды «Переменная». В Build 460 это работало корректно; регрессия появилась
в Build 461.

## 2. Корневая причина

Все блочные редакторы (`Блок`, `Дверь`, `Сундук`, `Спаунер испытаний`) используют тот же экран
`NpcDialogueGraphScreen` и то же контекстное меню `NpcGraphContextMenu`, но рисуют собственную компактную
палитру `BlockMenu363` (окно из 5 строк со скроллом).

- Штатный hit-test меню `NpcGraphContextMenu.rowAt` возвращает `scrollRow + localRow` (номер строки окна).
  Миксин `NpcPursuitContextMenuMixin272` расширяет верхнюю границу с `16` до `17`, чтобы вместить строку
  преследования (`PURSUIT_ROW = 16`) в NPC-меню.
- В Build 461 в компактную палитру была добавлена строка **«Создать блок»** (`CreateBlockNode461`). Для
  спаунера испытаний число строк стало `11` (стоковые) `+ 4` (Телепорт, Управление спаунером, Создать блок,
  Переменная) `+ 2` (модули спаунера) `= 17`, и **«Переменная» встала на компактную строку `16`**.
- При прокрутке до нижнего окна (`firstRow = 12`) строка «Переменная» видна на позиции `local = 4`, и
  штатный `rowAt` разрешает клик в `12 + 4 = 16 == PURSUIT_ROW`.
- Хук создания преследования `NpcPursuitGraphUiMixin272.settledlands$createPursuitNode` инжектирован в
  `mouseClicked` **раньше** хуков палитр (`NpcTrialPalette446Mixin` и др.) в `client[]`-списке миксинов,
  поэтому он перехватывал клик, видел `actionForMenuRow(16) != null` и создавал ноду преследования,
  не доходя до палитры, которая должна была создать «Переменную».

В NPC-редакторе коллизии нет (там «Переменная» — строка `19`, преследование — `16`), поэтому баг
проявлялся только в блочных редакторах и только начиная с Build 461.

## 3. Исправление

Преследование — узел NPC-графа и не входит ни в одну блочную палитру. Создание преследования ограничено
NPC-редакторами:

- **`PursuitGraphNode272.creationAllowed(int entityId)`** — новый helper: возвращает `false`, если id
  редактора попадает в диапазоны `BlockTrigger351` / `DoorGraph382` / `ChestGraph396` / `TrialGraph446`
  (все четыре — большие отрицательные sentinel-диапазоны, не пересекающиеся с реальными id NPC), и `true`
  для NPC-графов.
- **`NpcPursuitGraphUiMixin272.settledlands$createPursuitNode`** — сразу после проверки открытия меню
  добавлен guard: если `creationAllowed(entityId())` ложен, хук молча выходит, и клик обрабатывает
  соответствующая палитра (`NpcBlockGraph351Mixin` / `NpcChestPalette396Mixin` / `NpcTrialPalette446Mixin`),
  которая создаёт настоящий узел строки («Переменную»). Миксин перекомпилирован в Build 462; остальные
  его хуки (отрисовка карты/пинов/строки меню) байт-в-байт прежние.

Создание преследования в NPC-редакторе не изменилось. Порядок миксинов в `settledlands.mixins.json` не
менялся. Новых ключей локализации нет (паритет `ru_ru` / `en_us` сохранён).

## 4. Новые автопроверки (Probe462, `+20` к унаследованным `874`)

- Палитра спаунера: `count() == 17`, «Переменная» — компактная строка `16`, `PURSUIT_ROW == 16`.
- Нижнее окно (`scrollRow == 12`), клик по нижней строке даёт компактную строку `16`, арифметика
  штатного `rowAt` (`scrollRow + local`) разрешает клик в `PURSUIT_ROW` (коллизия), и
  `actionForMenuRow(PURSUIT_ROW)` возвращает действие преследования (перехват).
- `creationAllowed` блокирует создание преследования во всех четырёх блочных редакторах (включая нижние
  границы id-диапазонов) и разрешает в NPC-редакторе (`id 1 / 42 / 100000`).
- Сквозное решение: хук преследования перехватил бы строку `16`, но guard выходит, палитра создаёт ноду
  «Переменная» (`isVarDataNode == true`, `isPursuitNode == false`); путь создания преследования в
  NPC-редакторе остаётся рабочим.
- Байткод-маркеры: `NpcPursuitGraphUiMixin272` вызывает `creationAllowed` и `entityId()`;
  `PursuitGraphNode272.creationAllowed` содержит все четыре проверки `is*EditorId`.

---

## Состав сборки

- База: `settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar` (неизменна).
- Патчер: `tools/patch_build462.py`; гейт: `tools/build462_check.py`.
- Изменённые исходники: `dev/settledlands/npc/client/PursuitGraphNode272.java` (helper),
  `dev/settledlands/mixin/NpcPursuitGraphUiMixin272.java` (guard).
- Сохранены все фичи Build 453–461: строковые/шаблонные переменные (`tv461:`), синий захват
  (`bm=auto|capture|owner`, `MASK461`), сквозной узел «Создать блок» (`CreateBlockNode461`) во всех 6
  редакторах.

---

## Google Drive (папка релизов `0AB-al7DFuWhEUk9PVA`)

| файл | id | размер |
|---|---|---|
| `settledlands-0.8.0-build462-pursuit-block-menu-guard.jar` | `1qS3tKll8-KhSlK3PQAVS3Xo6OaY6quqZ` | 4 621 772 |
| `SettledLands-Build462-PursuitBlockMenuGuard-Source.zip` | `1Pnge2j1RCacs_jrKdiwbKPHXBnCZwEgk` | 5 737 507 |
| `README-Build462-RU.md` | `1cul6sOcmqMK4uUKsnoYXwzTJOnvnK71V` | — |

Прямая ссылка на мод: `https://drive.google.com/uc?export=download&id=1qS3tKll8-KhSlK3PQAVS3Xo6OaY6quqZ`
Прямая ссылка на исходники: `https://drive.google.com/uc?export=download&id=1Pnge2j1RCacs_jrKdiwbKPHXBnCZwEgk`

Git: ветка `arena/8f0837cd-mod`, коммит `85cf26b` (репозиторий `BORGERone/mod`).