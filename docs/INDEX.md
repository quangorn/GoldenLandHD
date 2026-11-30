# INDEX.md — указатель документации проекта

| что | файл |
|---|---|
| правила работы, проверка перед коммитом | `AGENTS.md` |
| что это за проект и с чего начать | `README.md` |
| состояние установки и проекта (истина на сейчас) | `docs/STATE.md` |
| модель проверки, классы чекера, allowlist | `docs/VERIFY.md` |
| все патчи: `client.dll`, ini, паки, шрифты | `docs/PATCHES.md` |
| канонические команды и порядок прогона | `docs/PIPELINE.md` |
| инвентарь инструментов, REA/Frida-квирки | `docs/TOOLS.md` |
| движок: разрешение, девайс, загрузка сейва, консоль | `docs/OBSERVATIONS_ENGINE.md` |
| UI: раскладка HUD, скины, скрипты, масштаб | `docs/OBSERVATIONS_UI.md` |
| формат `.pak`, приоритет update-паков, `fonts.scr` | `docs/OBSERVATIONS_PAK.md` |
| спрайты `.csx`, картинки в паках, чем распаковать | `docs/OBSERVATIONS_SPRITES.md` |
| грабли (симптом → причина → обход) | `docs/PITFALLS.md` |
| опровергнутые утверждения | `docs/CONTRADICTIONS.md` |
| внешние источники (форматы, обёртки) | `docs/REFERENCE.md` |
| восстановленный контекст сессии 2026-11-13 | `docs/archive/HANDOFF_2026-11-13.md` |
| хроника сессий | `docs/archive/SESSION_LOG.md` |

## Порядок чтения

`AGENTS.md` → `README.md` → `docs/STATE.md` → `docs/VERIFY.md` →
`docs/PATCHES.md` → `docs/PIPELINE.md` → `docs/TOOLS.md` →
`docs/OBSERVATIONS_ENGINE.md` → `docs/OBSERVATIONS_UI.md` →
`docs/OBSERVATIONS_PAK.md` → `docs/OBSERVATIONS_SPRITES.md` → `docs/PITFALLS.md` → `docs/CONTRADICTIONS.md` →
`docs/REFERENCE.md` → `docs/archive/**`.

## Где искать X

| вопрос | где |
|---|---|
| как проверить, что установка цела | `docs/VERIFY.md`, `tools/check_state.py` |
| какие байты правит каждый патч и как откатить | `docs/PATCHES.md`, `release/patches/*.json` |
| почему 16:9 получилось и что сломалось | `docs/OBSERVATIONS_ENGINE.md` |
| почему колбы уезжают и как это починили | `docs/OBSERVATIONS_UI.md` |
| как менять игровые скрипты без пересборки `scripts.pak` | `docs/OBSERVATIONS_PAK.md` |
| как вытащить спрайты и картинки из паков | `docs/OBSERVATIONS_SPRITES.md`, `tools/csx/csx.py` |
| как снять кадр из DirectDraw-игры | `docs/PITFALLS.md`, `tools/measure/snap_greenshot.ps1` |
| как загрузить сейв без мыши | `docs/OBSERVATIONS_ENGINE.md`, `tools/frida/gl_load.js` |
