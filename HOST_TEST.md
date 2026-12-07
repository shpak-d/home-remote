# Перевірка uinput PoC на Linux Mint

Статус: **PoC перевірений адміністратором частково; точні результати — TEST_RESULTS.md.**
Для v0.1.0 використовуйте DEPLOYMENT.md. Перед real PoC зупиніть тільки `home-remote`, щоб не створювати дублікати пристроїв. Наявні група GID986 та udev-правило вже встановлені; не повторюйте їх створення/rollback без перевірки походження.
Фактичні локальні результати — [TEST_RESULTS.md](TEST_RESULTS.md).
Зміни хоста нижче виконуються тільки вручну адміністратором. Код не встановлює
правила, не створює host group, не перезавантажує ОС і не керує іншими Docker-проєктами.

## 1. Початкові умови та read-only перевірки

Працювати через вже наявний SSH до `192.168.0.156`, залишивши можливість фізичного
керування ноутбуком/телевізором. Копію проєкту розмістити в окремому каталозі,
наприклад `~/home-remote`, та перейти до нього. Передавання файлів/публікація у GitHub
не виконується цим PoC; `git clone` придатний після того, як код буде у репозиторії.

Виконати всі шість розділів [HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md): Docker config,
rootless/user namespace, udev, CIDR, firewall backend, порт 8096. Перевірити локальний
Docker context. Rootless/remap не вимикати; якщо вони активні, спочатку розібрати
GID mapping окремо. Решта інструкції припускає rootful Engine без userns-remap.

```bash
cd ~/home-remote
test -f compose.poc.yaml && test -f compose.uinput.yaml && test -f deploy/70-home-remote-uinput.rules
test -c /dev/uinput
id
udevadm --version
docker compose -f compose.poc.yaml config
```

Потрібен udev >=247 для `:=`. Host Python 3.12.3 змінювати не потрібно: runtime —
Python 3.12 в image. Порт 8096, мережеву маску та firewall правила цей етап не використовує.

## 2. Зафіксувати стан перед ручними змінами

Створюється тільки каталог результатів у цій копії проєкту; `.gitignore` його виключає.

```bash
mkdir -p host-results
date -Is | tee host-results/start.txt
stat -c '%u %g %a' /dev/uinput | tee host-results/uinput.mode.before
getent group home-remote-uinput | tee host-results/group.before
sudo test ! -e /etc/udev/rules.d/70-home-remote-uinput.rules
```

Якщо остання команда неуспішна, **не перезаписувати існуючий файл**. Порівняти його
вміст і з'ясувати походження; зафіксувати власний план backup/restore перед змінами.
Наведений rollback розрахований на відсутність цього rule перед початком тесту.

Якщо `getfacl` вже встановлено, зберегти ACL (встановлювати пакет для цього автоматично не потрібно):

```bash
if command -v getfacl >/dev/null 2>&1; then
  getfacl -p /dev/uinput > host-results/uinput.acl.before
fi
```

`group.before` має показати, чи група існувала раніше. Не видаляти її при rollback,
якщо вона вже існувала. За попередньою діагностикою очікувався `root:root 0600`, але
для повернення використовується **фактичний збережений стан**, а не припущення.

## 3. Ручне створення вузької групи та udev-правила

Цей розділ змінює host group, один udev file і права лише `/dev/uinput`.
Виконати `groupadd` **тільки якщо** попередній `getent` не знайшов групу:

```bash
sudo groupadd --system home-remote-uinput
```

Не додавати den/tv у цю групу чи загальну `input`. Визначити числовий GID:

```bash
export HOME_REMOTE_UINPUT_GID="$(getent group home-remote-uinput | cut -d: -f3)"
test -n "$HOME_REMOTE_UINPUT_GID"
printf 'Container supplementary uinput GID=%s\n' "$HOME_REMOTE_UINPUT_GID"
```

Встановити тільки нове правило; захисна перевірка не дозволяє мовчки замінити існуюче:

```bash
sudo test ! -e /etc/udev/rules.d/70-home-remote-uinput.rules && \
  sudo install -o root -g root -m 0644 deploy/70-home-remote-uinput.rules /etc/udev/rules.d/70-home-remote-uinput.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --action=change --subsystem-match=misc --sysname-match=uinput
sudo udevadm settle --timeout=10
stat -c 'uid=%u gid=%g mode=%a type=%F' /dev/uinput
```

Очікування: char device, UID 0, GID `$HOME_REMOTE_UINPUT_GID`, mode 660.
Якщо права інші — зупинити реальні тести й дослідити конфлікт правил, без chmod 777,
privileged, загальної input group або вимкнення security profiles. Для вбудованого
uinput не створюються modules-load файли й не виконується modprobe.

## 4. Build і dry-run без device mapping

```bash
docker compose -f compose.poc.yaml build
docker compose -f compose.poc.yaml run --rm -T poc
docker compose -f compose.poc.yaml run --rm -T poc info
docker compose -f compose.poc.yaml run --rm -T poc release-check --seconds 0
docker compose -f compose.poc.yaml run --rm -T --entrypoint python poc -m unittest discover -s tests -v
```

Default command — help без `ready`/`frame`. `info` має показати UID 10001,
CapEff=0, NoNewPrivs=1, `uinput: null`, без видимих фізичних events та DISPLAY/Xauthority.
Unit tests усередині Linux image перевірять і dry-run SIGKILL subprocess; вони не
мають права інжектувати реальні events. Під час build мережа потрібна; runtime мережі немає.

## 5. Перевірка merged Compose та ізоляції реального контейнера

```bash
docker compose -f compose.poc.yaml -f compose.uinput.yaml config
```

Перевірити: тільки один mapping `/dev/uinput:/dev/uinput:rw`, UID/GID 10001:10001,
supplementary GID вузької host group, cap_drop ALL, no-new-privileges, read_only,
network_mode none. Немає ports, privileged, host mounts, X11 environment/socket.
GID обов'язковий: без env Compose має відмовити в обчисленні реальної конфігурації.

Визначити коротку функцію **тільки в поточній SSH shell**:

```bash
poc() {
  docker compose -p home-remote-uinput-poc -f compose.poc.yaml -f compose.uinput.yaml \
    run --rm -T --name home-remote-uinput-poc poc --backend uinput --execute "$@"
}
```

Фіксоване ім'я не дозволяє запустити другий одночасний експеримент через цю функцію.
Якщо воно вже зайняте, перевірити owner/labels контейнера, а не видаляти його навмання.
Для PoC вибрано окремий Compose project `home-remote-uinput-poc`; майбутній основний
Home Remote та інші проєкти не зупиняються.

Спершу metadata без відкриття devices:

```bash
poc info
```

Очікування: UID 10001, groups містять потрібний GID, DAC readable/writable true,
CapEff/CapBnd нулі, NoNewPrivs=1, `physical_event_nodes_visible=false`,
`display_environment_present=false`. DAC metadata ще не доводять cgroup/LSM доступ:
наступний явний виклик створює devices **без input**:

```bash
poc devices --seconds 30
```

Поки він виконується, у другій SSH shell прочитати стан тільки цього контейнера:

```bash
docker inspect --format 'User={{.Config.User}} Network={{.HostConfig.NetworkMode}} Privileged={{.HostConfig.Privileged}}' home-remote-uinput-poc
docker inspect --format 'Devices={{json .HostConfig.Devices}} CapDrop={{json .HostConfig.CapDrop}} Security={{json .HostConfig.SecurityOpt}}' home-remote-uinput-poc
docker inspect --format 'Ports={{json .HostConfig.PortBindings}} Mounts={{json .Mounts}} Restart={{.HostConfig.RestartPolicy.Name}}' home-remote-uinput-poc
docker exec home-remote-uinput-poc python -m home_remote_poc info
docker exec home-remote-uinput-poc python -c 'from pathlib import Path; print(Path("/proc/self/uid_map").read_text()); print(Path("/proc/self/gid_map").read_text())'
```

У rootful/no-remap очікується identity mapping. За невідповідності не намагатися
обійти її `--user root`, `userns_mode: host`, capabilities або розширенням devices.

### Read-only спостереження лише virtual device metadata

У другій shell можна визначити:

```bash
poc_devices() {
  for file in /sys/devices/virtual/input/input*/name; do
    [ -r "$file" ] || continue
    IFS= read -r device_name < "$file"
    case "$device_name" in
      'Home Remote Mouse'|'Home Remote Keyboard') printf '%s: %s\n' "${file%/name}" "$device_name" ;;
    esac
  done
}
poc_devices
```

Під час `devices` мають існувати рівно дві записи з потрібними іменами; після
завершення — жодної. Це читання sysfs metadata, **не** відкриття input/event stream.
У production-коді немає event-device reader або `UInput.from_device()`.
Для діагностики hotplug також можна переглянути журнал LightDM/Xorg відповідної сесії,
не читати фізичні `/dev/input/event*` і не міняти Xauthority/xhost.

## 6. Явні функціональні команди

На ТВ спочатку відкрити безпечну ділянку desktop і порожній редактор. Курсор поставити
подалі від вимкнення, видалення та інших важливих кнопок. Поки команда чекає hotplug,
не змінювати focus і не друкувати на фізичній клавіатурі.

```bash
poc move --dx 40 --dy 0
poc move --dx -40 --dy 0
poc move --dx 0 --dy 20
poc click left
poc click right
poc scroll --y -1
poc scroll --y 1
poc scroll --x 1
poc scroll --x -1
```

Для scroll потрібне поле/вікно з реальною вертикальною та горизонтальною смугою.
Напрямок може залежати від desktop natural-scroll settings. Один detent має
спричиняти одне очікуване прокручування, а не накопичений потік.

У порожньому редакторі з відомою us-розкладкою:

```bash
poc key KEY_A
poc key KEY_B
poc key KEY_C
poc key KEY_BACKSPACE
poc chord KEY_LEFTSHIFT KEY_A
poc chord KEY_LEFTCTRL KEY_A
```

Очікування: фізичні A/B/C відповідають їхнім реальним Linux keycodes (B=48, C=46),
Shift+A і Ctrl+A працюють у вибраному редакторі. За ua-розкладки інші символи
очікувані: Unicode-незалежність не є завданням цього етапу. Не вводити паролі.

У сесії з multimedia handlers, кожну дію окремо спостерігати на ТВ:

```bash
poc media volume-up
poc media volume-down
poc media mute
poc media mute
poc media play-pause
poc media next
poc media previous
```

На LightDM media shortcut може бути заблокований політикою або не мати player.
Відсутність дії там фіксується окремо від неспроможності створити keyboard device.
PoC надсилає тільки media key, не викликає паралельно wpctl/playerctl.

## 7. Звільнення стану та штатний SIGTERM

Утримання modifiers/buttons може впливати на desktop. Ці експерименти виконувати
у безпечному вікні, без реальних файлів для drag/drop.

```bash
poc release-check --keys KEY_LEFTCTRL KEY_LEFTSHIFT --buttons left right middle --seconds 2
```

Очікуються `holding`, `released` з `held_count: 0`, `closed`, exit 0; наступний
`poc key KEY_A` у редакторі не має сприйматися як Ctrl+A або Shift+A.
`poc_devices` після завершення порожній. Друга release_all не створює зайвих transitions.

```bash
poc crash-test --mode term --keys KEY_LEFTSHIFT --buttons left --seconds 2
status=$?
printf 'SIGTERM exit=%s (expected 143)\n' "$status"
```

Очікуються `closed` і `interrupted` signal 15, exit 143; немає stuck Shift/left.
Це контрольований SIGTERM, який **повинен** виконати finally. Не позначати expected
nonzero exit як несправність Docker. Якщо є error під час release — тест не пройдено,
навіть якщо пристрої зникли при завершенні процесу.

## 8. Аварійне завершення: SIGKILL і abrupt exit

```bash
poc crash-test --mode kill --keys KEY_LEFTSHIFT --buttons left --seconds 2
status=$?
printf 'SIGKILL Docker exit=%s (expected 137)\n' "$status"
poc_devices
```

Очікуються `holding`, `crash_trigger`, відсутність Python `closed`/`released`;
обидва virtual devices зникають. **На ТВ окремо перевірити**, що Shift і left
відпущені: звичайний рух фізичною мишею не тягне об'єкт, `poc key KEY_A` не має Shift.
Exit 137 сам не доводить звільнення стану Xorg. Якщо стан завис, зафіксувати FAIL,
припинити реальні експерименти й відновити локальне керування фізичним пристроєм;
не починати наступний етап Home Remote.

Додатково перевірити аварію без signal handler:

```bash
poc crash-test --mode exit --keys KEY_LEFTSHIFT --buttons left --seconds 2
status=$?
printf 'Abrupt exit=%s (expected 99)\n' "$status"
poc_devices
```

Для зовнішнього Docker kill у першій shell:

```bash
poc hold --keys KEY_LEFTSHIFT --buttons left --seconds 30
```

Дочекатися `holding`. У другій shell перевірити project label, потім зупинити
**саме цей** тестовий контейнер:

```bash
docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' home-remote-uinput-poc
# Продовжувати тільки якщо відповідь рівно home-remote-uinput-poc.
docker kill --signal KILL home-remote-uinput-poc
poc_devices
```

Повторити observation відсутності stuck state. Утримання має hard limit 30 s,
тому природне завершення раніше за kill означає, що зовнішній crash test не відбувся.
`restart: "no"` не дозволяє повторити небезпечну дію автоматично.

## 9. Матриця LightDM, den, tv та logout

Кожна команда запускається із SSH адміністратором; пристрій не залежить від UID
активного графічного користувача. Вхід/вихід і focus у потрібне поле робляться локально.
Не автоматизувати login і не надсилати справжній пароль через PoC.

| Контекст | Що зробити | Що записати |
| --- | --- | --- |
| LightDM перед login | `poc devices`, move, left/right click, KEY_A/Backspace у тестовому непарольному полі, release-check, term/kill | Видимий рух/клік, фізичні клавіші, cleanup, virtual devices до/після |
| den, UID 1000 | Після ручного входу виконати команди розділів 6–8 у порожньому editor/window | Mouse, X/Y scroll, key/chord/media, absence of stuck state |
| tv, UID 1001 | Після ручного входу повторити ту саму послідовність | Окремі результати, не переносити PASS із den автоматично |
| Після logout den → LightDM | Знову devices/move/click/key/release/kill | Greeter hotplug після завершення user session |
| Після logout tv → LightDM | Аналогічно | Немає залежності від сесії tv |
| Перемикання den↔tv, якщо використовується | Залишити тільки безподієву `devices --seconds 30`, перемкнути користувача; потім окремий явний move/key у новій сесії | Пристрої підхоплює активна seat0 session; жодного доступу до Xauthority |

Для підтвердження контексту read-only:

```bash
loginctl seat-status seat0
loginctl list-sessions
id den
id tv
```

У секції перемикання спочатку дочекатися завершення `devices`, щоб наступний
one-shot із фіксованим container name не конфліктував. Це не тест безперервного
WebSocket-вводу чи маршрутизації тексту — таких компонентів тут немає.

## 10. Після перезавантаження сервера

Адміністратор обирає час перезавантаження з урахуванням інших служб; PoC не виконує
reboot автоматично. Після вже виконаного планового reboot і **до графічного login**
підключитися через SSH й повторити:

```bash
cd ~/home-remote
getent group home-remote-uinput
stat -c 'uid=%u gid=%g mode=%a type=%F' /dev/uinput
export HOME_REMOTE_UINPUT_GID="$(getent group home-remote-uinput | cut -d: -f3)"
docker compose -f compose.poc.yaml -f compose.uinput.yaml config
```

Очікується, що GID/mode 660 збережено udev без ручного chmod. Знову визначити `poc`
і `poc_devices` з розділу 5 у новій shell. Повторити LightDM tests, login den/tv,
release-check і crash tests. Якщо потрібен chmod після кожного reboot — **FAIL**.

Контейнер не має автозапуску: після reboot реальний тест починається лише явною
адміністративною командою. Відсутність PoC-контейнера до цього є очікуваною поведінкою.

## 11. Запис результатів і критерій успіху

Для кожного контексту створити власну нотатку в `host-results/`, наприклад:

```text
Дата/час:
Mint/kernel/Docker/udev:
Docker rootless/remap:
uinput uid/gid/mode до/після reboot:
Контекст: LightDM / den / tv / logout / cold boot
Точна команда і exit code:
Очікувана подія:
Видимий результат на ТВ:
Virtual devices під час/після:
Stuck keys/buttons після release/SIGTERM/SIGKILL: так/ні
PASS / FAIL / НЕ ПЕРЕВІРЕНО:
```

У PoC-logs лише metadata/коди явних тестових клавіш, а не Unicode/password input.
Не додавати до GitHub паролі, повні конфігурації інших служб чи секрети з host logs.
Оновити TEST_RESULTS.md лише фактично отриманими даними.

Успіх етапу: усі потрібні input actions і cleanup підтверджені для den/tv і greeter,
після logout та reboot; UID/GID/capabilities/device isolation підтверджено; SIGKILL
не залишає desktop у stuck state. Усі неперевірені або failed checks лишають етап
відкритим; зелені unit tests самі по собі не дозволяють перейти до backend/UI.

## 12. Видалення PoC і скасування host changes

Спочатку переконатися, що поточний контейнер має label нашого project (розділ 8).
Зупинити тільки його, якщо він ще виконується:

```bash
docker stop --time 10 home-remote-uinput-poc
```

Для `--rm` контейнера normal exit автоматично видалить його. Якщо він залишився
у stopped state, видалити тільки це ім'я:

```bash
docker rm home-remote-uinput-poc
docker compose -p home-remote-uinput-poc -f compose.poc.yaml down
docker image rm home-remote-uinput-poc:local
```

«No such container» після auto-remove — очікувано. Не використовувати `docker system prune`,
`container prune`, видалення всіх images/volumes або `down` іншого project. Build cache
можна лишити; очищення загального cache не потрібне для rollback.

Якщо rule встановлено саме цим тестом і не змінювалося іншими адміністраторами:

```bash
sudo cmp deploy/70-home-remote-uinput.rules /etc/udev/rules.d/70-home-remote-uinput.rules
# Лише за однакового вмісту й підтвердженого походження:
sudo rm -- /etc/udev/rules.d/70-home-remote-uinput.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --action=change --subsystem-match=misc --sysname-match=uinput
sudo udevadm settle --timeout=10
```

Звірити збережені mode/owner/ACL з розділу 2. Якщо inode залишив тестові права,
вручну відновити **власний snapshot**, тільки якщо за цей час не було інших змін:

```bash
cat host-results/uinput.mode.before
read -r PREVIOUS_UID PREVIOUS_GID PREVIOUS_MODE < host-results/uinput.mode.before
sudo chown "$PREVIOUS_UID:$PREVIOUS_GID" /dev/uinput
sudo chmod "$PREVIOUS_MODE" /dev/uinput
if [ -s host-results/uinput.acl.before ] && command -v setfacl >/dev/null 2>&1; then
  sudo setfacl --restore=host-results/uinput.acl.before
fi
stat -c '%u %g %a' /dev/uinput
```

Якщо ACL були, але відновити їх неможливо, rollback не позначати повним. Зняття rule
прибирає постійний PoC override; після наступного reboot перевірити початкову політику.
Наявні правила інших програм не видаляти.

Групу видаляти **лише якщо її створили для цього PoC**, файл `group.before` порожній,
нових користувачів/інших споживачів немає, а device owner/group уже відновлено:

```bash
getent group home-remote-uinput
getent passwd | awk -F: -v gid="$HOME_REMOTE_UINPUT_GID" '$4 == gid {print $1}'
# Після перевірки відсутності споживачів:
sudo groupdel home-remote-uinput
unset HOME_REMOTE_UINPUT_GID
unset -f poc poc_devices
```

Код/результати можна лишити для review. Сам каталог проєкту не видаляється рекурсивною
командою. Жодних firewall/LightDM/Xorg/network конфігурацій цей план не змінював,
тому для них не потрібні «зворотні» зміни.
