import { useEffect, useRef, useState } from "react";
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
import {
  SLIDER_DEBOUNCE_MS,
  calculateRequest,
  impactResult,
  signedChangePercent,
} from "../whatIf.js";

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
  const [slider, setSlider] = useState(0);
  const [direction, setDirection] = useState("increase");
  const [sliderLive, setSliderLive] = useState(false);
  const [sliderBusy, setSliderBusy] = useState(false);
  const [sliderError, setSliderError] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState("");
  const requestId = useRef(0);

  useEffect(() => {
    if (!sliderLive) {
      return undefined;
    }
    const id = requestId.current + 1;
    requestId.current = id;
    const timer = setTimeout(async () => {
      setSliderBusy(true);
      try {
        const body = calculateRequest(slider, direction);
        const impact = await api("/api/analysis/calculate", {
          method: "POST",
          body,
        });
        if (id !== requestId.current) {
          return;
        }
        setResult(impactResult(body.change_percent, impact));
        setSaved(false);
        setSaveError("");
        setSliderError("");
        setError("");
      } catch (err) {
        if (id !== requestId.current) {
          return;
        }
        if (err.status === 401) {
          setUser(null);
          return;
        }
        setSliderError(err.message || "Could not calculate the impact.");
      } finally {
        if (id === requestId.current) {
          setSliderBusy(false);
        }
      }
    }, SLIDER_DEBOUNCE_MS);

    return () => clearTimeout(timer);
  }, [slider, direction, sliderLive, setUser]);

  async function onSubmit(event) {
    event.preventDefault();
    setError("");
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
      setResult(impactResult(petrol.change_percent, impact));
      setSaved(false);
      setSaveError("");
      setSliderError("");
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

  async function onSave() {
    if (!result) {
      return;
    }
    setSaveError("");
    setSaved(false);
    setSaving(true);
    try {
      await api("/api/analyses", {
        method: "POST",
        body: {
          change_percent: result.changePercent,
          transport_impact: result.transport,
          food_impact: result.food,
          fuel_impact: result.fuel,
          total_impact: result.total,
          severity: result.severity,
        },
      });
      setSaved(true);
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setSaveError(err.message || "Could not save the analysis.");
    } finally {
      setSaving(false);
    }
  }

  const signed = signedChangePercent(slider, direction);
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

      <div className="what-if">
        <h2>What if</h2>
        <div className="toggle" role="group" aria-label="Increase or decrease">
          <button
            type="button"
            aria-pressed={direction === "increase"}
            onClick={() => {
              setSliderLive(true);
              setDirection("increase");
            }}
          >
            Increase
          </button>
          <button
            type="button"
            aria-pressed={direction === "decrease"}
            onClick={() => {
              setSliderLive(true);
              setDirection("decrease");
            }}
          >
            Decrease
          </button>
        </div>
        <label htmlFor="what-if-slider">
          Price change: {signed}%
        </label>
        <input
          id="what-if-slider"
          type="range"
          min="0"
          max="50"
          step="1"
          value={slider}
          onChange={(event) => {
            setSliderLive(true);
            setSlider(Number(event.target.value));
          }}
        />
        <p className="hint">From 0% to 50%. The figures use the same calculation as the button above.</p>
        {sliderBusy ? <p className="status">Updating…</p> : null}
        {sliderError ? (
          <p className="error" role="alert">{sliderError}</p>
        ) : null}
      </div>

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
          <button type="button" onClick={onSave} disabled={saving}>
            {saving ? "Saving…" : "Save this analysis"}
          </button>
          {saved ? <p className="ok" role="status">Analysis saved.</p> : null}
          {saveError ? <p className="error" role="alert">{saveError}</p> : null}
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
