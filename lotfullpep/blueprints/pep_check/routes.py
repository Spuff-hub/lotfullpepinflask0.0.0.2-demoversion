"""
Проверка PEP8: главная страница, POST проверки, история (с расшифровкой для владельца/админа).

Анонимы: капча + rate limit. Авторизованные: сохранение истории с шифрованием кода.
"""
from __future__ import annotations

import json
import random
from dataclasses import asdict
from pathlib import Path

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from lotfullpep.blueprints.pep_check import bp
from lotfullpep.blueprints.pep_check.forms import PepCheckForm
from lotfullpep.extensions import db, limiter
from lotfullpep.models import CheckHistory
from lotfullpep.services.audit_log import audit_request
from lotfullpep.services.encryption import build_fernet_from_env
from lotfullpep.services.pep_runner import run_pycodestyle


def _vault():
    allow_ephemeral = bool(current_app.debug and not current_app.config.get("ENCRYPTION_KEY"))
    return build_fernet_from_env(current_app.config.get("ENCRYPTION_KEY"), allow_ephemeral=allow_ephemeral)


def _ensure_captcha() -> str:
    a = random.randint(1, 9)
    b = random.randint(1, 9)
    session["pep_captcha_sum"] = a + b
    session["pep_captcha_question"] = f"{a} + {b}"
    return session["pep_captcha_question"]


def _pep_rate() -> str:
    if request.method != "POST":
        return "2000 per minute"
    if current_user.is_authenticated:
        return "60 per minute"
    return "5 per minute"


@bp.route("/", methods=["GET", "POST"])
@limiter.limit(_pep_rate)
def index():
    form = PepCheckForm()
    question = None
    result = None
    violations = []
    runner_error = None

    if not current_user.is_authenticated:
        question = session.get("pep_captcha_question") or _ensure_captcha()

    if form.validate_on_submit():
        # Проверка капчи для анонимов
        if not current_user.is_authenticated:
            expected = session.get("pep_captcha_sum")
            try:
                ok = int(form.captcha_answer.data) == int(expected)
            except (TypeError, ValueError):
                ok = False
            if not ok:
                flash("Неверный ответ капчи.", "danger")
                question = _ensure_captcha()
                return render_template(
                    "pep_check/index.html",
                    form=form,
                    result=None,
                    violations=[],
                    captcha_question=question,
                    runner_error=None,
                )

        code = (form.code.data or "").strip()
        sandbox = Path(current_app.config["LOTFULLPEP_INSTANCE"]) / current_app.config["SANDBOX_SUBDIR"]
        pr = run_pycodestyle(code, sandbox_root=sandbox, timeout_sec=25)

        if pr.error:
            # pycodestyle не работает — показываем ошибку
            runner_error = pr.error
            flash(f"Ошибка проверки: {pr.error}", "danger")
        else:
            violations = pr.violations
            result = {"violations": [asdict(v) for v in violations], "raw": pr.raw_output}

            if current_user.is_authenticated:
                vault = _vault()
                enc = vault.encrypt(code)
                row = CheckHistory(
                    user_id=current_user.id,
                    encrypted_code=enc,
                    result_json=json.dumps(result["violations"], ensure_ascii=False),
                )
                db.session.add(row)
                db.session.commit()
                flash("Проверка сохранена в истории.", "info")

        if not current_user.is_authenticated:
            question = _ensure_captcha()

    elif not current_user.is_authenticated:
        question = session.get("pep_captcha_question") or _ensure_captcha()

    return render_template(
        "pep_check/index.html",
        form=form,
        result=result,
        violations=violations,
        captcha_question=question,
        runner_error=runner_error,
    )


@bp.route("/history")
@login_required
def history_list():
    rows = (
        CheckHistory.query.filter_by(user_id=current_user.id)
        .order_by(CheckHistory.created_at.desc())
        .limit(100)
        .all()
    )
    return render_template("pep_check/history.html", rows=rows)


@bp.route("/history/<int:check_id>")
@login_required
def history_detail(check_id: int):
    row = CheckHistory.query.get_or_404(check_id)
    if row.user_id != current_user.id and not current_user.is_admin:
        flash("Нет доступа.", "danger")
        return redirect(url_for("pep_check.history_list"))
    vault = _vault()
    code = vault.decrypt(row.encrypted_code)
    audit_request("encrypted_code_access", request, user_id=current_user.id, check_id=check_id, owner_id=row.user_id)
    violations = json.loads(row.result_json)
    return render_template(
        "pep_check/history_detail.html",
        row=row,
        code=code,
        violations=violations,
    )
