from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, render_template, request
from flask_login import login_required

from ..extensions import db
from ..i18n import t
from ..models import Product, ProductVariant, StockUpdate


dashboard_bp = Blueprint("dashboard", __name__)

PRESET_DAYS = {
    "7d": 7,
    "14d": 14,
    "21d": 21,
    "30d": 30,
    "60d": 60,
    "90d": 90,
}


def _parse_iso_date(raw):
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def _build_chart_series(start_day, end_day, updates, zone):
    """Aggregate stock updates into daily, weekly, or monthly buckets based on span."""
    span_days = (end_day - start_day).days + 1
    buckets = []
    bucket_map = {}

    if span_days <= 31:
        granularity = "daily"
        for offset in range(span_days):
            d = start_day + timedelta(days=offset)
            key = d.isoformat()
            buckets.append((key, d.strftime("%d %b")))
            bucket_map[key] = {"in": Decimal("0"), "out": Decimal("0")}
        for item in updates:
            dt = item.update_date
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local_day = dt.astimezone(zone).date()
            key = local_day.isoformat()
            if key in bucket_map:
                change = Decimal(item.quantity_change or 0)
                if change > 0:
                    bucket_map[key]["in"] += change
                elif change < 0:
                    bucket_map[key]["out"] += abs(change)
    elif span_days <= 120:
        granularity = "weekly"
        # Group into neat 7-day windows starting from start_day
        cur = start_day
        idx = 0
        while cur <= end_day:
            win_end = min(cur + timedelta(days=6), end_day)
            if cur.month == win_end.month:
                lbl = f"{cur.strftime('%d')}–{win_end.strftime('%d %b')}"
            else:
                lbl = f"{cur.strftime('%d %b')}–{win_end.strftime('%d %b')}"
            key = str(idx)
            buckets.append((key, lbl))
            bucket_map[key] = {"in": Decimal("0"), "out": Decimal("0")}
            cur = win_end + timedelta(days=1)
            idx += 1
        for item in updates:
            dt = item.update_date
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local_day = dt.astimezone(zone).date()
            if start_day <= local_day <= end_day:
                key = str((local_day - start_day).days // 7)
                if key in bucket_map:
                    change = Decimal(item.quantity_change or 0)
                    if change > 0:
                        bucket_map[key]["in"] += change
                    elif change < 0:
                        bucket_map[key]["out"] += abs(change)
    else:
        granularity = "monthly"
        y, m = start_day.year, start_day.month
        while (y, m) <= (end_day.year, end_day.month):
            key = f"{y:04d}-{m:02d}"
            lbl = date(y, m, 1).strftime("%b %Y")
            buckets.append((key, lbl))
            bucket_map[key] = {"in": Decimal("0"), "out": Decimal("0")}
            m += 1
            if m > 12:
                m = 1
                y += 1
        for item in updates:
            dt = item.update_date
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local_day = dt.astimezone(zone).date()
            key = f"{local_day.year:04d}-{local_day.month:02d}"
            if key in bucket_map:
                change = Decimal(item.quantity_change or 0)
                if change > 0:
                    bucket_map[key]["in"] += change
                elif change < 0:
                    bucket_map[key]["out"] += abs(change)

    labels = [lbl for _, lbl in buckets]
    in_series = [float(bucket_map[k]["in"]) for k, _ in buckets]
    out_series = [float(bucket_map[k]["out"]) for k, _ in buckets]
    total_in = sum(bucket_map[k]["in"] for k, _ in buckets)
    total_out = sum(bucket_map[k]["out"] for k, _ in buckets)
    return granularity, labels, in_series, out_series, total_in, total_out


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

    # Determine selected historical chart range (default: 7d)
    raw_range = (request.args.get("range") or "7d").strip().lower()
    raw_start = _parse_iso_date(request.args.get("start"))
    raw_end = _parse_iso_date(request.args.get("end"))

    if raw_range == "custom" and (raw_start or raw_end):
        selected_range = "custom"
        chart_end_day = raw_end or today
        chart_start_day = raw_start or (chart_end_day - timedelta(days=29))
        if chart_start_day > chart_end_day:
            chart_start_day, chart_end_day = chart_end_day, chart_start_day
        # Cap span at 366 days to keep queries crisp
        if (chart_end_day - chart_start_day).days > 365:
            chart_start_day = chart_end_day - timedelta(days=365)
    else:
        selected_range = raw_range if raw_range in PRESET_DAYS else "7d"
        days = PRESET_DAYS[selected_range]
        chart_end_day = today
        chart_start_day = today - timedelta(days=days - 1)

    chart_start_utc = datetime.combine(chart_start_day, time.min, tzinfo=zone).astimezone(timezone.utc)
    chart_end_utc = datetime.combine(chart_end_day + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)

    period_updates = StockUpdate.query.filter(
        StockUpdate.update_date >= chart_start_utc,
        StockUpdate.update_date < chart_end_utc,
    ).all()

    granularity, chart_labels, chart_in, chart_out, total_in_period, total_out_period = _build_chart_series(
        chart_start_day, chart_end_day, period_updates, zone
    )

    fmt_start = chart_start_day.strftime("%d %b %Y")
    fmt_end = chart_end_day.strftime("%d %b %Y")
    if selected_range == "7d":
        chart_title = t("dashboard.chart_title")
        chart_desc = t("dashboard.chart_desc")
        range_short_label = t("dashboard.range_7d_short")
    elif selected_range == "custom":
        range_label = f"{chart_start_day.strftime('%d %b')} – {chart_end_day.strftime('%d %b')}"
        chart_title = t("dashboard.chart_title_range", label=range_label)
        desc_key = (
            "dashboard.chart_desc_monthly"
            if granularity == "monthly"
            else "dashboard.chart_desc_weekly"
            if granularity == "weekly"
            else "dashboard.chart_desc_daily_range"
        )
        chart_desc = t(desc_key, start=fmt_start, end=fmt_end)
        range_short_label = t("dashboard.range_custom_short")
    else:
        chart_title = t("dashboard.chart_title_range", label=t(f"dashboard.range_{selected_range}"))
        desc_key = (
            "dashboard.chart_desc_weekly"
            if granularity == "weekly"
            else "dashboard.chart_desc_daily_range"
        )
        chart_desc = t(desc_key, start=fmt_start, end=fmt_end)
        range_short_label = t(f"dashboard.range_{selected_range}_short")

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
        total_in_7d=total_in_period,
        total_out_7d=total_out_period,
        chart_title=chart_title,
        chart_desc=chart_desc,
        selected_range=selected_range,
        range_short_label=range_short_label,
        chart_start_str=chart_start_day.isoformat(),
        chart_end_str=chart_end_day.isoformat(),
        today_str=today.isoformat(),
    )

