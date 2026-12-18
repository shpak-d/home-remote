# Безпека та межі довіри

Home Remote дає фізичне введення на екрані входу й у поточній сесії Linux.
Авторизований пристрій має можливості локальної клавіатури, включно з відкриттям
термінала через системні shortcuts. API не виконує shell-команди, однак це не
обмежує можливостей GUI-керування. Надавайте доступ тільки довіреним людям.

## Мережа та HTTP

Сервіс призначений тільки для довіреної `192.168.0.0/24`, IP `192.168.0.156`,
порт 8096. IP/CIDR/port налаштовуються через `.env`. Не публікуйте порт у WAN,
не налаштовуйте UPnP або forwarding на роутері. Firewall — окремий ручний крок
[DEPLOYMENT.md](DEPLOYMENT.md); адреса binding і application CIDR не замінюють
правил Docker forwarding. Loopback дозволений для healthcheck.

HTTP/WS не шифрує пароль, PIN, session cookie чи команди. Учасник мережі з
можливістю перехоплення/підміни трафіку може викрасти сесію або підмінити UI.
HttpOnly, SameSite і CSP цього не усувають. Cookie `Secure` вимкнено, щоб працював
погоджений HTTP; не використовуйте Linux-пароль як парольну фразу пульта.
Для недовірених мереж поточна конфігурація непридатна.

## Захист застосунку

- Точні Host і Origin з портом; будь-який інший Origin відхиляється. Для writes
  Origin обов'язковий, JSON content type; CSRF header потрібний після входу.
- WS перевіряє Host, Origin, CIDR, cookie та CSRF proof до введення. Credentials
  у query заборонені. X-Forwarded-* не довіряються, proxy headers Uvicorn вимкнені.
- Salted scrypt, випадкові сесії, digest-only DB, expiry, одноразовий PIN,
  persistent attempt limits; один KDF одночасно.
- 8 WS, 2/device, 180 msg/s burst 240, bounded writer queue 64, body bounds,
  HTTP API15req/s burst30/device, heartbeat cleanup, epoch/seq, allowlist фізичних команд і клавіш.
- Суворий JSON: зайві поля, дублікати ключів, NaN/Infinity, bool замість integer,
  невідомі клавіші/дії відхиляються. Команд для запуску програм немає.
- CSP self-only, no-inline JS/CSS, frame-ancestors none, nosniff, no-referrer,
  Cache-Control no-store, заборона camera/microphone/geolocation.
- Access logs Uvicorn та telemetry FastAPI вимкнені. Код не журналює введення,
  пароль, PIN, cookie або token. DB/backup містять хеші та приватні назви пристроїв;
  доступ до них слід обмежувати так само, як до конфігурації доступу.
- UID10001, cap_drop ALL, no-new-privileges, readonly rootfs, тільки `/dev/uinput`,
  без фізичних event devices/X11/Docker socket. Група uinput дає глобальне введення.
  Опціональний USB override додає лише один tty з `rw` та його фактичний host GID.

Не існує захисту від адміністратора Docker/хоста або вже скомпрометованого
авторизованого пристрою. Rate limits обмежують навантаження, проте не гарантують
доступності при мережевому DoS. До 64 активних записів пристроїв; старі непотрібні
входи адміністратор відкликає в UI. Назви — plain text, вставляються через textContent.

## Відкликання та відновлення

У «Параметри → Доступ до пульта» адміністратор відкликає конкретний пристрій.
Його сесії видаляються й живі з'єднання закриваються відразу. Інші пристрої
продовжують роботу. Logout відкликає поточну сесію, не всі записи адміністратора.
При підозрі на викрадення мережевої сесії спершу зупиніть тільки цей контейнер:
`docker compose stop home-remote`, потім відкличте доступ/відновіть контроль
довіреною локальною процедурою. Для повного скидання див. видалення volume в
DEPLOYMENT; усі pairing/settings буде втрачено. Автоматичного password reset API немає.

Ліцензії та lock-файли — [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Цей набір перевірок не є незалежним security audit або повним SBOM базового образу.

## Опціональний USB ІЧ

Обидва `/api/tv/*` використовують чинну авторизацію та per-device HTTP limits;
POST додатково CSRF/Origin/JSON bounds. API приймає лише символічний allowlist,
не байти, ACK або device path. Шлях задає адміністратор через env/Compose, а не
клієнт. Повідомлення про помилки не розкривають host paths чи сирі serial дані.
Авторизований controller може керувати ТВ так само, як Linux media keys.
ІЧ не автентифікується на самому телевізорі; ACK від ESP32 не засвідчує стан ТВ.

Процес не отримує root, sudo, privileged, capabilities, Docker socket, весь `/dev`
або wildcard device rules. Доступ `dialout` у контейнері поширюється лише на
явно переданий tty. Інші serial-програми не повинні тримати цей пристрій:
exclusive mode не видаляє вже відкриті сторонні descriptors.
