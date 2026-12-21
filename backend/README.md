# PoliSense backend

Flask backend for PoliSense. It exposes a health check, account registration, login, monthly expenses, a manual petrol price change, the rupee impact of that change (with a severity label), saved analyses, petrol and CPI trends, and an admin CSV import for petrol prices and CPI.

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
python -m spacy download en_core_web_sm
```

The second command installs spaCy's small English model, `en_core_web_sm`. Headline reading needs that model. If it is missing, `POST /api/headline` returns an error and the manual petrol form still works.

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

## Headline

`POST /api/headline` requires login. The JSON body is `{"headline": "..."}` only. Salary and expense figures are not read. An empty headline, or one longer than 500 characters, is rejected. Nothing is saved.

The reader uses spaCy (`en_core_web_sm`, loaded once at startup) and regular expressions. A clear petrol or fuel headline returns `status` `ok`, plus `fuel`, `direction` (`increase` or `decrease`), a positive `value`, `unit` (`rupees_per_litre` or `percent`), `effective_date` (or null), `confidence`, and `message`. An unclear headline, including diesel, LPG, CNG, electricity, tax, a proposal, or conflicting amounts, returns `status` `unclear` and no number.

When `status` is `ok` and `unit` is `rupees_per_litre`, `change_percent` is `value / latest price × 100`, with the sign taken from the direction. The latest price is the `petrol_prices` row with the newest `effective_date`, and the newest `id` if two rows share that date. The headline's own date is not used to choose the row. A percent headline already states `change_percent`, so no stored price is used. If no price is stored for a rupee headline, the reading is still returned and `change_percent` is null.

## Policy review

`POST /api/policies` requires login. The body is `headline_text`, `direction` (`increase` or `decrease`), a positive `value`, `unit` (`rupees_per_litre` or `percent`), `change_percent` (positive for an increase, negative for a decrease), and an optional `effective_date` (`YYYY-MM-DD`). The row is stored as `Pending`. A state or reviewer sent by the client is ignored.

`GET /api/admin/policies?state=Pending` and the approve, correct, and reject routes are admin only. They use the same check as CSV import: 401 when logged out, 403 when the account is not an admin. Only a `Pending` row can be reviewed. Approve, correct, and reject store `reviewer_id` and `reviewed_at`. Correct replaces `direction`, `value`, and `unit`, sets the state to `Corrected`, and stores a new `change_percent` (a percent is the signed value; rupees use the latest stored petrol price).

`GET /api/policies/public` requires login and returns `Approved` and `Corrected` rows, newest first. `Pending` and `Rejected` are not included.

## Rupee impact

`POST /api/analysis/calculate` requires login and a saved expense row. The JSON body is `change_percent`, where `10` means a 10% rise and `-10` means a 10% fall. The route reads that user's transport, food, and fuel costs and the fixed weights in `app/settings.py`. It returns `transport_impact`, `food_impact`, `fuel_impact`, and `total_impact` in whole rupees, plus a `severity` of Low, Medium, or High. Nothing is saved. If the user has no expenses, the route returns an error.

Severity is `abs(total impact) / salary`, compared with the limits in `app/settings.py`. A share exactly on a limit gets the higher label. With the current placeholders, below 2% of salary is Low, from 2% up to but not including 5% is Medium, and from 5% upward is High. The 10% limit sits inside High: a share exactly on it is High, because High is the top label.

## Admin import

Only a logged-in admin can call `POST /api/admin/import`. The form fields are `type` (`petrol` or `cpi`) and `file` (a `.csv` of at most 2 MB). Anyone else receives 401 when logged out and 403 when the account is not an admin.

Petrol columns are `effective_date` (`YYYY-MM-DD`) and `price_per_litre`. CPI columns are `month` (`YYYY-MM`), `transport_index`, and `food_index`. A month is stored as the first day of that month. If that date or month is already stored, the import updates that row instead of inserting a second copy. An update still counts in `saved_count`.

A file with a wrong `type`, a non-CSV name, or a missing column is rejected and nothing is written. Rows with a bad date, an empty cell, or a value that is not a positive number are skipped. The other rows are saved. The JSON body has `saved_count`, `rejected_count`, and `rejected`. Each rejected item has `row` (the line number in the file, with the header as line 1) and `reason`.

Promote an account after it has registered:

```powershell
python scripts\make_admin.py ali@example.com
```

Sample files are in `sample_data`: `petrol_prices.csv`, `cpi.csv`, and `petrol_prices_with_errors.csv`.

## Retraining the learned weights

`POST /api/admin/weights/retrain` refits the transport and food weights from the stored petrol prices and CPI, stores one row per target in `weight_retrain_runs`, and clears the weight cache so the next Calculate uses the new fit. `GET /api/admin/weights/retrain` lists the runs, newest first (`?limit=` up to 100). Both routes are admin only: 401 when logged out, 403 for a normal account. A new accepted fit whose holdout error is more than 10 percent above the previous accepted run is stored with status `warning`. It is still used, because it already beat the fixed weight on its own holdout. A successful CSV import also clears the cache.

From the backend folder you can run the same routine without the browser:

```
python scripts\retrain_weights.py
```

See `docs/retraining.md` in the project root for the steps.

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

- `requirements.txt` pins Flask, Flask-SQLAlchemy, psycopg2-binary, bcrypt, python-dotenv, pytest, and spaCy. Install `en_core_web_sm` with `python -m spacy download en_core_web_sm`.
- `.env.example` lists `APP_ENV`, `SECRET_KEY`, `FLASK_APP`, and `DATABASE_URL`.
- `app/__init__.py` is the `create_app` factory.
- `app/config.py` holds DevelopmentConfig, ProductionConfig, and TestingConfig.
- `app/models.py` holds User, Expense, Analysis, PetrolPrice, CpiData, and PolicyRecord.
- `app/settings.py` holds the transport, food, and severity constants. Those numbers are placeholders and are to be tuned.
- `app/passwords.py` checks password strength and hashes with bcrypt.
- `app/sessions.py` stores Flask sessions in the database.
- `app/imports.py` reads a petrol or CPI CSV and inserts or updates each valid row.
- `app/trends.py` reads petrol and CPI rows for an optional date range.
- `app/petrol.py` converts a rupee-per-litre change into a percent.
- `app/nlp/extractor.py` reads a petrol change from a headline. It does not touch the database.
- `app/calculator.py` turns a percent change and the user's costs into whole-rupee impacts.
- `app/severity.py` labels that impact Low, Medium, or High from its share of salary.
- `app/routes/` registers the health, auth, expenses, headline, petrol, analysis, admin, trends, and analyses blueprints.
- `scripts/make_admin.py` sets an existing account's role to admin.
- `scripts/retrain_weights.py` retrains the learned weights from the development database and prints the scores.
- `app/retrain.py` runs one retraining and stores its history.
- `scripts/seed_petrol_price.py` inserts one sample petrol price into the development database.
- `sample_data/` holds example petrol and CPI CSV files.
- `tests/conftest.py` builds the test app and client.
- `tests/test_health.py` checks `GET /api/health`.
- `tests/test_auth.py` checks registration, weak passwords, duplicate emails, and login errors.
- `tests/test_admin_import.py` checks admin import, rejected rows, and access rules.
- `tests/test_trends.py` checks petrol and CPI history, including the date range.
- `tests/test_analyses.py` checks saving an analysis, newest-first order, and delete access.
- `tests/test_expenses.py` checks monthly expense values, validation, and per-user access.
- `tests/test_petrol_change.py` checks percent mode, rupees mode, and rejected values.
- `tests/test_headline.py` checks headline rules, unclear cases, and `tests/data/headlines.csv`.
- `tests/test_policy_review.py` checks who may submit and review a policy, and which states are public.
- `tests/test_analysis.py` checks the rupee-impact formulas, including a price fall.
- `tests/test_severity.py` checks Low, Medium, and High, including each limit boundary.
