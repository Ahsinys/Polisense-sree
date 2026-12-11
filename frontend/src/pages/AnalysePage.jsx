import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

function formatRupees(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  const formatted = new Intl.NumberFormat("en-PK", {
    maximumFractionDigits: 0,
  }).format(number);
  return `${formatted} Rs`;
}

export default function AnalysePage() {
  const { setUser } = useAuth();
  const [mode, setMode] = useState("percent");
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  async function onSubmit(event) {
    event.preventDefault();
    setError("");
    setResult(null);
    setBusy(true);
    try {
      const petrol = await api("/api/petrol-change", {
        method: "POST",
        body: { mode, value: value.trim() },
      });
      const impact = await api("/api/analysis/calculate", {
        method: "POST",
        body: { change_percent: petrol.change_percent },
      });
      setResult({
        changePercent: petrol.change_percent,
        transport: impact.transport_impact,
        food: impact.food_impact,
        fuel: impact.fuel_impact,
        total: impact.total_impact,
        severity: impact.severity,
      });
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setError(err.message || "Could not calculate the impact.");
    } finally {
      setBusy(false);
    }
  }

  const chartData = result
    ? [
        { name: "Transport", rupees: result.transport },
        { name: "Food", rupees: result.food },
        { name: "Fuel", rupees: result.fuel },
      ]
    : [];

  return (
    <section className="card wide">
      <h1>Petrol price change</h1>
      <form onSubmit={onSubmit}>
        <fieldset>
          <legend>How is the change given?</legend>
          <label className="choice">
            <input
              type="radio"
              name="mode"
              value="percent"
              checked={mode === "percent"}
              onChange={() => setMode("percent")}
            />
            Percent
          </label>
          <label className="choice">
            <input
              type="radio"
              name="mode"
              value="rupees"
              checked={mode === "rupees"}
              onChange={() => setMode("rupees")}
            />
            Rupees per litre
          </label>
        </fieldset>
        <label htmlFor="value">
          {mode === "percent" ? "Change in percent" : "Change in rupees per litre"}
        </label>
        <input
          id="value"
          name="value"
          inputMode="decimal"
          placeholder={mode === "percent" ? "10 or -10" : "20 or -20"}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          aria-invalid={error ? true : undefined}
        />
        <p className="hint">A negative number is a price decrease.</p>
        {error ? (
          <p className="error" role="alert">{error}</p>
        ) : null}
        <button type="submit" disabled={busy}>
          {busy ? "Calculating…" : "Calculate impact"}
        </button>
      </form>

      {result ? (
        <div className="results">
          <p>
            Price change: <strong>{result.changePercent}%</strong>
          </p>
          <ul className="impacts">
            <li>Transport: {formatRupees(result.transport)}</li>
            <li>Food: {formatRupees(result.food)}</li>
            <li>Fuel: {formatRupees(result.fuel)}</li>
          </ul>
          <p className="total">Total: {formatRupees(result.total)}</p>
          <p>
            Severity:{" "}
            <span className={`severity severity-${String(result.severity).toLowerCase()}`}>
              {result.severity}
            </span>
          </p>
          <div className="chart">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip formatter={(amount) => formatRupees(amount)} />
                <Bar dataKey="rupees" fill="#1f6b4a" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      ) : null}
    </section>
  );
}
