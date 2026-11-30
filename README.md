# GoldenLand HD

HD-модификация «Златогорья 2» (Golden Land, движок AGE, Burut CT, 2003).
Проект держит установку игры в проверенном состоянии и развивает патчи:
истинное 16:9 без полос и растяжения, HUD, шрифты, а в перспективе —
HD-скины интерфейса и текстуры.

Репозиторий содержит **только авторский код, конфиги и документацию**.
Игровых файлов здесь нет: патчи применяются к своей лицензионной копии.

## Что уже работает

| что | чем держится |
|---|---|
| 16:9 1920×1080 без чёрных полос и растяжения | патч `ratio_16_9` в `client.dll` + `r_resolution 1920` |
| HUD-ряд (колбы, полосы, золото, опыт) впритык к нижней панели | патч `row_dynamic` (сдвиг `devH − 768`, любой размер поверхности) |
| Полоса статуса цели не висит в середине кадра | патч `lea_rect` |
| Заставка при старте отключена | `gv_skip_logo 1` в `GoldenLand.ini` |
| 4K-borderless, сохранение пропорций, Alt-Tab | `DDrawCompat-GoldenLand.ini` |
| Шрифты под высокое разрешение | `Z2FontScaler.exe` → `scripts.update.4.pak` |

Основной рабочий режим: поверхность **1920×1080**, DDrawCompat показывает её
на 3840×2160 целочисленным ×2.

## Быстрый старт

```bash
cp config.example.toml config.toml     # личные пути к игре и архиву
python3 -c "import paths; paths.validate_required()"
python3 tools/check_state.py           # состояние установки (rc 0 = канон)
python3 tools/exe/patch.py --status    # какие патчи стоят в client.dll
```

Приведение установки к канону: `docs/PIPELINE.md`.

## Структура

| путь | что |
|---|---|
| `paths.py`, `config.example.toml` | пути и конфиг (личные пути — только в `config.toml`) |
| `release/manifest.json` | чистый набор игры: 48 файлов, size+crc32 |
| `release/allowlist.json` | классы файлов: patched/mutable/known_drift/extra |
| `release/patches/*.json` | якорные патчи `client.dll` (offset + старые + новые байты) |
| `tools/check_state.py` | read-only проверка установки |
| `tools/exe/patch.py` | применение/откат патчей (запись только с `--install`) |
| `tools/pak/pak.py` | чтение и сборка `data/*.pak` без BurutPak |
| `tools/csx/csx.py` | спрайты `.csx` из паков → PNG (`info/png/dump/check`) |
| `tools/frida/gl_load.js` | загрузка сейва изнутри процесса |
| `tools/measure/*.ps1` | запуск игры, снимок через Greenshot, закрытие |
| `docs/` | состояние, проверка, патчи, наблюдения, грабли (см. `docs/INDEX.md`) |

## Откат

```bash
python3 tools/exe/patch.py --revert-all --install   # client.dll -> оригинал
rm "<install>/data/scripts.update.4.pak"            # шрифты -> родные
```

Игра при записи должна быть закрыта (`tools/measure/kill_game.ps1`).

## Документация

Начинать с `docs/INDEX.md`. Кратко: состояние — `docs/STATE.md`, модель
проверки — `docs/VERIFY.md`, все патчи — `docs/PATCHES.md`, команды —
`docs/PIPELINE.md`, факты о движке и UI — `docs/OBSERVATIONS_*.md`,
грабли — `docs/PITFALLS.md`.

## Лицензия

Код и документация — MIT (`LICENSE`). Игра и её ассеты — собственность
правообладателя.
