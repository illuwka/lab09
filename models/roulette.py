"""Записи віртуальних виграшів рулетки."""
from .db import get_db


def create_roulette_win(user_id, product):
    """Зберігає виграш як запис в історії користувача."""
    db = get_db()
    cursor = db.execute(
        """INSERT INTO roulette_wins (user_id, product_id, product_name, image_url, quality, price)
           SELECT ?, ?, ?, ?, ?, ?
           WHERE NOT EXISTS (SELECT 1 FROM roulette_wins WHERE user_id = ?)""",
        (
            user_id,
            product["id"],
            f"{product['weapon']} | {product['skin']}",
            product["image_url"],
            product["quality"],
            product["price"],
            user_id,
        ),
    )
    db.commit()
    return cursor.lastrowid if cursor.rowcount else None


def get_user_roulette_wins(user_id, limit=5):
    """Повертає останні виграші користувача."""
    return get_db().execute(
        """SELECT id, product_id, product_name, image_url, quality, price, created_at
           FROM roulette_wins WHERE user_id = ? ORDER BY id DESC LIMIT ?""",
        (user_id, limit),
    ).fetchall()
