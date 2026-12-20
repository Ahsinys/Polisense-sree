# Retraining the learned weights (PS-17)

PoliSense learns two numbers from data: how much the transport index and the
food index move when the petrol price moves. The calculator uses them in place
of the old fixed values (0.30 and 0.20) when the fit passes its checks. This
page explains when and how to retrain and retest them.

## When to retrain

Run it after any of these:

- you imported new petrol prices or CPI rows,
- a month of new data has arrived,
- you want a fresh set of scores for the report or the demo.

You do not have to run it for the app to use new data. The weights are refit
from the stored data, and a successful CSV import already clears the cache.
Retraining records the scores so you can see how the fit changes over time.

## Steps

1. Import the new petrol and CPI files on the **Import** page, and check that
   0 rows were rejected.
2. Retrain. Use either way:
   - In a terminal, from the `backend` folder with the virtual environment
     active:

     ```
     python scripts\retrain_weights.py
     ```

   - Or, as an admin, call `POST /api/admin/weights/retrain` (the admin page
     for this is a separate screen).
3. Read the table (see below). Each run stores two rows, one for transport and
   one for food.
4. Open Analyse, press Calculate, and check that the factors in the response
   (`transport_factor`, `food_factor`, `weight_source`) are what you expect.
5. To see earlier runs, call `GET /api/admin/weights/retrain`.

## How to read the table

| Column | Meaning |
|---|---|
| accepted | `yes` if the fit passed every rule, `no` if it was rejected |
| factor | the weight the calculator will use, or `-` when rejected |
| confidence | `strong` if the training fit explains at least half of the variation (R squared 0.5 or more), otherwise `weak` |
| n_train, n_test | month pairs used to fit, and month pairs kept back to test it |
| slope, p_value, r_squared | the fit on the training pairs |
| mae_learned, mae_fixed | average error on the test pairs using the learned weight and using the old fixed weight |
| status | `ok`, `warning`, or `failed` |

A fit is accepted only when all of these hold: at least 24 training pairs, a
slope above 0 and not above 1, a p-value below 0.05, and a lower test error
than the fixed weight. When a fit is rejected the calculator keeps using the
fixed Version 1.0 value for that target, and the reason is printed under the
table.

## What a warning means

`warning` means the new fit was accepted, but its test error is more than 10
percent higher than the previous accepted run for the same target. The test
months move forward as data arrives, so the two errors are not measured on the
same months. Treat it as a prompt to look at the data (a new price shock, a
bad import) and not as an error. The fit is still used, because it beat the
fixed weight on its own test months.

`failed` means the fit could not run at all. The reason column gives the
error, and the calculator keeps the fixed values.

## Rolling back

There is nothing to roll back. The live weights are never stored. They are
refit from the current data each time. To go back to older weights, fix or
remove the data that caused the change and retrain. Setting
`USE_LEARNED_WEIGHTS = False` in `app/config.py` switches every user back to
0.30 and 0.20.

## Limits to remember

- The history only records fits. It does not store the data behind them.
- An import that runs while a retrain is in progress can change the series
  during the fit. This is a single-user development setup, so there is no lock.
- Each server process keeps its own cache. With more than one process, a
  retrain clears the cache only in the process that handled it.
- The transport index contains motor fuel, so a strong transport fit is partly
  built in. The weights describe how the official indexes move, not what one
  household pays.
