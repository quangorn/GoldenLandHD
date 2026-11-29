# OBSERVATIONS_ENGINE.md — движок, разрешение, рантайм

Факты получены Ghidra-анализом `client.dll` (REA) и Frida-замерами на живом
процессе 13.11.2026. Модуль грузится по базе `0x12000000`.

## Карта образа и пересчёт адресов

| сегмент | VA | файл |
|---|---|---|
| `.text` | `0x12001000`–`0x120f1fff` | file offset = VA − `0x12000000` |
| `.rdata` | `0x120f5000`–`0x120f7fff` | то же |
| `.data` | `0x120f8000`–`0x12121efb` | то же |
| `.data1` | `0x12122000`–`0x12135fff` | file offset = VA − `0x12000000` − **`0x1B000`** |

Грабли пересчёта — `docs/PITFALLS.md`. Практика: брать `file_offset` из
`search_bytes`, а не считать вручную.

## Разрешение

- Один cvar: `r_resolution` (int, default `0x400` = 1024), рядом `r_windowed`.
  Регистрация — `FUN_120022d4`, объект cvar `DAT_12106c04`, значение `+0x8c`.
- Высота **не независима**: `height = round(width × double)`. Множитель лежит в
  `0x12133658` (создание окна, `FUN_120c9cc0`) и `0x12133670` (ресайз девайса,
  `FUN_120ca75c`). В файле там `1.8125` (`0x3FE8000000000000`), в рантайме
  движок пишет **0.75** — жёсткая 4:3.
- Списка режимов в бинаре нет: ни `640x480`, ни `1024x768`, ни `1280/1920`.
- `FUN_120c9cc0` не имеет прямых вызывающих — это колбэк применения cvar
  (создание окна/девайса). Запись `r_resolution` в память значение меняет, но
  поверхность не пересоздаёт: нужен старт процесса или вызов функции.
- Поверхность больше ~2560 по ширине не создаётся: 3200 и 3840 — падение на
  старте (`Client.dll`, site `0x408374ca`). 2560×1920 работает.

## Девайс и blit

- Глобал девайса `DAT_1210fd04`: ширина `+0x46b8`, высота `+0x46bc`,
  сдвиг интерфейса X `+0x475c`, Y `+0x4760`, blitter `+0x4434`
  (vtable-слот `+0x14` = `base+0x37d58`, `Interceptor` его не берёт).
- Общий blit — `FUN_12015d38`, обёртка `FUN_12021880`; stretch-blit —
  `FUN_12015348(surface, x, y, skin, flag)`.
- Класс окна движка — `GX-Class` (`FindWindow` по классу без заголовка
  возвращает 0, нужен `EnumWindows`).
- Импорт `client.dll`: `DDRAW.dll` (`DirectDrawCreateEx`), `WINMM.dll`,
  `Dare.dll` (звук). `GoldenLand.exe` импортирует `DINPUT.dll`
  (`DirectInputCreateEx`) — мышь идёт через DirectInput7, а не Win32-сообщения.

## Cvar-конфиг и заставка

- `GoldenLand.ini` — файл cvar: `r_resolution`, `gv_skip_logo`, `bind …`.
  Читается до инициализации графики, поэтому `r_resolution` работает.
- `gv_skip_logo`: `FUN_1208a6ec` (создание сплэша) начинается с
  `if (*(int *)(DAT_12106ac8 + 0x8c) != 0) return;` — ненулевое значение
  отменяет всю тройку логотипов (`new_logo`, `russobit`, `burut ct`).

## Загрузка сейва без мыши

- Исполнитель команд движка: `*(client.dll+0x1112f0)+0x94`, vtable-слот
  `+0x10`, вызов `(this, "game_load 0", 1)` → 0 при успехе.
  Готовый скрипт — `tools/frida/gl_load.js`.
- В движке есть консоль (`cl_mini_console_lines`), открывается по `` ` ``
  (VK `0x60`), команда `game_load %d` — но из меню консоль не открывалась,
  прямой вызов исполнителя надёжнее.
- Синтетический ввод мыши (`SetCursorPos` + `mouse_event`) движок не видит
  (raw DirectInput); клавиатурные VK-коды проходят.

## Диалоги

- `Choice magic` (выбор магии при загрузке сейва) — настоящее Win32-окно
  класса `#32770`, живёт внутри кадра; закрывается `WM_CLOSE`/`BM_CLICK`.

## Обёртка DirectDraw

- `ddraw.dll` = DDrawCompat v0.7.0: borderless на 3840×2160,
  `ResolutionScale = display(1)`, `DisplayAspectRatio = app`,
  `DisplayFilter = bilinear(40)`, `WinVersionLie = XP(2)`.
- `dxwrapper` пробовали 13.11: DirectDraw/Direct3D7 он конвертирует, но
  `Dinputto8` ломает клики мыши в borderless-окне → откат на DDrawCompat.
