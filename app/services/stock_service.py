from decimal import Decimal, InvalidOperation

from sqlalchemy import select, func

from ..extensions import db
from ..models import ProductVariant, StockUpdate


class StockValidationError(ValueError):
    """Raised when a stock change violates a KiosStok business rule."""


def _decimal_value(value, field_name="quantity"):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise StockValidationError(f"{field_name.replace('_', ' ').capitalize()} must be a valid number.")
    if not result.is_finite():
        raise StockValidationError(f"{field_name.replace('_', ' ').capitalize()} must be a valid number.")
    return result


def apply_stock_change(*, variant_id, user_id, update_type, quantity, notes=None, adjustment_direction=None):
    """Update a variant balance and write its audit row in one database transaction."""
    update_type = (update_type or "").strip().upper()
    allowed = {"INITIAL", "STOCK_IN", "SOLD", "ADJUSTMENT"}
    if update_type not in allowed:
        raise StockValidationError("Choose a valid stock change type.")

    amount = _decimal_value(quantity)
    if amount <= 0:
        raise StockValidationError("Quantity must be greater than zero.")
    if amount != amount.quantize(Decimal("0.01")):
        raise StockValidationError("Quantity can have no more than 2 decimal places.")
    if amount > Decimal("9999999999.99"):
        raise StockValidationError("Quantity is larger than the supported stock range.")

    note_text = (notes or "").strip() or None
    if note_text and len(note_text) > 255:
        raise StockValidationError("Notes cannot exceed 255 characters.")
    if update_type == "ADJUSTMENT" and not note_text:
        raise StockValidationError("Please provide a note explaining the stock adjustment.")

    try:
        try:
            variant_id = int(variant_id)
            user_id = int(user_id)
        except (TypeError, ValueError):
            raise StockValidationError("Select a valid product variant before saving.")
        # FOR UPDATE prevents two simultaneous updates from reading the same old balance.
        statement = select(ProductVariant).where(ProductVariant.variant_id == variant_id).with_for_update()
        variant = db.session.execute(statement).scalar_one_or_none()
        if variant is None:
            raise StockValidationError("The selected product variant could not be found.")

        before = Decimal(variant.current_stock or 0)
        if update_type == "INITIAL":
            history_count = db.session.query(func.count(StockUpdate.stock_update_id)).filter_by(
                variant_id=variant.variant_id
            ).scalar()
            if before != 0 or history_count:
                raise StockValidationError("Initial stock can only be recorded once, before other stock changes.")
            change = amount
        elif update_type == "STOCK_IN":
            change = amount
        elif update_type == "SOLD":
            change = -amount
        else:
            if adjustment_direction not in {"increase", "decrease"}:
                raise StockValidationError("Choose whether the adjustment increases or decreases stock.")
            change = amount if adjustment_direction == "increase" else -amount

        after = before + change
        if after < 0:
            raise StockValidationError(
                f"Insufficient stock. Available: {before.normalize()} {variant.unit}."
            )
        if after > Decimal("9999999999.99"):
            raise StockValidationError("The resulting stock exceeds the supported stock range.")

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
