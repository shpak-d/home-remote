# Home Remote — дослідження та проєктування

Дата дослідження: **7 грудня 2026 року** (Europe/Kyiv). Статус: **архітектурна рекомендація до погодження**.

## 0. Межі дослідження та достовірність

Виконано статичне читання вихідного коду чотирьох репозиторіїв через GitHub API, перегляд manifest-файлів залежностей, ліцензій, історії комітів, releases та всіх відкритих issues/PR. Для важливих питань перевірено документацію Linux, Docker, X.Org, Apple/WebKit, W3C та бібліотек. Аналіз не обмежувався README. Посилання на код нижче закріплено за повними commit SHA; issues та документація можуть змінюватися.

**Не виконувалося:** встановлення залежностей, збирання чи запуск досліджуваних застосунків, підключення до Linux-сервера, вимірювання затримки/CPU/RAM, випробування на телефонах, зміна udev, Docker, firewall, LightDM або Xorg. Створено лише цей звіт. Наведені конфігурації та структура файлів — проєкт майбутньої реалізації, а не розгорнутий застосунок.

Позначення:

- **Код** — безпосередньо прочитана реалізація у зафіксованій версії.
- **Документація** — опис автора, стандарт або офіційна документація; це не результат випробування на цільовому сервері.
- **Висновок** — обґрунтований результат статичного аналізу.
- **Проєкт** — запропоноване рішення Home Remote, яке ще потрібно реалізувати й перевірити.
- **Не перевірено** — даних або доступу для підтвердження немає.

HP ProBook 450 G0, Mint 22.3, Python 3.12.3, X11, LightDM, `seat0`, поточний `DISPLAY=:0`, користувачі `den`/1000 і `tv`/1001, IP `192.168.0.156`, порт 8096 та `CONFIG_INPUT_UINPUT=y` прийнято з наданої діагностики. Поточну зайнятість порту, маску мережі, версії Docker/udev/Xorg і властивості реальних мобільних пристроїв повторно не перевірено.

### Зафіксовані версії та стан розроблення

Дати в цій таблиці — **UTC з GitHub**, а кількість комітів — історія default branch, повернута API. Для remote-touchpad прочитано чотири сторінки історії: 100 + 100 + 100 + 40. Для решти повна історія помістилася на одну сторінку. Кількість issues відокремлено від PR.

| Репозиторій | Досліджений commit SHA | Дата останнього коміту UTC | Комітів | Відкриті issues / PR | Релізи та активність |
| --- | --- | --- | ---: | ---: | --- |
| [smit-shah-GG/phone-deck](https://github.com/smit-shah-GG/phone-deck) | [`a6dda92396f30e18761647daa73b97ad3cc61519`](https://github.com/smit-shah-GG/phone-deck/commit/a6dda92396f30e18761647daa73b97ad3cc61519) | 2026-07-09 23:43:09 | 32 | 0 / 0 | 3 GitHub releases; останній [v3.0.1](https://github.com/smit-shah-GG/phone-deck/releases/tag/v3.0.1). Коміти концентруються в червні–липні 2026. |
| [programadorisgod/phone-control](https://github.com/programadorisgod/phone-control) | [`26767c6b3aea1190d27a86466018aaacf0794d66`](https://github.com/programadorisgod/phone-control/commit/26767c6b3aea1190d27a86466018aaacf0794d66) | 2026-11-08 18:54:05 | 3 | 0 / 0 | GitHub releases немає. Початковий коміт 27.10.2026; два наступні додають Windows і виправлення UI/setup. |
| [Unrud/remote-touchpad](https://github.com/Unrud/remote-touchpad) | [`b0b6df3b02b140dc00e6a30c6d59ca03f9379e54`](https://github.com/Unrud/remote-touchpad/commit/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54) | 2026-12-06 22:12:33 | 340 | 12 / 3 | Розроблення з 2018 року; 44 releases, останній [v1.5.6](https://github.com/Unrud/remote-touchpad/releases/tag/v1.5.6). Є CI та кілька платформних backend. |
| [rust17/remote-mouse](https://github.com/rust17/remote-mouse) | [`2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be`](https://github.com/rust17/remote-mouse/commit/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be) | 2026-12-06 02:54:32 | 89 | 0 / 0 | 21 release records; останній [v1.2.0-rc.2](https://github.com/rust17/remote-mouse/releases/tag/v1.2.0-rc.2). Наприкінці історії додано новий Rust-сервер; Python-сервер також залишається. |

Джерела стану: GitHub API для [phone-deck](https://api.github.com/repos/smit-shah-GG/phone-deck), [phone-control](https://api.github.com/repos/programadorisgod/phone-control), [remote-touchpad](https://api.github.com/repos/Unrud/remote-touchpad), [remote-mouse](https://api.github.com/repos/rust17/remote-mouse), відповідні `/commits`, `/releases`, `/issues?state=open&per_page=100`. `pushed_at` не прирівнюється до дати коміту default branch: наприклад, у phone-deck metadata показує push у листопаді, але досліджений HEAD має липневу дату. Кешована HTML-сторінка remote-mouse показувала іншу кількість комітів; тут використано повніший результат API. Жоден із чотирьох репозиторіїв API не позначав archived.

## 1. Короткий підсумок

**Рекомендація: власна невелика реалізація на Python 3.12 + FastAPI + WebSocket + python-evdev/uinput + Vanilla JavaScript, з вибірковою адаптацією MIT-коду.** Повний форк будь-якого з чотирьох проєктів потребуватиме більше перероблення, ніж компактний застосунок під конкретні вимоги.

1. **uinput — правильна основа для миші, фізичних клавіш і мультимедійних клавіш до входу в систему.** Віртуальний пристрій створюється на рівні ядра; він не потребує `DISPLAY` чи Xauthority контейнера. Приймання його LightDM і сесіями den/tv необхідно окремо перевірити на сервері. [Linux uinput][S-kernel]
2. **Достатньо передати контейнеру `/dev/uinput` і вузьку додаткову групу.** Процес може працювати з UID 10001, без capabilities і `privileged`. Поточний режим `0600 root:root` для цього недостатній: після погодження потрібне постійне udev-правило. [Docker container specification][S-compose-container], [udev][S-udev]
3. **Сам uinput не розв'язує незалежний від розкладки український текстовий ввід.** Потрібні окремі режими фізичних клавіш і тексту. Для автоматичного тексту us/ua рекомендований обмежений X11-агент активної сесії; для greeter це окрема інтеграція, а не властивість контейнера. Без такого агента автоматична незалежність від поточної розкладки не гарантується.
4. **Три клієнти можуть залишатися підключеними одночасно, але введення має належати одному контролеру на короткий час.** Це запобігає змішуванню курсора, Ctrl/Shift та drag різних людей. Усі натиснення відстежуються за з'єднанням і відпускаються після втрати керування.
5. **HTTP достатній для основного інтерфейсу та `ws://`.** На LAN-IP не буде service worker і частини secure-context API. Apple підтримує ручне додавання на домашній екран; це не потребує service worker. Збереження авторизації та standalone перевіряються на конкретних версіях iOS/iPadOS. [WebKit 16.4][S-webkit164], [WebKit 26][S-webkit26], [Secure Contexts][S-secure]
6. **Жоден досліджений проєкт не можна прийняти як готове безпечне рішення для LightDM.** У phone-control є помилка таблиці літер та неповне звільнення стану, у phone-deck — ASCII-текст і зовнішні ресурси, remote-touchpad має GPL-3.0-or-later, а ліцензія всього remote-mouse не встановлена однозначно. Деталі й докази — нижче.

## 2. Порівняльна таблиця репозиторіїв

Таблиця описує **код зазначених SHA**, без заяв про результати запуску. «Можливо» означає необхідність власного пакування та перевірки.

| Ознака | phone-deck | phone-control | remote-touchpad | remote-mouse |
| --- | --- | --- | --- | --- |
| Backend | Python/FastAPI, окремий root-helper для системних дій | Node.js HTTP/`ws` + дочірній C-драйвер | Go; X11, portal, uinput та інші backend | Новий native Rust + збережений Python/FastAPI backend |
| Frontend | Великий Vanilla JS + Jinja HTML, Tailwind CDN | Vanilla JS/HTML/CSS, локальні файли | ES modules, HTML/CSS, вбудовані assets | TypeScript/Vite, PWA build; кілька UI-модулів |
| Транспорт вводу | JSON WebSocket `/ws/input`; окремий `/ws` для стану | JSON WS; далі текстові команди через stdin C-процесу | Короткі текстові WS-команди `m`, `b`, `s`, `t`, `k` | Бінарні opcodes вводу, JSON відповіді мультимедіа |
| Linux-емуляція | python-evdev UInput | `/dev/uinput`, ioctls і `input_event` | XTest або uinput; portal залежить від сесії | Rust: X11/XTest. Python: PyAutoGUI; clipboard для тексту |
| Мультитач | Pointer Events, 1/2 пальці | Pointer Events, 1/2 пальці, long press drag | Touch Events; 1/2/3 finger taps, tap-drag | Pointer Events; double-tap drag, 3 finger drag, cancel/reset |
| Прокручування | Тачпад вертикальний; backend має обидві осі | UI двома пальцями вертикальний; backend має обидві осі | Обидві осі, накопичення; поведінка залежить від backend | Обидві осі; scroll бере один із двох pointer |
| Чутливість/прискорення | Константи 3.0 / 0.06; множник залежить від відстані однієї події | Регульована чутливість, прискорення on/off за відстанню події | Швидкість за часом, інтерполяція кривої окремо по осях | Чутливість і scroll sensitivity; у touchpad-класі окремої кривої прискорення немає |
| Об'єднання рухів | Немає в основному touchpad path | Немає в основному touchpad path | Накопичення дробів, default 30 updates/s | Дробові накопичувачі; передавання з callbacks подій |
| Мобільний текст | Diff довжини поля; ASCII, без composition | Очищення input після кожної події; неповний UTF-8, помилкова карта літер | Окреме textarea з кнопкою надсилання; desktop keydown | Composition/beforeinput, realtime/draft; можливості backend різняться |
| Авторизація | PIN+scrypt → JWT HttpOnly/SameSite cookie | Спільний persistent token, URL/localStorage; кілька часткових захистів | Випадковий shared secret у fragment, HMAC challenge | У прочитаних WS/HTTP handlers автентифікації немає |
| Стан кількох клієнтів | Спільний UInput, немає обліку утримань клієнта | Спільний драйвер, disconnect відпускає 3 кнопки всіх клієнтів | Спільний controller, немає per-client cleanup | Є owner для drag і cleanup; це не повний арбітраж клавіатури |
| Перепідключення | 2 s, спроба відновлення при visible | 2.5 s після close; visible лише wake lock | Показує закриття, автоматичного reconnect у main/socket немає | 3 s reconnect, foreground probe; reset жестів |
| LightDM | uinput path перспективний; штатний user-service залежить від графічної сесії | uinput path перспективний; штатне встановлення орієнтоване на користувача | uinput build перспективний; X11/portal самі не вирішують greeter | Поточний Linux backend прив'язаний до доступного X-сервера |
| Docker | Можливо після суттєвого спрощення | Можливо з окремим build C/Node | Можливо для uinput build | Можливо, але X11 auth і платформне пакування зайві для цілі |
| Повністю локальні ресурси | Ні: CDN і Google Fonts у HTML | У прочитаному frontend зовнішніх CDN немає | Основні assets локальні | Build assets локальні; перевірити debug/PWA build |
| Ліцензія власного коду | MIT | MIT | GPL-3.0-or-later у headers + GPLv3 COPYING | Немає LICENSE/COPYING у дереві; Rust workspace містить `license = "MIT"`, повне покриття не підтверджено |
| Підтримуваність | Є pytest; багато зайвих підсистем і великий UI-файл | Дуже мало історії, тестів у дереві не знайдено | Найдовша історія, розділені backend, CI | Є численні тести; одночасно два серверні стеки, міграція свіжа |

Основні докази: [PD-hid], [PD-input-js], [PD-ws], [PD-deps], [PC-server], [PC-driver], [PC-gestures], [PC-keyboard], [RT-main], [RT-queue], [RT-touch], [RT-uinput], [RT-x11], [RM-web], [RM-linux], [RM-touch], [RM-keyboard], [RM-transport], [RM-py-deps].

## 3. Архітектура та аналіз кожного проєкту

### 3.1. smit-shah-GG/phone-deck

**Код.** `app/main.py` створює FastAPI, static/template routes, фонове збирання телеметрії та два WebSocket. `app/hid.py` ліниво створює один `UInput` і серіалізує доступ через `threading.Lock`. `deckd/daemon.py` та `deckd/actions.py` відокремлюють привілейовані системні дії; таблиця дій задає фіксовані argv та валідацію параметрів. Це корисний зразок межі дозволених операцій, але reboot, GPU, режими роботи та інші дії не потрібні Home Remote. [PD-main], [PD-hid], [PD-actions]

**Миша.** `_capabilities()` оголошує фізичні клавіші, 3 кнопки й `REL_X/Y/WHEEL/HWHEEL`. `handle()` приймає `move/scroll/click/text/key/combo`; `_tap()` натискає modifiers, клавішу, потім відпускає у зворотному порядку. `button()` забезпечує down/up для вводу на відео. Основний touchpad використовує `Map(pointerId)`, pointer capture, one-finger move/tap, two-finger vertical scroll/right tap. Формула `f = 3 * (1 + hypot(dx,dy) * 0.06)` залежить від розміру події, а не фізичної швидкості пальця. Налаштувань цих коефіцієнтів у цьому UI path немає. Горизонтальний scroll у backend є, у цьому жесті він не надсилається. [PD-hid], [PD-input-js]

**Клавіатура.** `CHAR_MAP` — явна US ASCII-карта. Непідтриманий символ `handle(t="text")` просто пропускає: український текст не вводиться. При активній ua-розкладці навіть ASCII-карта дасть інші символи. Diff поля `kbd` порівнює лише довжину: заміна слова такої самої довжини губиться, заміна в середині інтерпретується неправильно; немає composition transaction. Спеціальні клавіші й combos — короткі tap, а не повна модель утримуваних Ctrl/Shift. [PD-hid], [PD-input-js]

**Авторизація.** PIN хешується salted scrypt, порівняння через `hmac.compare_digest`; JWT HS256 зберігається в HttpOnly/SameSite=Strict cookie. Є глобальне блокування після 5 невдач з наростанням до 15 хвилин. Стан блокування лише в RAM; JWT має спільний `sub="deck"`, механізму окремого відкликання пристрою в цих модулях немає. WS перевіряє cookie при підключенні; явних Origin/Host allowlist та повторної перевірки exp у циклі немає. [PD-auth], [PD-config], [PD-login], [PD-ws]

**Ширші права авторизованого клієнта.** Коментар `commands.py` називає commands.json «локальним довіреним» файлом, однак `cfgedit.EDITABLE` включає `commands`, а authenticated `/config/{name}` дозволяє його перезаписати після лише JSON syntax validation. `/commands/run` потім виконує `run` string через `bash -lc` з правами web-app user. Отже клієнт із чинним PIN/JWT фактично отримує можливість задати shell-команду, хоча root-helper має власну allowlist. Це не unauthenticated exploit, але прямо суперечить потрібній моделі Home Remote. Також root-registry `perfmode` містить статичний `sh -c`; з нього варто взяти принцип allowlist, а не ці дії. [PD-cfgedit], [PD-config-api], [PD-commands], [PD-actions]

**Кілька клієнтів і обриви.** `_broadcast()` робить snapshot набору підключень і обмежує send timeout до 1 s — корисне виправлення реальних, описаних у коментарях зависань. Проте input path не веде state клієнта, а disconnect не звільняє `vdown`. Lock запобігає перемішуванню одного виклику, але не конфлікту двох drag або modifiers між викликами. Автоперепідключення є, відновлення `visible` перевіряє readyState, але не виявляє гарантовано напівмертвий OPEN socket. [PD-main], [PD-ws], [PD-input-js]

**Цільове середовище.** Ядрове введення можна винести в системний контейнер. Штатний `systemd/phone-deck.service` — user-service графічної сесії з Hyprland/Tailscale припущеннями; він не забезпечує роботу до login. Залежності включають aiortc і faster-whisper, що зайві для пульта. HTML завантажує Tailwind CDN і Google Fonts, тому поточний UI порушує вимогу незалежності від інтернету. Мультимедіа використовує user-level `pactl/wpctl/playerctl`, а отже потребує правильної сесії та її sockets/bus. [PD-service], [PD-deps], [PD-html], [PD-audio]

**Якість.** Є тести auth/config/HID та інших модулів. `tests/test_hid.py` перевіряє карту й capabilities без створення пристрою; це не доводить роботу LightDM. Сильні сторони — явна карта клавіш, невеликий HID-модуль, hashed PIN. Слабкі — синхронний HID усередині async handler, broad exception swallowing, великий UI-файл, багато специфічних для автора підсистем. [PD-tests], [PD-ws]

### 3.2. programadorisgod/phone-control

**Код.** `backend/server.mjs` обслуговує HTTP і WebSocket бібліотекою `ws`. Він запускає `uinput_driver` через `spawn` і пише команди `MOVE/BTN/KEY/TEXT/...` у stdin. C-драйвер створює один комбінований клавіатурно-мишачий пристрій, вмикає всі keycodes 1…KEY_MAX і відносні осі. Залежностей Node лише дві: `ws`, `qrcode-terminal`. Це найменший із основних проєктів, але межа Node→C має недоліки. [PC-server], [PC-driver], [PC-deps]

**Жести.** `attachTouchpad()` має pointer capture, відстеження відстані та 350 ms long-press drag; tap <240 ms, 2-finger tap — right click. Чутливість зберігається в localStorage. Прискорення `1 + min(hypot(deltaX,deltaY)/14, 2)` прив'язане до одного callback; незалежного регулятора сили кривої немає. Two-finger scroll бере delta кожного пальця, тільки Y, ділить на 6 і відкидає малі значення без накопичення. Це може дати подвійний внесок двох пальців, нерівномірність і втрату повільного scroll. Окремий fast-scroll rail також є. [PC-gestures], [PC-scroll-rail]

**Помилка літер.** `char_to_keycode()` повертає `KEY_A + (c - 'a')`. Linux keycodes відповідають розташуванню клавіш, а не алфавітному порядку. Наприклад, для `b` ця формула дає 31 (`KEY_S`), для `c` — 32 (`KEY_D`), тоді як KEY_B=48, KEY_C=46. Це однозначний дефект статичного аналізу, а не виміряний результат запуску; числові значення звірено з [Linux input-event-codes.h][S-keycodes]. Карта `KEY_MAP_LINUX` для combos у Node виписана окремо й не виправляє текстовий C-path. Українські UTF-8 bytes не відображаються; є лише окремі іспанські ñ/Ñ, також залежні від системної розкладки. [PC-char-map], [PC-server]

**Мобільна клавіатура.** `hiddenInput` очищується після кожного `input`; немає `compositionstart/end`, контролю автозаміни та diff стабільного тексту. `keydown` використовується для Backspace/Enter, хоча мобільний IME може видаляти через beforeinput без придатного keydown. Modifiers реально утримуються на драйвері, але при socket close звільняються лише 3 кнопки миші. Ctrl/Shift можуть залишитися натиснутими до перезапуску/явного keyup. [PC-keyboard], [PC-close]

**Додаткова помилка жестів.** `handleEnd()` перевіряє `pointers.size` до видалення пальця. При швидкому піднятті двох пальців у двох подіях перше завершення може надіслати right click, друге — left click. `pointercancel` викликає той самий handler без окремого скасування tap. Фізичні UI-кнопки у `setupButton()` не захоплюють pointer, тому відпускання поза кнопкою потребує перевірки. [PC-gestures], [PC-keyboard]

**Авторизація й безпека.** За замовчуванням token — 3 random bytes у hex (24 біти); зберігається plaintext у `.pin`, в URL/QR/консольному журналі та localStorage браузера. Є timing-safe compare, maxPayload 2048, CSP і per-IP cooldown. Проте блокування перевіряється під час нового upgrade; обробник `type="auth"` на вже відкритому socket продовжує приймати спроби, не перевіряючи blocked state. Це обходить задуманий ліміт. Origin порівнюється з клієнтським Host лише за hostname, з додатковим дозволом localhost; port/scheme та окремий довірений Host не перевіряються. Це не повний захист від DNS rebinding/CSWSH. [PC-token], [PC-upgrade], [PC-auth-events]

**Межа протоколу.** `TEXT ${msg.text}\n` не екранує CR/LF, а C читає `fgets` і виконує кожен рядок як команду. Отже багаторядковий текст може перетворитися на команди драйвера, включно із завершенням драйвера. Це не доводить виконання shell, але є підтверджена відсутність ізоляції даних і команд. `stdin.write()` не обробляє backpressure, черга необмежена. [PC-text-dispatch], [PC-driver-parser]

**Мультимедіа.** На Linux `handleMediaCommand()` одночасно викликає `wpctl/playerctl` і надсилає media key. Якщо обидва шляхи працюють, volume може змінитися двічі, mute/play-pause — двічі перемкнутися. У контейнері user-level sockets можуть бути недоступні. Потрібен один обраний backend, без паралельного «fallback». [PC-media]

**Розгортання/якість.** `setup.sh` компілює, встановлює Node packages, змінює udev/firewall і створює desktop entries; його не виконували. Він використовує загальну групу `input` і не містить гарантії, що запущений користувач до неї належить. Сервер сам шукає наступний вільний порт і слухає `0.0.0.0`, що не відповідає фіксованому 8096 без змін. Manifest не має icons, apple-touch-icon у HTML не знайдено. Тестів у дослідженому дереві немає. [PC-setup], [PC-start], [PC-manifest], [PC-html]

### 3.3. Unrud/remote-touchpad

**Код.** Go HTTP server роздає вбудований frontend; `inputcontrol.Controller` відокремлює backend. `processCommand()` розбирає перший byte команди та аргументи, перевіряє кількість чисел, enum і валідність UTF-8. Контролер спільний для всіх WS. uinput-файл має build tag `uinput`; його наявність у репозиторії не означає, що будь-який готовий binary містить цей backend. [RT-main], [RT-controller], [RT-uinput]

**Жести/рух.** `Touchpad`, `calculateAccelerationMult()`: пороги переміщення 10/15/15 px, інтервал tap/drag 250 ms, кусково-лінійна крива швидкості 0/87/173/553 px/s. Враховується `event.timeStamp`; це корисніше за відстань одного callback. Водночас прискорення обчислюється окремо для X/Y, що змінює напрямок діагонального руху. One/two/three-finger taps відповідають left/right/middle; другий дотик після tap утримує ліву кнопку для drag. Scroll має обидві осі. `InputController` сумує дробові рухи/scroll, надсилає цілі частини й залишає остачу; default update-rate — 30 Hz. Це найкорисніший концептуальний зразок coalescing серед чотирьох. [RT-touch], [RT-queue], [RT-main]

**Текст.** UI має окрему textarea й надсилання готового рядка; desktop `Keyboard` обробляє keydown, пропускаючи Ctrl/Alt/composing. Набір спеціальних enum містить Super, стрілки, Home/End, Backspace/Delete/Return і media, але не повну модель Ctrl/Alt/Shift down/up, Tab/Escape. uinput backend читає `REMOTE_TOUCHPAD_UINPUT_KEYMAP` (default `defkeymap`) і зіставляє rune→key/modifiers; це не запит активної XKB-розкладки. Unsupported rune повертає помилку. [RT-keyboard], [RT-ui], [RT-keymap], [RT-uinput]

**X11-текст.** `x11Controller.keyboardKeys()` шукає keycode/modifiers; за відсутності символу тимчасово змінює порожній keycode через `XChangeKeyboardMapping`, надсилає XTest і відновлює mapping. У коді прямо зазначено race condition та є 200 ms пауза для такого символу. Це показує реальну ціну Unicode через X11; його не слід рекламувати як універсальний безкоштовний uinput Unicode. X11-controller має mutex і відхиляє Xwayland. Scroll X11 накопичує значення з дільником 20, тоді як uinput path безпосередньо передає wheel, тому відчуття backend різнитиметься. [RT-x11]

**Авторизація.** Випадковий secret default 12 bytes зберігається в URL fragment, який не надсилається HTTP-серверу. WS challenge — HMAC-SHA256, де відкритий challenge використовується як HMAC key, а secret як message. Генератор дає глобально близько 10 challenges/s із burst 10. Це не TLS і не заміна rate limit для короткого PIN: перехоплений challenge/response дозволяє перевіряти словникові варіанти offline. Shared secret не дає окремого відкликання пристроїв. [RT-main], [RT-socket]

**Origin.** Не слід вважати `golang.org/x/net/websocket.Handler` достатнім same-origin захистом. У використаному v0.63.0 стандартний `checkOrigin()` перевіряє, що Origin — придатний URL і не відсутній; порівняння з allowlist має зробити застосунок. У `main.go` такого порівняння немає. [RT-main], [RT-ws-origin]

**Підключення.** `main.mjs` створює Socket один раз і після close перемикає UI; reconnect loop не знайдено. Серверний handler не веде набору натиснутих кнопок кожного socket і не звільняє їх у defer. Спільний X11 mutex серіалізує операції, але не їхню семантику між людьми; у uinput-controller централізованого арбітра в цих файлах немає. Контейнеризація uinput build можлива, тоді як X11/portal додають session auth/DBus і не забезпечують незалежність від login. [RT-main], [RT-client-main], [RT-uinput], [RT-x11]

**Підтримка та відкриті обговорення.** Переглянуто всі 12 open issues і 3 open PR. Релевантні:

- [#82](https://github.com/Unrud/remote-touchpad/issues/82): користувач повідомляє про повільний китайський текст; це повідомлення, а не наше підтвердження. Відповідей на момент перевірки немає.
- [#23](https://github.com/Unrud/remote-touchpad/issues/23): scroll/Firefox. [Коментар автора](https://github.com/Unrud/remote-touchpad/issues/23#issuecomment-1906919096) звужує проблему до remote desktop portal і повідомляє, що X11/uinput відтворити не вдалося. Переносити цю issue як доведений баг uinput неправильно.
- [#77](https://github.com/Unrud/remote-touchpad/issues/77): автозапуск/сталі credentials; обговорення показує залежність portal від графічної сесії та підтвердження доступу.
- [#56](https://github.com/Unrud/remote-touchpad/issues/56): запит на velocity/inertia; існуюча крива прискорення не є інерційним рухом після відпускання.
- [PR #68](https://github.com/Unrud/remote-touchpad/pull/68): кращий мобільний keyboard passthrough; PR відкритий, його можливості не зараховано до дослідженого HEAD.
- [#87](https://github.com/Unrud/remote-touchpad/issues/87) і [PR #90](https://github.com/Unrud/remote-touchpad/pull/90): 3-finger swipe для workspace; у HEAD цього функціоналу немає.

Решта issues стосуються локалізації, launcher/tray, macOS/VMware, stylus і мережевої доступності. Наявність багаторічної історії та CI — позитивна ознака, але код GPL не підходить для прямого включення у заплановану permissive codebase без прийняття GPL-зобов'язань.

### 3.4. rust17/remote-mouse

**Код та актуальність.** У дослідженому HEAD вже є **новий Rust-сервер** у `server-rs/`, доданий у попередньому коміті 06.12.2026; паралельно зберігається Python-сервер у `server/`. Python manifest вимагає **>=3.13**, тому це не готова база для host Python 3.12.3. Не можна описувати цей репозиторій лише як старий FastAPI/PyAutoGUI застосунок. [RM-cargo], [RM-py-deps], [RM-web], [RM-py-web]

**Архітектура.** Rust використовує std TCP/threads, власні HTTP і RFC6455 framing, модулі protocol/media/platform. Вхід — бінарний opcode: move/scroll по 5 bytes (opcode + два signed i16), drag 2 bytes, UTF-8 text і key-action. Відповіді multimedia — JSON. З'єднання отримує owner ID; `InputState` має `drag_owner`, блокує чужі moves і clicks/scroll під час drag та звільняє owner при disconnect. Це корисний приклад ownership, але не система незалежних held Ctrl/Shift кількох клієнтів. [RM-web], [RM-protocol], [RM-owner]

**Linux.** `LinuxInput` динамічно відкриває libX11/libXtst і X display. Рух/drag/scroll — XTest; це session/display-specific, не uinput. `Text` має коментар про clipboard fallback, але реалізація лише проходить символи через `XStringToKeysym`/`XKeysymToKeycode` і робить down/up, без встановлення Shift/group та без виклику xclip. Отже великий латинський регістр, символи й український текст не можна вважати коректно підтриманими новим Rust backend. `Click` розрізняє left і right; повноцінний middle-click у цьому enum/path відсутній. [RM-linux], [RM-protocol]

У збереженому **Python** backend Unicode path інший: `process_binary_command(OP_TEXT)` читає попередній clipboard через pyperclip, записує текст, чекає 100 ms, виконує Ctrl+V, чекає ще 100 ms і відновлює непорожній попередній clipboard. Це реальна clipboard-реалізація, проте fixed sleeps не підтверджують завершення paste, а робота з попереднім clipboard і managers небажана для паролів. При помилці fallback `pyautogui.write(text)` також не гарантує Unicode. Не змішувати можливості двох backend у спільну обіцянку. [RM-py-text]

**Frontend.** `TouchpadHandler` накопичує дроби, відділяє cancel від up, скидає drag на hidden/pagehide/lost capture. Є double-tap і drag, захист від руху останнього пальця після multitouch, горизонтальний scroll. Перший tap очікує до 300 ms, щоб розрізнити double-tap/drag; це відчутна затримка одиночного кліку, яку для Home Remote варто зробити опціональною. Scroll відстежує перший із двох pointers, а не їхній centroid. Окремої кривої прискорення в цьому класі немає. [RM-touch]

**Клавіатура.** `KeyboardHandler` розрізняє realtime/draft, compositionstart/end, фінальний дубль composition input, beforeinput delete, modifiers як локальну маску для коротких комбінацій. Це найкраще опрацьована мобільна частина серед кандидатів. Проте негайне очищення realtime input позбавляє браузер повного контексту автозаміни; переданий текст ще не означає його коректне виконання Linux backend. Draft очищується після прийняття transport, а коментар прямо пояснює, що це не execution ACK. [RM-keyboard]

**Відновлення.** `Transport` відсікає callbacks старого socket, перепідключається через 3 s, має `resume()`. UI при foreground надсилає probe; `MediaControls.probe()` дає 250 ms на відповідь, після чого створює нове з'єднання. Такий deadline може бути агресивним для слабкого Wi-Fi; сам принцип явної перевірки OPEN socket корисний. [RM-transport], [RM-resume], [RM-probe]

**Безпека.** Rust `/ws` handler не перевіряє credentials, Origin або довірений Host. Python `/ws` теж одразу робить accept; settings POST також без auth. Native parser допускає unmasked frames, не перевіряє RSV bits у показаному read path; ліміт frame — 8 MiB, надмірний для пульта. Самописний framing збільшує обсяг протокольної відповідальності. Це статичні недоліки; penetration test не проводився. [RM-web], [RM-framing], [RM-py-web]

**Ліцензія.** У повному дереві цього SHA не знайдено LICENSE/COPYING. `server-rs/Cargo.toml` містить `workspace.package.license = "MIT"`, але це не повний MIT permission notice для всього репозиторію; прочитаний package manifest навіть не успадковує `license.workspace = true`. Frontend і Python manifest не встановлюють ліцензію власного коду. До письмового уточнення прав рекомендується лише вивчати поведінку й самостійно реалізовувати концепції. Публічність GitHub не дає загального дозволу копіювання. [RM-cargo], [RM-cargo-app], [RM-web-deps], [RM-py-deps], [GitHub licensing][S-no-license]

## 4. Придатні компоненти та конкретні точки адаптації

«Безпосередньо» нижче означає допустимість ліцензії та вузьку корисну логіку; це не дозвіл пропустити review і приймальні випробування. Включення MIT-фрагмента потребує copyright і permission notice.

| Категорія | Файл / функція / клас | Що доцільно взяти | Обов'язкові зміни |
| --- | --- | --- | --- |
| Пряме невелике запозичення, MIT | [phone-deck `CHAR_MAP`, `SPECIAL`, `MODS`, `_capabilities()`][PD-hid] | Явну карту ASCII/фізичних кнопок, структуру capabilities | Використовувати лише у physical/known-layout режимі; додати media/F-keys; не обіцяти Unicode |
| Адаптація, MIT | [phone-deck `hash_pin()`, `check_pin()`][PD-config] | salted scrypt і constant-time compare | Параметри KDF, обмеження паралельних перевірок, SQLite, міграція параметрів і політика PIN |
| Адаптація, MIT | [phone-control `attachTouchpad()`][PC-gestures] | Невеликий Pointer Events каркас і long-press drag | Виправити завершення двох пальців/cancel, centroid, накопичення, частоту та dt-based acceleration |
| Адаптація, MIT | [phone-control `setupButton()`][PC-keyboard] | Розподіл button down/up | Pointer capture, lost capture/hidden cleanup, idempotent server state |
| Адаптація концепції allowlist, MIT | [phone-deck `validate()` та таблиця `ACTIONS`][PD-actions] | Ідентифікатор → перевірені параметри → фіксовані argv | Почати з порожньої таблиці потрібних дій; не переносити root power/GPU actions, статичний shell або вебредактор executable config |
| Самостійна реалізація алгоритму | [remote-touchpad `InputController.#startUpdate()`][RT-queue] | Накопичення дробових залишків і обмеження update rate | Написати власний модуль із JSON і бар'єрами down/up; GPL-код не копіювати |
| Самостійна реалізація алгоритму | [remote-touchpad `calculateAccelerationMult()`][RT-touch] | Швидкість через timestamp, інтерполяція | Використати довжину вектора, налаштовувану криву, захист dt=0; GPL-код не копіювати |
| Самостійна реалізація концепції | [remote-mouse `resetState()`/`InputState`/`Transport`][RM-touch], [RM-owner], [RM-transport] | Ownership drag, cleanup, foreground probe | Новий код; розширити на всі клавіші й lease; ліцензійне покриття upstream не підтверджене |
| Самостійна реалізація концепції | [remote-mouse `KeyboardHandler`][RM-keyboard] | Draft, composition transaction, обробка delete | Новий код з повним diff і ACK; не копіювати до з'ясування ліцензії |
| Відмовитися | [phone-control `char_to_keycode()` та stdin `TEXT`][PC-char-map], [PC-text-dispatch] | — | Неправильні keycodes; рядкове змішування команд і даних |
| Відмовитися | [phone-deck HTML і user-service][PD-html], [PD-service] | — | CDN/fonts, Hyprland/Tailscale та user-session залежність суперечать завданню |
| Не включати у базовий продукт | [remote-touchpad X11 remapping][RT-x11] | Лише дослідницький приклад | GPL, global mapping races, повільний fallback; не потрібен для вузького us/ua набору |
| Відмовитися | [remote-mouse власний WebSocket framing][RM-framing] | — | Використати підтримувану бібліотеку замість власної реалізації RFC6455 |

## 5. Виявлені баги та потенційні проблеми

Це **статичні findings** для застосування на цільовому сервері. Рівні важливості відображають ризик для Home Remote, а не офіційні security advisories upstream.

| Важливість | Проєкт / finding | Доказ і наслідок |
| --- | --- | --- |
| Висока | phone-control: арифметична карта A…Z | [C 114–118][PC-char-map]. Текстові `b/c` стають іншими фізичними клавішами. |
| Висока | phone-control: утримані клавіші не звільняються | [server close][PC-close], [modifiers][PC-keyboard]. Disconnect звільняє лише BTN 0/1/2. |
| Висока | phone-control: cooldown обходиться на відкритому WS | [auth handler][PC-auth-events]. `recordFailedAuth()` викликається, `isIpBlocked()` всередині message path — ні. |
| Висока | phone-control: CR/LF змінюють текст на команди драйвера | [TEXT dispatch][PC-text-dispatch], [parser][PC-driver-parser]. Може зупинити драйвер або змінити стан вводу. |
| Висока | phone-control: disconnect одного клієнта втручається у drag іншого | [close][PC-close]. Немає власника/лічильників кнопок. |
| Висока | remote-mouse: доступ без auth | [Rust handler][RM-web], [Python handler][RM-py-web]. Доступний у мережі клієнт отримує керування; Origin/Host не обмежені. |
| Висока для цільової моделі | phone-deck: authenticated remote shell через редактор config | [cfgedit][PD-cfgedit] + [HTTP routes][PD-config-api] + [commands.run][PD-commands]. Коментар про суто локальне походження config не відповідає всьому ланцюжку. |
| Висока | phone-deck / remote-touchpad: немає per-client release для довгих натиснень | [PD-ws], [RT-main]. Drag може пережити логічну втрату клієнта, доки пристрій/сервер не перезапущено. |
| Середня | phone-control: два media backends виконуються разом | [handleMediaCommand][PC-media]. Подвійне volume або скасування toggle. |
| Середня | phone-control: right tap може доповнитися left tap | [handleEnd][PC-gestures]. Рішення залежить від поточного pointer count до delete. |
| Середня | phone-deck: швидкий scroll/cancel може завершитися кліком | [pointermove/tpUp][PD-input-js]. Scroll не виставляє `moved`; cancel використовує tap path. |
| Середня | обидва основні проєкти: event-distance acceleration | [PD-input-js], [PC-gestures]. Зміна частоти подій змінює відчуття руху. |
| Середня | обидва основні проєкти: composition/автозаміна | [PD-input-js], [PC-keyboard]. Довжина/очищення поля не представляють редагування тексту. |
| Середня | phone-deck: немає явних Origin/Host allowlist і WS expiry loop | [PD-auth], [PD-ws]. Cookie gate не є повною моделлю довгого WS-сеансу. |
| Середня | remote-touchpad: стандартний Origin parser не є allowlist | [RT-ws-origin]. Синтаксично коректний чужий Origin сам по собі не відсікається. |
| Середня | remote-mouse Rust: заявка «clipboard fallback» не реалізована у Text branch | [Linux Text][RM-linux]. Не зараховувати повний Unicode за коментарем. |
| Середня | remote-mouse: неповна перевірка RFC6455 і великі input frames | [WsReader][RM-framing]. Зайва поверхня DoS/несумісності; експлуатація не тестувалася. |
| Вимога продукту | phone-deck зовнішні ресурси; phone-control немає власної icon | [PD-html], [PC-manifest], [PC-html]. Потрібна власна локальна оболонка. |

Не виявлено відкритих issues у двох основних репозиторіях і remote-mouse. Це не свідчить про відсутність дефектів: їхня база користувачів та обсяг історії різні. Власні findings не публікувалися авторам.

## 6. Ліцензування

### 6.1. Власний код репозиторіїв

| Джерело | Перевірена підстава | Наслідок для Home Remote |
| --- | --- | --- |
| phone-deck | [LICENSE, copyright Smit Shah 2026][PD-license] | MIT: дозволені використання/модифікація/поширення зі збереженням copyright і permission notice у копіях/суттєвих частинах. |
| phone-control | [LICENSE, copyright programadorisgod 2026][PC-license] | Аналогічно MIT; ліцензійна допустимість не виправляє технічні дефекти. |
| remote-touchpad | [COPYING][RT-license] і headers, які прямо дозволяють GPL v3 або пізнішу [RT-touch] | SPDX за headers: **GPL-3.0-or-later**. GitHub metadata `GPL-3.0` менш точна за заголовки файлів. Пряме включення/переклад істотного коду в Python/JS створює питання похідної роботи й GPL. |
| remote-mouse | Немає LICENSE/COPYING; [workspace MIT metadata][RM-cargo] без повного покриття frontend/Python | Не вважати весь проєкт MIT. До уточнення прав не копіювати реалізацію або assets; можна самостійно реалізувати загальні ідеї. [GitHub пояснює відсутність ліцензії][S-no-license]. |

**GPL при запозиченні та розповсюдженні.** За GPLv3 §§4–6 потрібно зберігати ліцензію й повідомлення, позначати зміни, ліцензувати відповідну похідну роботу на сумісних GPL-умовах і надати одержувачам Corresponding Source, включно з потрібними скриптами збирання/встановлення. Для певних User Products можуть діяти вимоги Installation Information. Видача Docker image теж може бути розповсюдженням object code. Суто приватне використання без передання іншим не вимагає публікувати код у відкритий інтернет. GPLv3 не має автоматичної мережевої вимоги AGPL; однак JS, який передається браузеру, сам є розповсюджуваною копією. Конкретну межу незалежних програм не визначає лише факт використання контейнерів чи IPC. Підстава — фактичний [текст COPYING, §§2, 4–6][RT-license].

Тому для permissive Home Remote рекомендовано **не переносити GPL-реалізацію жестів чи X11 backend**. Описану поведінку, математичні формули загального характеру та API можна використати як вимоги для власного коду; механічне переписування або переклад GPL-файлу не усуває його походження.

### 6.2. Компоненти рекомендованого мінімального стеку

Прочитано actual license files upstream. Версії runtime ще не резольвилися й не встановлювалися; таблиця не замінює аудит майбутнього lockfile та Docker image.

| Компонент | Ліцензія / джерело | Рішення |
| --- | --- | --- |
| Python 3.12 і stdlib | [PSF-2.0 та історичні notices](https://docs.python.org/3.12/license.html) | Залишити. Host Python не потрібно змінювати. |
| FastAPI | [MIT](https://github.com/fastapi/fastapi/blob/master/LICENSE) | Залишити. |
| Starlette | [BSD-3-Clause](https://github.com/Kludex/starlette/blob/main/LICENSE.md) | Транзитивна основа FastAPI. |
| Pydantic | [MIT](https://github.com/pydantic/pydantic/blob/main/LICENSE) | Типізована сувора валідація повідомлень; перевірити й pydantic-core у lockfile. |
| Uvicorn | [BSD-3-Clause](https://github.com/Kludex/uvicorn/blob/main/LICENSE.md) | Залишити; один worker. |
| websockets | [BSD-3-Clause](https://github.com/python-websockets/websockets/blob/main/LICENSE) | Явний підтримуваний WS backend Uvicorn. |
| python-evdev | [BSD-3-Clause](https://github.com/gvalkov/python-evdev/blob/main/LICENSE) | Залишити; він не GPL. |
| SQLite | [Public domain](https://www.sqlite.org/copyright.html) | Використати вбудований `sqlite3`; зберігати лише налаштування/авторизацію. |
| Linux uinput | Ядровий інтерфейс Linux, не копіювання коду ядра у застосунок | Не перетворює Python-програму автоматично на GPL. Ліцензії образу/ядра аналізуються окремо. |

При розповсюдженні зберігати notices MIT/BSD; для Apache-2.0 також враховувати її license/NOTICE і повідомлення про змінені файли. Власний новий код можна ліцензувати MIT, якщо до нього не включено несумісні фрагменти. Застосунок, бібліотеки та базовий Linux image не слід оголошувати одним суцільним MIT-компонентом.

### 6.3. Інші перевірені залежності кандидатів

Це пояснює, чому ліцензія репозиторію не дорівнює ліцензії всіх його залежностей.

| Група | Фактично перевірені upstream ліцензії | Рішення |
| --- | --- | --- |
| phone-deck auth/templates | [PyJWT MIT](https://github.com/jpadilla/pyjwt/blob/master/LICENSE), [Jinja BSD-3-Clause](https://github.com/pallets/jinja/blob/main/LICENSE.txt), [python-multipart Apache-2.0](https://github.com/Kludex/python-multipart/blob/master/LICENSE.txt) | У базовому Home Remote не потрібні: opaque sessions, статичний HTML, JSON login. |
| phone-deck extras | [psutil BSD-3-Clause](https://github.com/giampaolo/psutil/blob/master/LICENSE), [aiortc BSD-3-Clause](https://github.com/aiortc/aiortc/blob/main/LICENSE), [faster-whisper MIT](https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE) | Не включати телеметрію, відео та STT у пульт. Codec/model/transitive ліцензії цим не перевірені. |
| phone-control Node | [ws MIT](https://github.com/websockets/ws/blob/master/LICENSE), [qrcode-terminal Apache-2.0](https://github.com/gtanner/qrcode-terminal/blob/master/LICENSE) | Немає потреби в Node runtime у Python-рішенні. QR — окрема необов'язкова build/адмін-функція. |
| remote-touchpad Go | [bendahl/uinput MIT](https://github.com/bendahl/uinput/blob/master/LICENSE), [godbus BSD-2-Clause](https://github.com/godbus/dbus/blob/master/LICENSE), [go-qrcode MIT](https://github.com/skip2/go-qrcode/blob/master/LICENSE) | Ліцензії бібліотек permissive, але сам remote-touchpad залишається GPL. |
| remote-mouse Python | [PyAutoGUI BSD-3-Clause](https://github.com/asweigart/pyautogui/blob/master/LICENSE.txt), [pystray LGPLv3](https://github.com/moses-palmer/pystray/blob/master/COPYING.LGPL), [python-zeroconf LGPL-2.1-or-later](https://github.com/python-zeroconf/python-zeroconf/blob/master/COPYING), [Pillow license](https://pillow.readthedocs.io/en/stable/about.html#license) | Не переносити цей desktop/tray/discovery стек. LGPL вимагає окремого дотримання умов при поширенні; це не загальний дозвіл на власний код remote-mouse. |

Rust/TypeScript пакети, інші транзитивні пакети старого Python-стеку, codec-бібліотеки, fonts/icons і системні пакети образу **не пройшли повного ліцензійного SBOM-аудиту**. Вони не рекомендуються до включення. Перед release слід зафіксувати всі версії/хеші, перевірити кожен artifact та transitive dependency, зібрати `THIRD_PARTY_NOTICES` і license directory образу. Для додаткового X11-агента потрібен окремий перелік фактично вибраних бібліотек; його не слід непомітно додавати в мінімальний стек.

## 7. Рекомендована архітектура Home Remote

### 7.1. Базова служба

**Проєкт.** Один контейнер `home-remote`, один процес Uvicorn, один event loop, один серіалізований input writer. SQLite — один локальний файл. Окремі frontend/backend origin, Redis, Celery, Node, SPA framework і reverse proxy для цього завдання не потрібні.

```mermaid
flowchart LR
  P["iPhone / Android / iPad\nлокальні HTML/CSS/JS"] -->|"HTTP + ws:// :8096"| G["Host / Origin / session / schema gates"]
  G --> A["Арбітр керування\nlease + стан кожного клієнта"]
  A --> Q["Обмежена впорядкована черга"]
  Q --> U["Один input writer\nвіртуальні миша та клавіатура"]
  U --> D["/dev/uinput"]
  D --> X["Активна графічна сесія seat0\nLightDM / den / tv"]
  G --> DB[("SQLite\nпристрої / сесії / налаштування")]
  A -. "розширений текст / дії сесії" .-> H["Необов'язковий агент на хості\nUnix socket, вузький API"]
  H -.-> X
```

Контейнер самостійно створює **два** пристрої з постійними іменами `Home Remote Mouse` і `Home Remote Keyboard`: це спрощує класифікацію Xorg/libinput, діагностику та окремі можливі правила. Keyboard має лише потрібні звичайні, function, modifier і media keycodes; mouse — три кнопки, REL_X/Y та дві осі wheel. Не використовувати capabilities фізичної клавіатури через `UInput.from_device()` і не читати її події.

Xorg/LightDM на хості отримують створені ядром event devices звичайним способом. Контейнеру для ін'єкції не потрібні `/dev/input/event*`, X11 socket, `DISPLAY=:0`, домашні каталоги den/tv або сесійний DBus. **Це архітектурний висновок з інтерфейсу uinput, а не підтвердження hotplug на конкретному Mint.** [Linux uinput][S-kernel]

Власник мережевого процесу — службовий UID 10001; UID den/tv не використовується для нього. Процес, який має uinput, фактично здатний натискати клавіші у привілейованому UI. Відсутність root зменшує файлові/системні права, але не скасовує небезпеку самого дозволу керувати login screen.

Усередині коду розділити мережеву валідацію, авторизацію, арбітраж і роботу з пристроями. Спочатку це модулі одного процесу, не мікросервіси. За потреби жорсткішої ізоляції наступним кроком можна відокремити input broker від web-процесу через Unix socket. Це зменшить прямий доступ web-процесу до fd, проте скомпрометований авторизований клієнт усе одно зможе виконати дозволений ввід; друга служба не є автоматичним захистом від усіх атак.

### 7.2. Frontend та жести

**Проєкт.** Локальний український UI з темною темою, великим тачпадом, трьома кнопками, окремими панелями клавіатури/мультимедіа/налаштувань. Системний font stack, власні SVG/PNG assets, жодних CDN, analytics або зовнішніх artwork. Мінімальна ціль кнопок — приблизно 44 CSS px; врахувати safe-area iPhone, `100dvh` з fallback, зміну орієнтації та `visualViewport` при відкритті клавіатури. Не блокувати масштабування всієї сторінки; `touch-action: none` застосовувати до тачпада й керувальних кнопок.

Розпізнавач жестів — явна машина станів: `idle → possible_tap → move / scroll / drag → idle`, окремий `cancelled`. Початкові параметри для випробувань:

- One-finger tap: left click; два швидкі taps дають два clicks, інтервал визначає desktop. Спеціальну кнопку «Подвійний клік» можна реалізувати атомарним макросом із випробуваним інтервалом близько 100 ms.
- Long press приблизно 350 ms без руху: left down, подальший рух — drag, up/cancel — left up. Окреме утримання кнопки «Ліва» також забезпечує drag. Tap-then-hold — додатковий режим після перевірки; базовий single tap не затримувати на 300 ms.
- Two-finger movement: scroll X/Y за зміною **середини двох пальців**, незалежно від того, яка pointer-подія прийшла. Обидва координатні стани оновлювати до розрахунку; за появи/зникнення пальця перебазовувати centroid без стрибка.
- Після початку two-finger gesture останній палець не переводиться у move або tap до завершення всієї послідовності. Two-finger tap — опційний right click; middle гарантовано доступний окремою кнопкою.
- `pointercancel`, `lostpointercapture`, hidden, pagehide, blur та втрата lease означають скасування кліку й звільнення власних утримань. Capture встановлювати і на тачпаді, і на кнопках.

Пороги 6–10 CSS px і 250–350 ms — стартові налаштування для тестів, не виміряні оптимуми. Лічильник пальців має запам'ятовувати максимум у жесті; це усуває right→left помилку phone-control.

### 7.3. Мультимедіа й майбутні дії

**Базово:** `KEY_VOLUMEUP`, `KEY_VOLUMEDOWN`, `KEY_MUTE`, `KEY_PLAYPAUSE`, `KEY_NEXTSONG`, `KEY_PREVIOUSSONG` через той самий uinput writer, короткі down/up. Це дозволяє активній desktop-сесії обробити звичні media keys. На greeter/екрані блокування дія залежить від політики середовища; не гарантувати там керування player, якого немає.

«Повний екран» для комп'ютера — F11 як явна дія для Chrome/підтримуваних програм; «повний екран відео» може мати інший shortcut і залежить від фокусу. Власний fullscreen вебпульта на телефоні — інша функція; доступність Fullscreen API перевіряти, а standalone використовувати як основний app-like режим.

| Майбутня можливість | Реалістичний шлях | Умови та обмеження |
| --- | --- | --- |
| Запуск Chrome | Агент **активного користувача** на хості виконує фіксований executable/argv за action ID | Не запускати Chrome всередині службового контейнера. Потрібні правильні DISPLAY/Xauthority/DBus, наявний браузер і графічна сесія; не вимикати sandbox браузера. До login дія недоступна. |
| Екран on/off | X11 DPMS у агенті активного display | DPMS blanking не дорівнює живленню телевізора. Рух uinput може одразу розбудити екран. HDMI-CEC/DDC можливі тільки після окремої перевірки ТВ та адаптера; звичайний HDMI не гарантує CEC. |
| Home Assistant | Локальні REST actions зі службовою авторизацією або окремі вузькі authenticated endpoints Home Remote для HA | Без cloud/MQTT broker за замовчуванням. HA token лишається на сервері, не в JS; доступні лише наперед визначені дії. HA REST підтримує JSON і Bearer token. [Офіційний REST API][S-ha] |
| Налаштовувані кнопки | `{id, label, icon, action_id, validated_params}` у налаштуваннях | UI вибирає action ID; API не приймає `shell`, `command`, executable, довільний URL чи шлях. Налаштування каталогу доступних дій — локальне адміністрування. |

Для точного status/volume/player selection пізніше можна додати один user-session MPRIS/PipeWire backend. Ніколи не запускати його паралельно з відповідною media key як безумовний fallback: це породжує подвійні toggles.

## 8. Запропонована структура директорій і файлів

**Проєкт, жодного з цих файлів, окрім RESEARCH.md, на цьому етапі не створено.**

```text
home-remote/
  RESEARCH.md
  README.md
  LICENSE
  THIRD_PARTY_NOTICES.md
  pyproject.toml
  requirements.lock
  Dockerfile
  compose.yaml
  .env.example
  .dockerignore
  src/home_remote/
    main.py                  # FastAPI lifespan, готовність, маршрути
    config.py                # typed config; fail closed на небезпечних значеннях
    protocol.py              # strict JSON schemas, enum, version
    api.py                   # HTTP auth/settings/devices і WS endpoint
    security.py              # Host/Origin/CSRF, KDF, tokens, throttling
    storage.py               # sqlite3, транзакції, версія схеми
    connections.py           # session → sockets, heartbeat, expiry
    input/
      arbiter.py             # lease, client state, epoch, cleanup
      writer.py              # bounded ordered queue, один виконавець
      uinput_backend.py      # capabilities, SYN, lifecycle, error handling
      keycodes.py            # allowlist фізичних і media keys
    text/
      service.py             # commit/edit transaction і capabilities
      physical.py            # явно відома розкладка, без Unicode-обіцянок
      session_client.py      # необов'язковий вузький Unix-socket клієнт
    static/
      index.html
      styles.css
      manifest.webmanifest
      icons/
        icon.svg
        icon-192.png
        icon-512.png
        apple-touch-icon-180.png
      js/
        app.js
        transport.js         # reconnect, probe, backpressure, epochs
        gestures.js          # машина станів Pointer Events
        keyboard.js          # draft/composition/diff; секретний режим
        settings.js
  migrations/
    001_initial.sql
  deploy/
    70-home-remote-uinput.rules.example
    FIREWALL.md
    HOST_SETUP.md
  optional/session-agent/    # окремий етап, агент den/tv/greeter на хості
    DESIGN.md
  tests/
    test_protocol.py
    test_auth.py
    test_arbiter.py
    test_disconnect.py
    test_text_transactions.py
    test_writer_order.py
    browser/                 # записи/симуляції справжніх IME та жестів
    acceptance/              # ручна матриця Mint/LightDM/пристроїв
```

SQLite tables: `schema_version`, `devices`, `sessions`, `settings`, `auth_throttle`. `devices` містить назву, роль, creation/revocation timestamps; `sessions` — digest випадкового token, device ID, expiry/revoked state. Текст, паролі Linux, composition buffer, історія клавіш та стан утримань **не зберігаються**. Settings schema версіонувати; одна коротка транзакція на зміну, жодного запису в БД на кожен рух.

## 9. Необхідні залежності та обґрунтування стеку

| Рівень | Необхідне | Чому |
| --- | --- | --- |
| Runtime | Python 3.12, FastAPI, Uvicorn, websockets, evdev; Pydantic як явно оголошена залежність, якщо імпортуються його моделі | Вже відповідають вимогам; 3 WS-клієнти не виправдовують переписування в Rust/Go. |
| Stdlib | asyncio, threading/queue, sqlite3, hashlib.scrypt, hmac, secrets, time, json | Достатньо для state, settings і opaque auth; без JWT/ORM/Redis. |
| Build image | C toolchain і Linux input headers, якщо для обраної evdev версії/архітектури немає придатного wheel | Збирання evdev у builder stage; у runtime compiler не потрібний. python-evdev не потребує встановлення Python на хості. |
| Frontend | HTML/CSS, ES modules, Pointer Events, WebSocket, input/composition APIs | Без build framework та Node runtime; усі файли локальні. |
| Development, після погодження | pytest, httpx/ASGI transport; ізольовані browser fixtures | Потрібні тести протоколу/стану/безпеки; UI gestures/IME перевіряються також на реальних пристроях. |
| Опційний X11 етап | Xlib/XKB/XTest binding або малий окремий агент з перевіреними бібліотеками; API logind для активної сесії | Не включати до базового контейнера до вибору реалізації та тестів. Ліцензію binding перевірити окремо. |

Вибір **SQLite виправданий** для трьох remembered devices, відкликання, expiry та невеликої кількості settings. Не потрібні SQLAlchemy/aiosqlite: один відокремлений storage executor або короткі операції поза input writer достатні. KDF, потенційно блокувальні SQLite operations і великі text transactions не повинні затримувати WS loop.

Встановлювати пакети під час запуску контейнера не можна. У майбутньому збиранні зафіксувати Python patch/base-image digest, точні версії пакетів і hashes у lockfile, перевірити Python 3.12 support та advisory для фактичного набору. Тут **не підставляються неперевірені «останні безпечні» версії** й не заявляється відтворюваний build без виконаного resolve. `uvicorn[standard]` не обов'язковий: почати з asyncio і явно обраного WS backend, без uvloop/watchfiles extras.

## 10. Запропонований протокол WebSocket

### 10.1. Підключення та типи повідомлень

**Проєкт v1:** один same-origin endpoint `ws://192.168.0.156:8096/api/ws`. UTF-8 JSON, максимум 8192 bytes на WS message, compression вимкнена. Всі команди мають `v:1`, discriminator `type`; input-команди додатково мають `epoch`, `lease`, монотонний `seq`. Схема сувора, extra fields заборонені. Socket ID, device ID та роль визначає сервер з авторизованої сесії.

1. До accept перевірити Host, точний Origin, IP/network policy і чинний session cookie. Не приймати токени в URL.
2. Після accept дозволити лише `hello` з CSRF proof, отриманим через same-origin authenticated HTTP. Deadline 3 s. До його перевірки немає input чи protected state. На всіх етапах діють connection limits.
3. Відповісти server hello з новим connection epoch, capabilities і станом керування. Зміна boot ID означає перезапуск служби. Ідентифікатори нижче — умовні приклади, не credentials.

```json
{"v":1,"type":"hello","csrf":"opaque-in-memory-value"}
{"v":1,"type":"welcome","epoch":"connection-7","boot":"boot-2","heartbeat_ms":1000,"capabilities":{"pointer":true,"physical_keys":true,"text_mode":"physical_only","session_actions":false}}
{"v":1,"type":"control.request","epoch":"connection-7","seq":1}
{"v":1,"type":"control.granted","epoch":"connection-7","lease":"lease-4","expires_in_ms":3000}
{"v":1,"type":"pointer.move","epoch":"connection-7","lease":"lease-4","seq":2,"dx":12,"dy":-4}
{"v":1,"type":"pointer.button","epoch":"connection-7","lease":"lease-4","seq":3,"button":"left","down":true}
{"v":1,"type":"pointer.scroll","epoch":"connection-7","lease":"lease-4","seq":4,"x":0,"y":-1}
{"v":1,"type":"key.state","epoch":"connection-7","lease":"lease-4","seq":5,"code":"ControlLeft","down":true}
{"v":1,"type":"key.chord","epoch":"connection-7","lease":"lease-4","seq":6,"codes":["ControlLeft","KeyA"]}
{"v":1,"type":"text.commit","epoch":"connection-7","lease":"lease-4","seq":7,"id":"op-15","text":"Привіт, Україно!","mode":"auto"}
{"v":1,"type":"media.tap","epoch":"connection-7","lease":"lease-4","seq":8,"action":"play_pause","id":"op-16"}
{"v":1,"type":"release_all","epoch":"connection-7","lease":"lease-4","seq":9}
```

`text.commit` з `mode=auto` приймається лише за відповідної capability агента. У `physical_only` сервер повертає явну помилку; він не пропускає українські символи мовчки. Довільні цифрові evdev codes з мережі не дозволені: browser `code` відображається серверною allowlist у `KEY_*`.

| Тип | Семантика і початкові ліміти |
| --- | --- |
| `pointer.move` | Відносні signed integers, кожна вісь ±2048 на message; ≤60 messages/s штатно. Невалідні/надмірні значення відхиляти, не перетворювати bool/float/рядки на int. |
| `pointer.button` | `left/right/middle`, строгий boolean down; idempotent стан клієнта, без «натиснути те, що вже утримує інший». |
| `pointer.scroll` | Цілі wheel detents обох осей, наприклад ±20/message. CSS px→detents і дробова остача — у frontend; одиниці зафіксовані у v1. |
| `key.state` | Allowlist фізичних keys, down/up; повторний down не створює додаткового утримання. |
| `key.tap`, `key.chord` | Обмежений атомарний макрос, ≤4 keys; modifiers натискаються першими, відпускаються у зворотному порядку; не знімають попереднє власне утримання. |
| `text.commit` | ≤256 Unicode scalar values і ≤1024 UTF-8 bytes; mode/capability визначають backend. Unsupported символи перевіряти до початку, не вводити половину рядка. |
| `text.edit` | `id`, bounded `delete_before` і `insert`; тільки у синхронізованому realtime mode. Server не зберігає текстову історію. Якщо контекст невідомий — відхилити редагування й запропонувати draft. |
| `media.tap` | Лише `volume_up/down/mute/play_pause/next/previous/fullscreen`; частота tap обмежена, down/up керує сервер. |
| `heartbeat` | Lease renew і liveness; відправляється application JS, не тільки автоматичний WS pong. Не поновлює старі натиснення після timeout. |
| `release_all`, `control.release` | Звільнення власного стану; безпечні до повторення. Звільнення має пріоритет над новими натисненнями при overload. |

### 10.2. Впорядкування, ACK та помилки

- WS/TCP зберігає порядок у межах одного з'єднання; `seq` потрібний для перевірки актуальності та діагностики, а не для відновлення packet loss протоколом поверх TCP.
- Нове з'єднання/lease має новий epoch/token і порожній pressed state. Старі callbacks, pending gestures, accumulated moves і timers скидаються. Не відтворювати команди зі старого socket.
- Для clicks/chords/text/media давати `ack` з `id` або `seq` і результатом `applied/rejected/partial/unknown`. ACK «applied» означає запис input events/backend transaction, а не доказ зміни поля у Chrome.
- Для рухів достатньо періодичного cumulative ACK/статистики. ACK на кожні dx/dy не потрібний.
- Невеликий bounded dedup cache `id` на живий epoch запобігає повтору text/media при випадковому повторному message. Після reconnect не гарантувати exactly-once: якщо ACK загубився, показати «результат невідомий» і не повторювати toggle/пароль автоматично.
- При пошкодженій схемі — generic error без payload; при flood/великих messages — close 1008/1009. Непідтримана версія — явна помилка протоколу. Невідомий action ID не виконується.

Формат відповіді:

```json
{"v":1,"type":"ack","id":"op-15","status":"rejected","error":"text_backend_unavailable"}
{"v":1,"type":"control.busy","controller":"Планшет","retry_after_ms":1500}
{"v":1,"type":"state.reset","reason":"heartbeat_timeout","new_epoch":"connection-8"}
```

Назви пристроїв перед показом екранувати/вставляти через `textContent`; server error ніколи не повторює текст користувача.

## 11. Модель авторизації та безпеки

### 11.1. Довірена LAN та первинне надання доступу

**Проєкт.** Довірена домашня мережа, максимум кілька власних пристроїв, без WAN forwarding, VPN/Tailscale/cloud. Вебзастосунок має право натискати клавіші на login screen, тому «LAN» не є достатньою авторизацією.

Первинного власника створює локальний адміністратор під час майбутнього розгортання. Не використовувати default PIN і не дозволяти першому HTTP-відвідувачу призначити адміністратора. Рекомендована основна автентифікація — парольна фраза. Зручний варіант pairing — випадковий **одноразовий 8-значний PIN**, коротке локально відкрите вікно приблизно 2 хвилини й обмеження спроб; постійний 4-значний PIN неприйнятно слабкий. Нове pairing-вікно відкриває owner або локальна адміністративна дія.

Пароль/PIN не збігається з паролем Linux. Зберігати salted KDF record, наприклад `hashlib.scrypt` з початковими параметрами N=32768, r=8, p=1, випадковою сіллю ≥16 bytes. Це старт для вимірювання на ProBook, не універсальна оцінка швидкості; KDF виконувати поза event loop з малою semaphore. Порівняння constant-time. Одноразовий PIN має expiry/used flag і не стає постійним bearer credential.

### 11.2. Запам'ятовування, ролі та відкликання

Успішне pairing створює окремий device record і криптографічно випадковий session token ≥256 bits. Браузер отримує host-only cookie, наприклад `hr_session`, **HttpOnly; SameSite=Strict; Path=/**, обмежений Max-Age (початково до 30 днів із server expiry). Через HTTP `Secure` не встановлюється; назви з префіксами `__Secure-`/`__Host-` для цього режиму не використовувати. JS бачить тільки non-secret device/settings та in-memory CSRF proof; bearer token у localStorage не класти.

У SQLite зберігати SHA-256 digest високоентропійного token, а не його plaintext; KDF потрібен для слабкого пароля, не для випадкового 256-bit secret. Видавати новий token після pairing/reauth, відстежувати expiry й revocation. Cookie-файл/SQLite volume — службовому UID, mode приблизно 0600/0700 для файлу/каталогу; backup містить чутливі auth metadata.

Мінімальні ролі: `owner` (pair/revoke/settings) і `controller` (ввід). Owner бачить remembered devices, термін доступу й кнопку відкликання. Відкликання видаляє/позначає sessions, **одразу закриває всі sockets цього пристрою і звільняє його утримання**. Logout звільняє конкретну сесію. Для небезпечних admin actions потрібні reauth і CSRF. IP адреса — засіб throttling/мережевої політики, не ідентифікатор пристрою.

Cookie не ізольовані TCP-портом. Інший HTTP-сервіс на `192.168.0.156` може отримати host cookie, якщо збігається path; HttpOnly цьому не перешкоджає. Унікальна назва і Path не створюють надійної межі проти скомпрометованого застосунку на тому самому host. Окремий локальний hostname/host ізольовує частину такого ризику, але базова вимога IP:8096 зберігає його. [RFC6265 §§8.5–8.6][S-cookie]

### 11.3. Захист HTTP/WS

| Контроль | Запропонована поведінка |
| --- | --- |
| Host / authority | Точна конфігураційна allowlist `192.168.0.156:8096`; за потреби окремо визначений local hostname з портом. Відхиляти інші Host, неоднозначні/дубльовані headers. Не будувати довірену allowlist із самого запиту. |
| Origin | Для WS і state-changing HTTP точне `http://192.168.0.156:8096`, включно зі scheme/host/port. `null`, відсутній Origin у browser WS і localhost wildcard відхиляти. Native HA API з окремим token — окремий endpoint/policy. |
| CSWSH / CSRF | Cookie + точний Origin + CSRF proof; cookie сама по собі не достатня. CORS не захищає WebSocket. HTTP зміни тільки POST/DELETE/PUT JSON з CSRF; GET не змінює стан. |
| DNS rebinding | Host дозволений лише за наперед заданою IP/hostname authority, а не за збігом Origin із довільним Host. Не приймати всі `*.local` або private IP як Origin. |
| WS session | Auth до accept, hello deadline, expiry/revoke для довгого socket, per-command authorisation. Відкликана/прострочена сесія не зберігає право керування. |
| Credentials | Жодних PIN/token у URL, fragment для постійного доступу, access/debug logs або exception repr. Login body і Cookie/Authorization redacted. |
| Валідація | Суворі enum, integers, boolean, довжини; bounded UTF-8; заборона невідомих полів, numeric keycodes, paths, shell, uploads. Немає `eval`, pickle або командного інтерпретатора. |
| Browser headers | CSP `default-src 'self'`, локальні script/style; точний `connect-src` для цього WS endpoint; `object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`; nosniff, no-referrer, frame deny. На HTTP не задавати примусове upgrade-insecure-requests. |
| Проксі | Немає довіри до `X-Forwarded-For/Host/Proto` від LAN-клієнта; proxy headers вимкнені. Якщо проксі додасться — довіряти лише його адресу. |

Ці механізми узгоджуються з [RFC6455 Origin model][S-ws-rfc], [websockets authentication][S-ws-auth] та [OWASP WS guidance][S-owasp-ws]. Origin — браузерний захист, а не самостійний credential: довільний native клієнт може підставити його значення. CSRF/Host/Origin також не захищають від активного MITM на незашифрованому каналі.

### 11.4. Rate limits, черги та журнали

Початкова політика для випробувань:

- Login/pairing: приблизно 5 невдач/IP за 5 хвилин, з наростанням cooldown; додатковий глобальний бюджет, наприклад 30 за 10 хвилин. Короткий pairing window і одноразовість обов'язкові. Throttle record переживає restart у SQLite. Не давати одному IP безстроково заблокувати власника.
- До auth — мала кількість одночасних handshake (наприклад 4 глобально), короткі deadlines й HTTP body limit. Після auth — до 8 sockets глобально/до 2 на device, щонайменше 3 різні devices підтримуються.
- Input: token bucket близько 180 messages/s/device, burst 240; для трьох клієнтів глобальна межа близько 600/s. Дискретні clicks/chords/media мають окрему нижчу межу. Нормальна робота 60 moves/s плюс heartbeat вкладається в бюджет.
- На переповнення input queue спочатку згортати/відкидати рухи; якщо не можна зберегти порядок дискретних подій — відпустити стан і закрити перевантажений socket. Не губити keyup, продовжуючи вважати клієнта справним.
- Логувати лише тип результату, непублічний device ID, помилку enum, counters і час. **Не логувати текст, passwords, PIN, tokens, session IDs, вміст повідомлень, clipboard чи composition.** Не використовувати trace WS frame logging у production; вимкнути повні validation error dumps, які містять input.

Цифри — проєктні стартові межі, їх потрібно уточнити тестами. Вони не є заявою про продуктивність на HP ProBook.

### 11.5. Мережеві межі та залишковий ризик HTTP

Опублікувати порт лише на `192.168.0.156`, обмежити source subnet/інтерфейс host firewall і перевіряти remote address у застосунку. `192.168.0.0/24` — лише припущення до перевірки маски; не дозволяти автоматично всі RFC1918 мережі. Не створювати UPnP/port-forward, IPv6 publish або discovery назовні. Повна робота не потребує виходу в інтернет; можна додатково заборонити egress контейнера правилами firewall після перевірки відповіді встановлених з'єднань.

**Docker і UFW:** published traffic може пройти повз звичні UFW INPUT правила. Для Docker iptables backend потрібна відповідна forwarding policy, зокрема DOCKER-USER; для native nftables backend інша власна nft-chain з правильною hook priority. Не копіювати правила однієї моделі в іншу. Деталі — розділ 16. [Docker firewall][S-docker-firewall]

**Неможливо усунути без шифрування:** перехоплення тексту/паролів/cookie, підміна HTML/JS і команд, викрадення активного сеансу та активний MITM у мережі. SameSite, scrypt і випадкові tokens не забезпечують конфіденційність HTTP. Навіть challenge-response не захищає JS, який завантажено через HTTP. Сильний Wi-Fi пароль і власна LAN зменшують експозицію, але не дають end-to-end шифрування. Для чужої/гостьової мережі таку модель не слід вважати достатньою.

HTTPS лишається **необов'язковим майбутнім посиленням**; він не є технічною передумовою базового пульта за заданих умов. Інтерфейс має коротко повідомляти про незашифроване з'єднання, особливо перед режимом введення пароля Linux.

## 12. Одночасні клієнти та керування станом

### 12.1. Рекомендована політика володіння

**Проєкт.** Усі три пристрої можуть бути авторизовані й підключені. Один отримує коротку **оренду керування (lease)** для спільного потоку миші й клавіатури. Це свідоме продуктове правило: одночасні незалежні курсори на звичайному desktop не з'являються, а довільне сумування рухів двох людей некероване.

Перший усвідомлений дотик/натискання запитує lease. Інші отримують «Керує: Планшет» і можуть попросити передання. Якщо натиснутих keys/buttons немає і немає активності приблизно 1.5 s, lease можна передати. Поки утримується drag/Ctrl/Shift, автоматичного перехоплення немає. Owner може примусово відкликати: сервер спочатку звільняє старий стан, потім видає новий lease.

Навіть media keys за замовчуванням підпорядковані lease: вони теж можуть взаємодіяти з modifier state. Спільні позасесійні media actions можна дозволити пізніше лише за наявності незалежного перевіреного backend.

### 12.2. Стан і інваріанти

Для кожного **з'єднання**, не тільки device, зберігати в RAM:

```text
ClientState:
  device_id, connection_epoch, last_sequence
  lease_id, lease_deadline, last_application_heartbeat
  held_keys: set[physical_code]
  held_buttons: set[left|right|middle]
  pending_macro_ids, queue_generation
```

Один arbiter/writer володіє глобальним станом. Ключові інваріанти:

1. Input виконується лише від чинного власника з правильними epoch/lease/seq.
2. Duplicate down не збільшує кількість натиснень; up без власного down не знімає чужу кнопку.
3. Macro тимчасово додає лише відсутні власні modifiers; завершення macro не відпускає Shift/Ctrl, який клієнт тримав до macro.
4. `release_client()` прибирає лише внесок цього клієнта; алгоритм викликається у `finally`, на revoke, deadline, protocol error, cancellation і shutdown.
5. На помилку запису або порушення узгодженості — звільнити/закрити пристрої й перейти у fault, не продовжувати удавано успішне керування.
6. SQLite та reconnect не відновлюють held keys. Новий клієнт завжди починає з порожнього стану.

Для захисту від програмних помилок можна тримати `owners[code]: set[connection_epoch]`: фізичний down лише при переході 0→1, up — 1→0. **У рекомендованому exclusive режимі множина має не більше одного власника.** Самі reference counts у shared mode не розв'язують конфлікту «А тримає кнопку, Б хоче окремо клацнути»: повноцінний другий click фізично неможливий без зміни першого drag. Тому такий запит відхиляється як busy, а не імітується release/press.

### 12.3. Сценарії відмов

| Сценарій | Поведінка Home Remote |
| --- | --- |
| Два телефони рухають курсор | Рухи приймаються тільки від lease owner. Інші відкидаються з busy, не чекають у черзі для пізнішого виконання. |
| A утримує left, B клікає left/right | B отримує busy; стан A не змінюється. Передання можливе після release або owner revoke. |
| A утримує Ctrl/Shift, B друкує | Ввід B не виконується до передання. Після передання старі modifiers гарантовано відпущені. |
| A натиснув Ctrl і запускає chord/text | Chord враховує вже утримані keys. Text mode вимагає нейтрального remote modifier state або явного завершення режиму фізичних keys. |
| WS close / exception | Server `finally` звільняє keys/buttons цього connection, скасовує його queue generation і lease. |
| Wi-Fi зник, TCP ще OPEN | Application heartbeat кожну 1 s під час керування; lease expire через 3 s без нього. Server watchdog звільняє state незалежно від close. |
| Телефон заблоковано / hidden | Клієнт best-effort надсилає release_all/control.release, скасовує gestures і локальні modifiers. Гарантія звільнення спирається на server deadline, оскільки JS може зупинитися до надсилання. |
| Browser auto-pong у background | Сам протокольний pong не продовжує input lease: це не доказ активного application JS/жесту. |
| Повернення у foreground | Probe + deadline; за відсутності відповіді закрити старий socket і reconnect із jitter. Очистити local state, отримати новий lease; утримання не повторювати. |
| Прострочений heartbeat, але старий socket ожив | Старий lease/epoch відхиляється. Накопичені повідомлення не можуть знову натиснути Ctrl; потрібна нова процедура control.request. |
| SIGTERM контейнера | Зупинити приймання вводу, release_all глобально, SYN, закрити UInput, завершити сокети; timeout завершення обмежений. |
| SIGKILL/crash/restart | Kernel закриває fd процесу, віртуальний пристрій зникає; Xorg має обробити видалення. Це очікування, яке треба перевірити на Mint, особливо з modifiers; не покладатися лише на graceful handler. |

Початковий критерій для fault tests: звільнення всіх remote-held keys/buttons не пізніше **3.5 s** після припинення application heartbeats за справного планувальника. На зависання процесу watchdog у тому самому event loop не допоможе; readiness/зовнішній supervisor та перезапуск після виявленої несправності — окремий рівень. Docker `restart: unless-stopped` сам не перезапускає просто unhealthy контейнер.

Оскільки всі клієнти керують спільним фізичним seat, це рішення **не забезпечує ізоляцію Linux-користувачів**: авторизований контролер має доступ до активного екрану. Введення фізичною USB-клавіатурою також може взаємодіяти з remote modifiers; exclusive lease координує лише Home Remote, не фізичні пристрої.

## 13. Українська клавіатура та мобільний текст

### 13.1. Фізична клавіша і символ — різні операції

**Документація/висновок.** uinput надсилає, наприклад, `KEY_F`, а XKB/desktop визначає, чи це `f`, `F`, `а` або інший символ з урахуванням group, Shift, CapsLock, AltGr і IME. Переслати UTF-8 рядок як набір `KEY_*` без цієї інформації неможливо. Клавіша `KEY_U` не є командою «ввести Unicode». [Linux uinput][S-kernel], [XKB state][S-xkb-state]

Потрібні два окремі API/режими:

- **Фізичні клавіші:** `key.state`, `key.tap`, `key.chord`. Вони поводяться як апаратна клавіатура і діють відповідно до поточної розкладки Linux. Цей режим доступний до login.
- **Текст:** `text.commit` / обмежений `text.edit`. Передається текст, а backend явно повідомляє, який спосіб його введення доступний у поточній сесії. Непідтриманий символ повертає error, а не зникає.

### 13.2. Порівняння способів

| Спосіб | Український/англійський текст незалежно від поточної розкладки | LightDM | Звичайні програми / Chrome | Основні обмеження |
| --- | --- | --- | --- | --- |
| Надсилання shortcut перемикання розкладки | Сам по собі не гарантує: toggle не повідомляє поточний/кінцевий стан | Може перемикати, якщо greeter має такий shortcut/layouts | Залежить від desktop settings, per-window layout, focus | Можна опинитися не в тій group; shortcut може відрізнятися у den/tv/greeter. Не використовувати сліпе toggle перед кожним рядком. |
| Явна карта Unicode→physical key/modifiers для us/ua | Так лише за **відомої** активної group і lock/modifier state | Можливо після налаштування/визначення greeter layout | Підходить для обмеженого набору us/ua | Без state query це лише припущення. Треба ґ/є/ї/і, апострофи, регістр, punctuation, CapsLock; не всі Unicode мають клавішу. |
| `Ctrl+Shift+U`, hex, Enter | Частково, за наявного IM context; не властивість uinput | Не гарантується для конкретного greeter/password field | GTK підтримує; Chrome/Qt/термінали залежать від інтеграції IME | Повільно; shortcut/буква u можуть інтерпретуватися інакше, дія може бути перехоплена. Не універсальний fallback. [GTK IMContextSimple][S-gtk] |
| X11 CLIPBOARD + paste | Зазвичай переносить довільний Unicode незалежно від layout | Може бути заборонено; clipboard context greeter інший | Добрий явний спосіб для звичайного поля/Chrome; у terminal часто Ctrl+Shift+V | Password/security fields можуть блокувати; clipboard managers можуть зберегти секрет; потрібні X11 auth і ownership протокол. |
| XKB-aware X11 text + uinput для фізичного вводу | Реалістичне автоматичне us/ua рішення в доступній X11-сесії | Потрібен **окремо авторизований greeter agent** | Підходить для тестованих GTK/Chrome/інших полів, але не дає універсальної гарантії IME/паролів | Session/focus races, локальні modifiers, lock state, права X11; для незіставних символів потрібен явний fallback. |
| Тимчасовий X11 keysym remapping | Може додати відсутній символ | Лише з greeter X access | Деякі застосунки кешують mapping; є race/затримки | Не рекомендовано для v1; remote-touchpad сам має коментар про race і 200 ms очікування. [RT-x11] |

`XkbGetState()` дозволяє читати keyboard state, а `XkbLockGroup()` — запитувати конкретну group; це точніше за сліпе перемикання shortcut. Зміна group видима й фізичному користувачеві, а desktop може зберігати group за вікном. [X.Org XKB library][S-xkb-lib]

### 13.3. Рекомендований гібридний варіант

**Проєкт.** Базовий контейнер забезпечує весь фізичний ввід через uinput. Для вимоги «текст us/ua незалежно від поточної розкладки» додати малий **агент активної X11-сесії на хості** з вузьким API, наприклад `capabilities`, `commit_text`, `cancel`, а пізніше фіксовані session actions.

Агенти den і tv запускаються як відповідні користувачі у своїх графічних сесіях і самі отримують правильні DISPLAY/Xauthority/DBus. Центральна маршрутизація вибирає тільки **активну session seat0**, а не UID із параметра мережевого запиту. logind надає API визначення active session/UID; не слід вважати, що всі сесії завжди мають `:0`. Socket розміщувати у службовому host runtime directory з вузькими Unix permissions, перевіряти peer credentials/реєстрацію агента. Контейнер бачить лише цей каталог socket, а не всю `/run/user`, домашні каталоги чи DBus. [logind seat API][S-seat]

Text transaction:

1. Перевірити чинні lease/session generation, відсутність remote-held modifiers і можливість відобразити **весь** рядок у фактичній XKB map. Визначити group/level/Shift для кожного символу з урахуванням locks.
2. Зберегти початкову group і перевірений focus/session marker; групувати суміжні символи за потрібною розкладкою. Якщо map/focus/session змінюються, скасувати залишок із результатом partial/unknown.
3. Для text lane виконати керовані XKB/XTest операції через **одне авторизоване X11-з'єднання**, з ordered key down/up і зворотним звільненням modifiers. Фізичні клавіші/миша залишаються uinput. Не вважати, що XSync сам гарантує споживання окремих uinput events: саме тому довільне перемикання XKB навколо асинхронного uinput-тексту менш надійне.
4. Відновити group, якщо session/focus/map усе ще відповідають transaction; не перезаписувати свідоме перемикання користувачем. На timeout/cancel агент звільняє лише свої тимчасові modifiers.
5. Повернути результат без тексту. Підтвердити видимий текст у цільових програмах можна тільки приймальними тестами; без screen-reading сервіс не знає, чи програма вставила символи саме в очікуване поле.

Для обмеженого us/ua набору це потребує менше глобального втручання, ніж `setxkbmap` усього display або створення запасних keysyms для кожного невідомого символу. Відключати чи переналаштовувати фізичну клавіатуру не потрібно. За одночасного фізичного вводу абсолютної ізоляції немає; власні транзакції короткі, зміни state/focus перевіряються, конфлікт дає скасування.

**Greeter — окремий приймальний рубіж.** Агент користувача den або tv не отримує автоматично права на LightDM. Для layout-aware text до login потрібен greeter-side агент, запущений у правильному greeter context, або вузький launcher, який виконує початкову привілейовану операцію й скидає права. Конкретні hooks, greeter user, Xauthority та життєвий цикл треба дослідити на реальній конфігурації LightDM. Не запускати весь web-server як root і не монтувати йому `/run/lightdm` або cookies усіх сесій.

Xauthority дає широкий доступ до X-сервера; `xhost +` не є прийнятним рішенням. [X.Org Xsecurity][S-xsecurity]

**Чесна межа:** якщо окремий session/greeter agent небажаний, компактний uinput-only варіант забезпечить фізичну клавіатуру й ручний вибір розкладки на екрані, але **не виконає повністю** вимогу незалежного від поточної Linux-розкладки українського тексту. Це технічний компроміс, який потрібно прийняти явно, а не приховувати у README. Автоматичний український пароль на greeter не можна обіцяти до окремих тестів.

### 13.4. Мобільна клавіатура, composition та автозаміна

**Проєкт.** Використовувати справжнє textarea/input, яке фокусується безпосередньо з дотику користувача: програмний focus після асинхронного reconnect може не відкрити клавіатуру iOS.

**Основний надійний режим — «Підготувати текст → Ввести».** Системна клавіатура редагує локальну чернетку з українськими/англійськими символами, автозаміною та composition. Під час `compositionstart…compositionend` нічого не інжектувати. Після завершення composition і натискання «Ввести» передати остаточний рядок; не надсилати Enter автоматично. Чернетку не писати у localStorage/SQLite; після виконання очистити відповідно до UI, при невідомому результаті не повторювати самостійно.

**Додатковий realtime mode:** відстежувати `beforeinput`, `inputType`, `input`, `isComposing`, `compositionstart/update/end` і фактичне value/selection. Не обмежуватися `event.data` чи зміною довжини. Фінальний composition commit має відправитися рівно один раз незалежно від порядку останнього input/compositionend.

Для автозаміни потрібен diff попереднього підтвердженого та нового локального тексту (common prefix/suffix, змінений діапазон). Перетворювати його на backspaces + вставлення дозволено лише для відомого remote suffix, без переміщення remote caret, external edits або focus change. Лічильник видалення не дорівнює `string.length`: JS рахує UTF-16 units, а desktop може видаляти grapheme. Для emoji/combining sequences, невідомої selection або заміни давнішого слова переходити у draft, не видаляти навмання текст на комп'ютері. W3C Input Events описує replacement/composition, але специфікація не гарантує однакові порядки всіх мобільних IME. [Input Events Level 2, working draft][S-input-events]

Backspace/Delete обробляти через beforeinput/input із dedup від keydown; не надсилати двічі одну дію. Enter/Tab/стрілки/modifiers мають також окремі видимі кнопки. Схема гарячих клавіш передає physical codes, а не перетворює український текст на Ctrl-combos.

**Секретний режим** для login/password: видиме password input на телефоні, autocomplete/autocorrect/spellcheck вимкнені, без clipboard, persistence, telemetry та автоматичного повтору. Це зменшує випадкове збереження, але не захищає від HTTP MITM чи політик самої мобільної клавіатури. Віддалений сервіс не вгадує, чи поточне поле Chrome є password: режим вибирає користувач.

Як явну опцію для звичайного тексту можна додати **server-side X11 clipboard paste**. Browser Clipboard API на телефоні тут не потрібний: агент володіє X11 CLIPBOARD і обслуговує запит вставлення. Треба дочекатися фактичного transfer, а не очистити clipboard за довільною короткою паузою. Не читати й не зберігати попередній clipboard автоматично; не обіцяти стерти історію clipboard manager. Для паролів цей шлях вимкнений.

### 13.5. Очікувана доступність за контекстом

| Контекст | Базовий uinput | Автоматичний us/ua text | Clipboard/Unicode shortcut |
| --- | --- | --- | --- |
| LightDM login | Миша/physical keys очікувано доступні після hotplug; тест обов'язковий | Лише після окремого greeter agent і перевірки реальних полів | Не приймати як гарантований шлях; пароль через clipboard не дозволяти |
| Сесія den | Так, незалежно від UID процесу контейнера | XKB-aware agent den, активна seat0 session | Явний paste для звичайних полів; GTK Unicode лише у підтримуваному IM context |
| Сесія tv | Аналогічно | Агент tv; credentials агента den не використовуються | Аналогічно, але програми/keyboard settings можуть відрізнятися |
| Chrome URL/search/text | Physical keys залежать від Linux layout | Агент — рекомендований; перевірити mixed text, punctuation, password, focus | Paste зазвичай практичний для звичайного поля; не універсальний контракт |
| GTK / Qt / terminal / інші програми | Physical keys за їхніми правилами | Потрібні окремі acceptance tests; IME/dead keys можуть змінювати результат | Ctrl+Shift+U — не універсальний; terminal paste shortcut може відрізнятися |

## 14. Safari, iOS/iPadOS і робота через HTTP

Адреса `http://192.168.0.156:8096` є звичайним незашифрованим LAN origin. Вона **не стає secure context лише тому, що приватна**. Виняток localhost стосується самого пристрою, на якому відкрито браузер; телефон не сприймає чужий LAN-IP як localhost. [Secure Contexts][S-secure]

| Можливість | Що можна закласти у Home Remote через HTTP | Обмеження / рівень підтвердження |
| --- | --- | --- |
| HTML/CSS/JS, Pointer Events, native keyboard | Основний пульт працює через HTTP | Стандартні browser API; реальні жести/IME перевірити на ваших пристроях. |
| `ws://` | Same-origin WebSocket з HTTP-сторінки; cookies/Origin у handshake | RFC6455 не вимагає WSS для такого випадку. Не змішувати HTTPS page з незахищеним WS. [RFC6455][S-ws-rfc] |
| Manifest | Локальний `manifest.webmanifest`: українські name/short_name, lang=uk, start_url=/, scope=/, id=/, display=standalone, icons 192/512 | Наявність manifest не означає однакову installability в усіх браузерах. Safari ручний Home Screen сценарій розглядає окремо від Chromium install prompt. |
| `apple-touch-icon` | Публічний локальний PNG, наприклад 180×180; доступний без login | Apple документує link/root icon discovery; service worker не потрібний. [Apple Web Content Guide][S-apple-icon] |
| Add to Home Screen / standalone | Ручне додавання через Share; старіші версії враховують manifest/meta web-app-capable | WebKit 16.4 описує HTTP **або** HTTPS URL у Home Screen share flow та manifest/meta standalone. У iOS/iPadOS 26 є «Open as Web App», увімкнений за замовчуванням. Це не підстава вимагати HTTPS для пульта. [WebKit 16.4][S-webkit164], [WebKit 26][S-webkit26] |
| Service worker | На цьому HTTP origin не використовується | Реєстрація потребує secure context. Не будувати на ньому offline cache, auth чи reconnect. [Service Workers][S-service-worker] |
| Без інтернету | Усі assets і API на сервері в LAN; після повного reload не звертатися назовні | Відсутність інтернету допустима. Відсутність LAN/увімкненого сервера означає неможливість керування; service worker цього не виправив би. |
| Збереження авторизації | Persistent HttpOnly cookie і server-side device/session records | `Secure` cookie на цьому HTTP-IP не застосовувати. Safari і окремий Home Screen app можуть мати окремі storage/cookie contexts; передбачити повторне pairing. [Apple WWDC23][S-apple-webapps] |
| Повернення після блокування | visible/pageshow → probe → reconnect → новий input state | Background timers/socket можуть бути призупинені. Обов'язковий server lease timeout, жодної гарантії «завжди онлайн у фоні». |
| Wake Lock, Async Clipboard, інші secure API | Лише необов'язкове feature detection; базовий UX працює без них | Не обіцяти wake lock/clipboard на HTTP. Відсутність API не повинна блокувати тачпад або текст. |
| Android Home Screen | Ручний browser shortcut як мінімальний шлях | Повноцінний Chromium install prompt/PWA app mode на HTTP не гарантується; перевірити саме цільовий Android browser. |

Рекомендовано віддавати shell, manifest та icons без авторизації, а всі дії — після auth. Home Screen icon fetch не повинен редиректитися на login. `start_url` не містить PIN/token. Приватний browsing, ручне очищення website data, перевстановлення Home Screen app, expiry або політики storage можуть вимагати нового login; «запам'ятати назавжди» не обіцяти. Settings у localStorage дозволені як необов'язковий кеш із try/catch, credentials — у cookie.

Офіційна документація підтверджує можливість таких механізмів; **end-to-end тесту HTTP standalone, icon та cookies на конкретних iPhone/iPad не виконано**. Версії iOS/iPadOS не надані. Перевірка має включати Safari tab і окремо Home Screen app, перезапуск браузера/телефона, блокування, зміну Wi-Fi і повторне відкриття без інтернету.

## 15. Продуктивність, плавність і черги

### 15.1. Частота та алгоритм руху

**Проєкт.** Почати з **60 пакетів руху на секунду** максимум; режим 30 Hz для енергозбереження. 120 Hz додавати лише після вимірювання поліпшення на конкретних дисплеях/пристроях. Pointer callbacks можуть бути частішими: сумувати зміщення між відправленнями, відправляти через requestAnimationFrame з обмеженням до 60 Hz. `getCoalescedEvents()` — тільки необов'язкова оптимізація з feature detection, базова HTTP-робота від нього не залежить.

Чутливість і прискорення — різні регулятори. Для кожного сирого руху:

```text
dt = bounded positive time since previous sample
speed = hypot(dx, dy) / dt                  # CSS px/ms
gain = sensitivity * bounded_curve(speed, acceleration)
fraction_x += dx * gain
fraction_y += dy * gain
send integer parts; keep fractional remainders
```

Множник швидкості застосовувати до **вектора** перед coalescing; не обчислювати acceleration від розміру вже зібраного мережевого пакета. При dt=0/після довгої паузи перебазувати timestamp; не множити одиничний стрибок на необмежений gain. Початково дозволити sensitivity приблизно 0.3–4.0, acceleration=0…1 із cap близько 3×; це діапазон для налаштування, не фізично оптимальна константа.

Xorg/libinput може застосувати власне прискорення до віртуальної миші. Щоб уникнути подвійного прискорення без зміни ОС на цьому етапі, початково app acceleration=0, а регулятор увімкнути після порівняння. Можливий майбутній per-device flat profile — окрема погоджена зміна хоста, не прихована умова запуску.

Scroll має свої sensitivity/natural direction і дробові накопичувачі обох осей. Для v1 достатньо `REL_WHEEL/REL_HWHEEL`, наприклад один detent на налаштовувані 30 CSS px. High-resolution wheel (`*_HI_RES`) не потрібний для першого етапу; якщо додавати, треба коректно узгодити high-res і звичайні wheel events, а не дублювати прокручування. Курсор після відриву пальця не продовжує інерційний рух; це зменшує випадкові дії біля login/password полів.

### 15.2. JSON проти binary

Бінарний opcode для руху може мати 5–16 bytes; compact JSON з version/seq/lease/epoch — орієнтовно 100–180 bytes. При 60 Hz це приблизно **6–11 KB/s JSON payload для одного активного контролера**, без TCP/WS overhead. Навіть потроєний потік не є значним Wi-Fi навантаженням; у рекомендованій моделі активний input owner один. Це арифметична оцінка розміру запропонованих повідомлень, не benchmark.

**Вибрати JSON v1:** простіша валідація, читання й розвиток протоколу. Binary має сенс, якщо profiling виявить serialization bottleneck; для трьох клієнтів цього не доведено. Не створювати власний RFC6455 framing або text-over-stdin між процесами. WebSocket compression вимкнути: дрібні пакети майже не виграють, а CPU/стан і складність зростають.

### 15.3. Bounded backpressure та порядок

У клієнта — один pending motion accumulator, невелика discrete queue, жодної черги «на час offline». Контролювати `WebSocket.bufferedAmount`, початково поріг близько 16 KiB. За надмірного буфера зупинити рухи та показати погане з'єднання; якщо не вдається безпечно передати release, закрити socket і покластися на server timeout. Уже записаний у TCP старий рух неможливо обігнати новим keyup іншою priority-чергою.

На сервері — один writer, невелика обмежена черга (наприклад до 64 дискретних елементів плюс агреговані motion slots) і server monotonic timestamp приймання. Сумувати лише сусідні рухи одного lease/generation. **Не переносити рух через бар'єр button/key down/up чи text action**: це змінило б точку кліку/початку drag. Рухи, які чекають понад приблизно 100 ms, скидати замість прискореного відтворення старої траєкторії. Якщо перестала надходити application heartbeat, анулювати generation, щоб навіть прочитані пізніше frames не оживили стару дію.

Під час перевантаження control.release/release_all не губляться; якщо черга не дозволяє зберегти їхню семантику — fault/cleanup. Text jobs порціями, зі скасуванням і обмеженим часом; не ставити 256 повільних Unicode-комбінацій перед аварійним keyup. Неблокувальний uinput write/помилки/EAGAIN обробляються явно; не чекати нескінченно у event loop.

Uvicorn запустити з одним worker, обмеженими message size/queue і вимкненою compression. Декілька workers створили б незалежні arbiter/UInput state без потрібного глобального порядку. Настройки WS backend перевірити саме для зафіксованої версії Uvicorn. [Uvicorn settings][S-uvicorn]

### 15.4. Що виміряти

Нижче **цілі приймання**, не результати дослідження:

| Метрика | Початковий орієнтир | Метод |
| --- | --- | --- |
| JSON→input write на сервері | p95 до приблизно 5 ms за штатного навантаження | Monotonic timings без запису payload; окремо queue wait і write |
| WS RTT у добрій LAN | p95 приблизно до 20 ms | App ping/pong; це не повна finger-to-screen затримка |
| Від руху пальця до видимого курсора на ТВ | Бажано p95 до 80 ms | Зовнішнє high-frame-rate відео; включає browser sampling, Wi-Fi, Xorg/render і TV processing |
| CPU без вводу, 3 sockets | Орієнтир <1% одного core | `docker stats`/host process metrics, стабільний інтервал |
| CPU при 60 Hz input | Орієнтир <10% одного core | Однаковий сценарій 60 s; окремо auth/KDF і текст |
| Resident RAM базового процесу | Орієнтир до 100 MiB у steady state | RSS/PSS процесу; окремо Docker memory і peak під час KDF |
| Стабільність пам'яті | Без необмеженого росту за багато reconnect | Тривалий тест, queue/socket/device/fd counters |

На старому ProBook та телевізорі результат може відрізнятися. Не обіцяти «<1 ms» із повідомлення C-драйвера phone-control: воно не вимірює мобільний browser, мережу чи екран. 60 Hz дає інтервал до ~16.7 ms лише на одному етапі; жоден локальний таймер не є виміром повної затримки.

## 16. Рекомендоване Docker-розгортання та uinput

### 16.1. Права й постійність

**Проєкт.** Звичайний Linux Docker Engine з rootful daemon, але **процес контейнера непривілейований**. Це різні властивості. У поточному `0600 root:root /dev/uinput` UID 10001 доступу не має; `devices:` не обходить Unix DAC permissions.

Після окремого погодження реалізації й host setup:

1. Створити вузьку системну групу, наприклад `home-remote-uinput`, визначити її фактичний числовий GID. Не додавати den/tv у широку `input` тільки заради контейнера.
2. Встановити правило приблизно такого змісту в `/etc/udev/rules.d/70-home-remote-uinput.rules`:

```udev
SUBSYSTEM=="misc", KERNEL=="uinput", GROUP:="home-remote-uinput", MODE:="0660", OPTIONS+="static_node=uinput"
```

3. Перевірити підтримку `:=` фактичною версією udev та відсутність конфліктних пізніших правил, reload rules і адресний trigger для uinput. Одноразовий chgrp/chmod може бути діагностичною дією, але не заміною reboot-постійності.
4. Внести **цей числовий GID** у `group_add` контейнера. Додаткова група процесу достатня; однакова назва групи всередині image не обов'язкова за стандартного UID/GID mapping.
5. Після cold boot перевірити фактичні owner/group/mode `/dev/uinput`, supplementary groups процесу, відкриття пристрою та LightDM-ввід до login. Якщо Docker стартує раніше за готовність node/rule, потрібна вузька залежність startup від device/host readiness; restart policy не є гарантією створення контейнера за відсутнього device.

udev документує GROUP/MODE та static-node permissions. `CONFIG_INPUT_UINPUT=y` означає вбудовану підтримку: `modprobe`, `/etc/modules-load.d`, `/lib/modules` mount і завантаження модуля не потрібні. [udev][S-udev]

| Варіант | Оцінка |
| --- | --- |
| udev + окрема група + `devices` + числовий `group_add` | **Рекомендовано.** Постійні вузькі DAC права та явний device cgroup доступ. |
| Загальна група `input` | Зайва широта на хості: її учасники часто можуть читати фізичні event devices. Для цього застосунку не потрібна. |
| `TAG+="uaccess"` | ACL прив'язуються до активної локальної сесії; не найкраща основа для системного контейнера, який має працювати до login. |
| Разовий `chmod 666`/`777` | Світовий доступ до ін'єкції; неприпустимо. `777` також беззмістовно додає execute до device. |
| root усередині контейнера | Може обійти частину DAC за відповідних capabilities, але не мінімізує права; не рекомендовано. |
| `privileged: true` або весь `/dev/input` | Не потрібні; порушують вимоги й різко розширюють доступ. |
| Bind mount `/dev/uinput` без `devices` | Не забезпечує сам по собі потрібний cgroup device allow; краще явне `devices`. |
| `device_cgroup_rules` з broad wildcard | Не потрібні для одного відомого char device; не дозволяти `c *:* rwm`. |
| Окремий host input broker | Може взагалі прибрати uinput fd з web-контейнера; додатковий процес/IPC і host setup. Резерв для посилення ізоляції. |
| Rootless Docker / userns-remap | Числовий GID усередині може не відповідати host GID; device mapping/permissions і cgroups залежать від конфігурації. **Не перевірено**, не обіцяти роботу тим самим compose. |

Контейнеру достатньо `rw` на `/dev/uinput` для відкриття/налаштування; capability `SYS_ADMIN`, `SYS_RAWIO`, `NET_ADMIN` або mknod permission застосунку не потрібні за нормальної конфігурації Engine. Seccomp/AppArmor лишити типовими; у разі відмови дослідити конкретний denial, не вимикати профілі повністю.

### 16.2. Проєкт Compose

**Ілюстративний шаблон майбутнього deployment. Image та код ще не створено, цей compose не запускався.** Значення GID обов'язкове; service використовує тільки потрібний device, не має Docker socket/host network/X11 cookies.

```yaml
services:
  home-remote:
    image: home-remote:planned
    container_name: home-remote
    restart: unless-stopped
    user: "10001:10001"
    group_add:
      - "${HOME_REMOTE_UINPUT_GID:?set actual host uinput group GID}"
    devices:
      - "/dev/uinput:/dev/uinput:rw"
    ports:
      - "192.168.0.156:8096:8096/tcp"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=16m,mode=1777
    volumes:
      - home_remote_data:/data
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
      HR_DATA_DIR: /data
      HR_ALLOWED_HOST: "192.168.0.156:8096"
      HR_ALLOWED_ORIGIN: "http://192.168.0.156:8096"
      # Приклад subnet; перед deployment звірити фактичну маску LAN.
      HR_ALLOWED_SUBNET: "192.168.0.0/24"
    command:
      - python
      - -m
      - uvicorn
      - home_remote.main:app
      - --host
      - 0.0.0.0
      - --port
      - "8096"
      - --workers
      - "1"
      - --ws
      - websockets
      - --ws-max-size
      - "8192"
      - --ws-max-queue
      - "8"
      - --ws-per-message-deflate
      - "false"
      - --no-proxy-headers
      - --no-access-log
    pids_limit: 64
    mem_limit: 256m
    stop_grace_period: 5s
    logging:
      driver: json-file
      options:
        max-size: "5m"
        max-file: "2"

volumes:
  home_remote_data:
```

Dockerfile має заздалегідь створити `/data` із правами UID/GID 10001 і перевірити initial volume ownership. SQLite WAL/SHM/journal створюються поряд із DB, тому каталог volume повинен бути writable. Усі credentials готуються локально й не вбудовуються у image, build args або environment; перший admin secret не друкується в журнали служби. Limits 64 PID/256 MiB — старт для перевірки, не виміряна потреба.

Розрізняти `/health/live` і `/health/ready`: readiness вимагає успішного створення devices, storage та input writer. WebSocket welcome має повідомляти capabilities, а не показувати «підключено», коли uinput недоступний. Healthcheck не повинен здійснювати натискання. До image build треба звірити доступність зазначених Uvicorn flags у зафіксованій версії. `unless-stopped` відновлює процес після відповідних завершень, але не запускає автоматично контейнер, який користувач зупинив, і не лікує unhealthy сам по собі. [Compose container specification][S-compose-container], [Compose workload specification][S-compose-workload], [Uvicorn settings][S-uvicorn]

### 16.3. Особливість python-evdev без `/dev/input`

Перевірено не тільки kernel API, а й `UInput` реалізацію python-evdev на окремому source snapshot [`9508e5239ac50cd2ea9099519b3f17c9e3fc154d`](https://github.com/gvalkov/python-evdev/commit/9508e5239ac50cd2ea9099519b3f17c9e3fc154d).

`UInput.__init__()` після створення віртуального пристрою намагається знайти його event node для optional `self.device`. `_find_device_linux()` може чекати приблизно 1.9 s на `/dev/input/event*`; після OSError викликається fallback, який може повернути `None`. `util.list_devices()` використовує glob і фільтр доступності, тому відсутній `/dev/input` у цьому snapshot дає порожній список. Власне write/syn працюють через uinput fd; `capabilities()` за `self.device is None` недоступний. Тому відсутність mount усього `/dev/input` не слід «виправляти» розширенням прав. Створювати devices один раз при startup, capabilities зберігати у власній конфігурації; перевірити startup delay і поведінку саме закріпленого релізу бібліотеки. Не викликати `from_device()` або читання LED/physical event stream. [evdev source][S-evdev-source], [evdev util][S-evdev-util]

Якщо конкретний реліз виявиться непридатним для write-only сценарію, можливий вузький адаптер/мінімальний permissive patch, який вимикає optional discovery, з тестом сумісності. Це резервне рішення після відтворення проблеми, а не причина заздалегідь писати власні ctypes ioctls.

### 16.4. Firewall, seat і порядок перевірки

Bind на конкретну LAN-IP звужує exposure, але не є source ACL: маршрутизований клієнт іншої мережі теж може досягнути цього IP. Після погодження слід визначити фактичний firewall backend Docker:

- **iptables backend**, включно з iptables-nft frontend: forwarding rules у DOCKER-USER мають дозволяти established/related і нові LAN-source connections до опублікованого сервісу, а інші — відхиляти. У DOCKER-USER пакет уже може бути DNATed, тому match початкової destination IP/port вимагає conntrack original tuple або правила за фактичною container destination. Не блокувати весь Docker forwarding інших серверних проєктів. [Docker iptables][S-docker-iptables]
- **Native nftables backend Docker:** не має еквівалентного автоматичного DOCKER-USER chain. Потрібна власна table/base-chain з узгодженою hook priority і forward policy; не редагувати згенеровані Docker tables. Правила обмежуються цим сервісом і переживають reboot. [Docker nftables][S-docker-nft]

Заборонено припускати, що одного `ufw allow 8096` достатньо. Потрібен negative network test з недозволеного сегмента, включно з перевіркою IPv6, bridge-routing і виходу контейнера назовні. Правила не змінювалися у цьому дослідженні. [Docker/UFW][S-docker-firewall]

Для seat0 перевірити host udev classification нової миші/клавіатури та появу в активному X server після startup, login, logout, switch user і restart container. Зазвичай пристрої без спеціального ID_SEAT належать типовому seat, але фактичні теги/налаштування Xorg тут не досліджено. Не додавати `xhost +`, `DISPLAY` чи права на Xauthority як обхід невдалого uinput hotplug.

## 17. План тестування

**Усі нижченаведені випробування ще належить виконати після погодження реалізації. Поточний звіт не містить результатів runtime-тестів.** Спочатку використовувати тестову сесію з неважливим вікном і dummy-паролями; секрети не потрапляють у fixtures/відео/журнали.

| Група | Що перевіряється | Критерій приймання |
| --- | --- | --- |
| Unit: schemas | Unknown enum/fields, bool замість int, float/NaN-подібні payload, величезні масиви/text, invalid UTF-8, unsupported version | Немає input events або crash; контрольований error/close |
| Unit: клавіші | Повторні down/up, chord із уже утриманим modifier, cancel під час macro | Правильний порядок, рівно потрібні transitions, порожній state після cleanup |
| State/race tests | Перестановки 3 клієнтів, одночасний acquire/revoke/disconnect, старі epoch/seq, черга до/після lease expiry | Чужий socket не відпускає/не натискає чужі keys; інваріанти ownership зберігаються |
| Queue tests | Motion coalescing, дроби, бар'єри click/drag, затримані >100 ms рухи, overflow | Немає кліку в іншій точці через переупорядкування; keyup не загублений |
| Auth | Wrong PIN/password, brute force на одному вже відкритому WS, restart, expiry, revoked remembered device, CSRF | Ліміти діють на кожну спробу й переживають restart; revoked socket більше не керує |
| Web security | Чужий/відсутній/null Origin, правильний Origin + чужий Host, DNS-rebinding simulation, spoofed proxy headers | Відмова до виконання input; same-origin валідний клієнт працює |
| Logging/privacy | Ввести унікальні dummy текст/PIN/password/token, спричинити validation/backend помилки | Жодного збігу dummy секретів у app/Docker/access/debug logs, DB/settings чи browser persistent storage |
| Docker DAC/cgroups | Non-root UID, supplementary GID, cap_drop ALL, read-only root, тільки uinput device | Служба створює devices; фізичні `/dev/input` недоступні; немає privileged/capability обходів |
| Cold boot / LightDM | Служба до login, udev permissions після reboot, гарячий restart devices | Миша й physical keys доступні на greeter без входу den/tv; вузькі права зберігаються |
| Сесії | Login den, logout, login tv, fast user switch, lock/unlock | Керування активною seat0 session; жодного text у неактивну сесію; state скидається на переходах |
| Миша | Left/right/middle, tap/double tap, drag за край, два пальці X/Y, третій палець, cancel | Немає зайвих clicks, cursor jumps і затиснутих buttons; horizontal scroll працює |
| Українська | `Привіт! Ґґ Єє Іі Її`, латиниця A…Z/a…z, цифри, `'`/`’`, punctuation, mixed `Hello, Україно!` | Точний видимий результат у кожному підтримуваному text context; unsupported явно відхиляється |
| XKB/locks | us→ua, ua→us, CapsLock, Shift/AltGr, per-window layout, фізичне перемикання під час transaction | Коректний текст або явне скасування; група не лишається випадково зміненою |
| Застосунки | Chrome URL/search/звичайне поле/password, GTK editor, Qt app, terminal, LightDM | Окрема матриця доступних modes; жодної універсальної позначки «Unicode works» за одним тестом |
| Мобільний IME | iOS Ukrainian/English, Android keyboard, автозаміна тієї самої довжини/в середині слова, composition, delete без keydown, emoji | Рівно один commit; без знищення чужого suffix; сумнівний realtime case переходить у draft |
| Safari HTTP | Tab + Home Screen, manifest/icon, standalone, cookie після reopen/reboot, server reload без internet | Доступні основні дії; повторне pairing зрозуміле; відсутність SW не породжує помилок |
| Мультимедіа | Volume up/down/mute, play/pause/next/previous, Chrome F11 з фокусом/без нього | Одна дія на tap; непідтриманий контекст не видається за успіх player API |
| Network faults | Airplane mode/Wi-Fi loss, lock screen, browser kill, OPEN half-dead socket, повільний Wi-Fi | Remote-held state звільняється ≤3.5 s за справного server scheduler; старий ввід не відтворюється |
| Process faults | SIGTERM, SIGKILL, restart container під час Ctrl/drag/text | Після повторної готовності state порожній, немає stuck modifier у desktop; failure блокує input |
| Multi-client | 2 смартфони + iPad, 3 connected, часті handoff/reconnect | Передбачуваний lease, третій клієнт працює, memory/fd/device count не ростуть |
| Performance | 30/60/за потреби 120 Hz, 60 s однакових рухів, тривалий soak | Опубліковані p50/p95, CPU/RAM/queues із зазначеним середовищем; цілі з розділу 15 або пояснене відхилення |
| LAN isolation | Дозволений Wi-Fi, гостьова/інша subnet, IPv6, firewall після reboot, internet disconnected | Лише дозволені клієнти досягають API; усі runtime assets лишаються локальними |

Для input writer потрібні meaningful тести послідовностей events і cleanup, а не тільки повторення таблиці constants. Моки UInput придатні для unit tests, але **не замінюють LightDM acceptance**. Для заміру finger-to-screen потрібне зовнішнє спостереження; ping на WS показує лише мережеву/серверну частину.

## 18. Покроковий план реалізації

1. **Погодити цей звіт і межі text support.** Обрати гібридний X11 text етап або прийняти обмеження uinput-only. Зафіксувати expected browser/OS versions, хто owner і чи потрібен автоматичний український пароль на greeter.
2. **Перевірити найризикованіше припущення на хості після дозволу.** Вузька група/udev, non-root контейнер із лише uinput, два virtual devices. Перевірити greeter → den → tv → logout → restart/cold boot. Якщо це не працює, не починати великий UI до з'ясування hotplug/seat.
3. **Зробити backend skeleton без довільних команд.** FastAPI lifespan, config validation, readiness, SQLite schema, перший admin provisioning, password/pairing, opaque sessions і revoke.
4. **Реалізувати один input writer та arbiter.** Allowed physical/media keys, SYN, пер-клієнтські sets, lease, heartbeat, epoch, bounded queue, cleanup, fault state. Спочатку пройти state/disconnect tests.
5. **Реалізувати protocol v1 і захист.** Host/Origin/CSRF, schema limits, auth/handshake deadlines, token buckets, ACK/dedup для дискретних дій, redacted logs.
6. **Створити український touch UI.** Pointer capture, three buttons, one-finger movement/tap, long-press drag, centroid scroll X/Y, sensitivity/natural scrolling, connection/lease state, foreground probe/reconnect.
7. **Додати native keyboard draft і physical key panel.** Повні specials/modifiers/chords, secret mode, composition/dedup. Не позначати незалежний Unicode готовим на цьому кроці.
8. **Реалізувати й перевірити X11 text agent.** Спочатку den/tv, XKB map/state, us/ua transaction, focus/session cancellation; потім окремо greeter integration. Цей етап потрібний для повного автоматичного us/ua вводу за незалежної поточної layout.
9. **Додати media keys і F11.** Перевірити відповідні desktop/Chrome контексти. MPRIS/PipeWire status залишити окремим необов'язковим кроком.
10. **Оформити локальний manifest та власну icon.** Публічні assets, icon PNG для iOS, standalone metadata, HTTP fallback; перевірити actual iOS/Android/iPad scenarios.
11. **Підготувати reproducible image/Compose та вузький firewall.** Lock versions/hashes, multi-stage evdev build, UID/GID/volume, resource limits, startup/restart, notices; не втручатися в інші серверні проєкти.
12. **Виконати повну матрицю приймання й soak.** Опублікувати фактичні результати, відокремити unsupported contexts, налаштувати gain/rate/timeout на основі вимірів.
13. **Окреме розширення після стабільної v1.** Chrome launcher, DPMS, локальні HA actions, custom action catalog — через fixed typed API агента, з окремими auth/permission tests.

Не починати виконання цього плану як побічний ефект дослідження. Погодження результатів і дозвіл на host changes/реалізацію — наступний окремий етап, як задано у запиті.

## 19. Невирішені питання та технічні ризики

| Питання / ризик | Що відомо | Що потрібно для закриття |
| --- | --- | --- |
| LightDM hotplug і seat0 | uinput у ядрі є за наданою діагностикою; code path не залежить від UID login | Реальний non-root device test до входу, після switch/reboot; host udev/Xorg properties |
| Незалежний us/ua на greeter | Сам uinput не знає XKB group; den/tv agent не має автоматичного greeter access | Визначити greeter, hooks/UID/auth lifecycle і перевірити обмежений greeter agent або прийняти manual layout |
| Конкретні iOS/iPadOS/Android | Моделі/версії не вказані | Перевірити HTTP standalone/icon/cookie, клавіатури й lifecycle на трьох actual devices |
| Автозаміна realtime | Локальний IME і remote caret не мають спільної моделі документа | Draft за замовчуванням; обмежений suffix protocol з явним reset при невідомому контексті |
| Unicode поза us/ua | Keyboard map не містить довільних emoji/символів | Явний unsupported або opt-in clipboard для звичайного тексту; не universal password injection |
| Фізична клавіатура паралельно | Lease контролює лише Home Remote | Короткі text transactions, state/focus checks; задокументоване обмеження при локальному вводі |
| Docker firewall backend/маска LAN | IP відомий, маска й backend не надані | Read-only діагностика під час deployment, вузькі rules і negative tests; /24 зараз припущення |
| Rootless/userns | Може змінити GID/device доступ | Окремий POC; базова рекомендація — rootful Engine із non-root процесом |
| python-evdev discovery | Код optional event discovery прочитано; відсутність /dev/input може додати startup wait | Перевірити вибраний реліз у мінімальному контейнері; не розширювати device mounts без потреби |
| Crash із утриманими клавішами | Видалення virtual device очікувано скидає input state | SIGKILL/restart тест на real Xorg/LightDM; не покладатися на припущення |
| HTTP attack surface | Немає конфіденційності/цілісності; cookies ще й не port-isolated | Довірена LAN, сильна auth, isolation; усунути MITM/confidentiality risk можна лише шифруванням |
| Resource/latency targets | Runtime вимірів немає | 30/60 Hz profiling, video latency, 3-client soak на ProBook і ТВ |
| Мультимедіа до/після login | Media key доставляється як input, дія залежить від сесії | Перевірити LightDM, den/tv, Chrome/player та lock screen policy |
| Ліцензія remote-mouse | MIT у Rust workspace metadata, повного repository notice немає | Підтвердження правовласника або чітка repo-wide license; до того код/assets не копіювати |
| Порт 8096 | Був вільний за попередньою діагностикою | Повторно перевірити перед deployment; не вибирати інший порт мовчки |

## 20. Остаточна рекомендація

**Власна реалізація з вибірковою адаптацією permissive фрагментів — оптимальний варіант.**

- **phone-deck** вартий використання як джерело явної keymap, scrypt-перевірки та принципу allowlisted actions. Повний форк принесе Hyprland/Tailscale, відео/STT, CDN і неправильні для цього завдання межі user-session service.
- **phone-control** корисний невеликим UI та Pointer Events каркасом, але його auth/state/text path потребує суттєвого виправлення; Node+C не дає переваги над уже вибраним Python+evdev.
- **remote-touchpad** найкраще демонструє накопичення рухів, time-based acceleration і різні input backends. Для permissive власної реалізації використовувати концепції, не переносити GPL-код.
- **remote-mouse** корисний прикладами lifecycle, composition і drag ownership; свіжа міграція серверів, неповний Linux text path, відсутність auth і невизначене повне ліцензійне покриття роблять його невдалим форком для цієї цілі.

Мінімальний надійний Home Remote — локальний HTTP/WS сервіс, non-root uinput, один input arbiter, явні sessions/revoke і локальні static assets. **Автоматичний український текст незалежно від Linux layout додає окремий X11-session/greeter етап; без нього відповідну вимогу слід вважати невиконаною.** Це головна технічна межа, яку потрібно закрити до обіцянки повного функціоналу.

Результат цього етапу — дослідження та проєкт, придатні для розгляду. Home Remote не створювався і не розгортався; серверні проєкти, залежності та конфігурація ОС не змінювалися.

## 21. Джерела та посилання на код

Короткі посилання у звіті ведуть на зафіксовані файли й діапазони рядків. Наявність функції в source не означає перевірену сумісність із цільовим сервером. Ліцензії рекомендованих залежностей наведено також безпосередньо у розділі 6; їх потрібно повторно звірити для фактичних package artifacts майбутнього build.

[PD-main]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/main.py#L43-L135
[PD-hid]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/hid.py#L17-L140
[PD-input-js]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/static/app.js#L246-L335
[PD-ws]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/main.py#L425-L484
[PD-deps]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/pyproject.toml#L1-L30
[PD-actions]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/deckd/actions.py#L1-L77
[PD-auth]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/auth.py#L13-L67
[PD-config]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/config.py#L16-L62
[PD-login]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/main.py#L171-L190
[PD-service]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/systemd/phone-deck.service#L1-L27
[PD-html]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/templates/deck.html#L1-L17
[PD-audio]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/audio.py#L1-L203
[PD-tests]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/tests/test_hid.py#L1-L26
[PD-license]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/LICENSE#L1-L21
[PD-cfgedit]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/cfgedit.py#L14-L47
[PD-config-api]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/main.py#L291-L354
[PD-commands]: https://github.com/smit-shah-GG/phone-deck/blob/a6dda92396f30e18761647daa73b97ad3cc61519/app/commands.py#L1-L62
[PC-server]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L1-L644
[PC-driver]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/uinput_driver.c#L20-L93
[PC-gestures]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/public/app.js#L264-L375
[PC-keyboard]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/public/app.js#L433-L548
[PC-scroll-rail]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/public/app.js#L378-L422
[PC-char-map]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/uinput_driver.c#L113-L202
[PC-close]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L587-L592
[PC-token]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L24-L82
[PC-upgrade]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L405-L453
[PC-auth-events]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L455-L493
[PC-text-dispatch]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L570-L574
[PC-driver-parser]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/uinput_driver.c#L226-L308
[PC-media]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L258-L341
[PC-setup]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/setup.sh#L9-L41
[PC-start]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/server.mjs#L595-L627
[PC-manifest]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/public/manifest.json#L1-L9
[PC-html]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/public/index.html#L1-L15
[PC-deps]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/backend/package.json#L1-L16
[PC-license]: https://github.com/programadorisgod/phone-control/blob/26767c6b3aea1190d27a86466018aaacf0794d66/LICENSE#L1-L21
[RT-main]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/main.go#L45-L297
[RT-controller]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/inputcontrol/controller.go#L24-L93
[RT-touch]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/webdata/app/touchpad.mjs#L20-L232
[RT-queue]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/webdata/app/inputcontroller.mjs#L50-L131
[RT-uinput]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/inputcontrol/controller_uinput.go#L1-L200
[RT-x11]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/inputcontrol/controller_x11.go#L24-L397
[RT-keyboard]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/webdata/app/keyboard.mjs#L20-L74
[RT-ui]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/webdata/app/ui.mjs#L90-L135
[RT-keymap]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/inputcontrol/keymap.go#L20-L130
[RT-socket]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/webdata/app/socket.mjs#L20-L65
[RT-client-main]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/webdata/app/main.mjs#L20-L60
[RT-license]: https://github.com/Unrud/remote-touchpad/blob/b0b6df3b02b140dc00e6a30c6d59ca03f9379e54/COPYING#L154-L300
[RM-web]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/crates/remote-mouse/src/web.rs#L166-L414
[RM-linux]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/crates/remote-mouse/src/platform/linux_input.rs#L169-L295
[RM-touch]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/web-client/src/input/touchpad.ts#L1-L212
[RM-keyboard]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/web-client/src/input/keyboard.ts#L82-L252
[RM-transport]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/web-client/src/core/transport.ts#L32-L138
[RM-cargo]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/Cargo.toml#L1-L19
[RM-cargo-app]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/crates/remote-mouse/Cargo.toml#L1-L47
[RM-py-deps]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server/pyproject.toml#L1-L26
[RM-py-web]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server/src/server/services/web.py#L20-L108
[RM-protocol]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/crates/remote-mouse/src/protocol.rs#L5-L163
[RM-owner]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/crates/remote-mouse/src/media.rs#L61-L148
[RM-resume]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/web-client/src/main.ts#L177-L196
[RM-probe]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/web-client/src/ui/media-controls.ts#L84-L93
[RM-framing]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server-rs/crates/remote-mouse/src/ws.rs#L45-L156
[RM-web-deps]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/web-client/package.json#L1-L23
[RM-py-text]: https://github.com/rust17/remote-mouse/blob/2cd95f11de35e3ab5d8b63aa3d60d6edb6ad42be/server/src/server/core/protocol.py#L165-L200
[RT-ws-origin]: https://github.com/golang/net/blob/v0.63.0/websocket/server.go#L92-L112
[S-evdev-source]: https://github.com/gvalkov/python-evdev/blob/9508e5239ac50cd2ea9099519b3f17c9e3fc154d/src/evdev/uinput.py#L297-L382
[S-evdev-util]: https://github.com/gvalkov/python-evdev/blob/9508e5239ac50cd2ea9099519b3f17c9e3fc154d/src/evdev/util.py#L11-L40
[S-kernel]: https://www.kernel.org/doc/html/latest/input/uinput.html
[S-compose-container]: https://docs.docker.com/reference/compose-file/container-spec/
[S-compose-workload]: https://docs.docker.com/reference/compose-file/workload-spec/
[S-udev]: https://www.freedesktop.org/software/systemd/man/latest/udev.html
[S-webkit164]: https://webkit.org/blog/13878/
[S-webkit26]: https://webkit.org/blog/17333/webkit-features-in-safari-26-0/#every-site-can-be-a-web-app-on-ios-and-ipados
[S-secure]: https://www.w3.org/TR/secure-contexts/
[S-service-worker]: https://www.w3.org/TR/service-workers/#secure-context
[S-no-license]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository
[S-cookie]: https://datatracker.ietf.org/doc/html/rfc6265#section-8.5
[S-ws-rfc]: https://datatracker.ietf.org/doc/html/rfc6455#section-10.2
[S-ws-auth]: https://websockets.readthedocs.io/en/stable/topics/authentication.html
[S-owasp-ws]: https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html
[S-docker-firewall]: https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw
[S-docker-iptables]: https://docs.docker.com/engine/network/firewall-iptables/
[S-docker-nft]: https://docs.docker.com/engine/network/firewall-nftables/
[S-gtk]: https://docs.gtk.org/gtk4/class.IMContextSimple.html
[S-xkb-state]: https://xorg.freedesktop.org/archive/X11R7.5/doc/man/man3/XkbGetState.3.html
[S-xkb-lib]: https://www.x.org/releases/X11R7.7-RC1/doc/libX11/XKB/xkblib.pdf
[S-seat]: https://www.freedesktop.org/software/systemd/man/latest/sd_seat_get_active.html
[S-xsecurity]: https://xorg.freedesktop.org/archive/X11R6.8.2/doc/Xsecurity.7.html
[S-input-events]: https://www.w3.org/TR/input-events-2/
[S-apple-icon]: https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/SafariWebContent/ConfiguringWebApplications/ConfiguringWebApplications.html
[S-apple-webapps]: https://developer.apple.com/videos/play/wwdc2023/10120/
[S-uvicorn]: https://uvicorn.dev/settings/
[S-ha]: https://contributors.home-assistant.io/core/internals/rest-api/
[S-keycodes]: https://github.com/torvalds/linux/blob/v6.8/include/uapi/linux/input-event-codes.h#L105-L123
