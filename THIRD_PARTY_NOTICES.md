# Сторонні компоненти

Новий код Home Remote uinput PoC має ліцензію [MIT](LICENSE). Реалізації з phone-deck,
phone-control, remote-touchpad і remote-mouse не копіювалися й не перекладалися.
GPL-код та код з непідтвердженою ліцензією цих проєктів не включено.

## python-evdev 2.0.0

- Runtime dependency: [evdev 2.0.0 на PyPI](https://pypi.org/project/evdev/2.0.0/).
- Ліцензія: **BSD-3-Clause**; copyright (c) 2012–2025 Georgi Valkov.
- Повний notice: [licenses/python-evdev-LICENSE](licenses/python-evdev-LICENSE).
- Перевірений source snapshot:
  [`9508e5239ac50cd2ea9099519b3f17c9e3fc154d`](https://github.com/gvalkov/python-evdev/tree/9508e5239ac50cd2ea9099519b3f17c9e3fc154d).
- [UInput discovery hook](https://github.com/gvalkov/python-evdev/blob/9508e5239ac50cd2ea9099519b3f17c9e3fc154d/src/evdev/uinput.py#L297-L313)
  перекрито власним коротким subclass методом, який повертає `None`. Це вимикає
  optional discovery створеного event device; вихідний код методу upstream не скопійовано.
  Адаптер перевіряє точну версію evdev і не читає фізичні input devices.
- SHA-256 source archive за PyPI:
  `442fb3f4c8dfc9e61e901133c356220c02d663eca8f34722e0cecdd637eba504`.
  Docker builder використовує `--require-hashes`; wheel збирається локально у builder stage.

## Інструменти та образ

Python 3.12 має [PSF license та notices включених компонентів](https://docs.python.org/3.12/license.html).
Setuptools ([80.9.0](https://pypi.org/project/setuptools/80.9.0/)) та wheel
([0.45.1](https://pypi.org/project/wheel/0.45.1/)) потрібні лише на build stage (MIT);
GCC, libc development files і Linux headers — системні
build tools. Вони не переносяться в runtime stage цим Dockerfile. Числові Linux input
ABI-константи — інтерфейсні значення, а не перенесена GPL-реалізація ядра.

Базовий `python:3.12-slim-bookworm` містить ОС і бібліотеки з власними ліцензіями,
зокрема можливими GPL/LGPL-компонентами Debian. MIT застосунку не замінює їхні notices.
Під «без GPL-коду» для цього PoC мається на увазі відсутність запозиченої GPL-реалізації
у коді застосунку; Linux kernel/build tools та дистрибутив не оголошуються MIT.
Перед розповсюдженням готового image зберегти notices пакетів базового образу й
фактично встановленої бібліотеки. Повного SBOM-аудиту image ще не виконано.
