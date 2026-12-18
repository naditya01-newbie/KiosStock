from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..extensions import db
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
        flash("Username wajib diisi.", "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    if len(username) < 3 or len(username) > 50:
        flash("Username harus terdiri dari 3–50 karakter.", "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    if not username.isascii() or not all(char.isalnum() or char in "._-" for char in username):
        flash("Username hanya boleh berisi huruf, angka, titik, garis bawah, dan tanda hubung.", "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    existing = User.query.filter(
        func.lower(User.username) == username,
        User.user_id != current_user.user_id,
    ).first()

    if existing:
        flash("Username tersebut sudah digunakan akun lain.", "danger")
        return redirect(url_for("settings.index", _anchor="profile"))

    if username == current_user.username:
        flash("Username tidak berubah.", "info")
        return redirect(url_for("settings.index", _anchor="profile"))

    current_user.username = username
    try:
        db.session.commit()
        flash("Username berhasil diperbarui.", "success")
    except Exception:
        db.session.rollback()
        flash("Username gagal diperbarui. Silakan coba lagi.", "danger")

    return redirect(url_for("settings.index", _anchor="profile"))


@settings_bp.post("/password")
@login_required
def update_password():
    current_password = request.form.get("current_password") or ""
    new_password = request.form.get("new_password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    if not current_user.check_password(current_password):
        flash("Password saat ini tidak sesuai.", "danger")
        return redirect(url_for("settings.index", _anchor="security"))

    if len(new_password) < 8:
        flash("Password baru minimal 8 karakter.", "danger")
        return redirect(url_for("settings.index", _anchor="security"))

    if new_password != confirm_password:
        flash("Konfirmasi password baru tidak cocok.", "danger")
        return redirect(url_for("settings.index", _anchor="security"))

    if current_user.check_password(new_password):
        flash("Password baru harus berbeda dari password saat ini.", "warning")
        return redirect(url_for("settings.index", _anchor="security"))

    current_user.set_password(new_password)
    try:
        db.session.commit()
        flash("Password berhasil diperbarui.", "success")
    except Exception:
        db.session.rollback()
        flash("Password gagal diperbarui. Silakan coba lagi.", "danger")

    return redirect(url_for("settings.index", _anchor="security"))
