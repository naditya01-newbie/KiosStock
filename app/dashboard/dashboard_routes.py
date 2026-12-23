from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, render_template
from flask_login import login_required

from ..extensions import db
from ..i18n import t
from ..models import Product, ProductVariant, StockUpdate


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/")
@login_required
def index():
    timezone_name = current_app.config.get("APP_TIMEZONE", "Asia/Makassar")
    zone = ZoneInfo(timezone_name)
    today = datetime.now(zone).date()
    start_local = datetime.combine(today, time.min, tzinfo=zone)
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.astimezone(timezone.utc)
    end_utc = end_local.astimezone(timezone.utc)

    total_products = Product.query.count()
    total_variants = ProductVariant.query.count()
    low_stock_query = ProductVariant.query.filter(ProductVariant.current_stock <= ProductVariant.min_stock)
    low_stock_count = low_stock_query.count()
    out_of_stock_count = ProductVariant.query.filter(ProductVariant.current_stock <= 0).count()
    changes_today = StockUpdate.query.filter(
        StockUpdate.update_date >= start_utc,
        StockUpdate.update_date < end_utc,
    ).count()

    stock_to_review = low_stock_query.join(ProductVariant.product).order_by(
        ProductVariant.current_stock.asc(), Product.product_name.asc()
    ).limit(6).all()
    recent_activity = StockUpdate.query.order_by(
        StockUpdate.update_date.desc(), StockUpdate.stock_update_id.desc()
    ).limit(6).all()

    # Build 7-day stock movement series (incoming vs outgoing) in local timezone
    seven_days_ago = today - timedelta(days=6)
    chart_start_utc = datetime.combine(seven_days_ago, time.min, tzinfo=zone).astimezone(timezone.utc)
    week_updates = StockUpdate.query.filter(
        StockUpdate.update_date >= chart_start_utc,
        StockUpdate.update_date < end_utc,
    ).all()

    day_buckets = {}
    day_order = []
    for offset in range(7):
        d = seven_days_ago + timedelta(days=offset)
        day_order.append(d)
        day_buckets[d] = {"in": Decimal("0"), "out": Decimal("0")}

    for item in week_updates:
        dt = item.update_date
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local_day = dt.astimezone(zone).date()
        if local_day in day_buckets:
            change = Decimal(item.quantity_change or 0)
            if change > 0:
                day_buckets[local_day]["in"] += change
            elif change < 0:
                day_buckets[local_day]["out"] += abs(change)

    chart_labels = [d.strftime("%d %b") for d in day_order]
    chart_in = [float(day_buckets[d]["in"]) for d in day_order]
    chart_out = [float(day_buckets[d]["out"]) for d in day_order]
    total_in_7d = sum(day_buckets[d]["in"] for d in day_order)
    total_out_7d = sum(day_buckets[d]["out"] for d in day_order)

    chart_data = {
        "labels": chart_labels,
        "inSeries": chart_in,
        "outSeries": chart_out,
        "inLabel": t("dashboard.chart_in"),
        "outLabel": t("dashboard.chart_out"),
        "hasData": any(v > 0 for v in chart_in) or any(v > 0 for v in chart_out),
    }

    return render_template(
        "dashboard/index.html",
        total_products=total_products,
        total_variants=total_variants,
        low_stock_count=low_stock_count,
        out_of_stock_count=out_of_stock_count,
        changes_today=changes_today,
        stock_to_review=stock_to_review,
        recent_activity=recent_activity,
        chart_data=chart_data,
        total_in_7d=total_in_7d,
        total_out_7d=total_out_7d,
    )
