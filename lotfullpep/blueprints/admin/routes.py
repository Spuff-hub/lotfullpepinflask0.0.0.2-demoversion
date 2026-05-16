"""Простая админка: категории форума, пользователи, блокировка, роли."""
from __future__ import annotations

from functools import wraps

from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from lotfullpep.blueprints.admin import bp
from lotfullpep.blueprints.admin.forms import CategoryAdminForm, UserRoleForm
from lotfullpep.extensions import db
from lotfullpep.models import Category, User
from lotfullpep.models.user import UserRole


def admin_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


@bp.route("/")
@login_required
@admin_required
def dashboard():
    users = User.query.order_by(User.id.desc()).limit(50).all()
    cats = Category.query.order_by(Category.sort_order.asc()).all()
    return render_template("admin/dashboard.html", users=users, categories=cats)


@bp.route("/users/<int:user_id>/block", methods=["POST"])
@login_required
@admin_required
def toggle_block(user_id: int):
    u = User.query.get_or_404(user_id)
    if u.id == current_user.id:
        flash("Нельзя заблокировать самого себя.", "warning")
        return redirect(url_for("admin.dashboard"))
    u.is_blocked = not u.is_blocked
    db.session.commit()
    flash("Статус блокировки обновлён.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.route("/users/<int:user_id>/role", methods=["GET", "POST"])
@login_required
@admin_required
def set_role(user_id: int):
    u = User.query.get_or_404(user_id)
    form = UserRoleForm(role=u.role)
    if form.validate_on_submit():
        u.role = form.role.data
        db.session.commit()
        flash("Роль обновлена.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/user_role.html", form=form, user=u)


@bp.route("/categories/new", methods=["GET", "POST"])
@login_required
@admin_required
def category_new():
    form = CategoryAdminForm()
    if form.validate_on_submit():
        c = Category(
            name=form.name.data.strip(),
            slug=form.slug.data.strip().lower(),
            description=(form.description.data or "").strip() or None,
        )
        db.session.add(c)
        db.session.commit()
        flash("Категория создана.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/category_form.html", form=form, title="Новая категория")


@bp.route("/categories/<int:cat_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def category_edit(cat_id: int):
    c = Category.query.get_or_404(cat_id)
    form = CategoryAdminForm(obj=c)
    if form.validate_on_submit():
        c.name = form.name.data.strip()
        c.slug = form.slug.data.strip().lower()
        c.description = (form.description.data or "").strip() or None
        db.session.commit()
        flash("Категория обновлена.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/category_form.html", form=form, title="Редактирование категории")
