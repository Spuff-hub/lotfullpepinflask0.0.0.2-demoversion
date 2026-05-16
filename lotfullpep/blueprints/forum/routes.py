"""Маршруты форума: категории, темы, сообщения, поиск, превью Markdown."""
from __future__ import annotations

from datetime import datetime, timedelta

from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import validate_csrf
from sqlalchemy import or_
from werkzeug.exceptions import BadRequest

from lotfullpep.blueprints.forum import bp
from lotfullpep.blueprints.forum.forms import PostForm, SearchForm, ThreadForm
from lotfullpep.extensions import db
from lotfullpep.models import Category, CheckHistory, Post, Thread, User
from lotfullpep.services.markdown_render import render_markdown_safe
from lotfullpep.utils import escape_sql_like


def _can_moderate() -> bool:
    return current_user.is_authenticated and current_user.is_moderator


def _can_delete(post: Post) -> bool:
    if not current_user.is_authenticated:
        return False
    if current_user.is_moderator:
        return True
    if post.author_id != current_user.id:
        return False
    return datetime.utcnow() - post.created_at <= timedelta(minutes=15)


def _edit_window_ok(post: Post) -> bool:
    if not current_user.is_authenticated:
        return False
    if current_user.is_moderator:
        return True
    if post.author_id != current_user.id:
        return False
    return datetime.utcnow() - post.created_at <= timedelta(minutes=15)


@bp.route("/")
def categories():
    cats = Category.query.order_by(Category.sort_order.asc(), Category.id.asc()).all()
    return render_template("forum/categories.html", categories=cats)


@bp.route("/c/<slug>")
def category_threads(slug: str):
    cat = Category.query.filter_by(slug=slug).first_or_404()
    page = request.args.get("page", 1, type=int)
    q = Thread.query.filter_by(category_id=cat.id).order_by(Thread.last_post_at.desc())
    pagination = q.paginate(page=page, per_page=20)
    return render_template("forum/threads.html", category=cat, pagination=pagination)


@bp.route("/c/<slug>/new", methods=["GET", "POST"])
@login_required
def new_thread(slug: str):
    cat = Category.query.filter_by(slug=slug).first_or_404()
    form = ThreadForm()
    if form.validate_on_submit():
        t = Thread(
            category_id=cat.id,
            author_id=current_user.id,
            title=form.title.data.strip(),
        )
        db.session.add(t)
        db.session.flush()
        p = Post(thread_id=t.id, author_id=current_user.id, body=form.body.data.strip())
        db.session.add(p)
        t.last_post_at = datetime.utcnow()
        db.session.commit()
        flash("Тема создана.", "success")
        return redirect(url_for("forum.thread_view", thread_id=t.id))
    return render_template("forum/new_thread.html", form=form, category=cat)


@bp.route("/t/<int:thread_id>")
def thread_view(thread_id: int):
    thread = Thread.query.get_or_404(thread_id)
    thread.view_count = (thread.view_count or 0) + 1
    db.session.commit()
    page = request.args.get("page", 1, type=int)
    posts = (
        Post.query.filter_by(thread_id=thread.id)
        .order_by(Post.created_at.asc())
        .paginate(page=page, per_page=25)
    )
    form = PostForm()
    return render_template("forum/thread.html", thread=thread, posts=posts, form=form)


@bp.route("/t/<int:thread_id>/reply", methods=["POST"])
@login_required
def reply(thread_id: int):
    thread = Thread.query.get_or_404(thread_id)
    if thread.is_closed and not _can_moderate():
        flash("Тема закрыта.", "warning")
        return redirect(url_for("forum.thread_view", thread_id=thread.id))
    form = PostForm()
    if form.validate_on_submit():
        p = Post(thread_id=thread.id, author_id=current_user.id, body=form.body.data.strip())
        db.session.add(p)
        thread.last_post_at = datetime.utcnow()
        db.session.commit()
        flash("Ответ добавлен.", "success")
    return redirect(url_for("forum.thread_view", thread_id=thread.id))


@bp.route("/p/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id: int):
    post = Post.query.get_or_404(post_id)
    if not _edit_window_ok(post):
        abort(403)
    form = PostForm(obj=post)
    if form.validate_on_submit():
        post.body = form.body.data.strip()
        post.edited_at = datetime.utcnow()
        db.session.commit()
        flash("Сообщение обновлено.", "success")
        return redirect(url_for("forum.thread_view", thread_id=post.thread_id))
    return render_template("forum/edit_post.html", form=form, post=post)


@bp.route("/p/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id: int):
    post = Post.query.get_or_404(post_id)
    if not _can_delete(post):
        abort(403)
    tid = post.thread_id
    db.session.delete(post)
    db.session.commit()
    flash("Сообщение удалено.", "info")
    return redirect(url_for("forum.thread_view", thread_id=tid))


@bp.route("/t/<int:thread_id>/toggle_close", methods=["POST"])
@login_required
def toggle_close(thread_id: int):
    if not _can_moderate():
        abort(403)
    t = Thread.query.get_or_404(thread_id)
    t.is_closed = not t.is_closed
    db.session.commit()
    flash("Статус темы изменён.", "success")
    return redirect(url_for("forum.thread_view", thread_id=t.id))


@bp.route("/search")
def search():
    form = SearchForm(formdata=request.args)
    q = (form.q.data or "").strip()
    threads = []
    pagination = None
    if q:
        safe = escape_sql_like(q)
        pat = f"%{safe}%"
        subq = (
            db.session.query(Post.thread_id)
            .filter(Post.body.like(pat, escape="\\"))
            .distinct()
            .subquery()
        )
        query = Thread.query.filter(
            or_(Thread.title.like(pat, escape="\\"), Thread.id.in_(subq))
        ).order_by(Thread.last_post_at.desc())
        page = request.args.get("page", 1, type=int)
        pagination = query.paginate(page=page, per_page=20)
        threads = pagination.items
    return render_template("forum/search.html", form=form, threads=threads, pagination=pagination)


@bp.route("/preview", methods=["POST"])
def preview_md():
    """AJAX-превью Markdown: CSRF через заголовок X-CSRFToken."""
    token = request.headers.get("X-CSRFToken")
    if not token:
        raise BadRequest("Missing CSRF token")
    validate_csrf(token)
    data = request.get_json(silent=True) or {}
    text = (data.get("body") or "")[:20000]
    html = render_markdown_safe(text)
    return jsonify({"html": html})


@bp.route("/u/<int:user_id>")
def public_profile(user_id: int):
    user = User.query.get_or_404(user_id)
    post_count = Post.query.filter_by(author_id=user.id).count()
    checks = []
    if user.privacy_show_checks:
        import json as _json

        rows = (
            CheckHistory.query.filter_by(user_id=user.id)
            .order_by(CheckHistory.created_at.desc())
            .limit(5)
            .all()
        )
        for r in rows:
            viol = _json.loads(r.result_json)
            checks.append({"id": r.id, "created_at": r.created_at, "issues": len(viol)})
    return render_template(
        "forum/profile_public.html",
        user=user,
        post_count=post_count,
        checks_meta=checks,
    )
