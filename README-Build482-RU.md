# Settled Lands 0.8.0 — Build 482: Trial Spawner завершает обычный spawn-lifecycle

**Дата:** 1 декабря 2026  
**База:** build 481 (`settledlands-0.8.0-build481-relative-cutscenes`)  
**Спавнер:** Trial Tuner `trialtuner:trial_spawner`, v8.1  
**Minecraft:** 1.21.1 · NeoForge 21.1.233

## Проблема

Мобы, которых создаёт Trial Spawner, появлялись без агра на игрока при установленном **Hackers 'n Slashers**. Особенно заметно это было на Trial Spawner, граф которого мы редактировали.

## Что нашёл

В байткоде Trial Tuner v8.1 (`TrialSpawnerBlockEntity.spawnOne`) моб создаётся через `EntityType.create`, получает позицию и сразу добавляется через `ServerLevel.addFreshEntity`. Вызова `Mob.finalizeSpawn` между созданием и добавлением нет. Это отличается от обычного спавнерного lifecycle: моб пропускает ванильную финализацию с причиной появления `TRIAL_SPAWNER`, на которую могут опираться другие моды при настройке mob/AI.

Это — точечный диагноз по коду, не результат проверки в игре. Поэтому сборка **не назначает игрока целью напрямую**: скрытность и выбор цели остаются за HnS и штатным ИИ.

## Исправление

В `TrialSpawnerSpawn482` добавлена финализация моба с `MobSpawnType.TRIAL_SPAWNER`:

* основной успешный путь Trial Tuner — через redirect на `Mob.setPersistenceRequired`, до добавления моба и применения зловещих черт;
* запасной путь Build 479 для замурованного спавнера — тоже до добавления моба.

Вызовы Minecraft API разрешаются рефлексивно, поэтому внешних API-ссылок в bytecode не добавлено. Выбранный тип моба, таблица/вес волны, бюджет, участники волны и механика выбора цели не меняются. Если финализацию не удастся вызвать, моб всё равно добавляется в волну, а причина попадёт в лог.

## Проверки

* `verify_jar` — PASS (958 записей, 902 класса).
* `check_mixin_class --base build481` — OK, 195 mixin-классов, новых внешних API: **0**.
* `invoke_kind_check --base build481` — OK, 7983 цели вызова, исключений нет.
* `mixin_clash_check` — OK.
* `build482_check` — `BUILD482_OK=true checks=18`: проверен байткод Trial Tuner v8.1, основной и запасной пути, spawn reason `TRIAL_SPAWNER`; отрицательный контроль на 481 подтвердил, что там фикса нет.

**В игре ещё не проверено.** После установки проверьте именно активный Trial Spawner с HnS: новая волна должна выбирать игрока согласно обычным правилам зрения/скрытности HnS и атаковать его. Если цель всё ещё не выбирается, пришлите `latest.log` после спавна и ID одного моба из пула — не буду маскировать оставшийся дефект принудительным target.

## Артефакты

* JAR: `settledlands-0.8.0-build482-trial-spawn-finalize.jar`
* Исходники/проверки: `SettledLands-Build482-TrialSpawnFinalize-Source.zip`
* SHA-256 см. в `SHA256SUMS-build482.txt`.

## Сборка и проверка

```bash
JAVA_HOME=/tmp/venv/lib/python3.11/site-packages/jdk4py/java-runtime \
  /tmp/venv/bin/python tools/patch_build482.py \
  settledlands-0.8.0-build452-conditional-pools-and-clean-catalog.jar \
  --out . --classes /tmp/out482

python3 tools/verify_jar.py \
  settledlands-0.8.0-build482-trial-spawn-finalize.jar \
  --expect-version 0.8.0-build482-trial-spawn-finalize \
  --base settledlands-0.8.0-build481-relative-cutscenes.jar

python3 tools/build482_check.py settledlands-0.8.0-build482-trial-spawn-finalize.jar
```
