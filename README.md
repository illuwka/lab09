# LOQ Market — Інтернет-магазин скінів CS2 (Лабораторна робота №9)

**LOQ Market** — повнофункціональний вебзастосунок онлайн-магазину скінів Counter-Strike 2 на **Flask** та **SQLite** із клієнтським каталогом, системою замовлень і промокодів, адмін-панеллю, віртуальною рулеткою, версіонованим REST API (v1/v2 + Swagger UI), автотестами `pytest` та підтримкою Docker Compose.

- **Публічний застосунок (PythonAnywhere):** https://ilwka.pythonanywhere.com/
- **Репозиторій GitHub:** https://github.com/illuwka/lab09
- **Документація проєкту:** [`docs/README.md`](docs/README.md)

---

## Команда (група ІПЗ-22)

| Учасник | Роль | GitHub |
|---|---|---|
| Прадійчук Ілля Миколайович | Teamlead | https://github.com/illuwka |
| Завиднюк Влад Володимирович | Developer | https://github.com/flavour676767 |
| Біскій Давид Анатолійович | QA | https://github.com/Crunqz |

---

## 1. Опис проєкту та його призначення

LOQ Market вирішує задачу зручного пошуку, фільтрації, порівняння та оформлення замовлень на ігрові скіни CS2, а також надає адміністраторам повний контроль над каталогом, категоріями, замовленнями, промокодами, користувачами та відгуками. Крім веб-інтерфейсу, застосунок надає документований REST API для зовнішньої інтеграції.

---

## 2. Технологічний стек та обґрунтування вибору

| Компонент | Технологія | Обґрунтування вибору |
|---|---|---|
| **Backend** | Python 3.12+, Flask 3.1.3 | Легкий та гнучкий фреймворк із Blueprint-модульністю та швидкою розробкою REST API |
| **База даних** | SQLite 3 (`sqlite3`) | Не потребує окремого сервера БД, проста міграція, підтримка транзакцій і зовнішніх ключів |
| **API & Docs** | Flasgger 0.9.7.1, Flask-CORS 6.0.5 | Автоматична генерація інтерактивної документації Swagger UI (`/apidocs/`) |
| **Frontend** | HTML5, Jinja2, CSS3, Tailwind CSS v4 (CDN), Vanilla JS | Швидке прототипування адаптивного UI, підтримка світлої/темної теми |
| **Production** | Gunicorn 23.0.0, Nginx, Docker Compose, PythonAnywhere | Надійна багатопотокова обробка запитів та ізольоване розгортання |
| **Тестування та CI** | pytest 9.2.0, pytest-cov 7.1.0, GitHub Actions | Повна автоматизація unit- та integration-тестів при кожному коміті в `main` |

---

## 3. Архітектура системи

```mermaid
flowchart TB
    Client["Браузер / Клієнт API"] -->|HTTPS / HTTP| Proxy["Nginx / WSGI (PythonAnywhere)"]
    Proxy -->|"/static/*"| Static["Статичні файли (static/)"]
    Proxy -->|"Динамічні запити"| Flask["Flask Application (app.py)"]
    Flask --> Routes["Blueprints (routes/: shop, auth, admin, feedback, api, api_v2)"]
    Routes --> Models["Шар даних (models/: catalog, orders, users, feedback, roulette)"]
    Models --> DB[("SQLite DB")]
```

Детальний опис архітектури, структури проєкту та ER-діаграма бази даних (9 таблиць) наведені у [`docs/architecture.md`](docs/architecture.md).

---

## 4. Реалізований функціонал

### Для покупців
- **Каталог (`/shop`):** пошук за назвою/зброєю/якістю, фільтрація за деревом категорій, зброєю, якістю, наявністю, діапазоном цін, сортування (`price_asc`, `price_desc`, `name`).
- **Акаунт та автентифікація (`/register`, `/login`, `/account`):** реєстрація, вхід, перегляд історії замовлень та виграшів.
- **Обране (`/favorites`):** збереження вподобаних скінів.
- **Оформлення замовлень (`/shop/<id>/order`):** перевірка залишку на складі, автоматичне застосування активних промокодів, перерахунок суми та знижки.
- **Віртуальна рулетка (`/`, `/roulette/spin`):** одне безкоштовне обертання на акаунт для скінів до `$50` із CSRF-захистом.
- **Зворотний зв'язок (`/contacts`)** та **інтерактивне API-демо (`/api-demo`)**.

### Для адміністраторів (`/admin/*`)
- Первинне налаштування адміністратора (`/setup/admin`).
- Керування товарами та ієрархією категорій (`/admin/products`).
- Керування замовленнями та зміна їхніх статусів (`/admin/orders`).
- Створення та налаштування промокодів зі знижкою, терміном дії та лімітом використань (`/admin/promocodes`).
- Керування користувачами та ролями (`/admin/users`), перегляд і видалення відгуків (`/admin/feedback`).

### REST API
- **API v1** (`/api/*`, `/api/v1/*`) та **API v2** (`/api/v2/*`) з пагінацією, фільтрацією, валідацією та структурованими помилками.
- **Swagger UI:** `/apidocs/` (специфікації `/apispec_v1.json`, `/apispec_v2.json`).
- Детальна специфікація: [`docs/api.md`](docs/api.md).

---

## 5. Що зроблено в межах Лабораторної роботи №9

### Оптимізація продуктивності Backend, БД та Frontend
1. **Перенесення фільтрації та сортування каталогу в SQL** ([`models/catalog.py`](models/catalog.py), [`routes/shop.py`](routes/shop.py)): `get_products()` формує параметризовані `WHERE` та `ORDER BY` безпосередньо в SQLite замість фільтрації всього каталогу в Python.
2. **Індекси бази даних для каталогу** ([`models/db.py`](models/db.py)): додано `idx_products_category_id` на `products(category_id)` та `idx_products_price` на `products(price)` для прискорення SQL-фільтрації та сортування.
3. **Оптимізація вибірки для головної сторінки** ([`app.py`](app.py)): додано `get_roulette_prizes(max_price=50.0, limit=8)`, щоб не завантажувати весь каталог на `/`.
4. **Точковий запит для категорій** ([`models/catalog.py`](models/catalog.py)): `get_category(category_id)` виконує `SELECT ... WHERE id = ?` замість побудови всього дерева категорій.
5. **Кешування `has_admin()` у пам’яті** ([`models/users.py`](models/users.py)): усунено зайвий SQL-запит із контекст-процесора `inject_user_navigation()` на кожному HTTP-запиті; кеш автоматично інвалідується при зміні користувачів.
6. **Frontend та мережева оптимізація:** у [`templates/shop.html`](templates/shop.html) (а також `home.html`, `favorites.html`, `account.html`) увімкнено `loading="lazy"` для зображень товарів, а в [`nginx/default.conf`](nginx/default.conf) активовано `gzip`-стиснення (`text/plain`, `text/css`, `application/javascript`, `application/json`, `image/svg+xml`).

### Покращення UI/UX та безпеки
- Світла та темна тема інтерфейсу (`localStorage`), швидкий пошук, адаптивна навігація.
- Розділення доступу за ролями (`@app.before_request`), CSRF-захист форми рулетки (`hmac.compare_digest`), сувора валідація типів та меж значень в API (`routes/api_common.py`).

### Очищення репозиторію та комплексна документація
- Оновлено [`.gitignore`](.gitignore) (виключено `.coverage`, `.vscode/`, `.pytest_cache/`, `htmlcov/`, `*.sqlite`, `.env.*`), прибрано зайві локальні файли з трекінгу Git.
- Створено комплексну документацію у папці [`docs/`](docs/README.md):
  - [`docs/architecture.md`](docs/architecture.md) — архітектура, ER-діаграма БД, оптимізації;
  - [`docs/api.md`](docs/api.md) — повний опис REST API v1/v2 із прикладами `curl`;
  - [`docs/user-guide.md`](docs/user-guide.md) — інструкція користувача та адміністратора;
  - [`docs/deployment.md`](docs/deployment.md) — встановлення, Docker, бекапи SQLite, хмарне розгортання та тести.

---

## 6. Технічні виклики та їх вирішення

- **Перезапис `app.py` на PythonAnywhere:** під час створення Web App через майстер Flask стандартний шаблон замінив `app.py`. Проблему вирішено відновленням файлу з Git (`git checkout -- app.py`) та налаштуванням `/var/www/ilwka_pythonanywhere_com_wsgi.py` на імпорт `from app import app as application`.
- **Ефективність SQLite під навантаженням:** відмовилися від вибірки всіх рядків у Python на користь SQL-фільтрації, точкових запитів та кешування `has_admin()`.
- **Міграція схеми замовлень без втрати даних:** у [`models/db.py`](models/db.py) реалізовано автоматичне перенесення застарілої таблиці `orders` у нормалізовані `orders` + `order_items`.

---

## 7. Тестування

Усі тести проходять успішно на ізольованій тимчасовій SQLite-базі (`tests/conftest.py`):

- **`pytest -q`:** **86 passed** (71 параметризований unit-кейс у [`tests/test_validators.py`](tests/test_validators.py) + 15 integration-тестів API у [`tests/test_api.py`](tests/test_api.py)).
- **CI (GitHub Actions):** workflow [`.github/workflows/tests.yml`](.github/workflows/tests.yml) автоматично запускає `pytest -v --cov=app --cov-report=term-missing` на `push` та `pull_request` у `main`.
- Детальний звіт: [`TESTING.md`](TESTING.md).

---

## 8. Швидкий старт

### Локальний запуск

```bash
git clone https://github.com/illuwka/lab09.git
cd lab09
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
FLASK_DEBUG=1 python app.py
```

Після запуску сайт доступний на `http://127.0.0.1:5000/`, Swagger UI — на `http://127.0.0.1:5000/apidocs/`.

### Запуск у Docker Compose (Production)

```bash
cp .env.example .env
# Задайте надійний SECRET_KEY у файлі .env
docker compose up --build -d
curl -fsS http://localhost/health
```

Докладні інструкції щодо локального запуску, Docker та розгортання на PythonAnywhere дивіться у [`docs/deployment.md`](docs/deployment.md).

---

## Висновки

У ході лабораторної роботи №9 вебзастосунок **LOQ Market** доведено до production-готовності: оптимізовано роботу з базою даних SQLite та кешуванням на backend, очищено репозиторій, підготовлено повну технічну, API-, користувацьку та deploy-документацію в `docs/`, підтверджено стабільність 86 автотестами та розгорнуто проєкт у публічному доступі на PythonAnywhere.
