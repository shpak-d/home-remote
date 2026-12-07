# Історія змін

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
