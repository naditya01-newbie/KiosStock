from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..extensions import db
from ..i18n import t
from ..models import User

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")


@settings_bp.get("/")
@login_required
def index():
    return render_template("settings/index.html")


@settings_bp.post("/profile")
@login_required
def update_profile():
    username = (request.form.get("username") or "").strip().lower()

    if not username:
        flash(t("flash.settings_username_required"), "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    if len(username) < 3 or len(username) > 50:
        flash(t("flash.settings_username_length"), "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    if not username.isascii() or not all(char.isalnum() or char in "._-" for char in username):
        flash(t("flash.settings_username_chars"), "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    existing = User.query.filter(
        func.lower(User.username) == username,
        User.user_id != current_user.user_id,
    ).first()

    if existing:
        flash(t("flash.settings_username_taken"), "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    if username == current_user.username:
        flash(t("flash.settings_username_unchanged"), "info")
        return redirect(url_for("settings.index", _anchor="profile"))

    current_user.username = username
    try:
        db.session.commit()
        flash(t("flash.settings_username_updated"), "success")
    except Exception:
        db.session.rollback()
        flash(t("flash.settings_username_failed"), "danger")

    return redirect(url_for("settings.index", _anchor="profile"))


@settings_bp.post("/password")
@login_required
def update_password():
    current_password = request.form.get("current_password") or ""
    new_password = request.form.get("new_password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    if not current_user.check_password(current_password):
        flash(t("flash.settings_current_password_wrong"), "danger")
        return redirect(url_for("settings.index", _anchor="security"))

    if len(new_password) < 8:
        flash(t("flash.settings_new_password_min"), "danger")
        return redirect(url_for("settings.index", _anchor="security"))

    if new_password != confirm_password:
        flash(t("flash.settings_password_mismatch"), "danger")
        return redirect(url_for("settings.index", _anchor="security"))

    if current_user.check_password(new_password):
        flash(t("flash.settings_password_same"), "warning")
        return redirect(url_for("settings.index", _anchor="security"))

    current_user.set_password(new_password)
    try:
        db.session.commit()
        flash(t("flash.settings_password_updated"), "success")
    except Exception:
        db.session.rollback()
        flash(t("flash.settings_password_failed"), "danger")

    return redirect(url_for("settings.index", _anchor="security"))
