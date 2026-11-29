# REFERENCE.md — внешние источники

Не часть проекта, но полезно для разбора форматов и истории движка.

## Форматы файлов серии «Златогорье»

- **https://github.com/AlexKimov/goldenland-file-formats** — инструменты для
  форматов игр серии Златогорье (C++, MIT-подобная практика, июль 2026).
  Что есть в репозитории:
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

## Обёртки DirectDraw

- **DDrawCompat** — https://github.com/narzoul/DDrawCompat (используется сейчас,
  v0.7.0). Конфигурация: `wiki/Configuration`.
- **dxwrapper** — https://github.com/elishacloud/dxwrapper (пробовали, откат).
- **dgVoodoo 2** — альтернатива, не пробовали.

## Движок

- AGE Engine (Burut CT) — тот же скриптовый язык и паки, что в «Приключениях
  Трубадура» / других играх Burut. `BurutPak.exe` (Alexey Khoshenko, 2003–2014)
  лежит в `data/` установки.
