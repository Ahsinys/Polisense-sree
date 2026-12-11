# PoliSense backend

Flask backend for PoliSense. It exposes a health check, account registration, login, and an admin CSV import for petrol prices and CPI. Expenses and petrol-price calculations are not built yet.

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

## Accounts

Send JSON with `email` and `password`.

| Method and path | What it does |
| --- | --- |
| `POST /api/register` | Creates the account, stores a bcrypt hash, and logs the user in |
| `POST /api/login` | Logs in. A wrong password uses one general error |
| `POST /api/logout` | Ends the server-side session |
| `GET /api/me` | Returns the logged-in user |

A password must be at least 8 characters and include a letter and a number. The session cookie stores a random id. The user id itself is stored in the `server_sessions` table.

## Admin import

Only a logged-in admin can call `POST /api/admin/import`. The form fields are `type` (`petrol` or `cpi`) and `file` (a `.csv` of at most 2 MB). Anyone else receives 401 when logged out and 403 when the account is not an admin.

Petrol columns are `effective_date` (`YYYY-MM-DD`) and `price_per_litre`. CPI columns are `month` (`YYYY-MM`), `transport_index`, and `food_index`. A month is stored as the first day of that month. If that date or month is already stored, the import updates that row instead of inserting a second copy. An update still counts in `saved_count`.

A file with a wrong `type`, a non-CSV name, or a missing column is rejected and nothing is written. Rows with a bad date, an empty cell, or a value that is not a positive number are skipped. The other rows are saved. The JSON body has `saved_count`, `rejected_count`, and `rejected`. Each rejected item has `row` (the line number in the file, with the header as line 1) and `reason`.

Promote an account after it has registered:

```powershell
python scripts\make_admin.py ali@example.com
```

Sample files are in `sample_data`: `petrol_prices.csv`, `cpi.csv`, and `petrol_prices_with_errors.csv`.

## Trends

A logged-in user can read the stored history. Both routes accept optional `from` and `to` query parameters. Each value is `YYYY-MM-DD` or `YYYY-MM`. A month used as `from` is the first day of that month. A month used as `to` is the last day, so the whole month is included. Both ends are inclusive. Rows come back from earliest to latest. CPI `month` is the stored date, the first day of that month.

| Method and path | JSON |
| --- | --- |
| `GET /api/trends/petrol` | `prices`: `effective_date`, `price_per_litre` |
| `GET /api/trends/cpi` | `cpi`: `month`, `transport_index`, `food_index` |

A bad date, or a `from` after `to`, returns a clear error. With no matching rows the list is empty. A signed-out caller receives 401.

## Saved analyses

A logged-in user can keep the result on screen. The server stores the date. The body supplies the petrol change percent, the three impacts, the total, and the severity (`Low`, `Medium`, or `High`).

| Method and path | What it does |
| --- | --- |
| `POST /api/analyses` | Saves one analysis for the signed-in user |
| `GET /api/analyses` | That user's analyses, newest first |
| `DELETE /api/analyses/<id>` | Deletes that user's row |

Deleting another user's id returns 404, the same as an id that does not exist. A signed-out caller receives 401.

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
- `app/passwords.py` checks password strength and hashes with bcrypt.
- `app/sessions.py` stores Flask sessions in the database.
- `app/imports.py` reads a petrol or CPI CSV and inserts or updates each valid row.
- `app/trends.py` reads petrol and CPI rows for an optional date range.
- `app/routes/` registers the health, auth, admin, trends, and analyses blueprints.
- `scripts/make_admin.py` sets an existing account's role to admin.
- `sample_data/` holds example petrol and CPI CSV files.
- `tests/conftest.py` builds the test app and client.
- `tests/test_health.py` checks `GET /api/health`.
- `tests/test_auth.py` checks registration, weak passwords, duplicate emails, and login errors.
- `tests/test_admin_import.py` checks admin import, rejected rows, and access rules.
- `tests/test_trends.py` checks petrol and CPI history, including the date range.
- `tests/test_analyses.py` checks saving an analysis, newest-first order, and delete access.
