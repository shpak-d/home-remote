# Розгортання Home Remote v0.2.0

Для чинного встановлення v0.1.0 починайте з [USB IR v0.2.0](#usb-ir-v020).
Розділи 1–10 нижче описують базове первинне встановлення без USB ІЧ.

Команди призначені для адміністратора HP450G0 (Linux Mint22.3, Docker rootful
без remap). Агент не виконував їх на сервері. Група home-remote-uinput GID986 і
постійне udev-правило вже встановлені за наданими результатами. Не створюйте їх
заново, не міняйте firewall/daemon.json/rootless автоматично. Перезавантаження
для розгортання зараз не потрібне.

## 1. Перевірка та оновлення репозиторію

```bash
cd ~/home-remote
git status --short
git fetch origin
git switch codex/v0.2.0
git pull --ff-only origin codex/v0.2.0
git rev-parse HEAD
getent group home-remote-uinput
stat -c '%U:%G %a' /dev/uinput
sudo ss -ltnp 'sport = :8096'
```

За наявності локальних змін спершу збережіть їх. Нову копію можна отримати через
`git clone --branch codex/v0.2.0 https://github.com/shpak-d/home-remote.git ~/home-remote`.
Порт8096 повинен бути вільним; чужі контейнери не зупиняйте. Окремі read-only
перевірки Docker, namespaces, udev, CIDR, firewall backend і порту —
[HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md). Якщо rootless/remap активний, потрібна
окрема перевірка mapping GID; не вимикайте захист навмання.

Старі one-shot PoC не повинні працювати одночасно з сервісом. Перегляньте
`docker compose -f compose.poc.yaml ps -a`; зупиніть лише власний PoC командою
`docker compose -f compose.poc.yaml stop poc`. Не використовуйте prune чи загальні kill.

## 2. Конфігурація .env без втрати GID

```bash
test -e .env || cp .env.example .env
chmod 600 .env
grep '^HOME_REMOTE_' .env
getent group home-remote-uinput
```

У наявну `.env` вручну додайте тільки відсутні параметри. Не перезаписуйте файл.
Очікувана конфігурація цього сервера:

```dotenv
HOME_REMOTE_UINPUT_GID=986
HOME_REMOTE_HOST=192.168.0.156
HOME_REMOTE_PORT=8096
HOME_REMOTE_NETWORK=192.168.0.0/24
```

Це параметри адреси, не парольні дані. Пароль і PIN у `.env` не записуються.

## 3. Перевірка Compose та збирання

```bash
docker compose config --quiet
docker compose config
docker compose build --pull home-remote
```

Окремий test target не запускає uinput, не монтує volume й не публікує портів.
Він дозволяє виконати Python-тести на Linux без встановлення пакетів у host Python:

```bash
docker build --target tests -t home-remote:tests .
docker run --rm --network none --memory 256m --pids-limit 64 --cap-drop ALL --security-opt no-new-privileges home-remote:tests
```

Актуальна кількість тестів — у TEST_RESULTS.md. Це також перевіряє процес при
memory256MB/PIDs64; production login/load перевірте окремо нижче. На машині агента
цей Docker target не виконувався. Основний фінальний runtime stage не містить
dev-залежностей тестів або Node.

Перевірте UID10001, group_add986, єдиний device `/dev/uinput:rw`, bind саме
192.168.0.156:8096, cap_drop ALL, no-new-privileges, readonly, volume/data,
memory256m/pids64. Без host network, X11, home mounts і Docker socket.
Production/build залежності зафіксовані версіями та SHA-256 у lock-файлах;
Python image має точний patch tag3.12.16, але не digest: ОС/apt і image tag можуть
оновлюватися. Це відтворюваність Python artifacts, не bit-for-bit Docker build.

## 4. Первинне створення адміністратора

```bash
docker compose run --rm --no-deps home-remote admin-create
```

CLI відкриває SQLite volume і двічі запитує нову окрему фразу12–256 символів
без echo. Не передавайте її аргументом чи environment. Команда не створює uinput
пристроїв і не публікує service ports. SQLite volume створюється з власником10001.
Повторне admin-create не перезаписує чинний пароль. Збережіть фразу в менеджері паролів.

## 5. Запуск

Перш ніж публікувати порт, застосуйте обране й перевірене ручне firewall правило
з розділу нижче. Потім:

```bash
docker compose up -d --no-deps home-remote
docker compose ps
docker compose logs --tail=50 home-remote
```

## 6. Liveness, readiness та обмеження ресурсів

```bash
curl --fail http://192.168.0.156:8096/health/live
curl --fail http://192.168.0.156:8096/health/ready
docker compose exec -T home-remote python -m home_remote healthcheck
docker inspect home-remote --format '{{json .State.Health}}'
docker inspect home-remote --format '{{.Config.User}} {{json .HostConfig.CapDrop}} {{.HostConfig.ReadonlyRootfs}}'
docker inspect home-remote --format '{{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}'
docker stats --no-stream home-remote
```

Очікується ready=true/backend=uinput, memory268435456, pids64. `ready=false` —
керування заблоковане. В іншому терміналі запустіть `docker stats home-remote`
і перевірте memory/PIDs під час login та створення PIN. Відкрийте 3 клієнти й
спробуйте одночасний login: один KDF, решта429. Потім перевірте
`docker inspect home-remote --format '{{.State.OOMKilled}} {{.RestartCount}}'`.
Має залишатися false і без нових restart. Локальні Windows тести не доводять
достатність cgroup256MB на Linux; це обов'язкова acceptance перевірка.

## 7. Перший телефон

Відкрийте `http://192.168.0.156:8096` у домашній Wi-Fi мережі. «Я адміністратор» →
назва пристрою й створена фраза. Перевірте «Підключено», рух і клік у безпечній
порожній програмі. Не перевіряйте випадкові shortcuts над незбереженими документами.
Cookie запам'ятовує вхід30днів, поки не відкликаний доступ/не очищені browser data.

## 8. Інші пристрої

На адміністраторському пульті «Параметри → Створити PIN». На наступному телефоні/
iPad введіть назву і8цифр протягом2хвилин. Повторіть новим PIN для третього.
Три пристрої можуть бути підключені одночасно без передачі керування. Перевірте
настройки окремо; вони персональні. Відкличте тестовий пристрій та переконайтеся,
що його WS закрився і drag/модифікатори відпущені.

## 9. Ярлик iPhone/iPad

Safari → «Поділитися» → «На початковий екран» → Home Remote. Відкрийте ярлик,
перевірте safe-area, portrait/landscape, збереження cookie після закриття й
повторного запуску. За потреби підключіть standalone-вікно новим PIN. Manifest,
SVG і PNG180/192/512 локальні, service worker не потрібен. Реальну поведінку iOS
ще не підтверджено; HTTP installability залежить від Safari/iOS.

## 10. Acceptance на реальному хості

Зберігайте висновки в ігнорованому `host-results/`, без паролів/PIN/cookie.

| Контекст / дія | Що перевірити |
|---|---|
| LightDM до входу | Курсор, left/right, фізичні клавіші |
| den, tv | Рух, усі3кнопки, tap/double/righttap, довгийdrag та separatebuttondrag |
| Сторінка з overflow | Довгий vertical/horizontal two-finger scroll в обидва боки |
| Клавіатура УКР/ENG | Явне перемикання Linux, всі ряди/Shift/цифри/символи, Ctrl+C/V, F1–F12, nav |
| Медіа | Volume/mute/play/next/prev/F11, arrows/Enter/Esc |
| Переходи | Lock, logout, den↔tv, повернення LightDM: ті самі2пристрої |
| Втрата зв'язку | Затиснути Shift/left, вимкнути Wi-Fi; release близько3s, без replay після reconnect |
| Browser lifecycle | pointercancel/lostcapture, background/pagehide, tab switch, refresh |
| 3 клієнти | Кожен одразу рухає; чужий drag/modifier відхиляє конфлікт; release не чужий |
| Shutdown | Затиснути тестову клавішу, docker compose stop; штатний release |
| Kill | Лише контрольований тест: docker kill --signal KILL home-remote; після restart перевірити release |
| Ресурси | scrypt+3клієнти, stats, no OOM, bounded PIDs |
| Reboot пізніше | Права /dev/uinput, restartunlessstopped, LightDM control після boot |

Reboot зараз не виконувати. Позначте його «відкладено». Горизонтальний scroll,
матриця переходів, фактичні latency/CPU/RAM нового сервісу ще не підтверджені.
Не використовуйте часові цифри з dry-run як latency фізичного керування.

## 11. Оновлення

Точні команди зі збереженням запущеного образу, `.env` і backup наведені
в [USB IR v0.2.0](#usb-ir-v020). Без USB виконайте там варіант базового Compose.

Не використовуйте `down -v` під час update. Для майбутньої версії перевірте її
міграції перед відкриттям старого DB. Поточна версія не має destructive migrations.

## 12. Backup SQLite

```bash
docker compose exec -T home-remote python -m home_remote backup /data/backup-0.1.0.sqlite3
mkdir -p host-results
docker cp home-remote:/data/backup-0.1.0.sqlite3 host-results/backup-0.1.0.sqlite3
chmod 600 host-results/backup-0.1.0.sqlite3
```

Назва повинна бути новою; CLI не перезаписує існуючий файл. Backup містить доступи,
device names, налаштування; зберігайте його приватно. Не копіюйте живий sqlite3 без WAL.

## 13. Відкат і видалення

Для повернення з v0.2.0 до збереженого v0.1.0 без зміни DB використовуйте
[rollback нижче](#rollback-v020). Schema цих двох версій сумісна.

Для відновлення DB спершу зупиніть сервіс, збережіть поточний volume/backup.
Запустіть disposable CLI-контейнер **тільки цього проєкту** й відновіть файл із
перевіреної копії (не робіть цього над працюючим DB):

```bash
docker compose run --rm --no-deps --entrypoint python home-remote -c \
  'from pathlib import Path; import sqlite3; src=Path("/data/backup-0.1.0.sqlite3"); assert src.is_file(); a=sqlite3.connect(src); b=sqlite3.connect("/data/home-remote.sqlite3"); a.backup(b); b.close(); a.close()'
docker compose up -d --no-deps home-remote
```

Копія `/data/backup-0.1.0.sqlite3` має бути саме очікуваним backup; після відновлення
старі сесії з backup знову чинні до expiry, а новіші зникнуть. Для старого PoC:
`docker compose stop home-remote`, далі команди [POC.md](POC.md) з compose.poc.yaml.

<a id="usb-ir-v020"></a>

## USB IR v0.2.0: ручне оновлення з 11f033b

ESP32-C3 уже прошито: KY-005 на GPIO4 через150 Ом; не перепрошивайте його.
Wi-Fi/Bluetooth ESP32 не використовуються. Усі наведені дії виконує адміністратор
вручну на Linux Mint/HP ProBook450G0. Агент не підключався до сервера.
Передумова: зміни v0.2.0 мають бути доступні в репозиторії/передані на хост;
локальне створення гілки агентом саме по собі не публікує її в origin.

### Збереження та отримання коду

Переконайтеся, що `git status --short` порожній і ви оновлюєте саме цей проєкт.
Не змінюйте чинний project name/volume. Ці команди не зупиняють інші сервіси:

```bash
cd ~/home-remote
git status --short
git rev-parse HEAD
mkdir -p host-results
chmod 700 host-results
UPDATE_STAMP=$(date +%Y%m%d-%H%M%S)
cp -p .env "host-results/env-before-v0.2.0-$UPDATE_STAMP"
chmod 600 "host-results/env-before-v0.2.0-$UPDATE_STAMP"
docker inspect home-remote --format '{{.Image}}'
docker image tag "$(docker inspect home-remote --format '{{.Image}}')" home-remote:rollback-before-v0.2.0
docker compose -f compose.yaml exec -T home-remote python -m home_remote backup "/data/before-v0.2.0-$UPDATE_STAMP.sqlite3"
docker cp "home-remote:/data/before-v0.2.0-$UPDATE_STAMP.sqlite3" "host-results/before-v0.2.0-$UPDATE_STAMP.sqlite3"
chmod 600 "host-results/before-v0.2.0-$UPDATE_STAMP.sqlite3"
git fetch origin
git switch codex/v0.2.0
git pull --ff-only origin codex/v0.2.0
git merge-base --is-ancestor 11f033b HEAD
```

Зупиніться, якщо будь-яка команда неуспішна. Збережений rollback tag має бути
вільним або містити саме очікувану резервну версію; не перезаписуйте єдину
потрібну старішу копію при повторному оновленні. Паролі/admin-create не змінюйте.
SQLite schema v0.2.0 не змінюється; сесії та налаштування лишаються в `data`.

### Пристрій та фактичний GID (без передавання команд)

```bash
IR_BY_ID='/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_9C:CC:01:7B:7C:E8-if00'
test -c "$IR_BY_ID"
readlink -f -- "$IR_BY_ID"
getent group dialout
stat -Lc '%n %U:%G mode=%a gid=%g device=%t:%T' -- "$IR_BY_ID"
IR_GID=$(stat -Lc '%g' -- "$IR_BY_ID")
DIALOUT_GID=$(getent group dialout | cut -d: -f3)
test -n "$DIALOUT_GID" && test "$IR_GID" = "$DIALOUT_GID"
printf 'HOME_REMOTE_USB_IR_GID=%s\n' "$IR_GID"
getent group home-remote-uinput
docker compose version
```

Фактичний GID `dialout` агенту невідомий: його треба звірити цими командами,
**не підставляти навмання20**. Якщо GID tty не збігається з `dialout`, зупиніться
й перевірте локальні udev/права; не виправляйте chmod666 або privileged.
Очікуються character device, групові `rw`, root: dialout і зазвичай0660.
`/dev/ttyACM0` — лише поточне ім'я; Compose використовує стабільний by-id.
Закрийте Serial Monitor/інші програми, що вже відкрили саме цей порт.

У редакторі додайте до **наявної** `.env` тільки ці відсутні рядки. У першому
вкажіть числовий результат попередньої перевірки замість тексту-підказки:

```dotenv
HOME_REMOTE_USB_IR_GID=<фактичний числовий IR_GID>
HOME_REMOTE_USB_IR_HOST_DEVICE=/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_9C:CC:01:7B:7C:E8-if00
HOME_REMOTE_USB_IR_DEVICE=/dev/home-remote-ir
```

Не додавайте `HOME_REMOTE_USB_IR_ENABLED` або `COMPOSE_FILE`: увімкнення задає
явний override. Збережіть попередні HOST/PORT/NETWORK/UINPUT_GID. У контейнері
залишається UID10001; `group_add` додає числовий GID, назва dialout усередині
образу не потрібна. Немає sudo/root/privileged, wildcard device rules чи всього `/dev`.

### Збирання, перевірка та запуск

```bash
docker compose -f compose.yaml -f compose.usb-ir.yaml config --quiet
docker compose -f compose.yaml -f compose.usb-ir.yaml config
docker compose -f compose.yaml build --pull home-remote
docker compose -f compose.yaml -f compose.usb-ir.yaml up -d --no-deps --no-build --force-recreate home-remote
docker compose -f compose.yaml -f compose.usb-ir.yaml exec -T home-remote python -m home_remote healthcheck
docker inspect home-remote --format '{{.Config.User}} {{json .HostConfig.GroupAdd}} {{json .HostConfig.Devices}}'
docker inspect home-remote --format '{{json .HostConfig.CapDrop}} {{json .HostConfig.SecurityOpt}} {{.HostConfig.ReadonlyRootfs}}'
docker compose -f compose.yaml -f compose.usb-ir.yaml exec -T home-remote python -c 'import os,stat; p="/dev/home-remote-ir"; s=os.stat(p); print("uid",os.getuid(),"groups",os.getgroups(),"gid",s.st_gid,"character",stat.S_ISCHR(s.st_mode),"rw",os.access(p,os.R_OK|os.W_OK))'
curl --fail --max-time 5 http://192.168.0.156:8096/health/live
curl --fail --max-time 5 http://192.168.0.156:8096/health/ready
```

Перегляд `config` не відкриває tty; перевірте рівно два devices: чинний uinput і
один USB tty `rw`. Немає нового сервісу/порту/mount, privilege чи capabilities.
Довгий синтаксис `source/target/permissions` необхідний через двокрапки в by-id;
якщо ваша версія Compose його відхиляє, не запускайте неперевірену конфігурацію.
Потрібна сумісна Compose; не замінюйте by-id випадковим `/dev/ttyACM0`.
[Compose parser](https://github.com/compose-spec/compose-go/blob/main/transform/device.go)
і [schema devices](https://github.com/compose-spec/compose-go/blob/main/schema/compose-spec.json)
визначають цей синтаксис. [termios](https://docs.python.org/3.12/library/termios.html)
та [TIOCEXCL](https://man7.org/linux/man-pages/man2/TIOCEXCL.2const.html) — основа tty адаптера.

Якщо ESP32 зараз відсутній, **не застосовуйте USB override**. Оновіть лише базовий
сервіс, він матиме «USB ІЧ вимкнено», чинні input/auth/health продовжать роботу:

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml build --pull home-remote
docker compose -f compose.yaml up -d --no-deps --no-build --force-recreate home-remote
docker compose -f compose.yaml exec -T home-remote python -m home_remote healthcheck
```

### Ручна acceptance перевірка

1. Відкрийте чинну адресу, переконайтеся, що збережені вхід/settings, працюють
   тачпад і клавіатура. У «Телевізор» натисніть «Перевірити доступність» —
   **це не передає ІЧ** й підтверджує лише доступ до tty.
2. Спрямуйте KY-005 на Samsung і явно натисніть «Увімкнути», «Вимкнути»,
   «Гучніше», «Тихіше», перевіряючи кожну дію фізично. Очікується точний ACK
   відповідно `OK: POWER ON/OFF`, `OK: VOLUME UP/DOWN`. Передається один байт
   `1/0/+/-`, без LF. Додатковий Toggle — `p`, ACK `OK: POWER TOGGLE`.
3. ACK не свідчить, що ТВ увімкнений/вимкнений. UI має писати про передавання
   й невідомий стан ТВ. Після timeout/network error перевірте фізичний результат
   перед повторенням; усі команди, зокрема Toggle, автоматично не повторюються.
4. На іншому авторизованому пристрої перевірте доступ; неавторизований запит
   до `/api/tv/status` має401. POST потребує чинних cookie, CSRF та Origin.
5. Вийміть USB: перевірка/команда дасть недоступність, але health/input/auth
   залишаються працездатними. Перепідключіть і виконайте recreate нижче.
6. Повторіть основні acceptance кроки1–10 для uinput/mobile UI та stats/OOM.
   Не запускайте реальні input/ІЧ команди в автоматичних тестах.

### Перепідключення та робота без ESP32

Docker фіксує device mapping і major/minor під час створення контейнера.
Після unplug API закриває несправний descriptor. By-id знову вказуватиме на
потрібний ESP32, але старий container node/cgroup mapping може лишитися неактуальним.
Після replug або зміни tty/GID використовуйте **force-recreate**, restart недостатньо:

```bash
test -c "$IR_BY_ID"
stat -Lc '%g %a %t:%T' -- "$IR_BY_ID"
docker compose -f compose.yaml -f compose.usb-ir.yaml config --quiet
docker compose -f compose.yaml -f compose.usb-ir.yaml up -d --no-deps --no-build --force-recreate home-remote
docker compose -f compose.yaml -f compose.usb-ir.yaml exec -T home-remote python -m home_remote healthcheck
```

Повторіть перевірку фактичного GID і відкрийте «Перевірити доступність» в UI.
Новий процес не відтворює жодної старої команди. Показаний статус не є постійним
моніторингом; unplug відображається після наступної перевірки/команди.

Compose/Engine не вміє зробити відсутній `devices` source опціональним: створення
або запуск контейнера з USB override може не відбутися без ESP32, зокрема після
reboot. Це межа Docker до запуску Python. Для роботи без передавача застосуйте
наведений вище **базовий** `compose.yaml up ... --force-recreate`; `/data` зберігається.
Уже запущений Python із відсутнім tty стартує й лишає readiness незалежним від USB.

<a id="rollback-v020"></a>

### Rollback до v0.1.0 без відновлення SQLite

За відсутності інших локальних змін і за наявності збереженого образу:

```bash
docker compose -f compose.yaml stop home-remote
git switch codex/v0.1.0
git rev-parse HEAD
docker image tag home-remote:rollback-before-v0.2.0 home-remote:0.1.0
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml up -d --no-deps --no-build --force-recreate home-remote
docker compose -f compose.yaml exec -T home-remote python -m home_remote healthcheck
```

Очікуваний commit старої гілки — `11f033b`; звірте перед запуском. USB override
при rollback не використовується. Додані USB env рядки можна залишити: старий
Compose їх ігнорує. Не копіюйте стару `.env` поверх чинної без порівняння й не
відновлюйте стару SQLite без потреби — це повернуло б відкликані сесії й settings.
`down -v`, prune, видалення volume або новий admin-create не потрібні.

Видалення лише контейнера/мережі, зі збереженням авторизації:
`docker compose down`. Повне свідоме скидання **всіх** сесій/пароля/settings цього
проєкту: спершу backup, потім `docker compose down --volumes`. Не застосовуйте
Docker prune. Спільні udev-правило й групу986 залиште, якщо ними користується
PoC/інший сервіс; їх скасування — тільки відповідно до provenance у HOST_TEST.md.
Відкотіть лише firewall правила, які самі додали нижче, та власні env зміни.

## Ручне обмеження firewall з урахуванням Docker forwarding

Спочатку read-only розділ «Firewall backend» у HOST_DIAGNOSTICS.md. Не застосовуйте
обидва варіанти та не міняйте backend Docker. `ufw deny8096` в INPUT недостатньо:
Docker DNAT/forwarding може оминути його. Binding лише LAN IP також не фільтрує source.

Для **Docker iptables backend** (включно з iptables-nft frontend), коли існує
DOCKER-USER, після перевірки адрес/CIDR/interface адміністратор може вручну додати
вузькі правила для original destination. **Original tuple не означає напрямок
поточного пакета**: одна й та сама conntrack original destination є і в SYN клієнта,
і в SYN-ACK/даних контейнера. Тому потрібен явний `--ctdir ORIGINAL`; для nftables —
`ct direction original`. `REPLY` не повинен потрапляти під ці source/interface DROP.
Звірено з [Netfilter conntrack manual](https://ipset.netfilter.org/iptables-extensions.man.html),
[nftables conntrack expressions](https://netfilter.org/projects/nftables/manpage.html)
і [Docker DNAT/DOCKER-USER](https://docs.docker.com/engine/network/firewall-iptables/).

Перед редагуванням: залиште SSH/фізичний доступ, зафіксуйте чинні правила й зупиніть
лише цей сервіс. Не застосовуйте два backend одночасно. Не очищайте загальні chains,
не додавайте глобальний ACCEPT для ESTABLISHED,RELATED як обхід помилки.

```bash
mkdir -p host-results
sudo iptables-save > host-results/iptables.before-review.txt
sudo nft list ruleset > host-results/nft.before-review.txt
docker compose stop home-remote
```

Ці файли — довідковий snapshot. Не відновлюйте весь snapshot через iptables-restore
або `nft flush ruleset`: це може стерти нові правила інших Docker-проєктів.

### iptables: встановлення та перехід зі старих правил

Якщо попередні правила v0.1.0 **вже додані вами**, при зупиненому контейнері спочатку
звірте їх точні specs та provenance через `sudo iptables -S DOCKER-USER`. Видаліть
тільки старі власні записи; `-C` дає змогу не видаляти відсутні правила:

```bash
sudo iptables -w 5 -C DOCKER-USER -p tcp -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP && sudo iptables -w 5 -D DOCKER-USER -p tcp -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP
sudo iptables -w 5 -C DOCKER-USER -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN && sudo iptables -w 5 -D DOCKER-USER -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN
```

Не додавайте новий набір, якщо такий уже є; перевірте `-S` і відсутність дублікатів.
Після успішної перевірки, вручну встановіть:

```bash
sudo iptables -S DOCKER-USER
sudo iptables -w 5 -I DOCKER-USER 1 -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctdir ORIGINAL --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN
sudo iptables -w 5 -I DOCKER-USER 2 -p tcp -m conntrack --ctdir ORIGINAL --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP
sudo iptables -nvL DOCKER-USER --line-numbers
```

RETURN передає дозволені пакети наступним чинним правилам Docker/хоста, а не
гарантує ACCEPT всупереч їм. DROP стосується решти **ORIGINAL** пакетів лише цього
IP/port. Відповіді REPLY (наприклад source172.x контейнера, ingress Docker bridge)
не збігаються з жодним із цих двох правил. Host loopback healthcheck не проходить
через DOCKER-USER. Після перевірки specs запустіть тільки `home-remote` й виконайте
матрицю нижче. Зберігайте правила чинним механізмом firewall лише після acceptance.

### iptables: безпечний rollback

Спершу `docker compose stop home-remote`, щоб rollback не відкрив порт для всіх.
Видаляйте точні власні specs, не номери рядків; порядок — deny, потім allow.
Збережені інші правила не чіпайте. Якщо вже видалено — `-C` поверне ненульовий код.

```bash
sudo iptables -w 5 -C DOCKER-USER -p tcp -m conntrack --ctdir ORIGINAL --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP && sudo iptables -w 5 -D DOCKER-USER -p tcp -m conntrack --ctdir ORIGINAL --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP
sudo iptables -w 5 -C DOCKER-USER -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctdir ORIGINAL --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN && sudo iptables -w 5 -D DOCKER-USER -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctdir ORIGINAL --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN
sudo iptables -S DOCKER-USER
```

Сервіс залиште зупиненим, доки не відновлено перевірену мережеву політику.

### Native nftables: встановлення та rollback

Для **native Docker nftables backend** DOCKER-USER немає. Після перегляду
`sudo nft list ruleset` використовуйте власну table/forward hook перед Docker
(приклад priority -1 за умови, що Docker forward chain priority0). Не редагуйте
Docker-owned tables. Якщо стара `inet home_remote` вже існує й точно належить
цьому проєкту, при зупиненому сервісі збережіть `sudo nft list table inet home_remote`
і видаліть **лише її**. Якщо table чужа — не видаляйте і не перезаписуйте.
Нову конфігурацію спочатку створіть у файлі, перевірте без застосування, потім
однією транзакцією завантажте за умови відсутності table:

```bash
sudo nft list table inet home_remote
# Лише якщо table відсутня/власна стара видалена і priority підтверджено:
cat > host-results/home-remote.nft <<'EOF'
table inet home_remote {
  chain forward_guard {
    type filter hook forward priority -1; policy accept;
    meta l4proto tcp ct direction original ct original ip daddr 192.168.0.156 ct original proto-dst 8096 ip saddr != 192.168.0.0/24 counter drop
    meta l4proto tcp ct direction original ct original ip daddr 192.168.0.156 ct original proto-dst 8096 iifname != "enp4s0" counter drop
  }
}
EOF
sudo nft --check -f host-results/home-remote.nft
sudo nft -f host-results/home-remote.nft
sudo nft -a list table inet home_remote
```

Policy accept тут лише передає пакет іншим base chains; Docker/хост можуть його
відхилити. Два DROP обмежують тільки ORIGINAL: заборонена source-мережа або
неправильний ingress. Для REPLY обидва предикати хибні незалежно від source/ingress.
Priority та `nft --check` **на хості агентом не перевірені**. Не запускайте сервіс,
якщо backend чи результат перевірки невідомі.

Rollback: зупиніть тільки контейнер, звірте provenance та видаліть тільки власну
table (не робіть `flush ruleset`):

```bash
docker compose stop home-remote
sudo nft list table inet home_remote
sudo nft delete table inet home_remote
```

Не запускайте сервіс до відновлення погодженої політики. Якщо завантаження нового
файлу перервалося або `--check` не пройшов, залиште сервіс зупиненим.

### Перевірка ORIGINAL/REPLY та реальних підключень

| Пакет для original192.168.0.156:8096 | Напрямок conntrack | Наші правила |
|---|---|---|
| SYN/ACK/data клієнта192.168.0.x через enp4s0 | ORIGINAL, NEW або ESTABLISHED | Делегують чинному firewall Docker/хоста |
| SYN-ACK/data контейнера через Docker bridge, source172.x | REPLY | Не збігаються, не блокують відповідь |
| Клієнт з іншої source-мережі | ORIGINAL, будь-який state | DROP |
| Source192.168.0.x через інший ingress | ORIGINAL | DROP |
| Інший original IP або port | ORIGINAL/REPLY | Не змінюють його політику |

Для перевірки не змінюйте маршрути, інтерфейси чи налаштування інших проєктів.
З дозволеного реального LAN-клієнта (не з самого Docker-хоста):

```bash
curl --noproxy '*' --connect-timeout 3 --max-time 5 -i http://192.168.0.156:8096/health/live
curl --noproxy '*' --connect-timeout 3 --max-time 5 -i http://192.168.0.156:8096/health/ready
```

Очікується HTTP200 і JSON. Увійдіть пультом, перевірте WS/heartbeat і кілька команд:
успішний двосторонній обмін підтверджує, що REPLY досягає клієнта.
З наявного **забороненого маршрутизованого сегмента**, який має маршрут до хоста,
повторіть `curl` до `/health/live`: очікується timeout/відсутність TCP-встановлення,
без HTTP-відповіді. HTTP403 означає, що TCP дійшов до application CIDR guard,
тобто мережевий DROP для цього шляху ще не доведено. Відсутність маршруту або
Wi-Fi isolation теж не доводять роботу наших правил. Не підмінюйте source IP заради тесту.

Зіставте спробу з приростом лічильника саме власного deny rule (`iptables -nvL
DOCKER-USER --line-numbers` або `nft -a list table inet home_remote`). LAN-запит
повинен отримати повну відповідь; REPLY не повинен збільшувати deny counter.
Заборонений сегмент повинен збільшити відповідний counter. За відсутності такого
сегмента позначте тест невиконаним. Порівняйте доступність уже відомого контрольного
сервісу іншого Docker-проєкту до/після, не змінюючи його конфігурацію.
Ці kernel/network acceptance перевірки агентом **не виконані**; локальні regression
тести моделюють предикати з фактичних прикладів, а не виконують iptables/nft.
