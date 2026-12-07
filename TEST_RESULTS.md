# Фактичні результати етапу 1

Дата: **7 грудня 2026 року** (Europe/Kyiv).
Стан: **код і локальні dry-run/unit перевірки готові; перевірка сервера очікується**.

## Локальне середовище та виконані тести

Середовище автора: Windows, bundled CPython **3.12.16**, 64 bit.
Тести не встановлювали залежностей і не мали evdev/uinput. Виконано:

```text
PYTHONPATH=src python -m unittest discover -s tests -v
Ran 38 tests
OK (skipped=1)
```

Фактичний результат остаточного набору: **37 PASS, 1 SKIP, 0 FAIL**.
Пропущено `test_sigkill_never_runs_python_cleanup`: реальна семантика Linux SIGKILL
недоступна на Windows. Він запуститься у Linux image під час серверних unit tests.

Підтверджено локально:

- Balanced down/up та SYN у dry-run, обидві осі руху/scroll, physical keycodes.
- Duplicate down/up, зворотний release_all, chords зі збереженням вже затиснутого modifier.
- Validation до backend creation, явний `--execute`, help/info без пристроїв.
- Відмова за неправильного real/effective UID та іншої версії evdev до створення пристроїв.
- Обидва virtual-device definitions, вимкнення optional event discovery та cleanup
  після partial creation через **fake evdev adapter**, а не справжній kernel.
- Обробка partial write/release failure з продовженням cleanup інших кнопок.
- Окремий dry-run subprocess з SIGTERM: exit 143, release frames і closed.
- Окремий dry-run subprocess з `os._exit(99)`: cleanup не виконується.

Ці результати **не доводять** роботу реального uinput, Docker cgroups або LightDM.

Додатково перевірено синтаксис усіх 9 Python-файлів parser-ом Python 3.12,
`pyproject.toml` через stdlib `tomllib`, існування локальних Markdown links і баланс
code fences. Спроба `bash -n` для прикладів команд не дала результату: Git Bash
не зміг стартувати в Windows sandbox (`NtCreateDirectoryObject`, access denied).
Це обмеження запуску shell, а не зафіксована синтаксична помилка host-команд.
Автоматичну Bash-перевірку не позначено успішною; команди пройшли ручний review.

## Невиконані перевірки

Docker CLI/daemon у локальному середовищі відсутні; WSL не встановлено.
Збирання image, `docker compose config`, встановлення evdev та реальне відкриття
`/dev/uinput` **не виконувалися**. Direct shell download з PyPI також був недоступний
через DNS; version/license/source hash перевірено через вебджерело PyPI та GitHub source,
без заяви про локальне встановлення чи перевірку завантаженого archive.

| Цільова перевірка | Результат |
| --- | --- |
| Image build Python 3.12 + evdev 2.0.0 | НЕ ПЕРЕВІРЕНО |
| Обчислення Compose самим Docker Compose | НЕ ПЕРЕВІРЕНО |
| Rootless/userns фактичного Engine | НЕ ПЕРЕВІРЕНО |
| udev version / права / GID після reboot | НЕ ПЕРЕВІРЕНО |
| UID 10001, CapEff=0, NoNewPrivs=1 у контейнері | НЕ ПЕРЕВІРЕНО |
| Тільки uinput mapping, без physical events/X11/network | НЕ ПЕРЕВІРЕНО runtime |
| Mouse/key/chord/media на LightDM | НЕ ПЕРЕВІРЕНО |
| Mouse/key/chord/media у den | НЕ ПЕРЕВІРЕНО |
| Mouse/key/chord/media у tv | НЕ ПЕРЕВІРЕНО |
| Logout / fast user switch | НЕ ПЕРЕВІРЕНО |
| SIGTERM і SIGKILL з реальними held keys/buttons | НЕ ПЕРЕВІРЕНО |
| Відсутність stuck state Xorg після device removal | НЕ ПЕРЕВІРЕНО |
| Відновлення початкових host permissions/ACL | НЕ ПЕРЕВІРЕНО |
| CIDR, firewall backend, порт 8096 на сервері | НЕ ПЕРЕВІРЕНО |

Виконати [HOST_DIAGNOSTICS.md](HOST_DIAGNOSTICS.md) і [HOST_TEST.md](HOST_TEST.md).
Додати сюди тільки спостережені результати з датою, командами, exit codes і контекстом.
Жодних змін цільового сервера під час підготовки PoC не зроблено.
