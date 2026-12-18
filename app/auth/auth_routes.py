from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func

from ..extensions import db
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
            flash("The username or password is incorrect.", "danger")
            return render_template("auth/sign_in.html"), 401

        login_user(user, remember=remember)
        next_url = request.args.get("next")
        # Only allow local relative destinations to prevent open redirects.
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        flash(f"Welcome back, {user.username}.", "success")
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
            errors.append("Username is required.")
        elif len(username) < 3 or len(username) > 50:
            errors.append("Username must contain 3–50 characters.")
        elif not username.isascii() or not all(char.isalnum() or char in "._-" for char in username):
            errors.append("Username may contain lowercase letters, numbers, dots, underscores, and hyphens only.")
        if len(password) < 8:
            errors.append("Password must contain at least 8 characters.")
        if password != confirm_password:
            errors.append("Password and Confirm Password do not match.")
        if User.query.filter(func.lower(User.username) == username).first():
            errors.append("That username is already taken.")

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
            flash("The account could not be created. Please try again.", "danger")
            return render_template("auth/sign_up.html"), 500

        flash("Account created successfully. Sign in to continue.", "success")
        return redirect(url_for("auth.sign_in"))

    return render_template("auth/sign_up.html")


@auth_bp.post("/sign-out")
def sign_out():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.sign_in"))
