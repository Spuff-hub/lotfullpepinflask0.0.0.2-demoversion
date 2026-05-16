# LotfullPep

Web application on **Flask 3**: **PEP8** validation (pycodestyle), **forum** with Markdown, registration and roles (user / moderator / admin). Priority is **security**: CSRF, CSP + nonce for scripts, **Flask‑Talisman** (HSTS/HTTPS in production), rate limiting, login blocking, encryption of saved snippets (**Fernet**), auditing, avatars with type and size verification.

## Requirements

- Python **3.11+**

## Installation

```bash
cd "d:\LotfullPep website development on flask"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Create the `instance` directory (created automatically on first run) and set the environment variables if necessary (see below).

 Initializing the forum (default categories):

```bash
set FLASK_APP=wsgi:app
flask seed-forum
```

Creating an administrator:

```bash
flask create-admin
```

Running:

```bash
flask run
```

Open the browser address that Flask will display (usually http://127.0.0.1:5000/). The home page is a test