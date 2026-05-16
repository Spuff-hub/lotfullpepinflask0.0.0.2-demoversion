"""Маршруты: регистрация, вход, профиль, смена пароля, аватар."""
from __future__ import annotations

import hashlib
import io
from datetime import datetime, timedelta
from pathlib import Path

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from PIL import Image, UnidentifiedImageError

from lotfullpep.blueprints.auth import bp
from lotfullpep.blueprints.auth.forms import (
    ChangePasswordForm,
    LoginForm,
    ProfileForm,
    RegistrationForm,
)
from lotfullpep.extensions import db, limiter
from lotfullpep.models import LoginThrottle, User
from lotfullpep.models.user import UserRole
from lotfullpep.services.audit_log import audit_event, audit_request


def _throttle_key_ip() -> str:
    ip = request.headers.get("X-Forwarded-For", request.remote_addr) or "unknown"
    if "," in ip:
        ip = ip.split(",")[0].strip()
    return f"ip:{ip}"


def _get_ip_throttle() -> LoginThrottle:
    key = _throttle_key_ip()
    row = LoginThrottle.query.filter_by(key=key).first()
    if not row:
        row = LoginThrottle(key=key, failure_count=0)
        db.session.add(row)
        db.session.commit()
    return row


def _record_failed_login(user: User | None) -> None:
    now = datetime.utcnow()
    if user:
        user.failed_login_count = (user.failed_login_count or 0) + 1
        if user.failed_login_count >= current_app.config["LOGIN_MAX_FAILURES"]:
            user.locked_until = now + timedelta(minutes=current_app.config["LOGIN_LOCKOUT_MINUTES"])
            audit_event("user_lockout", user_id=user.id, until=user.locked_until.isoformat())
    ip_row = _get_ip_throttle()
    ip_row.failure_count = (ip_row.failure_count or 0) + 1
    if ip_row.failure_count >= current_app.config["LOGIN_MAX_FAILURES"]:
        ip_row.locked_until = now + timedelta(minutes=current_app.config["LOGIN_LOCKOUT_MINUTES"])
        audit_event("ip_lockout", key=ip_row.key, until=ip_row.locked_until.isoformat())
    db.session.commit()


def _reset_login_failures(user: User) -> None:
    user.failed_login_count = 0
    user.locked_until = None
    ip_row = LoginThrottle.query.filter_by(key=_throttle_key_ip()).first()
    if ip_row:
        ip_row.failure_count = 0
        ip_row.locked_until = None
    db.session.commit()


def _is_locked(user: User | None) -> bool:
    now = datetime.utcnow()
    if user and user.locked_until and user.locked_until > now:
        return True
    ip_row = LoginThrottle.query.filter_by(key=_throttle_key_ip()).first()
    if ip_row and ip_row.locked_until and ip_row.locked_until > now:
        return True
    return False


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("pep_check.index"))
    form = RegistrationForm()
    if form.validate_on_submit():
        u = User(
            email=form.email.data.strip().lower(),
            name=form.name.data.strip(),
            role=UserRole.user.value,
        )
        u.set_password(form.password.data)
        db.session.add(u)
        db.session.commit()
        flash("Регистрация успешна. Войдите в систему.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("pep_check.index"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if _is_locked(user):
            flash("Учётная запись или IP временно заблокированы после неудачных попыток.", "danger")
            audit_request("login_blocked", request, user_id=user.id if user else None, email=email)
            return render_template("auth/login.html", form=form)
        if not user or not user.check_password(form.password.data):
            _record_failed_login(user)
            audit_request("login_failed", request, user_id=user.id if user else None, email=email)
            flash("Неверный email или пароль.", "danger")
            return render_template("auth/login.html", form=form)
        if not user.is_active or user.is_blocked:
            audit_request("login_inactive", request, user_id=user.id)
            flash("Учётная запись отключена.", "danger")
            return render_template("auth/login.html", form=form)
        _reset_login_failures(user)
        login_user(user, remember=form.remember.data)
        audit_request("login_success", request, user_id=user.id)
        flash("Добро пожаловать.", "success")
        return redirect(request.args.get("next") or url_for("pep_check.index"))
    return render_template("auth/login.html", form=form)


@bp.route("/logout")
@login_required
def logout():
    uid = current_user.id
    logout_user()
    audit_request("logout", request, user_id=uid)
    flash("Вы вышли.", "info")
    return redirect(url_for("pep_check.index"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.name = form.name.data.strip()
        current_user.privacy_show_checks = bool(form.privacy_show_checks.data)
        current_user.avatar_is_public = bool(form.avatar_is_public.data)
        f = form.avatar.data
        if f and getattr(f, "filename", None):
            raw = f.read()
            if len(raw) > current_app.config["AVATAR_MAX_BYTES"]:
                flash("Файл слишком большой (макс. 2 МБ).", "danger")
                return render_template("auth/profile.html", form=form)
            try:
                img = Image.open(io.BytesIO(raw))
                img.verify()
            except (UnidentifiedImageError, OSError):
                flash("Недопустимый файл изображения.", "danger")
                return render_template("auth/profile.html", form=form)
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            img.thumbnail(current_app.config["AVATAR_SIZE"])
            digest = hashlib.sha256(raw).hexdigest()[:40]
            static_root = Path(current_app.root_path) / "static" / "uploads" / "avatars" / str(current_user.id)
            static_root.mkdir(parents=True, exist_ok=True)
            fname = f"{digest}.jpg"
            out_path = static_root / fname
            img.save(out_path, format="JPEG", quality=88, optimize=True)
            current_user.avatar_path = f"uploads/avatars/{current_user.id}/{fname}"
        db.session.commit()
        flash("Профиль обновлён.", "success")
        return redirect(url_for("auth.profile"))
    return render_template("auth/profile.html", form=form)


@bp.route("/password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.old_password.data):
            flash("Неверный текущий пароль.", "danger")
            return render_template("auth/password.html", form=form)
        current_user.set_password(form.password.data)
        db.session.commit()
        audit_request("password_changed", request, user_id=current_user.id)
        flash("Пароль изменён.", "success")
        return redirect(url_for("auth.profile"))
    return render_template("auth/password.html", form=form)


@bp.route("/avatar/<int:user_id>")
def avatar_file(user_id: int):
    """Раздача аватара с проверкой настроек приватности."""
    user = User.query.get_or_404(user_id)
    if not user.avatar_path:
        abort(404)
    allowed = user.avatar_is_public or (current_user.is_authenticated and (current_user.id == user_id or current_user.is_admin))
    if not allowed:
        abort(403)
    directory = Path(current_app.root_path) / "static" / Path(user.avatar_path).parent
    filename = Path(user.avatar_path).name
    return send_from_directory(directory, filename, mimetype="image/jpeg", max_age=3600, conditional=True)
