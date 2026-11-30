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
| `csx/csx.py` | спрайты `.csx`: info/png/dump (PNG) /check | есть |
| `csx/encode.py` | кодировщик `.csx` (roundtrip/encode), median-cut 256 | есть |
| `csx/csx2x.c` | 2x Lanczos апскейл `.csx` (C+OpenMP, 24 ядра) | есть |
| `csx/csx2x.exe` | сборка `csx2x.c` (`gcc -O3 -march=native -fopenmp`) | есть |
| `csx/upscale.py` | 2x одного пака/файла через ffmpeg (медленный путь) | есть |
| `csx/upscale_all.py` | 2x всех паков через `csx2x.exe` | есть |
| `csx/dump_png.py` | выгрузка `.csx` пака в PNG (для levels — по папкам уровней) | есть |
| `csx/layer_inject.py` | подмена `bitmaps\layer.jpg` в `levels.pak` из папки `assets.levels_hd` | есть |
| `csx/jpeg_quality.py` | замер качества JPEG: размер/PSNR/SSIM/эквивалент IJG | есть |
| `frida/gl_load.js` | загрузка сейва изнутри процесса (`game_load 0`) | есть |
| `measure/` | запуск игры, снимок через Greenshot, закрытие процесса | есть |
| `fonts/` | сверка `fonts.scr` с выводом `Z2FontScaler.exe`, пересборка update-пака | план |
| `install/` | установщик релиза (конфиги + патчи + update-паки) с бэкапом | план |

Соглашения: пути — forward-slash строки; артефакты распаковки — в `cache/`;
тестовые копии — в `scratch/`; запись в игру — только явным флагом
(`--install`) и только при закрытой игре (она держит `client.dll` и `*.pak`).
