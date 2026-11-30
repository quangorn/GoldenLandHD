# TOOLS.md — инвентарь инструментов

Все скрипты — stdlib Python 3.11+, запуск из корня репозитория.

## Что запускаемо

| инструмент | что делает | пишет? |
|---|---|---|
| `tools/check_state.py` | проверка установки по манифесту, классы `docs/VERIFY.md` | нет |
| `tools/base/make_manifest.py` | манифест size+crc32 из архива (`7z l -slt`) | `release/manifest.json` |
| `tools/exe/patch.py` | якорные патчи `client.dll`: status/check/apply/revert | только с `--install` |
| `tools/pak/pak.py` | list/extract/cat/verify/build паков | по `build`/`extract` |
| `tools/csx/csx.py` | спрайты `.csx`: info/png/dump (PNG) /check | по `png`/`dump` |
| `tools/csx/dump_png.py` | выгрузка `.csx` в PNG (levels → папки уровней) | по `dump` |
| `tools/csx/layer_inject.py` | подмена `layer.jpg` в `levels.pak` (`assets.levels_hd`) | по сборке |
| `tools/csx/jpeg_quality.py` | замер JPEG: размер/PSNR/SSIM/эквивалент IJG | нет |
| `tools/frida/gl_load.js` | `game_load 0` изнутри процесса | память процесса |
| `tools/frida/gl_input.js` | виртуальное устройство ввода: хук `IDirectInputDevice::GetDeviceState`, инжект кликов через блок в памяти | память процесса |
| `tools/measure/run_game.ps1` | старт игры, pid/hwnd, выравнивание окна до полного экрана | — |
| `tools/measure/shoot.py` | один прогон целиком: старт, окно, `game_load 0` (Frida), снимки в заданные секунды, закрытие в любом случае | png |
| `tools/measure/force_window.ps1` | держит окно `GX-Class` в 3840×2160 (окно borderless меньше кадра) | окно |
| `tools/measure/snap_screen.ps1` | DPI-aware снимок окна (полный кадр) | png |
| `tools/measure/window_info.ps1` | метрики окна: rect/client, рабочий стол, стиль | — |
| `tools/measure/input.ps1` | ввод: скан-коды клавиш, движение и клики мышью | — |
| `tools/measure/snap_greenshot.ps1` | снимок через Greenshot (резервный путь) | png |
| `tools/measure/flask_bbox.ps1` | положение красной колбы на снимке (сравнение раскладки) | — |
| `tools/measure/png_diff.ps1` | пиксельное сравнение двух снимков в области HUD | — |
| `tools/measure/windows_list.ps1` | окна процесса игры: класс, заголовок, прямоугольник | — |
| `tools/measure/kill_game.ps1` | закрыть игру | — |

## Внешние зависимости

- `7z` (Windows 7-Zip или cygwin p7zip) — манифест и восстановление.
- Greenshot с горячей клавишей PrintScreen → файл без диалога.
- REA MCP (Ghidra-провайдер) — статика и Frida attach.
- `BurutPak.exe` — необязателен: `tools/pak/pak.py` собирает паки сам.

## REA / Ghidra

- Провайдер: Ghidra. Цель: `client.dll` (sha оригинала `fbf213b4…`,
  патченного `3a6ecd9f…`). Декомпиляция, `xrefs`, `search_bytes`,
  `procedure_pseudo_code`, `procedure_assembly`.
- `search_bytes` возвращает `file_offset` — **использовать его**, а не
  пересчитывать VA (см. `docs/PITFALLS.md`, `.data1`).

## Frida через REA

- Только `attach` (spawn оставляет процесс paused, `Process.resume` в обёртке
  нет).
- Нет `toNumber`, нет `setTimeout`; `Memory.scan` — объектом
  `{onMatch, onComplete}`; `Interceptor.attach` падает на blitter-слотах
  (`base+0x37d58`) и некоторых call-site — хукать функции-владельцы.
- Страницы кода readonly: перед записью `Memory.protect(addr, 0x1000, "rwx")`.
- Захват сообщений: `start_frida_session {capture_limits:…}` +
  `load_frida_script` + `frida_session_status {detail:"complete"}`.

## Ключевые адреса (base = `0x12000000`)

| что | адрес |
|---|---|
| девайс `DAT_1210fd04` | `+0x10fd04`; w `+0x46b8`, h `+0x46bc`, shiftX `+0x475c`, shiftY `+0x4760` |
| cvar `r_resolution` | объект `+0x106c04`, значение `+0x8c` |
| исполнитель команд | `*(base+0x1112f0)+0x94`, vtable `+0x10` |
| UI-менеджер | `+0x110efc` |
| создание окна | `FUN_120c9cc0` |
| resizing девайса | `FUN_120ca75c` |
| общий blit | `FUN_12015d38` (обёртка `FUN_12021880`) |
| stretch-blit | `FUN_12015348` |
| ряд HUD | `FUN_12054f68`, колбы `FUN_12055c68` |

Все адреса — из сессии 13.11.2026; проверять по `--status` и снимкам.
