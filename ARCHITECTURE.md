# Архітектура Home Remote v0.1.0

## Потік введення

```mermaid
flowchart LR
  P[Телефон / iPad] -->|HTTP + cookie| A[FastAPI · один Uvicorn worker]
  P -->|WebSocket · heartbeat 1 s| A
  A -->|валідація + rate limit| Q[Обмежена черга · 64]
  Q --> W[Єдиний input writer thread]
  W --> M[Home Remote Mouse]
  W --> K[Home Remote Keyboard]
  A --> D[(SQLite volume)]
```

Пристрої створюються один раз writer-потоком при старті, існують до завершення
сервісу. Повторне підключення браузера не створює пристроїв. Перевірений адаптер
`home_remote_poc.backends.UInputBackend` використовує тільки `/dev/uinput` і
вимикає optional evdev discovery `/dev/input/event*`. Немає DISPLAY, X11, shell,
subprocess для введення чи залежності від den/tv. Власний dry-run backend має
кільцевий журнал останніх 512 фреймів лише для тестів.

## Порядок і життєвий цикл

Браузер накопичує дробові залишки, об'єднує рухи до 30/60 Hz. Перед дискретною
дією він надсилає накопичений рух: `move → down → move → up`. Черга FIFO не
переставляє бар'єри. Великі зміщення обмежуються; backlog не відтворюється.
`bufferedAmount > 16 KiB` закриває з'єднання; offline-черги немає.

WS handshake: cookie перевіряється до accept; перше повідомлення містить CSRF
proof і monotonic час клієнта. Сервер видає випадковий epoch; кожен пакет має
строго зростаючий seq. Рухи/scroll старші 100 ms відносно базового handshake
або перебування в черзі відкидаються. Надто старі дискретні пакети (>3 s),
неправильний epoch/seq і переповнення закривають з'єднання з cleanup. Це оцінка
віку відносно handshake, а не вимірювання односторонньої мережевої latency.

Writer тримає власника кожного фізичного down. Повторні down/up ідемпотентні.
Чужі утримувані клавіші/кнопки відхиляють конфліктну дію одразу при обробці;
вона не очікує завершення чужого drag. Release звільняє тільки власні натискання.
Це простий захист від випадкових конфліктів без lease чи ручного передавання.

Disconnect негайно позначає connection ID неактивним, інвалідуючи його чергу,
та ставить cleanup із пріоритетом перед звичайними пакетами. Всі фізичні writes,
включно з cleanup, виконує той самий потік. Condition захищає тільки queue/active/
cleanup metadata: apply, release, close та Future callbacks виконуються поза ним.
Одна вже вибрана команда може завершитися після disconnect; writer повторно
перевіряє active/stopping та звільняє її натискання перед завершенням Future і
перед наступною командою. Решта черги цього з'єднання отримує offline без writes.
Heartbeat кожну секунду; без нього з'єднання закривається приблизно через 3 s.
Очікування input Future має той самий heartbeat deadline; Activity не замінює heartbeat.
Якщо сам системний write завис, event loop/disconnect залишаються доступними, але
фізичний release може відбутися лише після повернення/помилки цього write. Інший
потік не пише й не закриває пристрої паралельно; hard deadline для завислого драйвера
не гарантується. Readiness не є watchdog тривалості окремого syscall.
Reconnect створює новий epoch, без відновлення натискань. SIGTERM проходить через
lifespan: закриття WS, release, закриття обох uinput пристроїв. SIGKILL не дає
виконати Python cleanup; поведінку ОС перевіряють на хості окремо.

## Авторизація та збереження

CLI створює єдину парольну фразу адміністратора. scrypt: N=32768, r=8, p=1,
16-byte випадкова salt, 32-byte hash, maxmem=64 MiB. Один окремий executor
виконує KDF; одночасна друга дорога операція отримує 429, не накопичує jobs.
PIN: 8 випадкових цифр, 120 s, одноразовий, новий замінює попередній.
PIN також зберігається через salted scrypt. 5 спроб/IP та 30 сумарно за 5 хвилин
зберігаються в SQLite й переживають restart. Ліміт враховує також успішні спроби.
Перевірка PIN читає snapshot під коротким DB lock, рахує scrypt без нього, потім
атомарно видаляє тільки той самий salt/hash/expiry із повторною перевіркою TTL.
Conditional DELETE та видача сесії — одна транзакція: replacement/інший consumer
інвалідує snapshot, а помилка видачі сесії відновлює PIN через rollback. Це працює
і для двох Store/SQLite connections; schema та один authentication executor не змінені.

Кожний вхід/підключення реєструє окремий пристрій (максимум 64 активних), з
персональними налаштуваннями. Випадковий session token має 32 bytes entropy;
SQLite зберігає SHA-256 digest, device ID, expiry. Cookie HttpOnly, SameSite=Strict,
Path=/api, 30 днів. CSRF proof виводиться HMAC із token, передається JS тільки
в оперативній пам'яті. Відкликання видаляє сесії пристрою та закриває його живі
WS із cleanup; logout закриває WS поточної сесії. Не використовуються Linux-паролі.

SQLite WAL, busy timeout, серіалізований доступ, файл 0600; `/data` у Docker 0700.
Backup використовує SQLite backup API з коректним закриттям destination, а не
копіювання відкритого WAL-файлу. Schema v0.1.0 не має руйнівних міграцій.

## Модулі

| Модуль | Відповідальність |
|---|---|
| config | IP, port, CIDR, backend, DB |
| protocol | Сувора схема JSON, allowlist, налаштування |
| guard | Host/Origin/CIDR, HTTP bounds, CSP |
| storage | scrypt, пристрої, сесії, PIN, налаштування, backup |
| writer | Єдиний writer, bounded FIFO, ownership, cleanup |
| app | HTTP, WS, lifecycle, connection limits |
| cli | serve, admin-create, backup, healthcheck |
| static/input.js | Coalescing, fractions, velocity gain, hold sources |
| static/gestures.js | Pointer state machine, centroid, drag/cancel |
| static/keyboard.js | Явні фізичні позиції й підписи УКР/ENG |

Ліміт 8 WS загалом, 2 на запис пристрою; три різні пристрої можуть бути
підключені одночасно. 180 повідомлень/s на WS із burst 240; WS 4 KiB, HTTP 8 KiB.
Uvicorn має один worker і concurrency limit 32. Авторизований HTTP API додатково
обмежений 15 запитами/s на пристрій із burst 30. Readiness залежить від writer і
SQLite; liveness перевіряє роботу HTTP. Backend fault робить readiness 503,
інтерфейс не показує підключення. Docker healthcheck не перезапускає unhealthy
контейнер автоматично: restart policy реагує на вихід процесу.

Frontend не має build step, CDN, framework, service worker чи secure-context
залежності. Вбудована telemetry FastAPI явно вимкнена; exporters не встановлені.
UK/EN — підписи фізичних позицій, реальну XKB розкладку Linux користувач змінює
вручну узгодженою комбінацією. Зворотного читання Caps/layout немає.
