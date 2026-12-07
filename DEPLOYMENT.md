# Розгортання Home Remote v0.1.0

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
git switch codex/v0.1.0
git pull --ff-only origin codex/v0.1.0
git rev-parse HEAD
getent group home-remote-uinput
stat -c '%U:%G %a' /dev/uinput
sudo ss -ltnp 'sport = :8096'
```

За наявності локальних змін спершу збережіть їх. Нову копію можна отримати через
`git clone --branch codex/v0.1.0 https://github.com/shpak-d/home-remote.git ~/home-remote`.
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

Очікується78тестів без Windows skip. Це також перевіряє тестовий процес при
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

Спершу backup (крок12), збережіть попередній image ID і commit. Наприклад:

```bash
docker image tag home-remote:0.1.0 home-remote:previous
git rev-parse HEAD
git fetch origin
git pull --ff-only origin codex/v0.1.0
docker compose build --pull home-remote
docker compose up -d --no-deps home-remote
docker compose exec -T home-remote python -m home_remote healthcheck
```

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

Для image rollback без зміни DB, якщо schema сумісна:

```bash
docker compose stop home-remote
docker image tag home-remote:previous home-remote:0.1.0
docker compose up -d --no-deps --no-build home-remote
```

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
вузькі правила для original destination. Спершу збережіть `sudo iptables-save`.

```bash
sudo iptables -S DOCKER-USER
sudo iptables -I DOCKER-USER 1 -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN
sudo iptables -I DOCKER-USER 2 -p tcp -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP
```

Другий rule блокує решту forwarded джерел тільки на цей original IP/port. Host
loopback healthcheck й CLI не проходять через DOCKER-USER. Збереження правил після
boot виконайте наявним механізмом firewall хоста після acceptance; не встановлюйте
новий менеджер автоматично. Відкат лише власних правил:

```bash
sudo iptables -D DOCKER-USER -i enp4s0 -p tcp -s 192.168.0.0/24 -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-lan -j RETURN
sudo iptables -D DOCKER-USER -p tcp -m conntrack --ctorigdst 192.168.0.156 --ctorigdstport 8096 -m comment --comment home-remote-deny -j DROP
```

Для **native Docker nftables backend** DOCKER-USER немає. Після перегляду
`sudo nft list ruleset` використовуйте власну table/forward hook перед Docker
(приклад priority -1 за умови, що Docker forward chain priority0). Не редагуйте
Docker-owned tables. Власна table має бути відсутня перед створенням:

```bash
sudo nft list table inet home_remote
# Лише якщо table відсутня і priority підтверджено:
sudo nft -f - <<'EOF'
table inet home_remote {
  chain forward_guard {
    type filter hook forward priority -1; policy accept;
    meta l4proto tcp ct original ip daddr 192.168.0.156 ct original proto-dst 8096 ip saddr != 192.168.0.0/24 drop
    meta l4proto tcp ct original ip daddr 192.168.0.156 ct original proto-dst 8096 iifname != "enp4s0" drop
  }
}
EOF
```

Відкат лише власної table: `sudo nft delete table inet home_remote`. Синтаксис/priority
прикладу **не перевірено на цьому хості**; перед застосуванням перевірте через
`nft --check -f` у файл та звірте backend. Не відкривайте порт, якщо невідомо,
який варіант діє. Перевірте доступ із дозволеного LAN та забороненого сегмента;
інші Docker-проєкти повинні зберегти свою мережеву поведінку.
