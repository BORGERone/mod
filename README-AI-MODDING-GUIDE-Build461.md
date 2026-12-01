# Гайд по разработке, проверкам и эффективному ведению проекта `Settled Lands` (актуально на Build 461)

Практическое руководство для ИИ-ассистентов и перенос полного контекста в новый диалог.  
Описывает:
1. **Как устроена разработка и сборка мода** (`Minecraft 1.21.1 / NeoForge / Java 21` на базе репо `BORGERone/mod`).
2. **Полный конвейер проверок** (почему ошибки отлавливаются ещё до запуска игры).
3. **За счёт чего работа идёт быстро, чисто и без регрессий** (реальные правила, паттерны и закрытые грабли Build 272–461).
4. **Готовый снимок состояния (Handoff)** и стартовый промпт для быстрого старта в новом чате.

---

## 1. Архитектура репозитория и процесс разработки мода

### 1.1. Как собирается мод (без полного Gradle-дерева)
В репозитории `BORGERone/mod` исходники мода развиваются как **инкрементальные слои поверх стабильного базового JAR**:

- **Чистая база (`base_jar`)**: `settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar`.  
  Все сборки **453–461** собираются **детерминированно от этой единой базы** (`tools/patch_build461.py`), а не наслаиваются поверх промежуточных патченных JAR. Это исключает накопление мусора, старых битых `.class` и рассинхрон миксинов.
- **Исходники изменений**: `build303-src/src/dev/settledlands/...` — все новые и изменённые классы/миксины.
- **Стабы внешнего API**: слои `tools/api271`, `build303-src/stubs`, `stubs345-src` … `stubs461-src` (`net.minecraft.*`, `net.neoforged.*`, `com.mojang.*`, `org.spongepowered.*` и минимальные compile-time мосты вроде `stubs345-src/.../GuideDialogue.java` для package-private `GuideDialogue$Session`).
- **Нетронутые классы**: не перекомпилируются и сохраняются побайтово из `base_jar`. Это защищает существующие `lambda$...`, сериализацию и сигнатуры от случайной поломки.

### 1.2. Двухпроходная компиляция через ECJ (`tools/patch_build461.py`)
Сборка идёт встроенным Eclipse Compiler (`tools/vendor/ecj-3.46.100.jar`) под `-21 -proc:none -nowarn` с Java 21 из `/tmp/venv` (`jdk4py`):

1. **Слой 1 (компиляция стабов)**: все stub-слои (`STUB_LAYERS`) компилируются во временный `stubs_out` против `base_jar`.
2. **Слой 2 (session-stub)**: `stubs345-src/dev/settledlands/npc/GuideDialogue.java` компилируется отдельно в `session_stub_out` (чтобы миксины с package-private `GuideDialogue$Session` в дескрипторе могли скомпилироваться без утечки стаба в финальный JAR).
3. **Pass 1 (основные классы и миксины)**: все `SOURCE_FILES` (кроме `SESSION_STUB_MIXINS`) компилируются против `base_jar:stubs_out`.
4. **Pass 2 (session-миксины)**: миксины из `SESSION_STUB_MIXINS` компилируются против `out_dir:session_stub_out:base_jar:stubs_out`.
5. **Упаковка JAR**:
   - Из `base_jar` удаляются только старые `.class` заменяемых классов (включая вложенные `Class$Inner.class`).
   - Вкладываются все свежескомпилированные `.class` (с проверкой обязательных bytecode-маркеров `MARKERS`).
   - Патчится `settledlands.mixins.json` (строгий порядок в `mixins[]` и `client[]`).
   - Обновляются `assets/settledlands/lang/ru_ru.json` и `en_us.json` (принудительный паритет ключей).
   - Обновляется `META-INF/neoforge.mods.toml` (`version`, `displayName`, `description`).
   - Записывается JAR с детерминированным временем (`1980-01-01 00:00:00`) и считаются `.sha256` / `.sha256sums.txt`.

### 1.3. Архитектурное правило разделения кода (почему почти нет крашей Mixin)
Главный принцип разработки в этом проекте: **«Тонкий `@Mixin`-мост + чистый helper-класс»**.

- **Внутри `@Mixin`-классов (`dev.settledlands.mixin.*`)**:
  - **Ноль синтетических лямбд** (`lambda$...`) и **ноль вложенных `$`-классов** (анонимные классы / внутренние рекорды запрещены в пакете миксинов).
  - **Ноль `invokedynamic`** (включая Java 21 `StringConcatFactory` для `+` со строками внутри миксинов, чтобы ASM/Mixin при трансформации не цеплял bootstrap-методы).
  - У всех `@Unique` полей и хелпер-методов — уникальные префиксы с номером/модом (`settledlands$...461`).
- **Вся бизнес-логика, UI, коллбэки, сложная работа со строками и потоками** выносится в обычные классы:
  - например `CreateBlockNode461`, `CreateBlockActions461`, `CreateBlockCard461`, `CreateBlockInspector461`, `CreateBlockPickerScreen461`, `VarDataNode453`, `VarScopeStore453`, `VarCatalogStore457`, `BlueLineTarget459`.
  - Миксины-инспекторы реализуют компактный `Host`-интерфейс и делегируют построение виджетов/лямбд в `*Inspector*.build(..., this)`.

---

## 2. Полный конвейер проверок (`tools/`)

Компиляция с `exit 0` в песочнице без клиента игры **ничего не доказывает**. Поэтому перед выдачей каждого JAR запускается многоуровневый конвейер проверок уже по **итоговому упакованному `.jar`**:

### Уровень 1 — `tools/verify_jar.py <jar> --expect-version <ver> --base <base_jar>`
Объединяет сразу 4 проверки:
1. `validate_jar.py`: целостность ZIP, чтение `META-INF/neoforge.mods.toml` (`modId`, точная `version`), валидность `settledlands.mixins.json` / `settledlands.compat.mixins.json`, физическое наличие каждого заявленного класса миксина.
2. `jvm_verify.py`: проверка структуры каждого `.class` в архиве (`major <= 65` для Java 21, таблицы констант, атрибуты).
3. `check_mixin_class.py --base ...`:
   - сверка **всех внешних вызовов** (`net.minecraft.*`, `net.neoforged.*` и т. д.) против рабочего `base_jar` (`new API refs == 0`, чтобы не проскочил несуществующий в 1.21.1 метод);
   - проверка сигнатур `@Inject`-хуков против целевых классов;
   - проверка корректности целевых классов миксинов.
4. `dangling_refs.py --base ...`: проверка, что ни один обновлённый класс не потерял метод/поле/внутренний класс, на который всё ещё ссылаются неперекомпилированные классы из `base_jar` (защита от `NoSuchMethodError` / `NoSuchFieldError`).

### Уровень 2 — `tools/mixin_clash_check.py <jar>`
Проверяет все миксины, разделяющие один целевой класс, и гарантирует, что никакие два миксина не добавляют метод с одинаковым именем и дескриптором. (На Build 461: `555` хелперов в `143` миксинах, `0` неожиданных коллизий.)

### Уровень 3 — `tools/invoke_kind_check.py <jar> --base <base_jar>`
Проверяет **способ вызова (`INVOKEVIRTUAL` vs `INVOKEINTERFACE` vs `INVOKESTATIC`)** каждого внешнего вызова против `base_jar`.  
Зачем это нужно: если stub объявил интерфейс как класс или подкласс не пронаследовал базовый класс (например `LocalPlayer` без полного `Player` или `ServerLevel` без `Level`), ECJ скомпилирует неправильный opcode, что даст `IncompatibleClassChangeError` в игре. На Build 461 проверяется `7686` уникальных целей вызовов — `0` ошибок.

### Уровень 4 — Сборный аудит байткода и миксинов внутри `tools/build461_check.py`
- **Проверка `RuntimeVisibleAnnotations` vs `RuntimeInvisibleAnnotations`**:
  - `@Mixin` / `@Pseudo` обязаны быть `RetentionPolicy.CLASS` (`RuntimeInvisibleAnnotations`).
  - `@Inject`, `@Redirect`, `@ModifyArg`, `@Unique`, `@Shadow`, `@Final`, `@Overwrite`, `@Accessor`, `@Invoker` обязаны быть `RetentionPolicy.RUNTIME` (`RuntimeVisibleAnnotations`), иначе SpongePowered Mixin `0.8.7` молча игнорирует их при старте.
- **Сканирование дубликатов `@Redirect` по ВСЕМ 184 миксинам JAR** (прямо из байткода аннотаций!):
  - Две попытки `@Redirect` на один и тот же `(targetClass, method, invokeTarget, ordinal)` вызывают фатальный краш `InjectionError` при запуске игры.
  - Именно эта проверка в Build 461 поймала скрытую коллизию: `BlueLineNpcMixin459` / `BlueLinePassMixin459` и `RadiusZoneNpcDialogueMixin456` / `RadiusZonePassMixin456` оба делали `@Redirect` на `findCheckTarget` / `findTarget`. В итоге захват цели в Build 461 переведён на `@Inject(method = "findCheckTarget(...)" / "findTarget(...)", at = @At("RETURN"))`, и все `77` `@Redirect` в JAR имеют `0` дублей.
- **Строгий порядок `settledlands.mixins.json`**:
  - `mixins[]`: `NpcProfileFillVarMixin457` < `NpcPursuitOutputMixin280`; `VarActionsSubstituteMixin457` < `TeleportActionsMixin424`; `TeleportWiringMixin424` < `CreateBlockWiringMixin461` < `VarGraphIoMixin453`; `VarExecutionNpcMixin453` < `BlueLineNpcMixin459` < `GuideRange450Mixin`.
  - `client[]`: `NpcDropdownFirst333` строго первый; `GraphHover448Mixin` строго последний; `VarDataMenuMixin453` < `CreateBlockMenuMixin461`; `CreateBlockGraphUiMixin461` < `VarDataGraphUi453Mixin`; `CreateBlockInspectorMixin461` < `GraphClickDragMixin453`.
- **Zero-lambda / Zero-invokedynamic / Zero-`$`**: проверяется отсутствие синтетических лямбд в `57` миксинах (`ZERO_LAMBDA_461`), отсутствие `invokedynamic` в `28` критических классах (`NO_INDY_461`) и запрет `$` / не-`@Mixin` классов в пакете миксинов.
- **Локализация и маркеры**:
  - полный паритет ключей `ru_ru.json` == `en_us.json`;
  - автоматический поиск всех строк `gui.settledlands.*` / `message.settledlands.*` во всех `.class` файлах мода (ни одного битого ключа локализации);
  - запрет утечки технических терминов вроде `"UE5"` в локализацию;
  - проверка наличия защитных маркеров от `|`-сдвига в `VarExecutionBlockMixin453`, `VarExecutionNpcMixin453`, `VarActionsSubstituteMixin457`.

### Уровень 5 — Сквозные JVM Runtime-пробы (`Probe450`, `Probe452`, `Probe455`, `Probe457`, `Probe459/460`, `Probe461`)
Реальный запуск скомпилированного кода **напрямую из байтов итогового `.jar`** (под `jdk4py` Java 21) с живыми тестовыми двойниками (`BuiltInRegistries.BLOCK/ITEM`, `TestServerLevel` с картой блоков/высотой мира/загрузкой чанков/`destroyBlock`, `TestServer`, `TestServerPlayer`, `TestGuideNpc` через `Unsafe`, `DimensionDataStorage`, `TestGuiGraphics` + `PoseStack` + `Screen` + `EditBox` + `Button`):
- На Build 461 суммарно выполняется **874 автоматических проверки**:
  - `BUILD450`: `642` (диапазоны, триалы, 3D-каталог мобов, инпуты)
  - `BUILD452`: `45` (условные пулы лута/мобов)
  - `BUILD455`: `12` (скроллируемое описание инспектора)
  - `BUILD457/458`: `70` (каталог переменных, формулы, UI)
  - `BUILD459/460`: `40` (`SLGRAPH318`, синяя адресация, сохранение `varInputNode` при `Node.copy()` / clipboard / common merge)
  - `BUILD461`: `65` (`tv461:` строковые переменные, `bm=auto|capture|owner`, `MASK461`, `CreateBlock` replace/keep/destroy, `[prop=val]`, кросс-измерения, `~`-якоря на сущность с синим проводом и поиск владеющего графа, защита `|`-переменных, границы высоты и выгруженных чанков, `BlockMenu363` `11+4/15..17`, `CreateBlockCard461` на `z=600.0`, `CreateBlockInspector461`, `CreateBlockPickerScreen461.init/render`).

### Уровень 6 — Дополнительные проверки при затрагивании смежных подсистем
Прогоняются релевантные профильные чекеры (`common_dialogue_check.py`, `common_graph_check.py`, `block_trigger_check.py`, `pursuit_check.py`, `dropdown_check.py`, `door_graph_check.py`, `blue_wire_check.py`, `self_link_check.py`), если менялись соответствующие узлы/меню/проводка.

---

## 3. Почему работа идёт быстро и эффективно (главные практики)

1. **Никогда не гадать вслепую — сразу проверять байткод через `tools/disasm.py`**  
   Вместо перебора версий:
   ```bash
   /tmp/venv/bin/python3 tools/disasm.py <base.jar> --class dev/settledlands/npc/GuideDialogue.class --method tickGraphCheckNodes
   ```
   За 1 команду видно точные сигнатуры, приватность, поля, локальные переменные и реальные `invoke*`-цели для `@Redirect`/`@Inject`. *(Важно: ключ `--class` требует суффикс `.class`.)*
2. **Параллельный аудит всех точек интеграции до написания кода**  
   Перед добавлением новой фичи (как `CreateBlockNode461`) за 1–2 батча вычитываются все связанные места: сериализация (`NpcDialogueGraph`, `NpcGraphClipboard318`, `NpcCommonDialogue335`), проводка (`VarNodeEntityInputMixin453`, `VarDataNode453`, `VarValueSourceBridgeMixin453`, `WireHover453`, `PursuitGraphNode272`), исполнение (`GuideDialogue`, `ActionSequence`, `BlockTrigger351`, `NpcActions`), UI (`BlockMenu363`, `GraphCardDesc448`, `GraphTooltips448`, `GraphRangeUi450`).
3. **Каждый пойманный баг сразу превращается в постоянную автоматическую проверку**  
   - Упала бы коллизия `@Redirect` в игре → в `build461_check.py` добавлен глобальный скан всех `184` миксинов JAR.
   - Потерялся бы `varInputNode` при `Node.copy()` → в `build460_check` добавлена проверка раундтрипа.
   - Переменная с `|` сдвигала бы поля `trigger:createblock:` → добавлены защиты в 3 миксинах + байткод-проверка маркеров + runtime-тест в `Probe461`.
4. **Единая чистая точка сборки + мгновенный регрессионный прогон**  
   - Пересборка с нуля от неизменной базы `build452` занимает ~2–3 секунды и полностью исключает «грязный» байткод от предыдущих патчей.
   - Полный цикл `verify_jar` + `mixin_clash_check` + `invoke_kind_check` + `build461_check` (`874` живые JVM-пробы по всем фичам 450–461) проходит ~10 секунд, позволяя отловить регрессии, битые ссылки и UI-сдвиги задолго до ручного теста в Minecraft.
5. **Чистая гигиена репозитория и предсказуемость**  
   - Никаких лишних временных папок в Git (`google_drive/`, `out461/`, `__pycache__/`).
   - Полные `Source.zip` с детерминированным временем `(1980, 1, 1)` для воспроизводимости.
   - Постоянный коммит и пуш в активную ветку.
   - Полная хронология недавних сборок зафиксирована в `README-Build459-RU.md`, `README-Build460-RU.md`, `README-Build461-RU.md` (а ранняя история 168–295 — в `AI-GUIDE-SettledLands.md` и `SESSION-STATE.md`).

---

## 4. Критические уроки и «грабли» (не повторять!)

- **`Block.asItem()` в стабах**: в `build303-src/api5-src/net/minecraft/world/level/ItemLike.java` интерфейс `ItemLike` пустой (маркер), поэтому в `stubs461-src/.../Block.java` нельзя ставить `@Override` на `asItem()`.
- **`super.init()` в `Screen` и `BuiltInRegistries.BLOCK.containsKey`**: дают новые внешние вызовы в `verify_jar` Gate 3 (`api_new > 0`) → использовать `this.clearWidgets()` и `BuiltInRegistries.BLOCK.getKey(block).equals(rl)`.
- **Касты к базовым типам MC**: для `invoke_kind_check.py` вызовы на `LocalPlayer` (`getInventory()`) и `ServerLevel` (`setBlock(...)`) при необходимости кастить к `(Player)` / `(Level)`, как в `base_jar`.
- **Захват сущности через `VarScopeStore453.recordCapturedEntity(...)`**: молча игнорируется, если не открыт `VarScopeStore453.pushCaptureFrame()` / `popCaptureFrame()`; а для `CreateBlockActions461.executeFull` при вызове вне `TextVarContext`/`NpcResolveFrame`/`BlockWalkFrame` нужен fallback-поиск владеющего графа у `GuideNpc` (`findOwningGraph`).
- **Защита `%var%` от преждевременной подстановки**: `VarExecutionNpcMixin453`, `VarExecutionBlockMixin453` и `VarActionsSubstituteMixin457` обязаны пропускать сырую строку `CreateBlock` (`isCreateBlockAction` / `isStrippedCreateBlockAction` / `!CreateBlockNode461.isCreateBlockNode(node)`), чтобы `CreateBlockActions461` сначала разобрал поля по `|`, а затем подставил `%var%` уже внутрь каждого поля отдельно.
- **Наследственные устаревшие скрипты в `tools/`**:
  - Часть старых автономных скриптов (`build450_check.py`..`build459_check.py` в main-режиме, `teleport_check.py`) проверяет старую версию или старое число строк меню (`20` вместо `21` в `NPC_MENU_ITEMS`, либо без `BlockMenu363` + `CreateBlock`); часть (`wire_points_check.py`, `card_sockets_check.py`, `clipboard_check.py`, `chest_graph_check.py`) не подтягивает расширенные стабы (`IBlockEntityExtension`, `nbt.Tag`).
  - Авторитетный сквозной прогон начиная с 461-й сборки: `verify_jar.py` + `mixin_clash_check.py` + `invoke_kind_check.py` + `tools/build461_check.py` (он сам вызывает `run_probe*` для 450, 452, 455, 457/458, 459/460 и 461).

---

## 5. Текущее состояние проекта (Handoff для нового чата)

- **Ветка Git**: `arena/861a21e8-mod` (коммит `52848cb05bcd6d6d701f5b2a3e689618132b6c72`, чистый рабочий каталог).
- **Последняя собранная и доставленная сборка**: **Build 461** (`0.8.0-build461-string-vars-and-create-block`).
  - JAR: `settledlands-0.8.0-build461-string-vars-and-create-block.jar` (`4 621 514` Б, `898` записей, `843` класса)
  - SHA-256: `c369612cdb8e860851f908987e5d991113a934f5155c08d0f47f3cf39c9af62d`
  - Source ZIP: `SettledLands-Build461-StringVarsAndCreateBlock-Source.zip` (`5 705 420` Б, `970` файлов)
  - Описание: `README-Build461-RU.md`
  - Папка Google Drive: `0AB-al7DFuWhEUk9PVA` (JAR ID `1LUcLHrJxldT-QS7ZmtZbDTAQAUQCvQ0w`, Source ZIP ID `1rLpzZvNLqk7Nrjyje7vpjLWIQiRSx95S`, README ID `1PXbJBLGnvXKjpvEjCNWLgjctzPvBp28S`).
- **Что нового уже в Build 461 (и должно сохраняться во всех будущих сборках)**:
  1. Строковые/шаблонные переменные (`tv461:...` в `Node.text`, каталог переменных мира, сравнения `==`/`!=`, разблокированные текстовые поля `GraphRangeUi450`).
  2. Синий вход с режимом `bm=auto|capture|owner` (`MASK461`) + захват цели из `Check`, `Damage`, `DoorSignal388.hack`, `DoorSignal398.open`, `ChestGraph396`, `TrialGraph446`.
  3. Сквозной узел `CreateBlockNode461` (`trigger:createblock:<blockSpec>|<dim>|<rx>|<ry>|<rz>|<mode>`) во всех 6 графах (`NPC` row `20`, `BlockMenu363` row `13`), визуальный каталог блоков `CreateBlockPickerScreen461`, состояния `[prop=val]`, `replace`/`keep`/`destroy`, `~` + синий якорь, защита `|` в `%var%`, автономный `BlockTrigger351.actServerOnly`.

### Быстрый старт песочницы в новом чате
```bash
git status && git log -n 3 --oneline
# Если /tmp/venv отсутствует (новый контейнер):
python3 -m venv /tmp/venv && /tmp/venv/bin/pip -q install jdk4py

# Проверка текущей сборки Build 461:
/tmp/venv/bin/python3 tools/verify_jar.py settledlands-0.8.0-build461-string-vars-and-create-block.jar \
  --expect-version 0.8.0-build461-string-vars-and-create-block \
  --base settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar
/tmp/venv/bin/python3 tools/mixin_clash_check.py settledlands-0.8.0-build461-string-vars-and-create-block.jar
/tmp/venv/bin/python3 tools/invoke_kind_check.py settledlands-0.8.0-build461-string-vars-and-create-block.jar \
  --base settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar
/tmp/venv/bin/python3 tools/build461_check.py settledlands-0.8.0-build461-string-vars-and-create-block.jar
```

При создании **Build 462+**:
- Скопировать `tools/patch_build461.py` → `tools/patch_build462.py` и `tools/build461_check.py` → `tools/build462_check.py` (базой по-прежнему оставлять `settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar`!).
- Добавить в `patch_build462.py` новые/изменённые исходники, маркеры и ключи локализации (`ru_ru` + `en_us`).
- Расширить `Probe462` проверками новой фичи/фикса, не теряя все `874` унаследованные пробы Build 450–461.
- Собрать JAR + Source ZIP + `README-Build462-RU.md`, прогнать все гейты, закоммитить в рабочую ветку, показать JAR через `present_file` и загрузить 3 файла на Google Drive в папку `0AB-al7DFuWhEUk9PVA`.

---

## 6. Готовый промпт для переноса в новый диалог

Можно просто скопировать и вставить в первое сообщение нового чата:

> Продолжаем работу над модом **Settled Lands** (`Minecraft 1.21.1 / NeoForge`) в этом репозитории.  
> Перед началом обязательно прочитай:  
> 1) `README-AI-MODDING-GUIDE-Build461.md` (полный гайд по сборке, проверкам, правилам миксинов и текущему состоянию проекта),  
> 2) `README-Build461-RU.md` (что сделано в последней актуальной сборке **Build 461**),  
> 3) `tools/patch_build461.py` и `tools/build461_check.py`.  
>  
> Базовый JAR для патчера — `settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar`, текущая актуальная версия — `settledlands-0.8.0-build461-string-vars-and-create-block.jar`.  
> Все новые сборки строй по этому же конвейеру: тонкие `@Mixin` без лямбд/invokedynamic/`$` + helper-классы + полная проверка `verify_jar`, `mixin_clash_check`, `invoke_kind_check`, проверка отсутствия дублей `@Redirect` и прогон сквозных `Probe*` тестов, с доставкой JAR + `*-Source.zip` + `README-Build*-RU.md` (Git push + Google Drive `0AB-al7DFuWhEUk9PVA` + `present_file`).  
>  
> Вот новая задача / баг-репорт для следующей сборки: **[опишите задачу]**.
