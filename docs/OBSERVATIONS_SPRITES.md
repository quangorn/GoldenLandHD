# OBSERVATIONS_SPRITES.md — спрайты и картинки в паках

Что и где лежит из графики, как распаковать. Всё read-only: `tools/pak/pak.py`
(архивы) + `tools/csx/csx.py` (спрайты `.csx`).

## Инвентарь

| пак | изображения | прочее рядом |
|---|---|---|
| `engineres.pak` | 1008 `.bmp` (скины интерфейса, курсоры, прицел, `aimed/`), 26 `.csx` (маски карты, кровь, `gpanel/anim/bar_ap`) | 6 `.ttf`, 26 `.csx` |
| `engineres.update.3.pak` | 9 `.jpg` — загрузочные экраны `interface/loading_jpg/background_0..8` | — |
| `items.pak` | 1938 `.bmp` — иконки предметов (8 бит, с палитрой) | 1848 `.itm` — описания предметов |
| `persons.pak` | 4902 `.csx` — кадры анимаций и тени персонажей | 276 `.pad`, 34 `.wav` |
| `wear.pak` | 6164 `.csx` — слои одежды/оружия по тем же анимациям | 345 `.seq`, 314 `.iad`, 7 `.had` |
| `levels.pak` | 8454 `.csx` (5859 масок, 84 анимаций, остальное — объекты/декор), 175 `.jpg` | 175 `.lvl`, 570 `.scr` |
| `magic.pak` | 148 `.csx` — кадры эффектов, 13 `.bmp` | 97 `.mdf` — описания эффектов |

Всего `.csx` — **19 694** (`python3 tools/csx/csx.py check <pak>` проходит без
ошибок; исключение — один пустой файл, см. ниже).

## `.csx` — спрайт с палитрой и RLE

Формат проверен построчным декодированием всех 19 694 файлов: каждая строка
распаковывается ровно в `width` пикселей.

```
header : u32 palette_count
         palette_count * u32 color      COLORREF (0x00BBGGRR); 0x00FF00FF = ключ
         u32 reserved (0)
         u32 width
         u32 height
         u32 reserved (0)
index  : u32 row_end[height]            конец каждой строки, от начала RLE-блока
rows   : RLE сверху вниз:
           0x6B <color>        экранированный литерал: пиксель индекса <color>
           0x69                один прозрачный пиксель
           0x6A <color> <n>    run: n пикселей индекса <color>
           0x6C <n>            пропуск n прозрачных пикселей
           любой другой байт   один пиксель (индекс палитры)
```

- Пиксели — **индексы палитры** (8 бит), альфа-канала нет.
- Прозрачность: пропуски `0x6C`, пиксель `0x69` и индекс палитры, равный
  magenta-ключу `0x00FF00FF`.
- Порядок каналов палитры — COLORREF: R в младшем байте. Проверено рендером
  `engineres/interface/about_menu/background.csx` (пергамент меню «Об игре»;
  при обратном порядке выходит циан).
- `0x6B <color>` — экранирование: позволяет `0x69/0x6A/0x6B/0x6C` быть
  индексами цвета. Проверено: в `bar_ap.csx` экранируются только эти четыре
  значения.
- Почему `0x69` — прозрачный, а не «повтор предыдущего»: в
  `engineres/gpanel/anim/bar_ap.csx` (полоса здоровья) `0x69` встречается 22 112
  раз, а индекс 0 (magenta-ключ) не используется ни разу — то есть это
  «дырки», а не заливка. Независимо подтверждено `CSX_Parser.cpp` из
  `DarkContact/GoldenLandEditor` (`docs/REFERENCE.md`).
- Известный дефект данных: `levels/pack/tl41/bitmaps/minimap.csx` — 0 байт;
  `check` считает его ошибкой, движку он, видимо, не нужен.
- `.csx` — это **лист кадров**, а не отдельный кадр: например у петуха
  `persons/l0.a11_cock1/animation/tb_stay.csx` — 656×185, `die.csx` — 4560×660.
  Сетка кадров (сколько направлений/кадров) задаётся метаданными `.pad`/`.seq`
  и пока не измерялась; `csx.py` отдаёт лист целиком.

## `.bmp` и `.jpg`

Обычные файлы: BMP — 8-битные `BI_RGB` с палитрой (`BM`, смещение данных 54,
палитра начинается с `00 00 00 00`, `ff ff ff 00`, `ff 00 ff 00`), JPEG — JFIF.
Достаются `python3 tools/pak/pak.py extract` как есть и открываются любым
просмотрщиком; конвертация не нужна.

## Фоны уровней (`layer.jpg`)

Движок сам собирает путь строками в `client.dll`: `levels\pack\%s\bitmaps\layer.jpg`
(и запасной `layer.bmp`), рядом — `masks\mask_%d`, `masks\alt\mask_%d`,
`animated\anim_%d`, `static\static_%d`, `minimap`, `data\animated\%s.lao`.
Кодек — **libjpeg внутри `client.dll`** (строки `Bogus JPEG colorspace`,
`Unknown APP0 marker (not JFIF)`, `JFIF APP0 marker, density %d`).

- 175 файлов, по одному на уровень, 273 МБ; размеры от 1680×1260 до 4780×3585.
- Все **progressive, 4:4:4**, маркеры `APP13 "Photoshop 3.0"` + `APP14 "Adobe"`
  → писали Photoshop'ом (эпоха релиза).
- Качество: две таблицы квантования (129 и 46 файлов), все коэффициенты 2…12,
  подгонка к libjpeg даёт **q ≈ 94–95** (Photoshop «11 из 12»). Не максимум:
  при q=100 таблица была бы из единиц.

Плоская папка апскейлов задаётся в `config.toml` ключом `assets.levels_hd`
(`<уровень>.jpg`), по умолчанию её читает `tools/csx/layer_inject.py`.
Замер качества JPEG для апскейлов — `tools/csx/jpeg_quality.py`
(на 3 эталонах: `-q:v 3` → IJG ≈91, `-q:v 4` → ≈88).

## Соседние форматы (не изображения, но ссылаются на графику)

| формат | сигнатура | что внутри | статус |
|---|---|---|---|
| `.itm` | — | описание предмета: числовые поля + пути к иконкам `puppet\...\00.bmp` | не разобран |
| `.mdf` | `MDF ` | описание магического эффекта + путь к `.csx` (напр. `dark\BoilingBlood_dark\blOOd.csx`) | не разобран |
| `.pad` | `PAD ` | параметры анимации персонажа: записи вида `07 00 01 00 0d 00 24 00` (кадр/направление/смещение) | не разобран |
| `.seq` | — | последовательность кадров слоя одежды (байты, напр. 60×`02`) | не разобран |
| `.f2d` | `F2D ` | один файл `engineres/interface/test.f2d` (floats, похоже на геометрию) | не разобран |

## Как достать

```bash
python3 tools/pak/pak.py list  "<install>/data/engineres.pak"
python3 tools/pak/pak.py extract "<install>/data/engineres.pak" cache/engineres
python3 tools/csx/csx.py info  cache/engineres/engineres/interface/bag.csx
python3 tools/csx/csx.py png   cache/engineres/engineres/interface/bag.csx cache/bag.png --scale 4
python3 tools/csx/csx.py dump  "<install>/data/persons.pak" cache/persons --match l0.a11_cock1
python3 tools/csx/csx.py check "<install>/data/levels.pak"
```

- `dump` пишет PNG с сохранением пути внутри пака, `--match` фильтрует по
  подстроке имени, `--limit` ограничивает число файлов.
- Артефакты распаковки — в `cache/`, тестовые — в `scratch/` (см. `AGENTS.md`).

## 2x-апскейл (эксперимент)

```bash
gcc -O3 -march=native -fopenmp -o tools/csx/csx2x.exe tools/csx/csx2x.c -lm
python3 tools/csx/upscale_all.py cache/up2x                 # все паки
python3 tools/csx/upscale_all.py cache/up2x --paks engineres.pak
python3 tools/csx/upscale.py --one in.csx out.csx           # один файл (ffmpeg)
```

- `csx2x` — C+OpenMP, 24 ядра: `engineres.pak` (26 спрайтов) за ~5 с,
  весь набор 19 704 спрайтов — минуты. Чистый Python (`upscale.py`) делает
  ~10 с на 1024×768 и для полного набора не годится.
- Пайплайн: индексы → RGBA → Lanczos (a=3) → 5-битный histogram → median cut
  255 цветов → LUT → RLE. RGB прозрачных пикселей обнуляется до масштабирования
  (иначе тёмные ореолы), альфа после решает прозрачность.
- Ограничение: 2x-лист должен влезать в `int` (до 32767 по каждой оси).
- Результат: `cache/up2x/*.pak` — те же имена/порядок записей, `.csx` удвоены,
  остальное скопировано. Ставится `cp` в `data/` (игра закрыта), откат —
  `7z x original.7z`.

## Границы

- Подмена картинки в игре — только через `*.pak` (см. `docs/OBSERVATIONS_PAK.md`);
  читает ли движок `.csx` из `*.update.N.pak` — **не проверено** (для `.jpg`
  из `engineres.update.3.pak` перекрытие работает).
- Палитра 8-битная и общая на файл: HD-апскейл `.csx` — это не «увеличить
  картинку», а пересборка листа и палитры (или новый формат поверх).
- Основной внешний референс по форматам — `DarkContact/GoldenLandEditor`
  (`src/parsers/`): `.csx`, `.pad` (сетка кадров, якоря, тени), `.mdf`, `.lvl`,
  `.sef`, `.sdb`, `.cs`. Наш `tools/csx/csx.py` с ним сверен.
