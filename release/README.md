# release/

Данные проверки и патчей. Игровых файлов здесь нет.

| файл | что |
|---|---|
| `manifest.json` | чистый набор игры: 48 файлов, `size` + `crc32` (собирается `tools/base/make_manifest.py`) |
| `allowlist.json` | классификация файлов установки: `patched`, `mutable`, `known_drift`, `missing_allowed`, `extra_allowed` |
| `patches/*.json` | якорные патчи `client.dll`: `name`, `order`, `sites[]` с `offset`/`va`/`old`/`new`/`note` |

Модель — `docs/VERIFY.md` и `docs/PATCHES.md`. Порядок применения — поле
`order`; сайт меняется только при точном совпадении `old`.
