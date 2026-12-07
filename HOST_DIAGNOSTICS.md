# Read-only діагностика цільового Linux-сервера

Виконувати на `192.168.0.156` через наявний SSH/термінал. Команди не встановлюють
пакети, не запускають контейнери, не змінюють Docker/udev/firewall/мережу.
`sudo` нижче потрібний лише для читання захищених системних даних.
Якщо команда відсутня/відмовлено в доступі — зафіксувати це, не встановлювати
пакети автоматично. Відповіді зіставляються з [TEST_RESULTS.md](TEST_RESULTS.md)
та [DEPLOYMENT.md](DEPLOYMENT.md).

## 1. Конфігурація Docker

```bash
docker version
docker compose version
docker context show
docker context inspect --format '{{json .Endpoints.docker.Host}}' "$(docker context show)"
docker info --format 'Server={{.ServerVersion}} OS={{.OperatingSystem}} Driver={{.Driver}} Cgroup={{.CgroupVersion}} Security={{json .SecurityOptions}}'
systemctl is-active docker
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
# З кореня копії проєкту: тільки обчислення конфігурації, без запуску.
docker compose -f compose.yaml config
```

Перевірити, що Docker context веде саме до цього сервера. Не виконувати host setup,
якщо CLI керує іншим Docker daemon. `/var/run/docker.sock` у rootful setup очікуваний;
не слід заради PoC змінювати права socket або додавати користувача до docker group.
Якщо доступу немає, адміністратор використовує вже дозволений спосіб доступу.

Вибіркове читання daemon config без друку proxy credentials:

```bash
sudo python3 - <<'PY'
import json
from pathlib import Path
p = Path('/etc/docker/daemon.json')
if p.exists():
    d = json.loads(p.read_text())
    print(json.dumps({k: d[k] for k in ('userns-remap', 'firewall-backend', 'iptables', 'ip6tables', 'userland-proxy') if k in d}, indent=2))
else:
    print('daemon.json absent; also inspect effective daemon flags/logs if needed')
PY
```

Відсутність опції у файлі не доводить її default: daemon може мати CLI flags.
Не редагувати daemon.json і не перезапускати Docker у межах цього PoC.

## 2. Rootless та user namespace

```bash
docker info --format '{{json .SecurityOptions}}'
systemctl --user is-active docker
cat /proc/self/uid_map
cat /proc/self/gid_map
getent group home-remote-uinput
```

`name=rootless` означає rootless daemon, `name=userns` — namespace remapping.
Maps тут належать поточній shell session, а не ще не створеному контейнеру.
Уже створений **власний PoC** додатково перевіряється в HOST_TEST через `info`
і `/proc/self/uid_map`, `/proc/self/gid_map` усередині контейнера.

Числовий `group_add` працює за обраного звичайного rootful setup без remap.
Якщо rootless/remap активний, зупинитися перед реальним тестом і окремо визначити
мапування host GID/device permissions; цей PoC не вимикає remap і не змінює daemon.
Джерела: [Docker rootless](https://docs.docker.com/engine/security/rootless/),
[userns-remap](https://docs.docker.com/engine/security/userns-remap/).

## 3. Версія udev та поточний uinput

```bash
udevadm --version
stat -c 'path=%n type=%F uid=%u gid=%g mode=%a device=%t:%T' /dev/uinput
udevadm info --query=all --name=/dev/uinput
getent group home-remote-uinput
```

У правилі використано final assignment `:=` (systemd-udev >=247). За старішої версії
не встановлювати це правило навмання. [udev manual](https://www.freedesktop.org/software/systemd/man/latest/udev.html).
За наданою діагностикою uinput вбудований у ядро: відсутність його в `lsmod` нормальна.
`modprobe` у плані не потрібний.

## 4. Мережева маска сервера

```bash
ip -o -4 addr show
ip -4 route show
ip -6 addr show
ip -6 route show
```

Адресу `192.168.0.156` знайти разом із її CIDR prefix та interface. Не припускати `/24`.
Для HP450G0 адміністратор уже підтвердив `192.168.0.0/24`, enp4s0; звірте актуальний
стан. Основний сервіс використовує CIDR allowlist. Старий PoC має `network_mode: none`.

## 5. Firewall backend

```bash
iptables --version
sudo iptables -t filter -S DOCKER-USER
sudo nft list tables
sudo ufw status verbose
sudo journalctl -u docker -b --no-pager -g 'firewall|iptables|nftables'
```

Якщо `nft list tables` показує native Docker tables, додатково прочитати лише їх:

```bash
sudo nft list table ip docker-bridges
sudo nft list table ip6 docker-bridges
```

Помилки «chain/table does not exist» тут є діагностикою, не приводом їх створити.
`iptables --version` з `nf_tables` означає iptables frontend поверх nft, а не обов'язково
native nftables backend Docker. Висновок робиться разом із daemon config/flags/logs
і фактичними tables. Для основного сервісу ручне обмеження Docker forwarding
описане в DEPLOYMENT.md; старий PoC не публікує порти.
Джерела: [Docker iptables](https://docs.docker.com/engine/network/firewall-iptables/),
[Docker nftables](https://docs.docker.com/engine/network/firewall-nftables/).

## 6. Доступність порту 8096

```bash
sudo ss -H -ltnp '( sport = :8096 )'
sudo ss -H -lunp '( sport = :8096 )'
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Перші дві команди перевіряють IPv4/IPv6 TCP/UDP listeners у момент запуску.
Docker може публікувати порт через NAT без окремого listening docker-proxy, тому
зіставити з published ports, Docker config і firewall rules. Порожній `ss` сам по собі
не є резервуванням порту чи остаточним доказом відсутності NAT mapping.
Не запускати test listener, не зупиняти знайдений сервіс і не звільняти порт автоматично.
Основний сервіс v0.1.0 публікує8096 лише після ручного запуску. Старий PoC порту не відкриває.
