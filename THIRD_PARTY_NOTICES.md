# Сторонні компоненти

Власний код Home Remote v0.1.0, збережений uinput PoC та власні іконки мають ліцензію [MIT](LICENSE). Реалізації з phone-deck,
phone-control, remote-touchpad і remote-mouse не копіювалися й не перекладалися.
GPL-код та код з непідтвердженою ліцензією цих проєктів не включено.

## python-evdev 2.0.0

- Runtime dependency: [evdev 2.0.0 на PyPI](https://pypi.org/project/evdev/2.0.0/).
- Ліцензія: **BSD-3-Clause**; copyright (c) 2012–2025 Georgi Valkov.
- Повний notice: [licenses/python-evdev-LICENSE](licenses/python-evdev-LICENSE).
- Перевірений source snapshot:
  [`9508e5239ac50cd2ea9099519b3f17c9e3fc154d`](https://github.com/gvalkov/python-evdev/tree/9508e5239ac50cd2ea9099519b3f17c9e3fc154d).
- [UInput discovery hook](https://github.com/gvalkov/python-evdev/blob/9508e5239ac50cd2ea9099519b3f17c9e3fc154d/src/evdev/uinput.py#L297-L313)
  перекрито власним коротким subclass методом, який повертає `None`. Це вимикає
  optional discovery створеного event device; вихідний код методу upstream не скопійовано.
  Адаптер перевіряє точну версію evdev і не читає фізичні input devices.
- SHA-256 source archive за PyPI:
  `442fb3f4c8dfc9e61e901133c356220c02d663eca8f34722e0cecdd637eba504`.
  Docker builder використовує `--require-hashes`; wheel збирається локально у builder stage.

## Python залежності v0.1.0

Ліцензії перевірені за metadata й повними license-файлами фактично встановлених
офіційних wheels. Тексти збережені в [licenses/dependencies](licenses/dependencies).
Власний код не копіює реалізацій із цих бібліотек; вони встановлюються як залежності.

| Runtime компонент | Версія | Ліцензія |
|---|---|---|
| [FastAPI](https://pypi.org/project/fastapi/0.165.2/) | 0.165.2 | MIT |
| [Uvicorn](https://pypi.org/project/uvicorn/0.55.0/) | 0.55.0 | BSD-3-Clause |
| [websockets](https://pypi.org/project/websockets/17.4/) | 17.4 | BSD-3-Clause |
| Starlette | 1.10.0 | BSD-3-Clause |
| AnyIO | 4.16.0 | MIT |
| idna | 3.21 | BSD-3-Clause |
| Pydantic / pydantic-core | 2.14.4 / 2.50.5 | MIT |
| annotated-types / annotated-doc | 0.8.0 / 0.0.7 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.5 | MIT |
| OpenTelemetry API | 1.46.1 | Apache-2.0 |
| Click | 8.5.1 | BSD-3-Clause |
| h11 | 0.16.0 | MIT |
| python-evdev | 2.0.0 | BSD-3-Clause |

OpenTelemetry API є транзитивною залежністю FastAPI. Tracing, metrics, logs,
operation spans та auto_configure явно вимкнені; SDK/exporters не встановлюються.
Застосунок не надсилає telemetry та не використовує зовнішні runtime API.

Dev-only: HTTPX0.29.0/HTTPCore1.0.9 (BSD-3-Clause), certifi2026.11.20 (MPL-2.0,
CA bundle; не входить у runtime image), Pillow13.0.0 (MIT-CMU), PyYAML6.0.4 (MIT),
Playwright1.65.3 (Apache-2.0), greenlet3.5.6 (MIT AND PSF-2.0), Ruff0.17.6 (MIT).
Вони потрібні для тестів/генерації власних PNG/перевірки коду, не для роботи пульта.
Pillow/Playwright wheels можуть містити власні bundled-компоненти; їх upstream
notices залишаються в dev installation. Browser test використовує вже встановлений
Chrome; браузер не включений у репозиторій або Docker runtime.
Для bundled FreeType у dev Pillow обрано permissive FreeType License (FTL),
а не альтернативну GPL. Acknowledgement: “Portions of this software are copyright
© The FreeType Project (https://freetype.org). All rights reserved.” Повний FTL
збережений у pillow-LICENSE разом з upstream переліком альтернативних ліцензій.
З XZ у Pillow використовується liblzma (0BSD), а не GPL shell tools XZ.

`requirements.txt`, `requirements-dev.txt`, `requirements-build.txt` містять точні
версії та SHA-256 artifacts з офіційного PyPI JSON API; `--require-hashes` перевіряє
вибраний artifact. Dev lock включає runtime lock.
Окремий `requirements-test.txt` містить runtime + HTTPX/HTTPCore/certifi/PyYAML
для Docker test stage; ці dev-бібліотеки не переносяться у фінальний runtime.
Refresh — tools/lock_dependencies.py, який запускають тільки явно під час оновлення
залежностей. Poetry/npm runtime немає.

Таблиця фізичних Linux ABI значень — наявний власний PoC. Власні підписи української
клавіатури звірені зі [специфікацією позицій XKB ua unicode](https://sources.debian.org/src/xkeyboard-config/2.26-2/symbols/ua/).
Код XKB не скопійований; використані факти про символи фізичних позицій. Default
apostrophe/Shift apostrophe та ґ/BKSL уточнені за цим джерелом; XKB variant хоста
потрібно перевірити вручну. Використання інтерфейсних значень не додає GPL реалізацію.

## Системні build tools та базовий образ

Python 3.12 має [PSF license та notices включених компонентів](https://docs.python.org/3.12/license.html).
Setuptools ([80.9.0](https://pypi.org/project/setuptools/80.9.0/)) та wheel
([0.45.1](https://pypi.org/project/wheel/0.45.1/)) потрібні лише на build stage (MIT);
GCC, libc development files і Linux headers — системні
build tools. Вони не переносяться в runtime stage цим Dockerfile. Числові Linux input
ABI-константи — інтерфейсні значення, а не перенесена GPL-реалізація ядра.

Базовий `python:3.12.16-slim-bookworm` (PoC: `python:3.12-slim-bookworm`) містить ОС і бібліотеки з власними ліцензіями,
зокрема можливими GPL/LGPL-компонентами Debian. MIT застосунку не замінює їхні notices.
Під «без GPL-коду» для цього PoC мається на увазі відсутність запозиченої GPL-реалізації
у коді застосунку; Linux kernel/build tools та дистрибутив не оголошуються MIT.
Перед розповсюдженням готового image зберегти notices пакетів базового образу й
фактично встановленої бібліотеки. Повного SBOM-аудиту image ще не виконано.
