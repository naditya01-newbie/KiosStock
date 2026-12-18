from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_, func

from ..extensions import db
from ..models import Product, ProductVariant, StockUpdate


products_bp = Blueprint("products", __name__, url_prefix="/products")
ALLOWED_UNITS = {"pcs", "buah", "pasang", "lusin", "pack", "bungkus", "set", "kg", "gram", "meter"}


def _decimal(raw, label, default=None):
    raw = (raw or "").strip()
    if raw == "" and default is not None:
        return Decimal(str(default))
    try:
        value = Decimal(raw)
        if not value.is_finite() or value < 0:
            raise InvalidOperation
        if value != value.quantize(Decimal("0.01")) or value > Decimal("9999999999.99"):
            raise InvalidOperation
        return value
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a valid non-negative number.")


def _save_product(product=None):
    is_new = product is None
    product_name = (request.form.get("product_name") or "").strip()
    category_name = (request.form.get("category_name") or "").strip() or None
    description = (request.form.get("description") or "").strip() or None

    if not product_name:
        flash("Product name is required.", "danger")
        return None
    if len(product_name) > 150 or (category_name and len(category_name) > 80) or (description and len(description) > 255):
        flash("One or more product fields exceed the allowed length.", "danger")
        return None

    ids = request.form.getlist("variant_id[]")
    names = request.form.getlist("variant_name[]")
    skus = request.form.getlist("sku[]")
    units = request.form.getlist("unit[]")
    openings = request.form.getlist("opening_stock[]")
    minimums = request.form.getlist("min_stock[]")
    remove_ids = {str(value) for value in request.form.getlist("remove_variant[]")}

    row_count = min(len(ids), len(names), len(skus), len(units), len(openings), len(minimums))
    prepared = []
    try:
        for index in range(row_count):
            variant_id = (ids[index] or "").strip()
            variant_name = (names[index] or "").strip()
            sku = (skus[index] or "").strip() or None
            unit = (units[index] or "pcs").strip().lower()
            min_stock = _decimal(minimums[index], "Minimum stock", 0)
            opening_stock = _decimal(openings[index], "Opening stock", 0)
            if variant_id and variant_id in remove_ids:
                prepared.append({"remove": True, "id": variant_id})
                continue
            if not variant_name:
                raise ValueError(f"Variant name is required on row {index + 1}.")
            if len(variant_name) > 100 or (sku and len(sku) > 50) or len(unit) > 30:
                raise ValueError(f"A field on variant row {index + 1} is too long.")
            if unit not in ALLOWED_UNITS:
                raise ValueError(f"Choose a supported unit on variant row {index + 1}.")
            prepared.append({
                "remove": False,
                "id": variant_id,
                "name": variant_name,
                "sku": sku,
                "unit": unit,
                "opening": opening_stock,
                "minimum": min_stock,
            })
    except ValueError as exc:
        flash(str(exc), "danger")
        return None

    active_rows = [row for row in prepared if not row["remove"]]
    if not active_rows:
        flash("A product must have at least one variant.", "danger")
        return None
    active_names = [row["name"].casefold() for row in active_rows]
    if len(active_names) != len(set(active_names)):
        flash("Variant names must be unique within the same product.", "danger")
        return None

    if is_new:
        product = Product()
    product.product_name = product_name
    product.category_name = category_name
    product.description = description

    try:
        db.session.add(product)
        db.session.flush()

        existing = {str(variant.variant_id): variant for variant in product.variants}
        for row in prepared:
            if row["remove"]:
                variant = existing.get(row["id"])
                if variant is None:
                    continue
                if StockUpdate.query.filter_by(variant_id=variant.variant_id).first():
                    raise ValueError(
                        f"Variant '{variant.variant_name}' has stock history and cannot be deleted. Keep it or create a replacement variant."
                    )
                db.session.delete(variant)
                continue

            if row["id"]:
                variant = existing.get(row["id"])
                if variant is None:
                    raise ValueError("An invalid existing variant was submitted. Refresh the page and try again.")
                has_history = StockUpdate.query.filter_by(variant_id=variant.variant_id).first() is not None
                if has_history and variant.unit != row["unit"]:
                    raise ValueError(
                        f"The unit for '{variant.variant_name}' cannot be changed after stock history exists. Create a new variant if the unit is different."
                    )
                variant.variant_name = row["name"]
                variant.sku = row["sku"]
                variant.unit = row["unit"]
                variant.min_stock = row["minimum"]
                # Existing balances are never edited here; stock changes belong in Record Stock Change.
            else:
                variant = ProductVariant(
                    product_id=product.product_id,
                    variant_name=row["name"],
                    sku=row["sku"],
                    unit=row["unit"],
                    current_stock=row["opening"],
                    min_stock=row["minimum"],
                )
                db.session.add(variant)
                db.session.flush()
                from ..models import StockUpdate
                if row["opening"] > 0:
                    db.session.add(StockUpdate(
                        user_id=current_user.user_id,
                        variant_id=variant.variant_id,
                        update_type="INITIAL",
                        quantity_change=row["opening"],
                        stock_before=Decimal("0"),
                        stock_after=row["opening"],
                        notes="Opening stock recorded when the variant was created.",
                    ))

        db.session.commit()
        flash("Product saved successfully.", "success")
        return product
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    except Exception as exc:
        db.session.rollback()
        # Covers duplicate SKU and database constraint errors without exposing credentials.
        flash("Product could not be saved. Check that each SKU is unique and all values are valid.", "danger")
    return None


@products_bp.get("/")
@login_required
def index():
    search = (request.args.get("search") or "").strip()
    category = (request.args.get("category") or "").strip()
    status = (request.args.get("status") or "all").strip()

    query = Product.query
    if category:
        query = query.filter(Product.category_name == category)
    if search:
        pattern = f"%{search}%"
        query = query.outerjoin(ProductVariant).filter(or_(
            Product.product_name.ilike(pattern),
            Product.category_name.ilike(pattern),
            ProductVariant.variant_name.ilike(pattern),
            ProductVariant.sku.ilike(pattern),
        )).distinct()

    products = query.order_by(Product.product_name.asc()).all()
    variant_groups = {}
    for product in products:
        variants = list(product.variants)
        if status == "low":
            variants = [variant for variant in variants if variant.is_low_stock]
        elif status == "healthy":
            variants = [variant for variant in variants if not variant.is_low_stock]
        if variants:
            variant_groups[product.product_id] = variants
    products = [product for product in products if variant_groups.get(product.product_id)]

    categories = [row[0] for row in db.session.query(Product.category_name)
                  .filter(Product.category_name.isnot(None)).distinct().order_by(Product.category_name).all()]
    return render_template(
        "products/index.html", products=products, variant_groups=variant_groups, categories=categories,
        search=search, selected_category=category, selected_status=status,
    )


@products_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        saved = _save_product()
        if saved:
            return redirect(url_for("products.index"))
        return render_template("products/form.html", product=None, page_title="Add Product"), 400
    return render_template("products/form.html", product=None, page_title="Add Product")


@products_bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit(product_id):
    product = Product.query.get_or_404(product_id)
    if request.method == "POST":
        saved = _save_product(product)
        if saved:
            return redirect(url_for("products.index"))
        return render_template("products/form.html", product=product, page_title="Edit Product"), 400
    return render_template("products/form.html", product=product, page_title="Edit Product")


@products_bp.post("/<int:product_id>/delete")
@login_required
def delete(product_id):
    product = Product.query.get_or_404(product_id)
    variant_ids = [variant.variant_id for variant in product.variants]
    if variant_ids and StockUpdate.query.filter(StockUpdate.variant_id.in_(variant_ids)).first():
        flash("This product has stock history and cannot be deleted. Keeping it preserves the audit trail.", "warning")
        return redirect(url_for("products.index"))
    try:
        # Explicitly delete child variants first because the FK uses RESTRICT.
        for variant in list(product.variants):
            db.session.delete(variant)
        db.session.delete(product)
        db.session.commit()
        flash("Product deleted.", "success")
    except Exception:
        db.session.rollback()
        flash("Product could not be deleted.", "danger")
    return redirect(url_for("products.index"))
