# OBSERVATIONS_PAK.md — формат .pak, update-паки, шрифты

## Формат (проверен побайтовой пересборкой)

```
header : "PAK " + u32 reserved(0) + u32 entry_count
entry  : u32 name_len, name[name_len] (latin1, обратные слэши),
         u32 unpacked_size, u32 data_offset
data   : u32 method (0 = stored, 1 = zlib)
         [u32 packed_size — только для method 1]
         payload
```

- `unpacked_size` — длина **распакованных** данных; для stored-записи данные
  начинаются на `+4`, для zlib — на `+8` и занимают `packed_size` байт.
  Отсюда грабля: нарезка `off:off+size` теряет последние 4 байта stored-записи
  (`docs/PITFALLS.md`).
- Имена — обратные слэши, сравнение регистронезависимое.
- `tools/pak/pak.py` — list/extract/cat/verify/build; сборка `--stored`
  воспроизводит `scripts.update.4.pak` байт в байт.

## Состав `scripts.pak` (оригинал)

4485 записей, 3 000 694 байта: `scripts/*.scr` (корень), `scripts/ui/*.scr`,
`scripts/dialogs*`, `globalmap`. Внутри — текстовый скриптовый язык AGE
(`name: "…" { file_name: … size: … }`, `OBJECT_LEFT/TOP/WIDTH/HEIGHT`).

## Приоритет паков

Движок читает `scripts.pak`, поверх — `scripts.update.3.pak` (560 записей,
официальный патч 2004) и `scripts.update.4.pak`. **Поздний пак перекрывает
ранний по имени файла.** Практика:

- править скрипт → собрать маленький `scripts.update.N.pak` (`N` — следующий
  свободный), не трогая 400 МБ `levels.pak` и 3 МБ `scripts.pak`;
- если правится `scripts.pak` напрямую (`BurutPak u`), правка всё равно будет
  перекрыта `scripts.update.3.pak`, если файл есть и там.

`BurutPak.exe` (в `data/`, 2014, Alexey Khoshenko) умеет `a/d/e/l/m/t/u/x`;
архив ему давать Windows-путём и запускать из целевой папки. Для сборки
update-пака он не нужен — `tools/pak/pak.py build`.

## `fonts.scr` и `Z2FontScaler.exe`

- `fonts.scr` в `scripts.pak`: 3458 байт, блоки `name: "…" { file_name: …,
  type_face: …, size: N, weight: …, antialiased: … }`; шрифт `pala.ttf`
  (Palatino Linotype), `console.ttf`, `arial.ttf`.
- `Z2FontScaler.exe` (из ReBuild) — утилита масштабирования шрифтов под
  высокое разрешение. Результат — `data/scripts.update.4.pak`: одна запись
  `scripts\fonts.scr`, 3360 байт, первая строка `//Scale=50`, размеры
  шрифтов пропорционально уменьшены (12→6, 14→7, 16→8, 20→10, 10→5).
- `//Scale=50` — метка утилиты (комментарий); эффект дают сами размеры.
  При поверхности 1920×1080, которую DDrawCompat растягивает ×2 на 4K,
  половинные размеры компенсируют даунскейл текста.
- Откат — удалить `scripts.update.4.pak` (файл не входит в чистый набор).

## Инвентарь паков установки

| пак | размер | записей |
|---|---|---|
| `levels.pak` | 402 004 345 | 10 111 |
| `persons.pak` | 327 370 036 | 5 212 |
| `sounds.pak` | 284 164 587 | 1 857 |
| `wear.pak` | 72 613 381 | 6 830 |
| `engineres.pak` | 49 247 901 | 1 041 |
| `magic.pak` | 39 700 439 | 258 |
| `music.pak` | 22 206 000 | 21 |
| `items.pak` | 4 044 708 | 3 786 |
| `scripts.pak` | 3 000 694 | 4 485 |
| `sdb.pak` | 542 847 | 45 |

Видеофайлов в паках нет: стартовые «ролики» — это анимация логотипов
(`engineres/interface/logos/new_logo`, `russobit`, `burut ct`), отключается
cvar `gv_skip_logo`.
