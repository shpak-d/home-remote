# Home Remote — uinput PoC, етап 1

Це документація збереженого етапу1. Основний застосунок v0.1.0 описаний у README.md.
Перед real PoC зупиніть тільки `home-remote`, щоб уникнути дублювання пристроїв.

Локальний CLI для перевірки двох віртуальних Linux-пристроїв **Home Remote Mouse**
і **Home Remote Keyboard** із Docker-процесу UID **10001**. Архітектурний контекст —
[RESEARCH.md](RESEARCH.md), репозиторій — [shpak-d/home-remote](https://github.com/shpak-d/home-remote).

**Немає HTTP, WebSocket, авторизації, вебінтерфейсу, портів або мережевого API.**
Default command показує help і завершується: не відкриває uinput і не надсилає подій.
Реальні дії потребують одночасно `--backend uinput --execute` та явної CLI-команди.

## Швидкий старт без uinput

Потрібен Python 3.12; evdev для dry-run і unit-тестів не встановлюється.
Виконувати з кореня проєкту:

```bash
PYTHONPATH=src python3.12 -m home_remote_poc --settle-seconds 0 --linger-seconds 0 move --dx 20 --dy -5
PYTHONPATH=src python3.12 -m unittest discover -s tests -v
```

У PowerShell:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m unittest discover -s tests -v
python -m home_remote_poc --settle-seconds 0 --linger-seconds 0 release-check --seconds 0
```

Dry-run друкує JSON frames з `EV_SYN/SYN_REPORT`, утримання та завершення.
Він не імпортує evdev, не створює virtual devices і не відкриває `/dev/uinput`.
`info` лише читає метадані процесу/`stat`/DAC-access, а не input events.

## Docker dry-run

```bash
docker compose -f compose.poc.yaml build
docker compose -f compose.poc.yaml run --rm -T poc
docker compose -f compose.poc.yaml run --rm -T poc move --dx 20 --dy -5
docker compose -f compose.poc.yaml run --rm -T poc release-check --seconds 0
docker compose -f compose.poc.yaml run --rm -T --entrypoint python poc -m unittest discover -s tests -v
```

`compose.poc.yaml` взагалі не передає input devices. Runtime network mode — `none`,
root filesystem read-only, capabilities порожні, `no-new-privileges` увімкнено.
Build потребує інтернету для базового образу/apt/PyPI; готовий PoC працює без мережі.
evdev 2.0.0 зафіксований із source hash; Python base tag рухомий у межах 3.12,
apt packages і build tool downloads не є повністю відтворюваним lockfile.

## Реальні тести на сервері

Спочатку [HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md), потім [HOST_TEST.md](HOST_TEST.md).
Там наведено окремі ручні кроки створення групи `home-remote-uinput`, встановлення
udev-правила, визначення GID та додавання `compose.uinput.yaml`.
Жоден скрипт не змінює сервер автоматично.

Додатковий Compose-файл передає **лише `/dev/uinput:rw`**. Звичайні стандартні
devices Docker (`null`, `random` тощо) залишаються; фізичні input devices,
Xauthority, DISPLAY, DBus та X11 socket не передаються. evdev discovery `/dev/input`
явно вимкнено для pinned версії; не потрібно монтувати весь каталог для обходу помилки.

Кожна команда — окремий process і пара нових virtual devices. Перед дією є
1 s на hotplug (мінімум 0.5 s), після release — 0.25 s до destroy (мінімум 0.1 s).
За потреби адміністратор може збільшити ці інтервали до 5 s. Команда `devices`
дозволяє перевірити реєстрацію без input events. Між CLI-викликами стан не зберігається.

## Команди

Global options ставляться **перед** назвою команди. У таблиці показано тільки
частину після `python -m home_remote_poc` або після Compose service `poc`.
За замовчуванням усі приклади dry-run.

| Команда | Дія |
| --- | --- |
| `info` | UID/GID/groups, CapEff/NoNewPrivs, наявність uinput; без device creation |
| `list-keys` | Allowlist доступних фізичних keys/media |
| `devices --seconds 10` | Створення пристроїв без input, до 30 s |
| `move --dx 40 --dy -10` | Відносний рух, кожна вісь ±1000 |
| `click left` / `click right` | Down/SYN/up/SYN; middle також доступний |
| `scroll --y -1` / `scroll --x 1` | Вертикальні/горизонтальні signed wheel detents, ±10 |
| `key KEY_A` | Фізична клавіша; результат залежить від Linux layout/locks |
| `chord KEY_LEFTCTRL KEY_A` | 2–4 різні keys: modifiers, потім одна основна |
| `media volume-up` | Також volume-down, mute, play-pause, next, previous |
| `hold --keys KEY_LEFTSHIFT --buttons left --seconds 2` | Контрольоване утримання з нормальним release у finally |
| `release-check --keys KEY_LEFTCTRL KEY_LEFTSHIFT --buttons left right middle --seconds 2` | Утримання, release_all двічі, перевірка порожнього власного state |
| `crash-test --mode term --seconds 2` | SIGTERM, очікується cleanup і exit 143 |
| `crash-test --mode kill --seconds 2` | Linux SIGKILL, cleanup Python не виконується; Docker exit зазвичай 137 |
| `crash-test --mode exit --seconds 2` | Portable abrupt `os._exit(99)`, без finally |

`release-check` доводить звільнення **стану цього процесу** та формування release events.
Він не читає desktop/input stream і не може звільнити пристрої іншого живого процесу.
Не запускати реальні експерименти паралельно. Використовуйте фіксоване container name
з інструкції, щоб Docker відхилив випадковий другий тест.

Нормальне завершення, SIGINT/SIGTERM і Python exceptions запускають best-effort
release усіх власних keys/buttons у зворотному порядку та закриття обох devices.
Одна помилка release не пропускає інші кнопки; помилка дає nonzero exit і закриття fd.
Після SIGKILL/_exit kernel закриває fd при смерті процесу; чи коректно скинув state
сам Xorg/LightDM, потрібно спостерігати на сервері. `restart: "no"` навмисний для PoC:
аварійна тестова команда не перезапускається автоматично.

Це фізична клавіатура, а не Unicode backend: не передавати паролі чи особистий текст.
Тестувати у порожньому редакторі та безпечній ділянці desktop; media/combos можуть
мати реальні наслідки у активній програмі. Користувачі den/tv не додаються до групи
`input` або `home-remote-uinput`; потрібний GID додається тільки процесу контейнера.

## Склад і перевірки

- `src/home_remote_poc/`: allowlist, dry-run/uinput backends, state controller, CLI.
- `tests/`: unit та dry-run subprocess tests; реальні events у тестах не виконуються.
- `deploy/70-home-remote-uinput.rules`: приклад ручного host setup.
- [HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md): шість окремих read-only перевірок.
- [HOST_TEST.md](HOST_TEST.md): LightDM/den/tv/logout/reboot, crash tests і rollback.
- [TEST_RESULTS.md](TEST_RESULTS.md): фактичні локальні результати та невиконані host checks.
- [MIT](LICENSE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Наступні етапи Home Remote починаються після успішної host-матриці, а не тільки
після зелених dry-run tests. Прототип не налаштовує автозапуск і не займає порт 8096.
