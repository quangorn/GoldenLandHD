# AGENTS.md — правила работы в этом репозитории

## Что здесь происходит

Проект — HD-модификация игры «Златогорье 2» (Golden Land; движок AGE, Burut CT,
2003; сборка на диске — ReBuild by Foxx 17.01.26). Агент развивает инструменты
и патчи и держит состояние установки проверенным. Перед изменениями читают:
`README.md`, `docs/INDEX.md`, `docs/STATE.md`, `docs/VERIFY.md`,
`docs/PATCHES.md`, `docs/PIPELINE.md`; наблюдения по темам —
`docs/OBSERVATIONS_ENGINE.md`, `docs/OBSERVATIONS_UI.md`,
`docs/OBSERVATIONS_PAK.md`; грабли — `docs/PITFALLS.md`; опровергнутые
утверждения — `docs/CONTRADICTIONS.md`.

## Железные правила

1. **Игра только для чтения.** Установленная игра — единственный экземпляр.
   Запись — только явным флагом проверенных инструментов (`patch.py --install`)
   при закрытой игре. Эксперименты — на копиях в `scratch/`.
2. **Никаких игровых файлов в git.** exe, dll, `.pak`, `.scr`, `.bmp`, `.ttf`,
   `.ani`, сейвы — запрещены в индексе (`.gitignore`). Апскейлы — только в
   приватном архиве `assets.hd_pack`.
3. **Личные пути** — только в `config.toml` (не в git). В `config.example.toml`,
   `paths.py`, инструментах, документации — плейсхолдеры.
4. **Канонические команды** — `python3 tools/<dir>/<script>.py` из корня репо,
   `PYTHONDONTWRITEBYTECODE=1` при всех запусках.
5. **Инструменты — Python 3.11+ (tomllib)**, stdlib. Пути — forward-slash
   строки, пробелы не экранируются; в subprocess пути — одним argv-элементом.
6. **Проверки — read-only.** `check_state.py` и `patch.py --status/--check`
   ничего не исправляют: печатают расхождение и точную команду восстановления.
7. **Патчи `client.dll`** живут в `release/patches/*.json` как якоря
   (file offset + старые байты + новые байты), а не «голыми» адресами; каждый
   патч описан в `docs/PATCHES.md` с проверкой и откатом.
8. **Документация — часть результата.** Факт из игры → `docs/OBSERVATIONS_*`
   или `docs/STATE.md`; грабля → `docs/PITFALLS.md`; опровергнутое → 
   `docs/CONTRADICTIONS.md`.
9. **Запуск игры** для замеров — только с разрешения пользователя (он играет);
   после замеров игру закрывать.

## Проверка перед коммитом

- `python3 -c "import paths; paths.validate_required()"` — конфиг валиден.
- `python3 tools/check_state.py` — rc 0.
- `python3 tools/exe/patch.py --check` — rc 0 (если канон — патченная сборка).
- `git status` — в индексе нет игровых файлов и личных путей.

## Коммиты

- Сообщение — по-русски, кратко: что изменилось и зачем.
- Один коммит — одна законченная мысль (инструмент + документация).
- Состояние проекта синхронизируется в `docs/STATE.md` тем же коммитом.
- Хроника — одна строка на дату в `docs/archive/SESSION_LOG.md`.
