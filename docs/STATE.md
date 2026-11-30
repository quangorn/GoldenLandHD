# STATE.md — состояние проекта и установки

Истина на 2026-11-30. Секции — текущее состояние, не хроника (хроника —
`docs/archive/SESSION_LOG.md`).

## Игра и установка

- «Златогорье 2» / Golden Land, движок AGE (Burut CT). Сборка на диске —
  **ReBuild by Foxx 17.01.26**: NoCD-патченный `GoldenLand.exe`, DDrawCompat
  v0.7.0 как `ddraw.dll`, `Z2FontScaler.exe`, `GoldenLand_Info.txt`.
- Установка: путь задаётся в `config.toml` (`game.install_dir`), здесь и далее
  обозначается `<install>`.
- Бэкап чистого набора: `original.7z`, **48 файлов, 1 216 485 764 байт**
  (манифест: `release/manifest.json`, size+crc32).
- Код: `GoldenLand.exe` (372 736) — загрузчик, `client.dll` (1 331 200,
  20.04.2004) — движок, `server.dll`, `dare.dll` (звук), `ddraw.dll` — прокси.
- Данные: `data/*.pak` (levels 402 МБ, persons 327 МБ, sounds 284 МБ,
  wear 73 МБ, engineres 49 МБ, magic 40 МБ, music 22 МБ, items 4 МБ,
  scripts 3 МБ, sdb 0.5 МБ + `*.update.3.pak`).

## Эталоны SHA-256

| файл | состояние | sha256 |
|---|---|---|
| `client.dll` | оригинал (2004) | `fbf213b4b820e767a529556d0f7e4d29ee2202e7e39c3e49043f49d55dab5c16` |
| `client.dll` | **патченный канон** (16:9 + HUD-ряд `devH−768` + LEA rect + панель без shiftY + кнопки/индикатор боя панели и ряд иконок состояний `devH−768`) | `6982cc00f1b57f7a54cc804f03d5a21c436c8cb677e6099e3d438af2b0a19b33` |
| `data/scripts.pak.bak` | оригинал | `25c2cf44dc3b45b6a1cc5cf0ff768efa9b4b76032fa590bc99018e6daa5aab46` |
| `data/scripts.pak` | оригинал (восстановлен 29.11) | `25c2cf44dc3b45b6a1cc5cf0ff768efa9b4b76032fa590bc99018e6daa5aab46` |
| `data/scripts.update.4.pak` | вывод `Z2FontScaler` (Scale=50) | `ed50d4eef55b8db252c7a72b4837ff0fc73b70f26c50683bcc90957377a1bc3f` |

## Текущие рабочие режимы

- **1920×1080 (канон)**: поверхность 1920×1080 при `r_resolution 1920` и
  патче 9/16; DDrawCompat кладёт её на 3840×2160 целочисленным ×2, без полос
  и без искажения. HUD-ряд (колбы/полосы/золото/опыт) впритык к нижней панели.
- Сдвиг HUD-ряда — **из высоты поверхности** (`row_dynamic`: `devH − 768`),
  а не константа 1080. Проверено при 1920×1080 (совпадает с прежним каноном)
  и 3840×2160 (ряд впритык к панели).
- Кнопки, хот-слоты и индикатор боя нижней панели — тот же сдвиг
  `devH − 768` (`panel_buttons_shiftY`): при 1080 индикатор стоит на
  `y ≈ 1044` (панель от 945), элементы инвентаря (260…446) не сдвигаются.
- 2560×1440 — тоже работает (×1.5 к 4K), проверено до патча ряда.
- 3840×2160 — работает (проверено 30.11: поверхность 3840×2160,
  `game_load 0` → 0, 30+ с в игре; HUD-ряд на месте с `row_dynamic`).
  Прежнее «падение 3840×2160» — ошибка: падали 4:3-поверхности выше экрана
  (3200×2400, 3840×2880) в `client.dll+0x2529d`.
- 1280×720 — 16:9 без полос, но HUD-ряд не рисуется (масштаб UI `h/768` < 1).

## Дрейф установки (что отличается от чистого набора)

| путь | что | класс |
|---|---|---|
| `client.dll` | якорные патчи (`docs/PATCHES.md`; `row_dynamic` замещает `row_y_1080`) | `PATCHED` |
| `GoldenLand.ini` | `r_resolution 1920`, `gv_skip_logo 1` | `MUTABLE` |
| `DDrawCompat-GoldenLand.ini` | `DisplayAspectRatio=app`, `DisplayResolution=3840x2160`, borderless | `MUTABLE` |
| `data/scripts.pak` | восстановлен к оригиналу 29.11 (правка `gpanel_new.scr` +255 снята) | `OK` |
| `data/scripts.update.4.pak` | вывод `Z2FontScaler.exe`, `//Scale=50` | `EXTRA_ALLOWED` |
| `client.dll.bak`, `GoldenLand.ini.bak`, `data/scripts.pak.bak` | бэкапы (`scripts.pak.bak` избыточен: `scripts.pak` уже оригинал, crc32 `c449c736`) | `EXTRA_ALLOWED` |
| `DDrawCompat_backup/`, `dxwrapper_backup/` | откат экспериментов с обёртками | `EXTRA_ALLOWED` |
| `0x60` | PNG-снимок 2194×1234, попал в папку по ошибке | `EXTRA_ALLOWED` |
| `saves/slot0.sav` | сейв пользователя (178 903) | `EXTRA_ALLOWED` |
| `*.log` | логи DDrawCompat | `EXTRA_ALLOWED` |

`python3 tools/check_state.py` → rc 0 при этом состоянии.

## Открытые вопросы

1. Подпись имени цели («Гог укроп…», y≈657 при 1080) осталась в середине
   кадра: рисуется текстовым слоем UI, не blit'ом полосы (`docs/PATCHES.md`).
2. Шрифты: `Z2FontScaler` даёт `scripts.update.4.pak` с половинными размерами;
   при 1920×1080 (×2 к 4K) это компенсирует даунскейл — оценить на глаз.
3. HD-ассеты (скины интерфейса 1024×768 → 2048×1536, курсоры `.ani`,
   текстуры тайлов) не начаты: чёрные «дыры» в меню и правой части нижней
   панели — это неперекрытые области скинов. Разбор графики сделан:
   `docs/OBSERVATIONS_SPRITES.md`, выгрузка — `tools/csx/csx.py`.
4. Инвентарь/лист персонажа рисуется 1024×768 без масштабирования в левом
   верхнем углу (`docs/OBSERVATIONS_UI.md`) — ждёт универсального решения по
   раскладке UI.
5. Клики мышью инжектятся хуком DirectInput (`tools/frida/gl_input.js`) —
   раскладку и кнопки теперь можно проверять автоматически.
6. Сдвиг HUD-ряда считается из высоты поверхности (`row_dynamic`,
   `devH − 768`), поэтому ряд держится у панели при любом размере. Отдельная
   «единая ручка» `ADD EBX, imm8` (`0x1204d5f6`) по-прежнему не нужна.
   `panel_free_shiftY` (панель без shiftY) остаётся в каноне как безвредная
   правка — при `shiftY = 0` раскладка не меняется.
7. Серое окно с крестиком и прокруткой в левом низу — **журнал боя**; в начале
   игры он пуст, это нормально (не дефект).

## Измерительный контур (проверен 2026-11-29)

| шаг | инструмент | результат |
|---|---|---|
| запуск | `tools/measure/run_game.ps1` | pid, окно выровнено до 3840×2160 |
| attach + сейв | REA `start_frida_session` + `tools/frida/gl_load.js` | `game_load 0` → 0, поверхность 1920×1080 |
| снимок | `tools/measure/snap_screen.ps1` | DPI-aware, 3840×2160, полный кадр |
| клавиши | `tools/measure/input.ps1 -Scan 01` | ESC открывает игровое меню |
| клики | `tools/frida/gl_input.js` + `input.ps1 -Move` | инжект ЛКМ работает (закрыт лист персонажа) |
