# Історія змін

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
