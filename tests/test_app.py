import re

import pytest
from cryptography.fernet import Fernet

from lotfullpep import create_app
from lotfullpep.extensions import db
from lotfullpep.models import Category, CheckHistory, Post, Thread, User


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        "testing",
        ENCRYPTION_KEY=Fernet.generate_key().decode(),
        LOTFULLPEP_INSTANCE=str(tmp_path),
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def _csrf(html: bytes) -> str:
    m = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert m, "csrf token not found"
    return m.group(1).decode("utf-8")


def test_register_and_login(client, app):
    rv = client.get("/auth/register")
    token = _csrf(rv.data)
    rv = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "email": "u1@example.com",
            "name": "User One",
            "password": "supersecret10",
            "password2": "supersecret10",
            "submit": "Зарегистрироваться",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    with app.app_context():
        assert User.query.filter_by(email="u1@example.com").first() is not None

    rv = client.get("/auth/login")
    token = _csrf(rv.data)
    rv = client.post(
        "/auth/login",
        data={
            "csrf_token": token,
            "email": "u1@example.com",
            "password": "supersecret10",
            "submit": "Войти",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    assert 'href="/auth/profile"' in rv.get_data(as_text=True)


def test_pep8_check_logged_in(client, app):
    with app.app_context():
        u = User(email="pep@example.com", name="Pep", role="user")
        u.set_password("password12345")
        db.session.add(u)
        db.session.commit()
    rv = client.get("/auth/login")
    token = _csrf(rv.data)
    client.post(
        "/auth/login",
        data={"csrf_token": token, "email": "pep@example.com", "password": "password12345", "submit": "Войти"},
        follow_redirects=True,
    )
    rv = client.get("/")
    token = _csrf(rv.data)
    code = "import os\n"  # часто даёт нарушение PEP8
    rv = client.post(
        "/",
        data={"csrf_token": token, "code": code, "submit": "Проверить"},
        follow_redirects=True,
    )
    assert rv.status_code == 200
    with app.app_context():
        u = User.query.filter_by(email="pep@example.com").first()
        assert CheckHistory.query.filter_by(user_id=u.id).count() >= 1


def test_encrypted_history_access(client, app):
    with app.app_context():
        a = User(email="a@example.com", name="A", role="user")
        a.set_password("password12345")
        b = User(email="b@example.com", name="B", role="user")
        b.set_password("password12345")
        db.session.add_all([a, b])
        db.session.commit()
        from lotfullpep.services.encryption import build_fernet_from_env

        vault = build_fernet_from_env(app.config["ENCRYPTION_KEY"], allow_ephemeral=False)
        row = CheckHistory(user_id=a.id, encrypted_code=vault.encrypt("x=1\n"), result_json="[]")
        db.session.add(row)
        db.session.commit()
        check_id = row.id

    def login(email):
        r = client.get("/auth/login")
        t = _csrf(r.data)
        client.post("/auth/login", data={"csrf_token": t, "email": email, "password": "password12345", "submit": "Войти"}, follow_redirects=True)

    login("a@example.com")
    rv = client.get(f"/history/{check_id}", follow_redirects=True)
    assert rv.status_code == 200
    assert "x=1" in rv.get_data(as_text=True)

    client.get("/auth/logout", follow_redirects=True)
    login("b@example.com")
    rv = client.get(f"/history/{check_id}", follow_redirects=True)
    assert "Нет доступа" in rv.get_data(as_text=True)


def test_forum_new_thread(client, app):
    with app.app_context():
        u = User(email="f@example.com", name="Forum", role="user")
        u.set_password("password12345")
        db.session.add(u)
        db.session.add(Category(name="General", slug="general", description="x", sort_order=0))
        db.session.commit()

    rv = client.get("/auth/login")
    token = _csrf(rv.data)
    client.post(
        "/auth/login",
        data={"csrf_token": token, "email": "f@example.com", "password": "password12345", "submit": "Войти"},
        follow_redirects=True,
    )
    rv = client.get("/forum/c/general/new")
    token = _csrf(rv.data)
    rv = client.post(
        "/forum/c/general/new",
        data={
            "csrf_token": token,
            "title": "Hello",
            "body": "This is **bold** text",
            "submit": "Создать тему",
        },
        follow_redirects=True,
    )
    assert rv.status_code == 200
    with app.app_context():
        assert Thread.query.count() == 1
        assert Post.query.count() == 1


def test_markdown_filter_escapes_xss(app):
    from lotfullpep.services.markdown_render import render_markdown_safe

    html = render_markdown_safe("<script>alert(1)</script>")
    assert "<script>" not in html.lower()


def test_pep8_anonymous_requires_captcha(client, app):
    rv = client.get("/")
    token = _csrf(rv.data)
    rv = client.post(
        "/",
        data={
            "csrf_token": token,
            "code": "a=1\n",
            "captcha_answer": "999999",
            "submit": "Проверить",
        },
        follow_redirects=True,
    )
    assert "Неверный ответ капчи" in rv.get_data(as_text=True)


def test_health_about(client):
    rv = client.get("/about")
    assert rv.status_code == 200
