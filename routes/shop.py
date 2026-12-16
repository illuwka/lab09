"""Маршрути каталогу магазину, обраного та оформлення замовлень."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

import models
from .auth import login_required
from .api_common import parse_optional_nonnegative_float

shop_bp = Blueprint("shop", __name__)


@shop_bp.route("/shop")
def shop():
    all_products = models.get_products()
    categories = models.get_categories()
    category_value = request.args.get("category_id", "").strip()
    try:
        selected_category = int(category_value) if category_value else None
    except ValueError:
        selected_category = None

    category_ids = set()
    if selected_category is not None:
        category_ids.add(selected_category)
        while True:
            children = {category["id"] for category in categories if category["parent_id"] in category_ids}
            updated = category_ids | children
            if updated == category_ids:
                break
            category_ids = updated

    query = request.args.get("q", "").strip()
    weapon = request.args.get("weapon", "").strip()
    quality = request.args.get("quality", "").strip()
    availability = request.args.get("availability", "").strip()
    sort = request.args.get("sort", "default").strip()

    price_min, _ = parse_optional_nonnegative_float(request.args.get("price_min", ""))
    price_max, _ = parse_optional_nonnegative_float(request.args.get("price_max", ""))
    products = models.get_products(
        query=query or None,
        weapon=weapon or None,
        quality=quality or None,
        category_ids=category_ids if selected_category is not None else None,
        in_stock=(availability == "in_stock"),
        price_min=price_min,
        price_max=price_max,
        sort=sort,
    )

    return render_template(
        "shop.html",
        products=products,
        promocodes=models.get_available_promocodes(),
        filters={
            "q": query,
            "weapon": weapon,
            "quality": quality,
            "category_id": selected_category,
            "availability": availability,
            "price_min": request.args.get("price_min", ""),
            "price_max": request.args.get("price_max", ""),
            "sort": sort,
        },
        weapons=sorted({product["weapon"] for product in all_products}),
        qualities=sorted({product["quality"] for product in all_products}),
        categories=categories,
        category_paths={category["id"]: category["path"] for category in categories},
        favorite_ids=models.get_favorite_product_ids(g.current_user["id"]) if g.current_user else set(),
        total_products=len(all_products),
    )


@shop_bp.route("/favorites")
@login_required
def favorites():
    categories = models.get_categories()
    return render_template(
        "favorites.html",
        products=models.get_favorite_products(g.current_user["id"]),
        categories=categories,
        category_paths={category["id"]: category["path"] for category in categories},
        favorite_ids=models.get_favorite_product_ids(g.current_user["id"]),
    )


@shop_bp.post("/favorites/<int:product_id>/toggle")
@login_required
def toggle_product_favorite(product_id):
    if models.get_product(product_id) is None:
        abort(404)
    saved = models.toggle_favorite(g.current_user["id"], product_id)
    flash("Товар додано до обраного." if saved else "Товар видалено з обраного.", "success")
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for("shop.favorites"))


@shop_bp.route("/shop/<int:product_id>/order", methods=["GET", "POST"])
@login_required
def order_product(product_id):
    product = models.get_product(product_id)
    if product is None:
        abort(404)
    if request.method == "POST":
        try:
            quantity = int(request.form.get("quantity", ""))
        except ValueError:
            quantity = 0
        try:
            order_id = models.create_order(
                product_id,
                g.current_user["name"],
                g.current_user["email"],
                quantity,
                user_id=g.current_user["id"],
                promo_code=request.form.get("promo_code", ""),
            )
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("shop.order_product", product_id=product_id))
        flash(f"Замовлення №{order_id} оформлено.", "success")
        return redirect(url_for("auth.account"))
    return render_template("order.html", product=product, user=g.current_user)
