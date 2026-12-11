# PoliSense backend

Flask skeleton for PoliSense. It exposes a health check and defines the database models. Accounts, expenses, and petrol-price calculations are not built yet.

Python 3.9 or newer is required. These steps use Python 3.10 on Windows. Run them from this `backend` folder.

## 1. Create and activate a virtual environment

PowerShell:

```powershell
cd C:\Users\Ahsin\Downloads\Polisense-sree\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell refuses to run the activate script, allow it for this window only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

Command Prompt:

```cmd
cd C:\Users\Ahsin\Downloads\Polisense-sree\backend
python -m venv venv
venv\Scripts\activate.bat
```

The prompt shows `(venv)` when the environment is active.

## 2. Install the pinned libraries

```powershell
python -m pip install -r requirements.txt
```

## 3. Create the environment file

PowerShell:

```powershell
Copy-Item .env.example .env
```

Command Prompt:

```cmd
copy .env.example .env
```

`APP_ENV` chooses the configuration:

| APP_ENV | Database |
| --- | --- |
| `development` | SQLite file `polisense_dev.db` in this folder |
| `production` | PostgreSQL URL in `DATABASE_URL` |
| `testing` | In-memory SQLite, used by pytest |

A variable already set in the terminal takes priority over `.env`.

## 4. Run the app

With the virtual environment active:

```powershell
flask --app app:create_app --debug run
```

The API listens on http://127.0.0.1:5000 . The health check is http://127.0.0.1:5000/api/health and returns:

```json
{"status": "ok"}
```

Stop the server with Ctrl+C.

## 5. Run the test

From this folder, with the virtual environment active. The server can stay stopped.

```powershell
python -m pytest
```

## Layout

- `requirements.txt` pins Flask, Flask-SQLAlchemy, psycopg2-binary, bcrypt, python-dotenv, and pytest.
- `.env.example` lists `APP_ENV`, `SECRET_KEY`, `FLASK_APP`, and `DATABASE_URL`.
- `app/__init__.py` is the `create_app` factory.
- `app/config.py` holds DevelopmentConfig, ProductionConfig, and TestingConfig.
- `app/models.py` holds User, Expense, Analysis, PetrolPrice, and CpiData.
- `app/settings.py` holds the transport, food, and severity constants. Those numbers are placeholders and are to be tuned.
- `app/routes/` registers the health blueprint.
- `tests/conftest.py` builds the test app and client.
- `tests/test_health.py` checks `GET /api/health`.

bcrypt is installed so a later login feature can hash passwords. This skeleton only defines the `password_hash` column.
