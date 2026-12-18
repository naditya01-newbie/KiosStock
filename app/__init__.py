from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import click
from flask import Flask, redirect, url_for
from sqlalchemy import func, text

from config import Config
from .extensions import db, login_manager, csrf


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = "auth.sign_in"
    login_manager.login_message = "Please sign in to access that page."
    login_manager.login_message_category = "warning"

    from .models import User, Product, ProductVariant, StockUpdate

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    from .auth.auth_routes import auth_bp
    from .products.product_routes import products_bp
    from .inventory.inventory_routes import inventory_bp
    from .dashboard.dashboard_routes import dashboard_bp
    from .settings.settings_routes import settings_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(settings_bp)

    @app.template_filter("localtime")
    def localtime(value, fmt="%d %b %Y, %H:%M"):
        if not value:
            return "—"
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        local_zone = ZoneInfo(app.config.get("APP_TIMEZONE", "Asia/Makassar"))
        return value.astimezone(local_zone).strftime(fmt)

    @app.context_processor
    def inject_globals():
        return {"app_name": "KiosStok"}

    @app.get("/health")
    def health():
        return {"status": "ok", "application": "KiosStok"}, 200

    @app.cli.command("check-db")
    def check_db_command():
        """Check whether the configured database connection is reachable."""
        try:
            db.session.execute(text("SELECT 1"))
            db.session.rollback()
            click.echo("Database connection is working.")
        except Exception as exc:
            db.session.rollback()
            click.echo("Database connection failed. Check DATABASE_URL in .env and the Supabase Connect settings.", err=True)
            raise click.ClickException(str(exc))

    @app.cli.command("init-db")
    def init_db_command():
        """Create the four KiosStok tables in the configured PostgreSQL database."""
        db.create_all()
        click.echo("Database tables are ready (users, products, product_variants, stock_updates).")

    @app.cli.command("seed-demo")
    @click.option("--username", default=None, help="Username that will be recorded as the creator of initial stock.")
    def seed_demo_command(username):
        """Insert a small set of sample products. Does nothing if products already exist."""
        if Product.query.first():
            click.echo("Sample data was not inserted because products already exist.")
            return

        user_query = User.query
        if username:
            user_query = user_query.filter(func.lower(User.username) == username.strip().lower())
        user = user_query.order_by(User.user_id.asc()).first()
        if user is None:
            click.echo("No user account was found. Sign up in KiosStok first, then run seed-demo again.")
            return

        samples = [
            ("Kaos Polos", "Pakaian", "Kaos polos untuk contoh data.", [("M", "pcs", 8, 2), ("L", "pcs", 6, 2)]),
            ("Kaos Motif", "Pakaian", "Kaos bermotif untuk contoh data.", [("M", "pcs", 5, 2)]),
            ("Topi Baseball", "Aksesori", "Topi baseball untuk contoh data.", [("Hitam", "pcs", 6, 2), ("Navy", "pcs", 2, 3)]),
            ("Celana Pendek", "Pakaian", "Celana pendek untuk contoh data.", [("M", "pcs", 5, 2), ("L", "pcs", 4, 4)]),
            ("Gantungan Kunci", "Suvenir", "Gantungan kunci untuk contoh data.", [("Reguler", "pcs", 12, 3)]),
            ("Tas Souvenir", "Suvenir", "Tas souvenir untuk contoh data.", [("Reguler", "pcs", 6, 2)]),
        ]

        try:
            for name, category, description, variants in samples:
                product = Product(product_name=name, category_name=category, description=description)
                db.session.add(product)
                db.session.flush()
                for variant_name, unit, opening_stock, minimum in variants:
                    variant = ProductVariant(
                        product_id=product.product_id,
                        variant_name=variant_name,
                        unit=unit,
                        current_stock=opening_stock,
                        min_stock=minimum,
                    )
                    db.session.add(variant)
                    db.session.flush()
                    db.session.add(StockUpdate(
                        user_id=user.user_id,
                        variant_id=variant.variant_id,
                        update_type="INITIAL",
                        quantity_change=opening_stock,
                        stock_before=0,
                        stock_after=opening_stock,
                        notes="Sample opening stock — replace with the kiosk's physical count.",
                    ))
            db.session.commit()
            click.echo("Sample products and opening-stock history were inserted successfully.")
            click.echo("These values are illustrative. Verify physical stock before daily use.")
        except Exception as exc:
            db.session.rollback()
            click.echo(f"Could not insert sample data: {exc}", err=True)
            raise click.Abort()

    @app.errorhandler(404)
    def not_found(_error):
        return "<h1>404 — Page not found</h1><p><a href='/dashboard/'>Back to KiosStok</a></p>", 404

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return "<h1>500 — Something went wrong</h1><p>Please check the terminal for the error details.</p>", 500

    return app
