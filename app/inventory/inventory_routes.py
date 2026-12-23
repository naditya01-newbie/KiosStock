from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from ..extensions import db
from ..i18n import t
from ..models import Product, ProductVariant, StockUpdate, User
from ..services.stock_service import apply_stock_change, StockValidationError


inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


def _local_date_bounds(start_day, end_day, app_timezone="Asia/Makassar"):
    zone = ZoneInfo(app_timezone)
    start_local = datetime.combine(start_day, time.min, tzinfo=zone)
    end_local = datetime.combine(end_day + timedelta(days=1), time.min, tzinfo=zone)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


@inventory_bp.route("/record", methods=["GET", "POST"])
@login_required
def record():
    variants = ProductVariant.query.join(Product).order_by(Product.product_name, ProductVariant.variant_name).all()
    selected_variant_id = request.args.get("variant_id", type=int)

    if request.method == "POST":
        variant_id = request.form.get("variant_id", type=int)
        selected_variant_id = variant_id
        update_type = request.form.get("update_type", "")
        quantity = request.form.get("quantity", "")
        notes = request.form.get("notes", "")
        direction = request.form.get("adjustment_direction")
        try:
            update = apply_stock_change(
                variant_id=variant_id,
                user_id=current_user.user_id,
                update_type=update_type,
                quantity=quantity,
                notes=notes,
                adjustment_direction=direction,
            )
            flash(
                t(
                    "flash.stock_updated",
                    balance=Decimal(update.stock_after).normalize(),
                    unit=update.variant.unit,
                ),
                "success",
            )
            return redirect(url_for("inventory.history"))
        except StockValidationError as exc:
            flash(str(exc), "danger")
        except Exception:
            flash(t("flash.stock_save_failed"), "danger")

    return render_template(
        "inventory/record.html", variants=variants, selected_variant_id=selected_variant_id
    )


@inventory_bp.get("/history")
@login_required
def history():
    search = (request.args.get("search") or "").strip()
    update_type = (request.args.get("type") or "").strip().upper()
    user_id = request.args.get("user_id", type=int)
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    query = StockUpdate.query.join(StockUpdate.variant).join(ProductVariant.product).join(StockUpdate.user)
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(
            Product.product_name.ilike(pattern),
            ProductVariant.variant_name.ilike(pattern),
            ProductVariant.sku.ilike(pattern),
            User.username.ilike(pattern),
            StockUpdate.notes.ilike(pattern),
        ))
    if update_type in {"INITIAL", "STOCK_IN", "SOLD", "ADJUSTMENT"}:
        query = query.filter(StockUpdate.update_type == update_type)
    if user_id:
        query = query.filter(StockUpdate.user_id == user_id)

    try:
        start = date.fromisoformat(date_from) if date_from else None
        end = date.fromisoformat(date_to) if date_to else None
        if start and end and end < start:
            flash(t("flash.end_before_start"), "warning")
        else:
            if start or end:
                local_start = start or date(2000, 1, 1)
                local_end = end or datetime.now(ZoneInfo(current_app.config.get("APP_TIMEZONE", "Asia/Makassar"))).date()
                start_utc, end_utc = _local_date_bounds(local_start, local_end)
                query = query.filter(StockUpdate.update_date >= start_utc, StockUpdate.update_date < end_utc)
    except ValueError:
        flash(t("flash.invalid_date_filter"), "warning")

    updates = query.order_by(StockUpdate.update_date.desc(), StockUpdate.stock_update_id.desc()).limit(250).all()
    users = User.query.order_by(User.username.asc()).all()
    return render_template(
        "inventory/history.html", updates=updates, users=users, search=search,
        selected_type=update_type, selected_user_id=user_id, date_from=date_from, date_to=date_to,
    )
