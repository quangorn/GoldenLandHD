# tools/

Канонические инструменты проекта: `python3 tools/<dir>/<script>.py` из корня
репозитория, `PYTHONDONTWRITEBYTECODE=1`. Только авторский код; личные пути —
только через `config.toml`.

| Каталог / файл | Назначение | Статус |
|---|---|---|
| `check_state.py` | единая read-only проверка установки по `release/manifest.json` | есть |
| `base/make_manifest.py` | манифест (size+crc32) из архива pristine, без распаковки | есть |
| `exe/patch.py` | якорные патчи `client.dll` из `release/patches/*.json`: status/apply/revert, запись только с `--install` | есть |
| `pak/pak.py` | чтение/распаковка/сборка `data/*.pak` (чистый Python, zlib) | есть |
| `frida/gl_load.js` | загрузка сейва изнутри процесса (`game_load 0`) | есть |
| `measure/` | запуск игры, снимок через Greenshot, закрытие процесса | есть |
| `fonts/` | сверка `fonts.scr` с выводом `Z2FontScaler.exe`, пересборка update-пака | план |
| `install/` | установщик релиза (конфиги + патчи + update-паки) с бэкапом | план |

Соглашения: пути — forward-slash строки; артефакты распаковки — в `cache/`;
тестовые копии — в `scratch/`; запись в игру — только явным флагом
(`--install`) и только при закрытой игре (она держит `client.dll` и `*.pak`).
