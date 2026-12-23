from datetime import datetime, timezone
from decimal import Decimal

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash
from sqlalchemy import CheckConstraint, Index

from .extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column("is_active", db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    stock_updates = db.relationship("StockUpdate", back_populates="user", lazy="select")

    def get_id(self):
        return str(self.user_id)

    @property
    def is_active(self):
        return bool(self.active)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="scrypt")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Product(db.Model):
    __tablename__ = "products"

    product_id = db.Column(db.Integer, primary_key=True)
    product_name = db.Column(db.String(150), nullable=False, index=True)
    category_name = db.Column(db.String(80), nullable=True, index=True)
    description = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    variants = db.relationship(
        "ProductVariant",
        back_populates="product",
        lazy="selectin",
        order_by="ProductVariant.variant_id",
        passive_deletes=True,
    )

    def __repr__(self):
        return f"<Product {self.product_name}>"


class ProductVariant(db.Model):
    __tablename__ = "product_variants"
    __table_args__ = (
        CheckConstraint("current_stock >= 0", name="ck_variant_current_stock_nonnegative"),
        CheckConstraint("min_stock >= 0", name="ck_variant_min_stock_nonnegative"),
        Index("ix_product_variants_product_id", "product_id"),
    )

    variant_id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.product_id", ondelete="RESTRICT"),
        nullable=False,
    )
    variant_name = db.Column(db.String(100), nullable=False)
    sku = db.Column(db.String(50), nullable=True, unique=True)
    unit = db.Column(db.String(30), nullable=False, default="pcs")
    current_stock = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0"))
    min_stock = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    product = db.relationship("Product", back_populates="variants")
    stock_updates = db.relationship("StockUpdate", back_populates="variant", lazy="select")

    @property
    def is_out_of_stock(self):
        return Decimal(self.current_stock or 0) <= 0

    @property
    def is_low_stock(self):
        return Decimal(self.current_stock or 0) <= Decimal(self.min_stock or 0)

    def __repr__(self):
        return f"<ProductVariant {self.variant_name} of {self.product_id}>"


class StockUpdate(db.Model):
    __tablename__ = "stock_updates"
    __table_args__ = (
        CheckConstraint("stock_before >= 0", name="ck_stock_update_before_nonnegative"),
        CheckConstraint("stock_after >= 0", name="ck_stock_update_after_nonnegative"),
        CheckConstraint(
            "update_type IN ('INITIAL', 'STOCK_IN', 'SOLD', 'ADJUSTMENT')",
            name="ck_stock_update_type",
        ),
        Index("ix_stock_updates_variant_id", "variant_id"),
    )

    stock_update_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    variant_id = db.Column(
        db.Integer,
        db.ForeignKey("product_variants.variant_id", ondelete="RESTRICT"),
        nullable=False,
    )
    update_type = db.Column(db.String(20), nullable=False)
    quantity_change = db.Column(db.Numeric(12, 2), nullable=False)
    stock_before = db.Column(db.Numeric(12, 2), nullable=False)
    stock_after = db.Column(db.Numeric(12, 2), nullable=False)
    update_date = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, index=True)
    notes = db.Column(db.String(255), nullable=True)

    user = db.relationship("User", back_populates="stock_updates")
    variant = db.relationship("ProductVariant", back_populates="stock_updates")

    def __repr__(self):
        return f"<StockUpdate {self.update_type} {self.quantity_change}>"
