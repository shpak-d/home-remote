# Діагностика

## UI: «Помилка сервера» або readiness 503

```bash
docker compose ps
docker compose logs --tail=60 home-remote
docker compose exec -T home-remote python -m home_remote healthcheck
getent group home-remote-uinput
stat -c '%U:%G %a %t:%T' /dev/uinput
docker inspect home-remote --format '{{json .HostConfig.GroupAdd}} {{json .HostConfig.Devices}}'
```

Звірте `.env` GID986 з хостом. Не застосовуйте chmod666/privileged. `/dev/uinput`
має бути character device root:home-remote-uinput0660, UID10001 у контейнері.
Rootless/userns-remap потребує окремої перевірки mapping; не вимикайте його
автоматично. [HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md) містить окремі read-only команди.

Backend failure зберігає HTTP діагностику, закриває пристрої та робить readiness503.
Після усунення причини: `docker compose restart home-remote`. Unhealthy сам по собі
не викликає restart. Перед перевіркою real uinput зупиніть старий PoC.

## 403 / WS не підключається

Відкривайте точну адресу з `.env`, включно з портом. `localhost`, DNS-псевдонім,
інший IP, iframe або сторонній Origin не входять до allowlist. Телефон має бути
в погодженій домашній підмережі, без guest isolation. Не додавайте wildcard Host,
не вимикайте CSRF. Після зміни IP/port пересоздайте лише цей контейнер і відкрийте
нову адресу. Перевірте, що 8096 не зайнятий іншим проєктом; не зупиняйте його навмання.

## 429 / PIN не працює / забутий пароль

Після 5 спроб з IP або 30 загалом зачекайте 5 хвилин. PIN чинний 2 хвилини,
одноразовий; створення нового скасовує старий. 429 також може означати зайнятий
scrypt executor — повторіть через секунду. Не передавайте пароль у CLI аргументах,
URL або environment. Без первинного admin-create login не працюватиме.
Відновлення пароля адміністратора автоматично не реалізоване; збережіть доступ
до хоста й backup. Свідоме повне скидання volume описано в DEPLOYMENT.

## Клавіші або drag «зависли»

«Відпустити всі клавіші» звільняє тільки поточне WS. При конфлікті відпустіть
модифікатори/кнопки на іншому пристрої. При закритті вкладки або heartbeat loss
очікується cleanup близько3s; перевірте через секундомір на хості. Якщо серверний
writer не працює, readiness має бути503; зупиніть цей контейнер штатно.
Після reconnect старі down не відновлюються. Окремі modifier кнопки фіксуються
до повторного дотику; перемикання розділів/приховування сторінки їх скидає.

## Інші літери / Caps / системна розкладка

Перемикач УКР/ENG змінює лише підписи. «Перемкнути в Linux» надсилає вибрану
комбінацію Alt+Shift, Ctrl+Shift або Super+Space. Вона повинна вже бути налаштована
в кожній сесії Linux. Caps і активна XKB розкладка не зчитуються. Це фізичний
ввід, не Unicode injection. Символи залежать також від XKB variant; UK підписи
орієнтовані на стандартну українську розкладку, з ґ у позиції backslash.

## Scroll / плавність / мобільний браузер

Використовується REL_WHEEL/REL_HWHEEL зі збереженням дробових detents; короткий
рух менше одного кроку може бути невидимим. Збільште швидкість у параметрах і
перевірте на сторінці з достатнім вертикальним/горизонтальним переповненням.
Не робіть висновок про HI_RES з одноразового PoC тесту: причина раніше не встановлена.
Для слабкого Wi-Fi спробуйте30Hz. Acceleration за замовчуванням off; Linux libinput
може мати власне прискорення. Немає виміряної гарантії latency.

Safari: відкрийте напряму в Safari, «Поділитися → На початковий екран».
HTTP ярлик/standalone і cookie retention залежать від версії iOS; реальний iPhone/iPad
ще не перевірений. Базове керування працює без service worker і HTTPS API.

## Перевірка без фізичного введення

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements-dev.txt
PYTHONPATH=src python -m unittest discover -s tests -v
node --test tests/frontend/*.test.js
PYTHONPATH=src python tools/browser_test.py
```

Browser test використовує локально встановлений Chrome (channel chrome) headless
та тимчасовий loopback dry-run сервер8806. Node потрібний лише для JS тестів,
не runtime застосунку. Для Windows async-тестам потрібний дозвіл на loopback.
