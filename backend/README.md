# PoliSense backend

Flask backend for PoliSense. It exposes a health check, account registration, login, monthly expenses, a manual petrol price change, and the rupee impact of that change. Saving an analysis is not built yet.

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

## Expenses

A logged-in user sends `salary`, `food_cost`, `transport_cost`, and `fuel_cost`. Each value must be a positive number. `PUT /api/expenses` creates that user's row or updates it. `GET /api/expenses` returns the same user's saved values, including after they log in again. Both routes answer 401 when nobody is logged in.

## Petrol price change

`POST /api/petrol-change` requires login. The JSON body has `mode` (`percent` or `rupees`) and `value`. The response `change_percent` is the change in percent: `10.00` means a 10% rise and `-10.00` means a 10% fall. Zero is rejected.

In `rupees` mode, `value` is rupees per litre. It is converted with the latest stored petrol price: `change_percent = value / latest_price_per_litre * 100`. If no price is stored, the route returns an error.

Seed one sample price, 250.00 Rs/litre on 2026-01-01, so the route can be tried before the CSV import exists:

```powershell
python scripts\seed_petrol_price.py
```

A logged-in request with `{"mode": "rupees", "value": 25}` then returns a 10% change.

## Rupee impact

`POST /api/analysis/calculate` requires login and a saved expense row. The JSON body is `change_percent`, where `10` means a 10% rise and `-10` means a 10% fall. The route reads that user's transport, food, and fuel costs and the fixed weights in `app/settings.py`. It returns `transport_impact`, `food_impact`, `fuel_impact`, and `total_impact` in whole rupees, plus a `severity` of Low, Medium, or High. Nothing is saved. If the user has no expenses, the route returns an error.

Severity is `abs(total impact) / salary`, compared with the limits in `app/settings.py`. A share exactly on a limit gets the higher label. With the current placeholders, below 2% of salary is Low, from 2% up to but not including 5% is Medium, and from 5% upward is High. The 10% limit sits inside High: a share exactly on it is High, because High is the top label.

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
- `app/petrol.py` converts a rupee-per-litre change into a percent.
- `app/calculator.py` turns a percent change and the user's costs into whole-rupee impacts.
- `app/severity.py` labels that impact Low, Medium, or High from its share of salary.
- `app/routes/` registers the health, auth, expenses, petrol, and analysis blueprints.
- `scripts/seed_petrol_price.py` inserts one sample petrol price into the development database.
- `tests/conftest.py` builds the test app and client.
- `tests/test_health.py` checks `GET /api/health`.
- `tests/test_auth.py` checks registration, weak passwords, duplicate emails, and login errors.
- `tests/test_expenses.py` checks monthly expense values, validation, and per-user access.
- `tests/test_petrol_change.py` checks percent mode, rupees mode, and rejected values.
- `tests/test_analysis.py` checks the rupee-impact formulas, including a price fall.
- `tests/test_severity.py` checks Low, Medium, and High, including each limit boundary.
