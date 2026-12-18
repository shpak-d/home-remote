# Історія змін

## v0.2.0 — 2026-12-18

- Опціональний USB ІЧ для Samsung UE40D8000: ESP32-C3/KY-005 GPIO4,
  115200 8N1, перевірені користувачем `1`, `0`, `p`, `+`, `-` та точні ACK.
- Розділ «Телевізор» у чинному UI, чотири основні кнопки й додатковий Toggle;
  доступність tty і результат передавання відокремлені від невідомого стану ТВ.
- Окремий USB executor, persistent exclusive tty, один запит без backlog,
  неблокувальні read/write з дедлайном 1 s, bounded ACK128 bytes, без автоповторів.
- Захищені GET `/api/tv/status` та POST `/api/tv/command`: чинні session,
  Host/Origin/CIDR, CSRF, strict JSON і per-device HTTP rate limit.
- Явний Compose override додає лише USB tty та фактичний host GID, зберігаючи
  UID10001, cap_drop, readonly і мережеві обмеження. Базовий режим не потребує USB.
- Unit/API/frontend/browser тести з моками USB та перевіркою незалежності
  uinput, health і authentication під час повільної USB-команди.
- Інструкції update/backup/rollback, hotplug/recreate та діагностики.
  SQLite schema, сесії, персональні налаштування й firmware не змінюються.

Фактичні тести — [TEST_RESULTS.md](TEST_RESULTS.md). Docker/Linux acceptance
і фізичний тест нової інтеграції мають бути виконані вручну на HP ProBook.

## Виправлення після review v0.1.0 — 2026-12-07

- Виправлено firewall приклади: явний `--ctdir ORIGINAL` / `ct direction original`
  обмежує source/interface DROP вхідним напрямком і не блокує REPLY контейнера.
  Додано міграцію старих власних правил, acceptance з дозволеного/забороненого
  сегмента, перевірку counters та rollback зі зупиненням лише Home Remote.
- scrypt PIN більше не утримує SQLite lock. Conditional claim після hashing
  перевіряє generation і expiry; споживання й видача сесії лишаються атомарними.
- Writer не тримає Condition під час input/release/close або Future callbacks.
  In-flight команда при disconnect компенсується release перед наступною дією;
  queued input інвалідується. Очікування writer у WS обмежене heartbeat deadline.
- Додано regression тести contention, replacement/expiry/concurrent PIN claim,
  disconnect під час apply, cleanup, shutdown і завислого input, а також модель
  firewall ORIGINAL/REPLY з правил у DEPLOYMENT.md. Архітектура й функції не розширені.
- Фактичні повторні перевірки та невиконані Linux/kernel тести — TEST_RESULTS.md.

## v0.1.0 — 2026-12-07

- Постійний FastAPI/Uvicorn сервіс із єдиним input writer і двома uinput пристроями.
- Локальний український UI: тачпад, фізична УКР/ENG клавіатура, медіа, налаштування.
- Жести, centroid scroll двома осями, drag, дробові залишки, 30/60 Hz coalescing.
- Кілька підключень без lease, ownership натискань, heartbeat/disconnect cleanup.
- CLI administrator, scrypt, PIN pairing, remembered cookie sessions, revocation,
  персональні налаштування в SQLite та штатний backup.
- Host/Origin/CSRF, strict schema, bounds/rate limits, CSP, Docker hardening.
- Старий PoC та всі 38 його тестів збережені; окремі Dockerfile.poc/compose.poc.yaml.
- Адміністраторські результати Linux PoC відокремлені від нових локальних тестів.

Фізичний Linux тест v0.1.0, горизонтальний scroll, restart/reboot persistence,
реальні iOS/Android жести й мережеві latency показники ще потребують перевірки.
