# Документація REST API LOQ Market

Застосунок надає дві версії REST API у форматі JSON, а також інтерактивну специфікацію **OpenAPI / Swagger UI** на базі бібліотеки `flasgger`.

- **Swagger UI:** `GET /apidocs/`
- **OpenAPI JSON (v2):** `GET /apispec_v2.json`
- **OpenAPI JSON (v1):** `GET /apispec_v1.json`
- **Інтерактивний клієнт у браузері:** `GET /api-demo`
- **Перевірка стану (Healthcheck):** `GET /health`

---

## 1. Загальні правила та версіонування

| Префікс | Версія | Заголовок відповіді | Особливості |
|---|---|---|---|
| `/api/*` та `/api/v1/*` | `1.0` | `X-API-Version: 1.0` | Базове API (товари, категорії, замовлення, відгуки); помилки у форматі `{"error": "..."}` |
| `/api/v2/*` | `2.0` | `X-API-Version: 2.0` | Повне API з пагінацією (`page`, `per_page`), фільтрацією, промокодами, користувачами, `PATCH` для товарів та стандартизованими об'єктами помилок |

- **CORS:** увімкнено для всіх маршрутів `/api/*` (`origins: "*"`).
- **Content-Type:** запити `POST`, `PUT`, `PATCH` очікують заголовок `Content-Type: application/json` (інакше повертається `400` або `415`).

### Формат помилок

**API v1 (`/api/*`, `/api/v1/*`):**
```json
{
  "error": "Товар з ID 999 не знайдено."
}
```

**API v2 (`/api/v2/*`):**
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Помилка валідації вхідних даних.",
    "status": 422,
    "details": {
      "price": "Поле price має бути невід'ємним числом."
    }
  }
}
```

Коди помилок v2 (`API_ERROR_CODES` у [`routes/api_common.py`](../routes/api_common.py)): `BAD_REQUEST` (400), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `NOT_FOUND` (404), `METHOD_NOT_ALLOWED` (405), `CONFLICT` (409), `UNSUPPORTED_MEDIA_TYPE` (415), `VALIDATION_ERROR` (422), `INTERNAL_SERVER_ERROR` (500), `SERVICE_UNAVAILABLE` (503).

---

## 2. Ендпоінти API v2 (`/api/v2`)

### Товари (`/api/v2/products`)

| Метод | Шлях | Опис | Статус-коди |
|---|---|---|---|
| `GET` | `/api/v2/products` | Список товарів із фільтрацією, сортуванням та пагінацією | `200`, `422` |
| `GET` | `/api/v2/products/<id>` | Отримати один товар за ID | `200`, `404` |
| `POST` | `/api/v2/products` | Створити новий товар | `201`, `400`, `422` |
| `PUT` | `/api/v2/products/<id>` | Повністю оновити товар | `200`, `400`, `404`, `422` |
| `PATCH` | `/api/v2/products/<id>` | Частково оновити товар | `200`, `400`, `404`, `422` |
| `DELETE` | `/api/v2/products/<id>` | Видалити товар (якщо не пов'язаний із замовленнями/рулеткою) | `200`, `404`, `409` |

**Query-параметри `GET /api/v2/products`:**
- `q` — пошук за зброєю, скіном або якістю;
- `weapon`, `quality` — фільтр за точним значенням;
- `category_id` — фільтр за категорією (включно з підкатегоріями);
- `in_stock=true|1` — лише товари зі `stock > 0`;
- `price_min`, `price_max` — діапазон цін;
- `sort` — `price_asc`, `price_desc`, `name`, `default`;
- `page` (за замовчуванням `1`), `per_page` (від `1` до `100`).

### Категорії (`/api/v2/categories`)

| Метод | Шлях | Опис | Статус-коди |
|---|---|---|---|
| `GET` | `/api/v2/categories` | Дерево категорій (з полями `depth`, `path`) + пагінація | `200`, `422` |
| `GET` | `/api/v2/categories/<id>` | Деталі категорії за ID | `200`, `404` |
| `POST` | `/api/v2/categories` | Створити категорію (`name`, опціонально `parent_id`) | `201`, `400`, `409`, `422` |
| `PUT` | `/api/v2/categories/<id>` | Оновити назву або батьківську категорію | `200`, `400`, `404`, `409`, `422` |
| `DELETE` | `/api/v2/categories/<id>` | Видалити категорію | `200`, `404` |

### Замовлення (`/api/v2/orders`)

| Метод | Шлях | Опис | Статус-коди |
|---|---|---|---|
| `GET` | `/api/v2/orders` | Список замовлень (фільтр за `status`, `user_id`, пагінація) | `200`, `422` |
| `GET` | `/api/v2/orders/<id>` | Деталі замовлення разом із позиціями `items` | `200`, `404` |
| `POST` | `/api/v2/orders` | Створити замовлення (`product_id`, `quantity`, `customer_name`, `customer_email`, опц. `promo_code`, `user_id`) | `201`, `400`, `404`, `422` |
| `PATCH` | `/api/v2/orders/<id>` | Оновити статус (`pending`, `processing`, `shipped`, `completed`, `cancelled`) | `200`, `400`, `404`, `422` |
| `DELETE` | `/api/v2/orders/<id>` | Видалити замовлення | `200`, `404` |

### Промокоди (`/api/v2/promocodes`)

| Метод | Шлях | Опис | Статус-коди |
|---|---|---|---|
| `GET` | `/api/v2/promocodes` | Список промокодів (опціонально `active=true/false`, пагінація) | `200`, `422` |
| `GET` | `/api/v2/promocodes/<id>` | Отримати промокод за ID | `200`, `404` |
| `POST` | `/api/v2/promocodes` | Створити промокод (`code`, `discount_percent`, `active`, `expires_on`, `usage_limit`) | `201`, `400`, `409`, `422` |
| `PUT` | `/api/v2/promocodes/<id>` | Оновити промокод | `200`, `400`, `404`, `409`, `422` |
| `DELETE` | `/api/v2/promocodes/<id>` | Видалити промокод | `200`, `404` |

### Користувачі (`/api/v2/users`)

| Метод | Шлях | Опис | Статус-коди |
|---|---|---|---|
| `GET` | `/api/v2/users` | Список користувачів (фільтр за `role`, пагінація; без передачі паролів) | `200`, `422` |
| `GET` | `/api/v2/users/<id>` | Інформація про користувача за ID | `200`, `404` |
| `POST` | `/api/v2/users` | Створити користувача (`name`, `email`, `role`) | `201`, `400`, `409`, `422` |
| `PATCH` | `/api/v2/users/<id>` | Оновити ім'я, email або роль | `200`, `400`, `404`, `409`, `422` |
| `DELETE` | `/api/v2/users/<id>` | Видалити користувача (останнього адміна видалити не можна) | `200`, `404`, `409` |

### Відгуки (`/api/v2/feedback`)

| Метод | Шлях | Опис | Статус-коди |
|---|---|---|---|
| `GET` | `/api/v2/feedback` | Список відгуків із пагінацією | `200`, `422` |
| `GET` | `/api/v2/feedback/<id>` | Відгук за ID | `200`, `404` |
| `POST` | `/api/v2/feedback` | Створити відгук (`name`, `email`, `message`) | `201`, `400`, `422` |
| `DELETE` | `/api/v2/feedback/<id>` | Видалити відгук | `200`, `404` |

---

## 3. Ендпоінти API v1 (`/api` та `/api/v1`)

Маршрути v1 доступні одночасно за обома префіксами для зворотної сумісності:

- `GET /api/v1/products`, `GET /api/v1/products/<id>`, `POST /api/v1/products`, `PUT /api/v1/products/<id>`, `DELETE /api/v1/products/<id>`
- `GET /api/v1/categories`
- `GET /api/v1/orders`, `GET /api/v1/orders/<id>`, `POST /api/v1/orders`, `PATCH /api/v1/orders/<id>`, `DELETE /api/v1/orders/<id>`
- `GET /api/v1/feedback`, `POST /api/v1/feedback`

---

## 4. Приклади запитів та відповідей

### Отримання товарів із фільтрацією та пагінацією (v2)

```bash
curl -s "http://localhost:5000/api/v2/products?q=AWP&sort=price_desc&page=1&per_page=2"
```

```json
{
  "items": [
    {
      "id": 1,
      "weapon": "AWP",
      "skin": "Dragon Lore",
      "quality": "Factory New",
      "price": 12500.0,
      "image_url": "https://...",
      "stock": 2,
      "category_id": 2,
      "category_name": "Снайперські гвинтівки"
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 2,
    "total": 4,
    "total_pages": 2,
    "has_next": true,
    "has_prev": false
  }
}
```

### Створення замовлення з промокодом (v2)

```bash
curl -s -X POST "http://localhost:5000/api/v2/orders" \
  -H "Content-Type: application/json" \
  -d '{
    "product_id": 1,
    "quantity": 1,
    "customer_name": "Олексій",
    "customer_email": "oleksiy@example.com",
    "promo_code": "WELCOME10"
  }'
```

**Відповідь `201 Created`:**
```json
{
  "message": "Замовлення створено.",
  "order": {
    "id": 12,
    "user_id": null,
    "customer_name": "Олексій",
    "customer_email": "oleksiy@example.com",
    "total_price": 11250.0,
    "promo_code": "WELCOME10",
    "discount_amount": 1250.0,
    "status": "pending",
    "created_at": "2026-12-16 21:00:00",
    "items": [
      {
        "id": 12,
        "order_id": 12,
        "product_id": 1,
        "product_name": "AWP | Dragon Lore",
        "unit_price": 12500.0,
        "quantity": 1
      }
    ]
  }
}
```

### Перевірка стану сервісу

```bash
curl -s http://localhost:5000/health
```

```json
{
  "status": "healthy",
  "database": "connected"
}
```
