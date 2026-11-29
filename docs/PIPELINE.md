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

```
powershell -NoProfile -File tools/measure/run_game.ps1 -GameDir "<install>"
#   -> pid, окно выровнено до 3840x2160 (без этого низ кадра за экраном)

# Frida attach (REA MCP):
#   start_frida_session {mode:"attach", pid, device_id:"local"}
#   load_frida_script {source_kind:"file", path:"tools/frida/gl_load.js"}
#   -> {w:1920, h:1080, load:0}

powershell -NoProfile -File tools/measure/snap_screen.ps1 -OutFile "shots/x.png"
powershell -NoProfile -File tools/measure/input.ps1 -Scan 01        # ESC (меню)
powershell -NoProfile -File tools/measure/input.ps1 -Click 1500,1250
powershell -NoProfile -File tools/measure/window_info.ps1
powershell -NoProfile -File tools/measure/kill_game.ps1
```

Клавиши работают только скан-кодами (`-Scan <hex>`); клики мышью до движка не
доходят (`docs/PITFALLS.md`).

## 6. Сверка кадра

Смотреть глазами/глазами модели: положение ряда колб относительно нижней
панели, отсутствие полос и растяжения, артефакты скинов. Скриншоты — рабочий
материал (`shots/`, не коммитится).
