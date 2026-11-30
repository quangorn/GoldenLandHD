# PIPELINE.md — канонические команды

Все команды — из корня репозитория, `PYTHONDONTWRITEBYTECODE=1`.
Запись в игру — только с явным флагом и только при закрытой игре.

## 0. Конфиг и проверка

```
cp config.example.toml config.toml      # один раз, личные пути
python3 -c "import paths; paths.validate_required()"
python3 tools/check_state.py            # rc 0 — установка в каноне
python3 tools/exe/patch.py --check      # rc 0 — все якоря на месте
```

## 1. Манифест (после смены бэкапа/сборки игры)

```
python3 tools/base/make_manifest.py     # release/manifest.json из архива
```

## 2. Патчи `client.dll`

```
python3 tools/exe/patch.py --status
python3 tools/exe/patch.py --apply-all --install
python3 tools/exe/patch.py --revert-all --install
python3 tools/exe/patch.py --apply ratio_16_9 --install --file <копия>
```

Перед записью закрыть игру (`tools/measure/kill_game.ps1`) — она держит dll.
Проверка после записи: `--status` (все `APPLIED`) и `check_state.py` (`PATCHED`).

## 3. Скрипты без пересборки `scripts.pak`

```
mkdir -p cache/pak/scripts/ui
# правим cache/pak/scripts/ui/gpanel_new.scr
python3 tools/pak/pak.py build data/scripts.update.5.pak --root cache/pak \
        cache/pak/scripts/ui/gpanel_new.scr --stored
# положить в <install>/data/ (игра закрыта), запустить, снять кадр
```

`scripts.update.N.pak` перекрывает `scripts.pak`; N — следующий свободный.
Проверка содержимого: `python3 tools/pak/pak.py cat <pak> 'scripts\ui\gpanel_new.scr'`.

## 4. Шрифты

```
<install>/Z2FontScaler.exe            # утилита сборки; пишет data/scripts.update.4.pak
python3 tools/pak/pak.py cat <install>/data/scripts.update.4.pak 'scripts\fonts.scr' | head -3
```

Ожидаемый признак: первая строка `//Scale=NN`, размеры шрифтов пропорционально
уменьшены. Откат — удалить `scripts.update.4.pak`.

## 5. Прогон игры и снимок

Один прогон целиком (старт → окно → `game_load 0` → снимки → закрытие; игра
гарантированно закрывается, даже при ошибке):

```
python3 tools/measure/shoot.py --shots 5,15 --out-dir shots --prefix test
python3 tools/measure/shoot.py --game-dir <копия игры> --shots 5   # эксперимент на копии
#   -> started pid=…, surface: 1920x1080 load=0, saved …png, game closed
```

По шагам (если нужен ручной контроль):

```
powershell -NoProfile -File tools/measure/run_game.ps1 -GameDir "<install>"
#   -> pid, окно выровнено до 3840x2160 (без этого низ кадра за экраном)

# Frida attach (REA MCP):
#   start_frida_session {mode:"attach", pid, device_id:"local"}
#   load_frida_script {source_kind:"file", path:"tools/frida/gl_load.js"}
#   -> {w:1920, h:1080, load:0}   (вызов идёт с ABI thiscall, иначе «system error»)

powershell -NoProfile -File tools/measure/snap_screen.ps1 -OutFile "shots/x.png"
powershell -NoProfile -File tools/measure/input.ps1 -Scan 01        # ESC (меню)
powershell -NoProfile -File tools/measure/input.ps1 -Click 1500,1250
powershell -NoProfile -File tools/measure/window_info.ps1
powershell -NoProfile -File tools/measure/kill_game.ps1
```

Клавиши работают только скан-кодами (`-Scan <hex>`); клики мышью до движка не
доходят — нажатия инжектятся хуком DirectInput (`tools/frida/gl_input.js`,
`docs/PITFALLS.md`).

## 6. Клики в игре (инжект через DirectInput)

```
# 1) загрузить виртуальное устройство, забрать адрес управляющего блока
tools/frida/gl_input.js  ->  {ctl: "0x....", vtable: "...", getDeviceState: "..."}

# 2) навести системный курсор на нужную кнопку
powershell -File tools/measure/input.ps1 -Move 1920,1490

# 3) клик: ++ счётчика команд в блоке (3 кадра удержания ЛКМ)
var ctl = ptr("0x...."); ctl.add(20).writeU32(ctl.add(20).readU32() + 1);

# держать кнопку / двигать мышью:
ctl.writeU32(1)   # ЛКМ вниз; ctl.writeU32(0) — отпустить
ctl.add(12).writeS32(5)  # дельта X на кадр
```

Поля блока: `+0` ЛКМ, `+4` ПКМ, `+8` СКМ, `+12/+16` дельты X/Y, `+20` счётчик
одиночных кликов, `+24` счётчик выполненных инжектов.

## 6. Сверка кадра

Смотреть глазами/глазами модели: положение ряда колб относительно нижней
панели, отсутствие полос и растяжения, артефакты скинов. Скриншоты — рабочий
материал (`shots/`, не коммитится).
