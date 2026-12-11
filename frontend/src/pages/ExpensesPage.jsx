import { useEffect, useState } from "react";

import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

const FIELDS = [
  ["salary", "Monthly salary (Rs)"],
  ["food_cost", "Food (Rs)"],
  ["transport_cost", "Transport (Rs)"],
  ["fuel_cost", "Fuel (Rs)"],
];

const EMPTY = {
  salary: "",
  food_cost: "",
  transport_cost: "",
  fuel_cost: "",
};

function fieldMessage(error, field) {
  if (!error || !error.startsWith(`${field} `)) {
    return "";
  }
  return error;
}

export default function ExpensesPage() {
  const { setUser } = useAuth();
  const [values, setValues] = useState(EMPTY);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api("/api/expenses")
      .then((data) => {
        if (cancelled) {
          return;
        }
        if (data.expenses) {
          setValues({
            salary: data.expenses.salary ?? "",
            food_cost: data.expenses.food_cost ?? "",
            transport_cost: data.expenses.transport_cost ?? "",
            fuel_cost: data.expenses.fuel_cost ?? "",
          });
        }
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err.status === 401) {
          setUser(null);
          return;
        }
        setError(err.message || "Could not load expenses.");
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [setUser]);

  function onChange(field, value) {
    setValues((current) => ({ ...current, [field]: value }));
    setSaved(false);
  }

  async function onSubmit(event) {
    event.preventDefault();
    setError("");
    setSaved(false);
    setBusy(true);
    try {
      const data = await api("/api/expenses", {
        method: "PUT",
        body: {
          salary: values.salary.trim(),
          food_cost: values.food_cost.trim(),
          transport_cost: values.transport_cost.trim(),
          fuel_cost: values.fuel_cost.trim(),
        },
      });
      if (data.expenses) {
        setValues({
          salary: data.expenses.salary,
          food_cost: data.expenses.food_cost,
          transport_cost: data.expenses.transport_cost,
          fuel_cost: data.expenses.fuel_cost,
        });
      }
      setSaved(true);
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setError(err.message || "Could not save expenses.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <p className="status">Loading expenses…</p>;
  }

  const generalError = error && !FIELDS.some(([field]) => fieldMessage(error, field))
    ? error
    : "";

  return (
    <section className="card">
      <h1>Monthly expenses</h1>
      <p className="hint">Enter your usual monthly amounts in rupees.</p>
      <form onSubmit={onSubmit}>
        {FIELDS.map(([field, label]) => {
          const message = fieldMessage(error, field);
          return (
            <div key={field}>
              <label htmlFor={field}>{label}</label>
              <input
                id={field}
                name={field}
                inputMode="decimal"
                value={values[field]}
                onChange={(event) => onChange(field, event.target.value)}
                aria-invalid={message ? true : undefined}
                aria-describedby={message ? `${field}-error` : undefined}
              />
              {message ? (
                <p id={`${field}-error`} className="error" role="alert">{message}</p>
              ) : null}
            </div>
          );
        })}
        {generalError ? (
          <p className="error" role="alert">{generalError}</p>
        ) : null}
        {saved ? <p className="ok" role="status">Expenses saved.</p> : null}
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save expenses"}
        </button>
      </form>
    </section>
  );
}
