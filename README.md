# Home Remote v0.2.0

Локальний вебпульт для Linux через дві постійні uinput мишу/клавіатуру.
Тачпад, фізична УКР/ENG клавіатура та мультимедіа у браузері телефона або iPad.
Початкова адреса: **http://192.168.0.156:8096**.

Стек: Python3.12, FastAPI/Uvicorn з одним worker, WebSocket, python-evdev, SQLite,
HTML/CSS/VanillaJS. Усі UI-ресурси локальні. Node потрібний тільки для JS тестів.

## Можливості

- Tap/double tap, two-finger right tap, long press drag, окремі3кнопки миші,
  рух і centroid-прокручування двома осями; Pointer Events/capture/cancel.
- Fractional motion/scroll, 30/60Hz coalescing, sensitivity, scroll speed/invert,
  optional velocity acceleration (за замовчуванням off), bounded queue/backpressure.
- Фізичні клавіші, УКР/ENG підписи, утримання modifiers, F1–F12, navigation,
  shortcuts та налаштовувана кнопка системного перемикання розкладки.
- Volume/mute/play/next/previous/F11, arrows/Enter/Esc через той самий uinput.
- Кілька підключених пристроїв без lease; ownership натискань, reject conflicts,
  heartbeat1s, cleanup близько3s, без replay після reconnect.
- Адміністратор із локальної CLI, scrypt, одноразовий PIN, remembered сесії,
  негайне відкликання доступу, per-device налаштування, SQLite backup.
- Темний український UI, safe-area, portrait/landscape, manifest і власні іконки.
- Окремий розділ «Телевізор»: Samsung UE40D8000 через USB ESP32-C3 + KY-005,
  увімкнення/вимкнення, гучність і додатковий Toggle. Без Wi-Fi/Bluetooth ESP32.

USB ІЧ опціональний і за замовчуванням вимкнений. Чинний `compose.yaml` працює
без ESP32; для передавача додається `compose.usb-ir.yaml` до того самого сервісу.
ACK підтверджує тільки передавання команди; стан телевізора завжди невідомий.
Перевірка доступності не надсилає ІЧ. Немає автоматичного повторення команд.
Оновлення зі збереженням `.env`, SQLite та налаштувань, фактичний GID `dialout`,
перепідключення й точні команди — [оновлення до v0.2.0](DEPLOYMENT.md#usb-ir-v020).

Вибір УКР/ENG змінює **тільки підписи**. Системна XKB розкладка Linux перемикається
вручну користувачем; Unicode/clipboard injection і native phone keyboard не входять
у поточну версію. Жести й медіа залежать від обробки активною програмою Linux.

## Розгортання на HP450G0

Повна послідовність, backup, acceptance та rollback — [DEPLOYMENT.md](DEPLOYMENT.md).
Після перевірки конфігурації Docker, порту8096 і ручного firewall:

```bash
git fetch origin
git switch codex/v0.2.0
git pull --ff-only origin codex/v0.2.0
test -e .env || cp .env.example .env
# Звірте чинну .env: HOME_REMOTE_UINPUT_GID=986. Не перезаписуйте її.
docker compose config --quiet
docker compose build --pull home-remote
docker compose run --rm --no-deps home-remote admin-create
docker compose up -d --no-deps home-remote
docker compose exec -T home-remote python -m home_remote healthcheck
```

Admin-create вводить нову парольну фразу інтерактивно, без стандартного пароля.
Це крок лише первинного встановлення; під час оновлення повторювати його не потрібно.
Потім відкрийте адресу, увійдіть через «Я адміністратор», створіть PIN у параметрах
для інших пристроїв. Cookie живе30днів. Не використовуйте справжній Linux-пароль.

Контейнер `home-remote`: UID10001, group_add фактичного GID986, базово `/dev/uinput`,
cap_drop ALL, no-new-privileges, readonly rootfs, persistent/data, memory256MB/PIDs64,
restartunlessstopped. Немає X11, Docker socket, privileged, `/dev/input` чи home mounts.
USB override додає тільки один tty та його фактичний GID. Код не змінює
udev/firewall/інші Docker-проєкти. Перепрошивання ESP32 не потрібне.

## Локальна розробка та dry-run

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements-dev.txt
PYTHONPATH=src python -m unittest discover -s tests -v
node --test tests/frontend/*.test.js
PYTHONPATH=src python tools/browser_test.py
```

Browser test: встановлений Chrome, headless, тимчасовий loopback8806 і DB,
жодного uinput. Артефакти в ігнорованому `test-artifacts/`. Windows: Python із
`.venv\Scripts\python.exe`, `$env:PYTHONPATH='src'`. Якщо Windows sandbox блокує
socketpair asyncio, потрібний дозвіл на локальні loopback сокети.

Для ручного dry-run сервісу (Linux/macOS shell):

```bash
mkdir -p local-data
export HOME_REMOTE_BACKEND=dry-run HOME_REMOTE_DATABASE="$PWD/local-data/dev.sqlite3"
export HOME_REMOTE_HOST=127.0.0.1 HOME_REMOTE_PORT=8806 HOME_REMOTE_NETWORK=127.0.0.0/8
PYTHONPATH=src python -m home_remote admin-create
PYTHONPATH=src python -m home_remote serve
```

Тільки serve створює backend. CLI admin/backup/health не створюють input devices.
Паролі, PIN і tokens не зберігайте в URL/localStorage; база та backup ігноруються Git.

## Збережений PoC

Старий прототип незмінний у `src/home_remote_poc`, усі38тестів збережені.
Інструкції — [POC.md](POC.md), [HOST_TEST.md](HOST_TEST.md). Окремі Dockerfile.poc,
compose.poc.yaml та явний compose.uinput.yaml. Не запускайте real PoC одночасно
з основним сервісом. Безпечна перевірка не відкриває uinput:

```bash
docker compose -f compose.poc.yaml build poc
docker compose -f compose.poc.yaml run --rm poc move --dx 20 --dy -10
```

## Статус та документація

Фактичні локальні перевірки й окремо надані адміністратором Linux результати PoC —
[TEST_RESULTS.md](TEST_RESULTS.md). Новий сервіс ще потребує acceptance на реальному
Linux, iPhone/iPad/Android, horizontal scroll, reboot persistence і повної матриці
LightDM/den/tv/lock/logout. Latency/CPU/RAM фізичного керування не виміряні.

HTTP не шифрує введення й сесії. Використовуйте лише довірену домашню мережу;
див. [SECURITY.md](SECURITY.md). Розгортання у WAN не передбачене.

| Документ | Призначення |
|---|---|
| [DEPLOYMENT.md](DEPLOYMENT.md) | Установлення, firewall, acceptance, update/backup/rollback |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Потоки, протокол, state, обмеження |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Readiness, доступ, клавіатура, scroll |
| [HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md) | Шість окремих read-only перевірок хоста |
| [CHANGELOG.md](CHANGELOG.md) | Версії та зміни |
| [RESEARCH.md](RESEARCH.md) | Попереднє дослідження; нове уточнення без lease має пріоритет |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Залежності й ліцензії |

Ліцензія власного коду та іконок — [MIT](LICENSE).
