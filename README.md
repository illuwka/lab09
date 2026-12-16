# LOQ Market (Лабораторні роботи №7–8 — Тести та контейнеризація)

Вебзастосунок магазину скінів Counter-Strike 2 **LOQ Market** використовує **Flask**, **SQLite**, **pytest** та **Docker Compose**. Тести запускаються в **GitHub Actions**, а production-схема розгортає Gunicorn за Nginx reverse proxy.

## Контейнеризація: Nginx, Flask та SQLite

### Архітектура

```mermaid
flowchart LR
    Client[Браузер] -->|HTTP :80| Nginx[Nginx]
    Nginx -->|запити застосунку| Web[Gunicorn / Flask :5000]
    Nginx -->|/static/* з /app/static/| Static[Статичні файли]
    Web -->|/app/data/database.db| DB[(Іменований volume sqlite_data)]
```

Nginx приймає HTTP на порті `80`, передає запити застосунку сервісу `web:5000`, а файли `/static/...` читає безпосередньо з `/app/static/`. Flask працює через Gunicorn у production. SQLite зберігається в іменованому Docker volume `sqlite_data`, тому переживає перезапуск і `docker compose down`.

### Запуск production

Потрібні Docker Engine та плагін `docker compose`.

```bash
git clone https://github.com/illuwka/lab08.git
cd lab08
cp .env.example .env
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Скопіюйте згенерований секрет у `SECRET_KEY` файлу `.env`, потім запустіть стек:

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://localhost/health
curl -I http://localhost/static/js/api-demo.js
```

Сайт доступний на `http://localhost/`. `web` не публікує порт назовні — до нього звертається Nginx усередині Compose-мережі. Health check сервісу `web` перевіряє `/health`, включно з доступом до SQLite; Nginx запускається після того, як `web` стане healthy.

### Запуск dev

Dev-конфігурація монтує вихідний код для автоматичного перезавантаження Flask і додатково відкриває його на `127.0.0.1:5000`. Nginx на порті `80` залишається доступним:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build
```

Відкрийте `http://localhost:5000/` для Flask dev server або `http://localhost/` через Nginx. Завершення `Ctrl+C` зупиняє foreground-запуск.

### Образи та журнали

`Dockerfile` має стадії `builder` і `runtime`: залежності збираються у wheel-файли, а фінальний образ `python:3.12-slim` містить лише production-залежності та працює від непривілейованого користувача `app`. Фактичний розмір зібраного образу `loq-market-web:local` — **227 MB** (`58.1 MB` content size). Nginx використовує `nginx:alpine`. Локальний розмір образів показує команда:

```bash
docker images loq-market-web:local
docker images nginx:alpine
```

Обидва сервіси записують stdout/stderr у Docker `json-file` з ротацією `10m` і трьома файлами. Перегляд журналів:

```bash
docker compose logs -f web nginx
```

### Сервіси, змінні та сховище

| Частина | Налаштування |
|---|---|
| `web` | Flask + Gunicorn, внутрішній порт `5000`, health check `/health`, перезапуск `unless-stopped` |
| `nginx` | `nginx:alpine`, публічний порт `80`, proxy до `web:5000`, пряма роздача `/static/` з `/app/static/` |
| `sqlite_data` | Named volume, змонтований у `web:/app/data`; містить `/app/data/database.db` |
| `SECRET_KEY` | Секрет Flask-сесій; зберігається лише у локальному `.env` |
| `FLASK_DEBUG` | `0` у production; dev overlay вмикає `1` |
| `DATABASE_PATH` | Шлях до SQLite всередині контейнера, за замовчуванням `/app/data/database.db` |

Звичайний `docker compose down` зберігає БД. Команда `docker compose down -v` видаляє `sqlite_data` разом із БД — використовуйте її лише коли дані більше не потрібні.

### Резервне копіювання та відновлення SQLite

Створення копії виконує SQLite Online Backup API, тому копія узгоджена навіть під час роботи застосунку. Файл потрапляє у локальний каталог `backups/`, який ігнорується Git:

```bash
./scripts/db_backup.sh check
./scripts/db_backup.sh backup
```

Щоб відновити копію, вкажіть її шлях. Скрипт зупинить `web`, перевірить цілісність SQLite, атомарно замінить файл у volume та знову запустить сервіс:

```bash
./scripts/db_backup.sh restore ./backups/database_YYYYMMDD_HHMMSS.db
docker compose ps
curl -fsS http://localhost/health
```

Зберігайте резервні копії поза хостом з Compose та періодично перевіряйте відновлення на окремому середовищі.

### Перевірка після запуску

1. Переконайтесь, що обидва сервіси запущені, а `web` має стан `healthy`: `docker compose ps`.
2. Перевірте головну сторінку, `/health` та файл `/static/js/api-demo.js` через Nginx.
3. Створіть або змініть запис через сайт/API, виконайте `docker compose restart web`, а потім підтвердьте, що запис залишився.
4. Запустіть dev overlay окремою командою вище й перевірте обидва адреси: `localhost:5000` і `localhost`.
5. Створіть резервну копію, змініть дані, відновіть копію та перевірте `/health` і відновлений запис.

### Troubleshooting

- **Nginx повертає `502 Bad Gateway`:** перевірте `docker compose ps` та `docker compose logs web nginx`; Nginx очікує healthy-сервіс `web` на порту `5000`.
- **`SECRET_KEY` не заданий:** створіть `.env` із `.env.example` та запишіть у нього випадковий секрет.
- **`/health` повертає `500`:** перевірте `DATABASE_PATH` і права запису volume через `./scripts/db_backup.sh check`.
- **Статика повертає `404`:** перевірте наявність файлу у `static/` та bind mount `./static:/app/static:ro` у Compose.
- **Після змін досі видно старий код:** перебудуйте образ `docker compose up --build -d`; dev-запуск монтує вихідний код напряму.
- **Потрібно почати з порожньої БД:** після резервного копіювання виконайте `docker compose down -v`, потім знову `docker compose up --build -d`.

## Команда

| Учасник | Роль | Внесок у ЛР №7–8 | GitHub |
|---|---|---|---|
| Прадійчук Ілля Миколайович | Teamlead | **ЛР №7:** `pytest.ini`, `requirements.txt`, fixture `client` у `tests/conftest.py`, 7 позитивних тестів у `tests/test_api.py`, CI `.github/workflows/tests.yml`. **ЛР №8:** підготовка `app.py` (конфігурація через змінні середовища, `/health`), `.env.example`, `.gitignore`, базовий backup SQLite. | https://github.com/illuwka |
| Завиднюк Влад Володимирович | Developer | **ЛР №7:** рефакторинг валідаторів/парсерів, 71 unit-кейс у `tests/test_validators.py`. **ЛР №8:** multi-stage `Dockerfile`, `compose.yaml` та `compose.dev.yaml`, Nginx reverse proxy (`nginx/default.conf`), ротація логів, скрипти `scripts/db_backup.sh` і `scripts/sqlite_backup.py`, розділ документації з контейнеризації. | https://github.com/flavour676767 |
| Біскій Давид Анатолійович | QA | **ЛР №7:** 8 негативних/крайових integration-тестів у `tests/test_api.py`, покриття `pytest-cov`, скріншоти/логи та `TESTING.md`. **ЛР №8:** початкова Docker-конфігурація та розширення каталогу товарів у `seed_data.py`. | https://github.com/Crunqz |

Група: **ІПЗ-22**

---

## Що змінено та додано в ЛР №7

1. **Конфігурація тестування та залежності:**
   - Додано [pytest.ini](pytest.ini) (`testpaths = tests`, `pythonpath = .`) для автоматичного пошуку тестів та імпорту модулів проєкту.
   - Оновлено [requirements.txt](requirements.txt): додано `pytest==9.2.0` та `pytest-cov==7.1.0`.
2. **Ізольована тестова база даних (fixture):**
   - У [tests/conftest.py](tests/conftest.py) реалізовано fixture `client(tmp_path)`, яка вмикає `TESTING = True`, створює тимчасову SQLite-базу `test.sqlite3` для кожного тесту й ініціалізує таблиці через `models.init_db()`, не зачіпаючи робочу БД.
3. **Рефакторинг валідаторів та unit-тести:**
   - У [routes/api_common.py](routes/api_common.py), [routes/api_v2.py](routes/api_v2.py) та [routes/shop.py](routes/shop.py) винесено й уніфіковано чисті функції валідації та парсингу.
   - У [tests/test_validators.py](tests/test_validators.py) написано **11 unit-тестових функцій** (**71 кейс** з урахуванням `@pytest.mark.parametrize`) за схемою **AAA (Arrange–Act–Assert)** з перевіркою граничних значень (`None`, порожні рядки, `0`, `-1`, `bool`, `inf`, `nan`, `10**10000`, довгий email, межі `page`/`per_page`).
4. **Integration-тести API:**
   - У [tests/test_api.py](tests/test_api.py) написано **15 integration-тестів** для ендпоінтів `/api/v1/*` і `/api/v2/products`:
     - **7 позитивних:** порожній список товарів, створення товару, отримання товару за ID, оновлення та видалення, створення й отримання замовлення, створення й отримання відгуку, пошук і пагінація у v2;
     - **8 негативних/крайових:** від'ємна ціна (`400`), некоректний JSON (`400`), не-JSON `Content-Type` (`400`), перевищення залишку при замовленні (`400`), невалідний email (`400`), відсутній товар при `GET`/`PUT`/замовленні (`404`).
5. **Документація та CI:**
   - Створено детальний опис тестових сценаріїв у [TESTING.md](TESTING.md).
   - Налаштовано автоматичний запуск `pytest -v --cov=app --cov-report=term-missing` у [.github/workflows/tests.yml](.github/workflows/tests.yml) на `push` та `pull_request` у гілку `main`.

---

## Структура тестової частини проєкту

| Призначення | Шлях у проєкті | Опис |
|---|---|---|
| **Конфігурація pytest** | `pytest.ini` | Задає каталог тестів `tests` та `pythonpath = .` |
| **Залежності** | `requirements.txt` | Включає `Flask`, `Werkzeug`, `flasgger`, `flask-cors`, `pytest`, `pytest-cov` |
| **Спільні fixtures** | `tests/conftest.py` | Fixture `client(tmp_path)` із тимчасовою SQLite-базою даних |
| **Unit-тести** | `tests/test_validators.py` | 11 тестових функцій (71 параметризований кейс) для валідаторів і парсерів |
| **Integration-тести** | `tests/test_api.py` | 15 тестів API (7 позитивних, 8 негативних/крайових) |
| **Звіт про тестування** | `TESTING.md` | Команди запуску, таблиці сценаріїв, результати та покриття коду |
| **Скріншоти та логи** | `lab-reports/screenshots/` | `pytest-v.png`, `pytest-coverage.png`, `pytest-v.txt`, `pytest-coverage.txt` |
| **GitHub Actions CI** | `.github/workflows/tests.yml` | Автоматичний прогін тестів і покриття на Python 3.12 |

---

## Результати запуску та покриття коду

- `pytest -v`: **86 passed** (71 unit + 15 integration-кейсів).
- `pytest --cov=app --cov-report=term-missing`: **86 passed**, покриття `app.py` — **66%** (80 statements, 27 не виконано).

### Повний прогін `pytest -v`
![Повний прогін pytest: 86 passed](lab-reports/screenshots/pytest-v.png)

### Звіт про покриття `pytest-cov`
![Coverage для app.py: 66%, 86 passed](lab-reports/screenshots/pytest-coverage.png)

Детальний перелік усіх тестів і тестових сценаріїв наведено у [TESTING.md](TESTING.md).

---

## Запуск проєкту та тестів

1. Клонуйте репозиторій та перейдіть у каталог проєкту:
   ```bash
   git clone <URL_репозиторію>
   cd lab08
   ```
2. Створіть та активуйте віртуальне середовище:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate      # Linux / macOS
   # .venv\Scripts\activate       # Windows
   ```
3. Встановіть залежності:
   ```bash
   pip install -r requirements.txt
   ```
4. Запустіть тести:
   ```bash
   pytest -v
   pytest --cov=app --cov-report=term-missing
   ```
5. Запустіть вебзастосунок (за потреби):
   ```bash
   python app.py
   ```
   - Демонстраційна сторінка API: `http://127.0.0.1:5000/api-demo`
   - Інтерактивна документація Swagger UI: `http://127.0.0.1:5000/apidocs/`

---

## Контрольні запитання

1. **У чому полягає різниця між unit та integration тестами? Наведіть приклади з вашого проєкту.**  
   Unit-тести перевіряють окремі функції в ізоляції без БД, мережі та вебсервера (наприклад, `test_is_valid_email`, `test_validate_product_price_boundaries` у `tests/test_validators.py`). Integration-тести перевіряють взаємодію кількох компонентів разом — HTTP-запит через `app.test_client()`, обробку маршрутом, роботу з тестовою SQLite-БД і формування JSON-відповіді (наприклад, `test_create_then_get_order_v1` у `tests/test_api.py`).

2. **Що таке схема AAA (Arrange-Act-Assert) та чому вона робить тести зрозумілішими?**  
   AAA розділяє кожен тест на три чіткі етапи: **Arrange** (підготовка вхідних даних та умов), **Act** (виконання тестованої функції або HTTP-запиту) та **Assert** (перевірка очікуваного результату). Це робить структуру тесту передбачуваною й полегшує його читання та підтримку.

3. **Як pytest знаходить тести і як записується перевірка в тесті?**  
   `pytest` рекурсивно сканує каталоги (задані в `pytest.ini` через `testpaths = tests`), шукає файли з префіксом `test_` (або суфіксом `_test.py`) і виконує в них функції, назви яких починаються з `test_`. Перевірки записуються стандартним оператором Python `assert`.

4. **Що таке fixture і навіщо integration тестам окрема тестова база даних?**  
   Fixture — це підготовча функція (`@pytest.fixture`), яка створює потрібне середовище для тесту (у нас — `client(tmp_path)` у `tests/conftest.py`). Окрема тимчасова БД гарантує ізольованість тестів один від одного та не змінює робочу базу даних застосунку.

5. **Навіщо перевіряти не лише успішні, а й помилкові сценарії?**  
   Негативні сценарії підтверджують, що застосунок коректно обробляє некоректний ввід, відсутні ресурси та порушення бізнес-обмежень (наприклад, повертає `400` при від'ємній ціні чи перевищенні залишку та `404` для неіснуючого товару), замість того щоб падати з `500` або зберігати зіпсовані дані.

6. **Що показує метрика покриття коду тестами? Чи означає 100% покриття відсутність помилок у коді?**  
   Покриття коду показує, яка частка рядків/інструкцій виконувалася під час запуску тестів. 100% покриття не гарантує відсутності помилок, оскільки тест може виконати рядок коду, але не перевірити всі граничні умови чи бізнес-вимоги.

7. **Чому unit тестів має бути більше ніж integration тестів згідно з пірамідою тестування?**  
   Unit-тести виконуються значно швидше, не залежать від БД чи сервера та простіші в локалізації помилок, тому вони складають основу піраміди (у нашому проєкті: 71 unit-кейс проти 15 integration-тестів).

---

## Висновки

### ЛР №8
Застосунок **LOQ Market** контейнеризовано за допомогою багатоетапного `Dockerfile` на базі `python:3.12-slim` (розмір образу `loq-market-web:local` — **227 MB**, content size — **58.1 MB**) із запуском через **Gunicorn** під непривілейованим користувачем `app`. Налаштовано production (`compose.yaml` з **Nginx** reverse proxy, роздачею статики, health check `/health`, ротацією логів та іменованим volume `sqlite_data`) і development (`compose.dev.yaml`) середовища, а також скрипти резервного копіювання й відновлення SQLite.
### ЛР №7

У ході лабораторної роботи №7 для вебзастосунку **LOQ Market** реалізовано повний набір автоматизованих тестів на базі **pytest**: 71 unit-кейс для валідаторів та парсерів (із застосуванням `@pytest.mark.parametrize` і схеми AAA) та 15 integration-тестів для REST API з ізольованою тимчасовою SQLite-базою через fixture `client`. Налаштовано вимірювання покриття через `pytest-cov`, підготовлено документацію у `TESTING.md` та автоматизовано запуск тестів у GitHub Actions.
