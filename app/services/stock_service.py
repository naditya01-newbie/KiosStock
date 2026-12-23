from decimal import Decimal, InvalidOperation

from sqlalchemy import select, func

from ..extensions import db
from ..i18n import t
from ..models import ProductVariant, StockUpdate


class StockValidationError(ValueError):
    """Raised when a stock change violates a KiosStok business rule."""


def _decimal_value(value, field_name="quantity"):
    label = t("record.quantity_label") if field_name == "quantity" else field_name.replace("_", " ").capitalize()
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise StockValidationError(t("stock.invalid_number", field=label))
    if not result.is_finite():
        raise StockValidationError(t("stock.invalid_number", field=label))
    return result


def apply_stock_change(*, variant_id, user_id, update_type, quantity, notes=None, adjustment_direction=None):
    """Update a variant balance and write its audit row in one database transaction."""
    update_type = (update_type or "").strip().upper()
    allowed = {"INITIAL", "STOCK_IN", "SOLD", "ADJUSTMENT"}
    if update_type not in allowed:
        raise StockValidationError(t("stock.invalid_type"))

    amount = _decimal_value(quantity)
    if amount <= 0:
        raise StockValidationError(t("stock.qty_positive"))
    if amount != amount.quantize(Decimal("0.01")):
        raise StockValidationError(t("stock.qty_decimals"))
    if amount > Decimal("9999999999.99"):
        raise StockValidationError(t("stock.qty_too_large"))

    note_text = (notes or "").strip() or None
    if note_text and len(note_text) > 255:
        raise StockValidationError(t("stock.notes_too_long"))
    if update_type == "ADJUSTMENT" and not note_text:
        raise StockValidationError(t("stock.adjustment_note_required"))

    try:
        try:
            variant_id = int(variant_id)
            user_id = int(user_id)
        except (TypeError, ValueError):
            raise StockValidationError(t("stock.invalid_variant"))
        # FOR UPDATE prevents two simultaneous updates from reading the same old balance.
        statement = select(ProductVariant).where(ProductVariant.variant_id == variant_id).with_for_update()
        variant = db.session.execute(statement).scalar_one_or_none()
        if variant is None:
            raise StockValidationError(t("stock.variant_not_found"))

        before = Decimal(variant.current_stock or 0)
        if update_type == "INITIAL":
            history_count = db.session.query(func.count(StockUpdate.stock_update_id)).filter_by(
                variant_id=variant.variant_id
            ).scalar()
            if before != 0 or history_count:
                raise StockValidationError(t("stock.initial_once"))
            change = amount
        elif update_type == "STOCK_IN":
            change = amount
        elif update_type == "SOLD":
            change = -amount
        else:
            if adjustment_direction not in {"increase", "decrease"}:
                raise StockValidationError(t("stock.invalid_direction"))
            change = amount if adjustment_direction == "increase" else -amount

        after = before + change
        if after < 0:
            raise StockValidationError(
                t("stock.insufficient", available=before.normalize(), unit=variant.unit)
            )
        if after > Decimal("9999999999.99"):
            raise StockValidationError(t("stock.overflow"))

        variant.current_stock = after
        update = StockUpdate(
            user_id=user_id,
            variant_id=variant.variant_id,
            update_type=update_type,
            quantity_change=change,
            stock_before=before,
            stock_after=after,
            notes=note_text,
        )
        db.session.add(update)
        db.session.commit()
        return update
    except StockValidationError:
        db.session.rollback()
        raise
    except Exception:
        db.session.rollback()
        raise
