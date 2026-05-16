"""
Фабрика приложения LotfullPep: безопасность (Talisman, CSRF, лимиты), расширения, blueprint'ы.

Комментарии на русском для сопровождения; публичные docstring — кратко.
"""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, flash, redirect, request, session, url_for
from flask_login import current_user, logout_user

from lotfullpep.config import config_by_name
from lotfullpep.extensions import csrf, db, limiter, login_manager as lm, migrate, talisman
from lotfullpep.models import User
from lotfullpep.services.audit_log import init_audit_logging

logger = logging.getLogger(__name__)


def create_app(config_name: str | None = None, **kwargs) -> Flask:
    load_dotenv()
    cfg_name = config_name or os.environ.get("FLASK_CONFIG") or os.environ.get("FLASK_ENV", "development")
    if cfg_name not in config_by_name:
        cfg_name = "default"
    cfg_obj = config_by_name[cfg_name]

    if cfg_name == "production":
        missing = [k for k in ("SECRET_KEY", "DATABASE_URL", "ENCRYPTION_KEY") if not os.environ.get(k)]
        if missing:
            raise RuntimeError(f"Missing required environment variables for production: {', '.join(missing)}")

    app = Flask(
        __name__,
        instance_relative_config=False,
        static_folder="static",
        template_folder="templates",
    )
    app.config.from_object(cfg_obj)
    app.config.update(kwargs)

    Path(app.config["LOTFULLPEP_INSTANCE"]).mkdir(parents=True, exist_ok=True)
    (Path(app.config["LOTFULLPEP_INSTANCE"]) / app.config["SANDBOX_SUBDIR"]).mkdir(parents=True, exist_ok=True)

    _init_extensions(app)
    _register_blueprints(app)
    _register_cli(app)
    _register_hooks(app)
    _register_template_filters(app)

    with app.app_context():
        import lotfullpep.models  # noqa: F401 — все таблицы в metadata

        db.create_all()

    return app


def _init_extensions(app: Flask) -> None:
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    lm.init_app(app)
    lm.login_view = "auth.login"
    lm.login_message_category = "warning"

    @lm.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    limiter.init_app(app)

    audit_path = Path(app.config["LOTFULLPEP_INSTANCE"]) / "audit.log"
    init_audit_logging(audit_path)

    force_https = bool(app.config.get("FORCE_HTTPS", False))
    csp = {
        "default-src": ("'self'",),
        "base-uri": ("'self'",),
        "img-src": ("'self'", "data:", "https:"),
        "font-src": ("'self'", "https://cdn.jsdelivr.net"),
        "style-src": ("'self'", "https://cdn.jsdelivr.net"),
        "script-src": (
            "'self'",
            "https://cdn.jsdelivr.net",
        ),
        "form-action": ("'self'",),
        "frame-ancestors": ("'none'",),
    }
    if force_https:
        csp = {**csp, "upgrade-insecure-requests": ()}

    talisman.init_app(
        app,
        force_https=force_https,
        strict_transport_security=force_https,
        strict_transport_security_max_age=31536000,
        content_security_policy=csp,
        content_security_policy_nonce_in=["script-src"],
        frame_options="DENY",
        referrer_policy="strict-origin-when-cross-origin",
    )


def _register_blueprints(app: Flask) -> None:
    from lotfullpep.blueprints.admin import bp as admin_bp
    from lotfullpep.blueprints.auth import bp as auth_bp
    from lotfullpep.blueprints.forum import bp as forum_bp
    from lotfullpep.blueprints.main import bp as main_bp
    from lotfullpep.blueprints.pep_check import bp as pep_bp

    app.register_blueprint(pep_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(forum_bp)
    app.register_blueprint(admin_bp)


def _register_hooks(app: Flask) -> None:
    @app.before_request
    def _session_touch():
        """Таймаут неактивности 30 минут для авторизованных пользователей."""
        if not request.endpoint or request.endpoint == "static":
            return
        if not current_user.is_authenticated:
            return
        now = time.time()
        last = session.get("_la")
        limit = app.permanent_session_lifetime.total_seconds()
        if last is not None and now - float(last) > limit:
            logout_user()
            session.clear()
            flash("Сессия завершена из‑за неактивности.", "info")
            return redirect(url_for("auth.login"))
        session["_la"] = now


def _register_cli(app: Flask) -> None:
    @app.cli.command("create-admin")
    def create_admin():
        """Создать администратора: flask create-admin --email ... --password ..."""
        import click
        from lotfullpep.models.user import UserRole

        email = click.prompt("Email")
        password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
        name = click.prompt("Имя", default="Admin")
        u = User(email=email.strip().lower(), name=name.strip(), role=UserRole.admin.value)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        click.echo(f"Admin created: {u.email}")

    @app.cli.command("seed-forum")
    def seed_forum():
        """Начальные категории форума, если пусто."""
        from lotfullpep.models import Category

        if Category.query.count() > 0:
            print("Categories already exist.")
            return
        db.session.add_all(
            [
                Category(name="Общее", slug="general", description="Обсуждения", sort_order=0),
                Category(name="PEP8 и стиль", slug="pep8", description="Код-стайл", sort_order=1),
            ]
        )
        db.session.commit()
        print("Seeded categories.")


def _register_template_filters(app: Flask) -> None:
    from markupsafe import Markup

    from lotfullpep.services.markdown_render import render_markdown_safe

    @app.template_filter("markdown_safe")
    def markdown_safe_filter(text):
        return Markup(render_markdown_safe(text or ""))
