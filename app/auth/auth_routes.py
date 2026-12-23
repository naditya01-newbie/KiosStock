from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func

from ..extensions import db
from ..i18n import t
from ..models import User


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/sign-in", methods=["GET", "POST"])
def sign_in():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"

        user = User.query.filter(func.lower(User.username) == username).first()
        if user is None or not user.is_active or not user.check_password(password):
            flash(t("flash.invalid_credentials"), "danger")
            return render_template("auth/sign_in.html"), 401

        login_user(user, remember=remember)
        next_url = request.args.get("next")
        # Only allow local relative destinations to prevent open redirects.
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        flash(t("flash.welcome_back", username=user.username), "success")
        return redirect(url_for("dashboard.index"))

    return render_template("auth/sign_in.html")


@auth_bp.route("/sign-up", methods=["GET", "POST"])
def sign_up():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        errors = []
        if not username:
            errors.append(t("flash.username_required"))
        elif len(username) < 3 or len(username) > 50:
            errors.append(t("flash.username_length"))
        elif not username.isascii() or not all(char.isalnum() or char in "._-" for char in username):
            errors.append(t("flash.username_chars"))
        if len(password) < 8:
            errors.append(t("flash.password_min"))
        if password != confirm_password:
            errors.append(t("flash.password_mismatch"))
        if User.query.filter(func.lower(User.username) == username).first():
            errors.append(t("flash.username_taken"))

        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("auth/sign_up.html"), 400

        user = User(username=username, active=True)
        user.set_password(password)
        try:
            db.session.add(user)
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash(t("flash.account_create_failed"), "danger")
            return render_template("auth/sign_up.html"), 500

        flash(t("flash.account_created"), "success")
        return redirect(url_for("auth.sign_in"))

    return render_template("auth/sign_up.html")


@auth_bp.post("/sign-out")
def sign_out():
    logout_user()
    flash(t("flash.signed_out"), "info")
    return redirect(url_for("auth.sign_in"))
