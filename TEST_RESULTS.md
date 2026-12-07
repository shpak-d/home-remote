# Фактичні результати та невиконані перевірки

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

## Локальні перевірки v0.1.0 — 2026-12-07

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
