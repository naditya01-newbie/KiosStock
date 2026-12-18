from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, render_template
from flask_login import login_required

from ..extensions import db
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

    return render_template(
        "dashboard/index.html",
        total_products=total_products,
        total_variants=total_variants,
        low_stock_count=low_stock_count,
        changes_today=changes_today,
        stock_to_review=stock_to_review,
        recent_activity=recent_activity,
    )
