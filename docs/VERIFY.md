# VERIFY.md — модель проверки установки

Единая точка — `tools/check_state.py`, **только чтение**. Сравнивает установку
с `release/manifest.json` (48 файлов чистого набора, size+crc32) и
классифицирует каждый файл. Ничего не исправляет: печатает расхождение и
готовую команду восстановления из архива.

## Ярусы

| флаг | что проверяется |
|---|---|
| `--quick` | `*.exe`, `*.dll` — то, что грузит движок (быстрый CI) |
| (по умолчанию) | все файлы манифеста + лишние файлы в установке |
| `--untouched` | то же, но информационные классы печатаются списком |
| `--verbose` | каждый классифицированный файл |
| `--json` | машинный отчёт |

## Классы

| класс | значение | провал? |
|---|---|---|
| `OK` | size и crc32 совпали | нет |
| `PATCHED` | файл из `allowlist.patched`, sha256 равен эталону канонной сборки | нет |
| `MUTABLE` | путь в `mutable` (игра/установщик пишут сами: ini, сейвы, логи) | нет |
| `KNOWN_DRIFT` | путь в `known_drift`, печатается пояснение | нет |
| `MISSING_ALLOWED` | файла нет, путь в `missing_allowed` | нет |
| `EXTRA_ALLOWED` | файл есть, в манифесте его нет, путь в `extra_allowed` | нет |
| `MISSING` | файла нет, не разрешён | **да** |
| `CHANGED` | crc32/sha256 другой и файл не patched/mutable/drift | **да** |
| `EXTRA` | лишний файл, не разрешён | **да** |

Код возврата: 0 — расхождений нет, 1 — есть `MISSING`/`CHANGED`/`EXTRA`.

## `release/allowlist.json`

- `patched` — файлы, которые меняем мы: `client.dll` → sha256 канонной сборки
  (сейчас `3a6ecd9f…`, см. `docs/STATE.md`). Любой другой хэш = `CHANGED`.
- `mutable` — `GoldenLand.ini`, `DDrawCompat-GoldenLand.ini`, `saves/*`, `*.log`.
- `known_drift` — задокументированные расхождения, которые не считаем ошибкой
  (`data/scripts.pak` — пересобран с неэффективной правкой скрипта).
- `extra_allowed` — бэкапы (`*.bak`), `scripts.update.4.pak` (вывод
  `Z2FontScaler`), папки отката обёрток, `0x60` (случайный PNG), `*.log`.
- `missing_allowed` — сейчас пусто.

Шаблоны — `fnmatch` (Python): `*` захватывает и `/`.

## Манифест

`release/manifest.json` собирается из архива `game.pristine_archive` **без
распаковки**: `7z l -slt` отдаёт size+crc32 каждого файла.

```
python3 tools/base/make_manifest.py          # перезаписать манифест
python3 tools/base/make_manifest.py --print  # посмотреть, не записывая
```

Поля: `schema`, `title`, `version`, `source` (только имя архива, без личных
путей), `files_count`, `total_size`, `files` — `путь -> {size, crc32}`.

## Патчи проверяются отдельно

`python3 tools/exe/patch.py --check` — rc 0, только когда все сайты из
`release/patches/*.json` стоят в состоянии `new`. Это независимая от чекера
проверка: она не доверяет хэшу, а смотрит на байты в якорях.

## Восстановление

Чекер печатает `7z x "<архив>" "1GL/<путь>" -o"<install>" -y`. Для отката
патчей — `python3 tools/exe/patch.py --revert-all --install` (игра закрыта) или
`client.dll.bak` из установки.
