# Встановлення, тестування та розгортання

Документ містить інструкції для локальної розробки, запуску автотестів і розгортання **LOQ Market** у production-середовищі.

---

## 1. Системні вимоги та залежності

- **Python:** 3.12+
- **Docker та Docker Compose** (для контейнеризованого запуску)
- **Production-залежності** ([`requirements-prod.txt`](../requirements-prod.txt)): `Flask==3.1.3`, `Werkzeug==3.1.9`, `flasgger==0.9.7.1`, `flask-cors==6.0.5`, `gunicorn==23.0.0`
- **Залежності розробки і тестів** ([`requirements.txt`](../requirements.txt)): включає `requirements-prod.txt`, а також `pytest==9.2.0`, `pytest-cov==7.1.0`

---

## 2. Змінні оточення

Шаблон конфігурації знаходиться у [`.env.example`](../.env.example). Файл `.env` ігнорується Git і **не повинен** потрапляти в репозиторій.

| Змінна | Значення за замовчуванням | Опис |
|---|---|---|
| `SECRET_KEY` | `loq-market-development-key` (локально) / обов'язковий у Compose | Криптографічний ключ для підпису сесій Flask. У production потрібно задати довгий випадковий рядок |
| `FLASK_DEBUG` | `0` | `0` — production-режим (вимкнено відладчик і reloader); `1` — режим розробки |
| `DATABASE_PATH` | `instance/loq_market.sqlite3` (локально) / `/app/data/database.db` (Docker) | Шлях до файлу SQLite бази даних |

Згенерувати надійний `SECRET_KEY` можна командою:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

---

## 3. Локальний запуск без Docker (розробка)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Опціонально: явна ініціалізація бази даних
python init_db.py

# Запуск у режимі розробки
FLASK_DEBUG=1 python app.py
```

Застосунок буде доступний за адресою `http://127.0.0.1:5000/`. Під час старту `app.py` автоматично викликає `models.init_db()` та `seed_data.seed()`.

---

## 4. Запуск через Docker Compose (Production та Dev)

### Production (`compose.yaml`)

1. Підготуйте `.env`:
   ```bash
   cp .env.example .env
   # Впишіть згенерований SECRET_KEY у .env
   ```
2. Запустіть контейнери у фоні:
   ```bash
   docker compose up --build -d
   docker compose ps
   ```
3. Перевірте працездатність:
   ```bash
   curl -fsS http://localhost/health
   curl -I http://localhost/static/js/api-demo.js
   ```

**Особливості production-схеми:**
- `Dockerfile` виконує multi-stage збірку на базі `python:3.12-slim` та запускає процес від непривілейованого користувача `app` (UID `10001`).
- `web` запускається під `gunicorn --workers=2 --threads=4 --preload app:app` на внутрішньому порту `5000` (не відкритий назовні).
- `nginx` (`nginx:alpine`) слухає порт `80`, напряму роздає `./static` з кешуванням `expires 7d` і проксіює динамічні запити на `web:5000`.
- База даних SQLite зберігається в іменованому томі `sqlite_data` (`/app/data/database.db`).

### Development overlay (`compose.dev.yaml`)

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build
```

Монтує вихідний код `.` у `/app`, вмикає `FLASK_DEBUG=1` та відкриває порт `127.0.0.1:5000` для Flask dev-сервера з автоперезавантаженням.

---

## 5. Резервне копіювання та відновлення SQLite

У каталозі [`scripts/`](../scripts/) знаходяться утиліти на основі SQLite Online Backup API (`sqlite_backup.py` та `db_backup.sh`):

```bash
# Перевірка цілісності поточної БД у томі Docker
./scripts/db_backup.sh check

# Створення узгодженої резервної копії у ./backups/
./scripts/db_backup.sh backup

# Відновлення БД із резервної копії (зупиняє web, перевіряє файл і запускає сервіс)
./scripts/db_backup.sh restore ./backups/database_YYYYMMDD_HHMMSS.db
```

---

## 6. Розгортання на хмарних платформах

| Платформа | Сумісність | Важливі зауваження |
|---|---|---|
| **VPS / Docker host** | Повна (рекомендовано) | Використовує `compose.yaml` (Nginx + Gunicorn + `sqlite_data` volume) |
| **PythonAnywhere** | Повна | Підходить для Flask + SQLite без змін коду; файл БД зберігається постійно; WSGI-точка входу — `app:app` |
| **Render** | З обмеженнями | Підтримує розгортання з `Dockerfile`. **Увага:** на безкоштовному тарифі файлова система ефемерна — SQLite-база скидається при перезапуску контейнера (за замовчуванням `seed_data.seed()` заповнить каталог повторно) |

---

## 7. Тестування та CI/CD

Налаштування `pytest` описано у [`pytest.ini`](../pytest.ini), детальний звіт про тести — у [`TESTING.md`](../TESTING.md).

```bash
# Запуск усіх тестів
pytest -v

# Запуск тестів із вимірюванням покриття app.py
pytest -v --cov=app --cov-report=term-missing
```

- **Unit-тести** ([`tests/test_validators.py`](../tests/test_validators.py)): перевірка функцій валідації та парсингу даних (включно з граничними значеннями).
- **Integration-тести** ([`tests/test_api.py`](../tests/test_api.py)): перевірка API-ендпоінтів на ізольованій тимчасовій базі даних (`tests/conftest.py`).
- **CI (GitHub Actions):** workflow [`.github/workflows/tests.yml`](../.github/workflows/tests.yml) автоматично запускає `pytest -v --cov=app --cov-report=term-missing` на кожний `push` та `pull_request` у гілку `main`.
