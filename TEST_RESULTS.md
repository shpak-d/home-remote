# Фактичні результати та невиконані перевірки

## v0.2.0 — локальна перевірка 2026-12-18

База: `codex/v0.1.0`, commit `11f033b`; реалізація в `codex/v0.2.0`.
Перед змінами прочитано SECURITY.md, ARCHITECTURE.md, код і deployment contracts;
AGENTS.md у репозиторії та батьківських каталогах не знайдено.
Середовище: Windows, Python3.12.16, Node та встановлений Chrome/Chromium.
Docker CLI/Engine і Linux/WSL у цьому середовищі недоступні.

| Перевірка | Фактичний результат |
|---|---|
| `PYTHONPATH=src python -m unittest discover -s tests -q` | **111 tests: 110 passed, 1 skipped**, 46.564 s; штатний skip реального Linux SIGKILL |
| Нові USB тести | **18 passed**: allowlist і точні bytes/ACK; disabled/missing/permissions/busy; cancellation/concurrency; no Toggle retry; LF/CRLF, malformed/oversized ACK, EOF, deadline та termios.error; mocked tty flags/exclusive mode; replacement/HUP; API auth/CSRF/Origin/Host/strict JSON/rate limit; input/health/auth під час blocked IR |
| Чинні регресії | Повний набір, включно з PoC, input ownership/cleanup, auth/PIN contention, SQLite та firewall models, пройшов у складі111 |
| `node --test tests/frontend/*.test.js` | **17/17 passed**:11чинних +6USB UI, включно з error/timeout, concurrency, unavailable, auth expiry, no replay та невідомим станом ТВ |
| `PYTHONPATH=src python tools/browser_test.py` | **Passed**: admin/cookie/WS, touch/keyboard/media, USB status/four commands/removal/recovery через mock, settings persistence, PIN,2клієнти, live revocation, local-only requests, no page errors/overflow |
| UI | 390×844, 1024×768, 844×390; `test-artifacts/television-mobile.png` оглянуто: чотири кнопки, додатковий Toggle, статус/ACK,5розділів навігації |
| Ruff | `ruff check` і `ruff format --check` для `src/home_remote`, чинних service/review/firewall/deployment тестів, нового USB тесту та `tools` — passed,20Python files |
| Compilation / Git | `compileall -q src tests tools`, `git diff --check` і `tools/check_repository.py` — passed; початковий PoC і38його тестів незмінні; секретні patterns/artifacts не знайдені |
| Залежності | Нових runtime/dev пакетів немає, hash lock-файли незмінні; USB використовує Linux stdlib |
| Compose | Base/USB YAML і static security contracts passed. Довгий devices синтаксис звірено зі schema/parser Compose; **Docker config/build/runtime тут не виконано** |

Усі нові USB/OS calls замокані; браузер використовує тільки injected fake USB
і dry-run uinput. Автотести не передавали реальних ІЧ або input команд.
Чинна `.env`, робоча SQLite та settings не змінювалися. Firmware не змінювалася.
Початковий lint усього репозиторію також показав старі style issues у збереженому
PoC/його тестах; вони не виправлялися в цій версії. Чинні Starlette HTTPX і Uvicorn
websockets deprecation warnings лишилися без оновлення зафіксованих залежностей.

Не виконано: фактичний `dialout`/tty GID і group mapping на HP, Docker merged
config/build, native Linux kernel tty, replug/recreate/reboot, фізичний Samsung,
реальні iOS/Android та production cgroup256MB. Перевірені користувачем UART
команди й ACK — вихідні дані завдання, не результати фізичних тестів агента.
Ручні update/acceptance/rollback — [DEPLOYMENT.md](DEPLOYMENT.md#usb-ir-v020).
ACK не доводить стан ТВ; timeout має невідомий результат. USB override із відсутнім
пристроєм може блокувати створення контейнера в Docker; базовий Compose цього
пристрою не потребує. Серверне розгортання та push агент не виконував.

## Надано адміністратором цільового сервера

Джерело: технічне завдання до v0.1.0; ці дії **не виконував агент у поточному
середовищі**. Це результати попереднього PoC, не acceptance нового вебсервісу.

HP ProBook450G0, Mint22.3, X11/LightDM, den UID1000/tv UID1001; Docker29.1.3,
Compose2.40.3, udev255. IP192.168.0.156, CIDR192.168.0.0/24, enp4s0.
Container Python3.12.16; home-remote-uinput GID986; `/dev/uinput`
root:home-remote-uinput0660, постійне udev-правило встановлене.

Підтверджено адміністратором:

- Усі38PoC unit tests пройшли на Linux, image зібрався.
- UID10001 без capabilities; два окремих virtual devices.
- Курсор у LightDM; left/right click, фізична клавіатура, сесії den/tv.
- Volume up/down/mute, ChromeF11, штатний release.
- Після зовнішнього `docker kill --signal KILL` не спостерігалося stuck keys/buttons.
- Vertical scroll:10подій REL_WHEEL по1кроку з інтервалом300ms на одному
  постійному пристрої успішно прокручували в обидва боки.

Окрема одноразова scroll-команда не дала видимого результату. Причину **не
встановлено**; HI_RES у v0.1.0 не додано. Підтвердження vertical scroll не доводить
роботу horizontal scroll або нових mobile gestures.

Не підтверджені адміністратором: горизонтальне прокручування, права після reboot,
повна матриця переходів графічних сесій, latency майбутнього вебпульта.
Reboot зараз неможливий і залишається відкладеною перевіркою.

## Первинні локальні перевірки v0.1.0 — 2026-12-07, commit261a32c

Середовище агента: Windows, Python3.12.16; реального `/dev/uinput`, Docker Engine
та встановленого Linux/WSL немає. Точний підсумок після фінального прогону
наведено нижче; проміжні помилки не вважаються успішними тестами.

Під час розроблення реальні тести виявили й допомогли виправити cleanup writer
при порожній черзі, закриття destination SQLite backup і browser timer binding.
Форми мають POST action навіть без JS, щоб native submit не передавав credentials
у URL. Telemetry FastAPI явно вимкнена. Локальні тести не виконують фізичного введення.

| Перевірка | Фактичний результат |
|---|---|
| `python -m unittest discover -s tests -v` | 78 тестів: **77 passed, 1 skipped** (34.235 s) |
| Збережені38PoC tests | 37 passed; actual SIGKILL test skipped тільки через Windows |
| Нові40Python tests | Всі passed: auth/PIN/expiry/revoke, Host/Origin/CSRF/CIDR, HTTP/WS rate/size/connection limits,3клієнти, ownership/cleanup/epoch/stale/queue/fault/shutdown, persistence/backup/health, static Docker contracts |
| `node --test tests/frontend/*.test.js` | **11/11 passed**: gestures, centroid, no false click, drag, fractions, order, frequency, acceleration, reset, physical labels |
| `tools/browser_test.py` | Реальний installed Chrome/Chromium headless, dry-run: login/cookie/WS, tap, keys/modifiers/layout chord, media, settings persistence, PIN pairing,2клієнти, live revocation, local-only requests, без page errors/URL credentials; пройдено |
| Browser viewport | 390×844, 1024×768, 844×390; screenshots оглянуті; горизонтального overflow сторінки немає |
| Чисте встановлення | Нова `.cache/repro-venv`: `pip install --require-hashes -r requirements-dev.txt` успішно; `pip check` без помилок; evdev Linux marker очікувано skipped |
| Resource probe | Windows dry-run test process: **85 938 176 bytes (~82 MiB) peak working set**,5Python threads,3одночасні login →200/429/429; readiness200 |
| Ruff / compilation / Git hygiene | Новий Python-код lint+format пройшов; compileall пройшов; git diff check без помилок; секретні patterns і runtime DB/.env artifacts у кандидатах Git не знайдені |
| Ліцензії | Metadata й повні license texts Python deps перевірені, notices збережені; runtime Python libs permissive; certifi MPL-2.0 тільки dev; GPL реалізацій у власний код не копіювали |
| Docker | YAML/static security contracts пройшли; **Docker build/compose Engine виконання не запускалися** — Docker відсутній |

Resource probe вимірює весь локальний тестовий процес із FastAPI/TestClient і
серіалізованим реальним scrypt. Це не Linux RSS/cgroup-тест, не гарантія256MB
для production і не CPU/latency benchmark. PIDs64 на хості не перевірені.
Browser emulation не є перевіркою Safari/iOS/Android чи фізичного введення.
Starlette попереджає про майбутнє вилучення HTTPX adapter; Uvicorn — про legacy
websockets implementation. Зафіксовані версії працюють у цих тестах; це відомі
deprecation warnings, не приховані помилки. Future dependency updates потребують
повторного прогону й оновлення lock hashes.

## Повторна перевірка після code review — 2026-12-07

Гілка `codex/v0.1.0`, база review — `261a32c`. Виправлено всі три заявлені
проблеми без зміни функцій, SQLite schema чи архітектури одного writer/одного
authentication executor. Firewall змінений **тільки в інструкції**, не на хості.

| Повторна перевірка | Фактичний результат |
|---|---|
| Всі Python tests: `PYTHONPATH=src python -m unittest discover -s tests -v` | **92 tests: 91 passed, 1 skipped**, 20.568s; skip — actual SIGKILL на Windows |
| Нові regression tests | **14/14 passed**: 5PIN race/contention, 4writer concurrency, 1HTTP/WS event loop, 4firewall model/rollback |
| Всі JavaScript tests: `node --test tests/frontend/*.test.js` | **11/11 passed** |
| `PYTHONPATH=src python tools/browser_test.py` | **Passed**, installed Chrome/Chromium headless, dry-run; login/cookie/WS, tap/keyboard/modifier/layout/media, settings persistence, PIN pairing,2клієнти, live revoke; без page errors, зовнішніх requests або credentials у URL |
| Browser viewports | 390×844,1024×768,844×390; не перевіряє реальні Safari/iOS/Android |
| `tools/resource_probe.py` | **Passed**:85 737 472bytes peak working set,5Python threads,3паралельні login →200/429/429; Windows process, не cgroup test |
| Ruff lint + format, compileall, pip check | Passed; без нових залежностей |
| Git hygiene та PoC preservation | Secret/artifact scan і diff checks пройшли; вихідний PoC та всі38його tests незмінні |

PIN regression тести штучно призупиняють саме KDF: session/settings/health читаються
поки hashing не завершений; replacement та expiry під час hashing скасовують
snapshot. Два окремі Store/SQLite connections одночасно перевіряють той самий PIN:
видається лише одна сесія. Помилка session issue відновлює PIN транзакційним rollback.

Writer тести призупиняють down, apply або cleanup й перевіряють доступність
submit/register/disconnect/stop metadata, інвалідацію queued down і порядок
`old down → old up → next client down`. Backend writes/close залишаються в одному
writer thread. HTTP health і WS heartbeat timeout працюють під час блокування
input; у тесті deadline0.2s, це не вимірювання physical/network latency.

Додаткова негативна контрольна перевірка у тимчасовому локальному процесі:
підстановка старого `Store.consume_pin` із261a32c у тест читання та старого
`InputWriter._run` у тест metadata відтворила очікувані TimeoutError (2/2).
Файли реалізації при цій перевірці не змінювалися. Firewall test видаляє direction
guard у моделі й підтверджує, що старі правила знову DROP-ають REPLY.

Firewall regression читає фактичні specs з DEPLOYMENT.md і моделює ORIGINAL/REPLY,
NEW/ESTABLISHED, sourceCIDR/ingress і original IP/port. Перевірено відповідність
точних rollback specs новим правилам та порядок deny-before-allow. Це **не запуск
iptables/nft і не перевірка їхнього parser/kernel**. Синтаксис direction звірено
з upstream Netfilter manuals, forwarding — з Docker Docs. Приклади містять ручні
allowed/denied connection checks, counters і rollback із зупиненим Home Remote.

Не виконано під час review: `nft --check`, реальний DOCKER-USER/nft ruleset,
мережеві allowed/denied/REPLY перевірки на HP450G0, Docker build/run і cgroup limits,
фізичний uinput/driver stall, LightDM/den/tv, Wi-Fi loss, iOS/Android, reboot.
У локальному Windows середовищі немає Docker, iptables чи nft. Серверні результати
з попереднього розділу не оголошуються повторно перевіреними.

Обмеження: для незавершеного системного write неможливо обіцяти фізичний release
за3s; writer виконає компенсацію після його повернення/помилки. Event loop,
логічний disconnect і heartbeat deadline не чекають цього write. Readiness не є
окремим watchdog завислого драйвера. Відомі deprecation warnings HTTPX/Starlette
та legacy Uvicorn websockets залишилися; версії залежностей не змінювалися.

## Що ще виконати на HP450G0

- Збирання нового Docker image, `compose config`, hashes Linux artifacts,
  реальний UID/GID/devices/caps/readonly/health, cgroup256MB/PIDs64 під час scrypt.
- Всі жести на реальних iOS Safari/Chrome/Android та iPad у двох орієнтаціях.
- Home Screen standalone, safe-area й cookie persistence на реальному iPhone/iPad.
- Horizontal scroll у програмі з горизонтальним overflow, усі фізичні shortcuts
  та УКР/ENG XKB варіант конкретного сервера.
- Новий сервіс у LightDM, den/tv, lock/logout/switch;3пристрої, Wi-Fi loss,
  heartbeat cleanup приблизно3s, revoke, reconnect, SIGTERM і контрольований SIGKILL.
- Фактична затримка, плавність, CPU/RAM, firewall дозволений/заборонений сегменти.
- Права uinput і доступність після reboot, коли адміністратор зможе його виконати.

Покрокова acceptance матриця й команди — [DEPLOYMENT.md](DEPLOYMENT.md).
Не позначайте ці перевірки пройденими лише на підставі dry-run або попереднього PoC.
