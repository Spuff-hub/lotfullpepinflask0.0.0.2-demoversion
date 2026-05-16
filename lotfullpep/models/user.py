"""
Пользователь, роли и блокировка входа.

Роли: user, moderator, admin. TOTP для админов/модераторов — поля-заглушка под будущую реализацию.
"""
from __future__ import annotations

import enum
from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from lotfullpep.extensions import db


class UserRole(str, enum.Enum):
    user = "user"
    moderator = "moderator"
    admin = "admin"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    # Строка для совместимости SQLite/PostgreSQL без нативного ENUM.
    role = db.Column(db.String(20), default=UserRole.user.value, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_blocked = db.Column(db.Boolean, default=False, nullable=False)

    avatar_path = db.Column(db.String(512), nullable=True)  # относительный URL-путь или None
    avatar_is_public = db.Column(db.Boolean, default=True, nullable=False)
    privacy_show_checks = db.Column(db.Boolean, default=False, nullable=False)

    # Заглушка 2FA (TOTP): при включении потребуется секрет и проверка кода.
    totp_enabled = db.Column(db.Boolean, default=False, nullable=False)
    totp_secret_encrypted = db.Column(db.LargeBinary, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    failed_login_count = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime, nullable=True)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="scrypt")

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.admin.value

    @property
    def is_moderator(self) -> bool:
        return self.role in (UserRole.moderator.value, UserRole.admin.value)

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email}>"


class LoginThrottle(db.Model):
    """
    Ограничение попыток входа по IP (для несуществующих учёток и доп. защита).

    Для существующего пользователя также используются поля User.failed_login_count / locked_until.
    """

    __tablename__ = "login_throttles"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(512), unique=True, nullable=False, index=True)
    failure_count = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime, nullable=True)
