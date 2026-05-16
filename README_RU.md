# LotfullPep

Веб‑приложение на **Flask 3**: проверка **PEP8** (pycodestyle), **форум** с Markdown, регистрация и роли (user / moderator / admin). Приоритет — **безопасность**: CSRF, CSP + nonce для скриптов, **Flask‑Talisman** (HSTS/HTTPS в production), rate limiting, блокировка входа, шифрование сохранённых сниппетов (**Fernet**), аудит, аватары с проверкой типа и размера.

## Требования

- Python **3.11+**

## Установка

```bash
cd "d:\LotfullPep website development on flask"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Создайте каталог `instance` (создаётся автоматически при первом запуске) и при необходимости задайте переменные окружения (см. ниже).

Инициализация форума (категории по умолчанию):

```bash
set FLASK_APP=wsgi:app
flask seed-forum
```

Создание администратора:

```bash
flask create-admin
```

Запуск:

```bash
flask run
```

Откройте в браузере адрес, который выведет Flask (обычно http://127.0.0.1:5000/). Главная страница — проверка PEP8.

## Переменные окружения

| Переменная | Описание |
|------------|----------|
| `SECRET_KEY` | Секрет Flask (сессии, CSRF). В production **обязателен**. |
| `ENCRYPTION_KEY` | Ключ **Fernet** (результат `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`). В production **обязателен** для расшифровки истории проверок. В development без ключа используется ephemeral‑ключ (данные не переживут перезапуск). |
| `DATABASE_URL` | SQLAlchemy URI. По умолчанию SQLite в `instance/lotfullpep.db`. Для PostgreSQL: `postgresql+psycopg://user:pass@host:5432/dbname` |
| `LOTFULLPEP_INSTANCE` | Каталог для SQLite (если не задан `DATABASE_URL`), песочницы PEP8 и `audit.log`. |
| `FLASK_CONFIG` | `development` (по умолчанию), `testing`, `production`. |
| `RATELIMIT_STORAGE_URI` | Например `redis://localhost:6379` для нескольких воркеров; по умолчанию `memory://`. |

### Production

```bash
set FLASK_CONFIG=production
set SECRET_KEY=...
set DATABASE_URL=postgresql+psycopg://...
set ENCRYPTION_KEY=...
flask run --host=0.0.0.0
```

Включены **принудительный HTTPS**, **HSTS** и флаги **Secure** для cookie сессии (см. `lotfullpep/config.py`).

## Миграции (опционально)

Таблицы создаются при старте через `db.create_all()`. Для Alembic/Flask‑Migrate:

```bash
flask db init
flask db migrate -m "initial"
flask db upgrade
```

## Тесты

```bash
pytest
```

## Двухфакторная аутентификация (заглушка)

В модели `User` есть поля `totp_enabled` и `totp_secret_encrypted` под будущую реализацию TOTP для админов и модераторов.

## Лицензия

Учебный/демонстрационный проект — используйте и дорабатывайте по своим правилам.
