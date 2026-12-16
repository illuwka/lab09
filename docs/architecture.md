# Технічна архітектура та база даних LOQ Market

Документ описує архітектуру вебзастосунку **LOQ Market**, структуру модулів, схему бази даних SQLite та реалізовані технічні рішення (включно з оптимізаціями продуктивності та механізмами безпеки).

---

## 1. Загальна архітектура системи

LOQ Market побудований за клієнт-серверною архітектурою. У production-конфігурації перед застосунком працює **Nginx** як зворотний проксі (reverse proxy), який обслуговує статичні файли та передає динамічні запити на **Gunicorn** із **Flask**. Дані зберігаються у файловій базі **SQLite** (у Docker — на іменованому томі `sqlite_data`).

```mermaid
flowchart TB
    Client["Браузер / Клієнт API"] -->|HTTP :80| Nginx["Nginx (nginx:alpine)"]
    Nginx -->|"GET /static/*"| Static["Статичні файли (/app/static/)"]
    Nginx -->|"Проксіювання запитів"| Gunicorn["Gunicorn (2 workers, 4 threads) :5000"]
    Gunicorn --> Flask["Flask Application (app.py)"]

    subgraph Blueprints["Модулі маршрутів (routes/)"]
        ShopBP["shop_bp (/shop, /favorites)"]
        AuthBP["auth_bp (/login, /register, /account, /setup/admin)"]
        AdminBP["admin_bp (/admin/*)"]
        FeedbackBP["feedback_bp (/contacts)"]
        ApiV1["api_bp / api_v1_bp (/api/*, /api/v1/*)"]
        ApiV2["api_v2_bp (/api/v2/*)"]
    end

    Flask --> Blueprints
    Blueprints --> Models["Шар даних (models/)"]
    Models --> SQLite[("SQLite DB\n/app/data/database.db")]
```

### Стек технологій

| Шар | Технологія / бібліотека | Призначення |
|---|---|---|
| Backend | Python 3.12, Flask 3.1.3 | Маршрутизація, шаблонізація Jinja2, сесії, REST API |
| WSGI-сервер | Gunicorn 23.0.0 | Багатопотоковий запуск Flask у production |
| Reverse Proxy | Nginx (`nginx:alpine`) | Прийом HTTP `:80`, роздача `/static/` з кешем 7 днів, проксі до `web:5000` |
| Документація API | Flasgger 0.9.7.1, Flask-CORS 6.0.5 | Генерація OpenAPI/Swagger UI та CORS для `/api/*` |
| База даних | SQLite 3 (`sqlite3` зі стандартної бібліотеки) | Реляційне збереження каталогу, замовлень, користувачів, промокодів |
| Frontend | HTML5, Jinja2, CSS3, Tailwind CSS v4 (CDN), Vanilla JS | Адаптивний інтерфейс, інтерактивна сторінка `/api-demo`, темна/світла тема |
| Тестування та CI | pytest 9.2.0, pytest-cov 7.1.0, GitHub Actions | Unit- та integration-тести, контроль покриття коду |
| Контейнеризація | Docker (multi-stage), Docker Compose | Ізольована збірка та розгортання |

---

## 2. Структура проєкту

```text
lab09/
├── app.py                   # Точка входу Flask, конфігурація, error handlers, рулетка, /health
├── init_db.py               # CLI-скрипт ініціалізації та початкового наповнення БД
├── seed_data.py             # Демонстраційні дані (категорії, скіни CS2, промокоди)
├── models/
│   ├── __init__.py          # Публічний експорт функцій моделей
│   ├── db.py                # Підключення до SQLite, схема таблиць, індекси та міграції
│   ├── catalog.py           # Категорії (дерево), товари, SQL-фільтрація, обране
│   ├── orders.py            # Замовлення, позиції замовлень, промокоди, підрахунок знижок
│   ├── users.py             # Користувачі, ролі, автентифікація, кешування has_admin()
│   ├── feedback.py          # Збереження та перегляд відгуків
│   └── roulette.py          # Історія виграшів віртуальної рулетки
├── routes/
│   ├── __init__.py          # Експорт Blueprint-ів
│   ├── shop.py              # Каталог /shop, обране /favorites, оформлення замовлення
│   ├── auth.py              # Реєстрація, вхід, вихід, кабінет /account, /setup/admin
│   ├── admin.py             # Адмін-панель (/admin/products, orders, users, promocodes, feedback)
│   ├── feedback.py          # Сторінка контактів та відгуків /contacts
│   ├── api_common.py        # Спільні валідатори payload, парсери параметрів, пагінація, помилки
│   ├── api.py               # REST API v1 (/api/* і /api/v1/*) + конфігурація Flasgger
│   └── api_v2.py            # REST API v2 (/api/v2/*) із пагінацією та кодами помилок
├── templates/               # Jinja2-шаблони (base.html, home.html, shop.html, admin_*.html тощо)
├── static/js/               # Клієнтські скрипти для /api-demo (api-demo.js, api-demo-ui.js)
├── scripts/
│   ├── db_backup.sh         # Check / backup / restore SQLite у Docker volume
│   └── sqlite_backup.py     # Online Backup API та перевірка цілісності SQLite
├── nginx/default.conf       # Конфігурація Nginx reverse proxy
├── tests/                   # Автоматизовані тести (conftest.py, test_validators.py, test_api.py)
├── docs/                    # Документація проєкту
├── Dockerfile               # Multi-stage образ (builder + runtime від користувача app)
├── compose.yaml             # Production-стек (web + nginx + sqlite_data)
└── compose.dev.yaml         # Development overlay з live reload
```

---

## 3. Структура бази даних (SQLite)

Схема БД ініціалізується автоматично під час запуску застосунку у [`models/db.py`](../models/db.py) (`init_db()`). Увімкнено підтримку зовнішніх ключів (`PRAGMA foreign_keys = ON`) та автоматичну міграцію застарілої схеми `orders` у пару `orders` + `order_items`.

### ER-діаграма

```mermaid
erDiagram
    CATEGORIES ||--o{ CATEGORIES : "parent_id (ієрархія)"
    CATEGORIES ||--o{ PRODUCTS : "category_id"
    USERS ||--o{ ORDERS : "user_id"
    USERS ||--o{ FAVORITES : "user_id"
    PRODUCTS ||--o{ FAVORITES : "product_id"
    USERS ||--o{ ROULETTE_WINS : "user_id"
    PRODUCTS ||--o{ ROULETTE_WINS : "product_id"
    ORDERS ||--|{ ORDER_ITEMS : "order_id"
    PRODUCTS ||--o{ ORDER_ITEMS : "product_id"

    CATEGORIES {
        int id PK
        text name
        int parent_id FK
        text created_at
    }
    PRODUCTS {
        int id PK
        text weapon
        text skin
        text quality
        real price
        text image_url
        int stock
        int category_id FK
        text created_at
    }
    USERS {
        int id PK
        text name
        text email UK
        text role
        text password
        text password_hash
        text created_at
    }
    ORDERS {
        int id PK
        int user_id FK
        text customer_name
        text customer_email
        real total_price
        text promo_code
        real discount_amount
        text status
        text created_at
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        int product_id FK
        text product_name
        real unit_price
        int quantity
    }
    PROMOCODES {
        int id PK
        text code UK
        int discount_percent
        int active
        text expires_on
        int usage_limit
        text created_at
    }
    FAVORITES {
        int user_id PK,FK
        int product_id PK,FK
        text created_at
    }
    FEEDBACK {
        int id PK
        text name
        text email
        text message
        text created_at
    }
    ROULETTE_WINS {
        int id PK
        int user_id FK
        int product_id FK
        text product_name
        text image_url
        text quality
        real price
        text created_at
    }
```

### Опис таблиць та обмежень

| Таблиця | Ключові обмеження та індекси | Призначення |
|---|---|---|
| `categories` | `UNIQUE` індекс `idx_categories_parent_name` на `(COALESCE(parent_id, 0), name COLLATE NOCASE)` | Дерево категорій скінів довільної вкладеності |
| `products` | `price >= 0`, `stock >= 0`, `category_id REFERENCES categories(id) ON DELETE SET NULL` | Каталог скінів CS2 (зброя, назва скіну, якість, ціна, залишок, зображення) |
| `users` | `email UNIQUE`, `role IN ('admin', 'customer')` | Облікові записи користувачів та адміністраторів |
| `orders` | `total_price >= 0`, `discount_amount >= 0`, `status IN ('pending','processing','shipped','completed','cancelled')`, індекс `idx_orders_user_id` | Замовлення клієнтів, застосований промокод і сума знижки |
| `order_items` | `unit_price >= 0`, `quantity > 0`, індекс `idx_order_items_order_id` | Позиції замовлення зі знімком ціни та назви товару на момент купівлі |
| `promocodes` | `code UNIQUE COLLATE NOCASE`, `discount_percent BETWEEN 1 AND 100`, `active IN (0, 1)`, `usage_limit > 0` | Промокоди на знижку з датою завершення та лімітом використань |
| `favorites` | Складений `PRIMARY KEY (user_id, product_id)`, каскадне видалення | Список обраних товарів користувача |
| `feedback` | — | Повідомлення форми зворотного зв'язку |
| `roulette_wins` | Індекс `idx_roulette_wins_user_created(user_id, created_at DESC)` | Історія виграшів віртуальної рулетки (одне безкоштовне обертання на акаунт) |

---

## 4. Ключові технічні рішення та оптимізації

### Продуктивність backend
1. **Фільтрація та сортування каталогу на рівні SQL** ([`models/catalog.py`](../models/catalog.py), [`routes/shop.py`](../routes/shop.py)):
   - `models.get_products(...)` формує параметризований `WHERE` (пошук `LIKE`, зброя, якість, піддерево категорій, наявність `stock > 0`, діапазон цін `price_min` / `price_max`) та `ORDER BY` безпосередньо у SQLite замість вибірки всього каталогу в Python.
2. **Оптимізована вибірка призів рулетки** ([`app.py`](../app.py)):
   - `models.get_roulette_prizes(max_price=50.0, limit=8)` завантажує з БД лише скіни для вітрини головної сторінки замість повного каталогу.
3. **Точковий запит для категорії**:
   - `models.get_category(category_id)` виконує `SELECT ... WHERE id = ?` замість побудови всього дерева категорій.
4. **Кешування `has_admin()`** ([`models/users.py`](../models/users.py)):
   - Контекст-процесор `inject_user_navigation()` виконується на кожному рендері HTML-сторінки. Результат `has_admin()` кешується в словнику `_has_admin_cache` із прив'язкою до шляху БД (`current_app.config["DATABASE"]`) та інвалідується при створенні, редагуванні або видаленні користувача (`invalidate_has_admin_cache()`).

### Безпека та цілісність даних
- **Захист адмін-маршрутів:** обробник `@app.before_request` перевіряє `endpoint.startswith("admin.")`, перенаправляє на `/setup/admin`, якщо адміністратора ще немає, на `/login` для неавторизованих, або повертає `403` для користувачів без ролі `admin`.
- **CSRF-захист рулетки:** форма `/roulette/spin` перевіряє одноразовий криптографічний токен у сесії через `hmac.compare_digest`.
- **Уніфікована валідація:** чисті функції в [`routes/api_common.py`](../routes/api_common.py) перевіряють типи, межі чисел (`math.isfinite`, заборона `bool` як числа), довжину рядків та формат `email` ще до звернення до БД.
- **Контроль залишків:** оформлення замовлення (`create_order`) атомарно зменшує `stock` товару та перевіряє достатність залишку в межах транзакції SQLite.
- **Обробка помилок API:** для шляхів `/api/...` глобальні обробники `HTTPException` та `Exception` у `app.py` гарантують JSON-відповідь (формату v1 або v2) замість HTML-сторінок помилок.
