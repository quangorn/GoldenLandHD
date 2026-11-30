# REFERENCE.md — внешние источники

Не часть проекта, но полезно для разбора форматов и истории движка.

## Форматы файлов серии «Златогорье»

- **DarkContact/GoldenLandEditor** — редактор уровней «Златогорье 2 / Холодные
  небеса» (C++, SDL3/ImGui, 2025–2026, сборки в Releases):
  `https://github.com/DarkContact/GoldenLandEditor`.
  **Это тот самый «репозиторий с распаковщиком ресурсов»**: парсеры
  `src/parsers/` — `CSX_Parser.cpp` (спрайты), `PAD_Parser.cpp` (анимации
  персонажей), `MDF_Parser.cpp`, `LVL_Parser.cpp`, `SEF_Parser.cpp`,
  `SDB_Parser.cpp`, `CS_Parser.cpp`; просмотрщики в `src/windows/`.
  Сверено с `tools/csx/csx.py`: структура `.csx` (colorCount, палитра, w/h,
  построчные смещения, RLE `0x6B/0x69/0x6A/0x6C`) совпадает; `0x69` —
  прозрачный пиксель (подтверждено `bar_ap.csx`: 22k «дырок», ключ не
  используется).
- **CTPAX-X / GoldenLand (Златогорье 2) tools v1.1** — `.PAK unpacker` и
  `.CSX to .TGA converter` с исходниками на C (2014):
  `https://www.ctpax-x.org/index.php?goto=files&down=136` (и зеркало `show=136`).
- **AlexKimov/goldenland-file-formats** — инструменты для
  форматов игр серии Златогорье (C++, MIT-подобная практика, июль 2026).
  **Златогорье 1 (Heath)**, не наша сборка: `.nrm`, `.idt/.itd`, `.map`; `.pak`
  и `.csx` там нет. Что есть:
  - спецификации для 010 Editor: `formats/010editor/IDT.bt`, `MAP.bt`, `NRM.bt`;
  - плагин GIMP `plugins/gimp/itd.py` — импорт изображений `.itd`;
  - плагины Tiled (`plugins/Tiled/extensions/*.mjs`) — карты, тайлсеты, bmp;
  - Noesis (`plugins/noesis/fmt_heath_itd.py`, `fmt_heath_nrm.py`) и quickbms
    (`unpack_nrm.bms`);
  - плагины Godot (`plugins/godot/addon/*.gd`);
  - **`tools/heath_wrapper_dll/`** — обёртка DirectDraw на C++ для «Мистических
    земель» / Heath: `DirectDrawWrapper.cpp`, `D3D9Renderer.cpp`, хуки
    IAT/inline, keyboard/mouse, window manager, settings. Прямой референс
    архитектуры, если понадобится своя обёртка вместо DDrawCompat.

Пригодится: `.idt/.itd` и `.nrm` — форматы соседней игры той же серии, могут
встретиться в `engineres.pak`; плагин Tiled — для карт `levels.pak`.

Важно: репозиторий про **Златогорье 1** (Heath) — архивы `.nrm`, предметы
`.idt/.itd`, карты `.map`. Нашей сборки он не покрывает: `.pak` у нас свой
(`tools/pak/pak.py`), спрайтов `.csx` там нет вообще
(`docs/OBSERVATIONS_SPRITES.md`).

## Обёртки DirectDraw

- **DDrawCompat** — https://github.com/narzoul/DDrawCompat (используется сейчас,
  v0.7.0). Конфигурация: `wiki/Configuration`.
- **dxwrapper** — https://github.com/elishacloud/dxwrapper (пробовали, откат).
- **dgVoodoo 2** — альтернатива, не пробовали.

## Движок

- AGE Engine (Burut CT) — тот же скриптовый язык и паки, что в «Приключениях
  Трубадура» / других играх Burut. `BurutPak.exe` (Alexey Khoshenko, 2003–2014)
  лежит в `data/` установки.
