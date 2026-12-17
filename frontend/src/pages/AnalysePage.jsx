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
import SimilarChangeCard from "../components/SimilarChangeCard.jsx";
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

const UNIT_LABEL = {
  rupees_per_litre: "rupees per litre",
  percent: "percent",
};

export default function AnalysePage() {
  const { setUser } = useAuth();
  const [mode, setMode] = useState("percent");
  const [value, setValue] = useState("");
  const [headline, setHeadline] = useState("");
  const [extracting, setExtracting] = useState(false);
  const [extractError, setExtractError] = useState("");
  const [reading, setReading] = useState(null);
  const [filled, setFilled] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitMessage, setSubmitMessage] = useState("");
  const [submitError, setSubmitError] = useState("");
  const headlineRef = useRef(null);
  const beforeFill = useRef({ mode: "percent", value: "" });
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
  const [similar, setSimilar] = useState(null);
  const requestId = useRef(0);

  async function loadSimilar(changePercent) {
    try {
      const body = await api("/api/analysis/similar", {
        method: "POST",
        body: { change_percent: changePercent },
      });
      setSimilar(body);
    } catch {
      setSimilar(null);
    }
  }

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
        try {
          const similarBody = await api("/api/analysis/similar", {
            method: "POST",
            body: { change_percent: body.change_percent },
          });
          if (id !== requestId.current) {
            return;
          }
          setSimilar(similarBody);
        } catch {
          if (id !== requestId.current) {
            return;
          }
          setSimilar(null);
        }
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

  async function onExtract(event) {
    event.preventDefault();
    setExtractError("");
    setReading(null);
    setFilled(false);
    setExtracting(true);
    try {
      const body = await api("/api/headline", {
        method: "POST",
        body: { headline: headline.trim() },
      });
      setReading(body);
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setExtractError(err.message || "Could not read the headline.");
    } finally {
      setExtracting(false);
    }
  }

  function onConfirm() {
    if (!reading || reading.change_percent == null) {
      return;
    }
    beforeFill.current = { mode, value };
    setMode("percent");
    setValue(String(reading.change_percent));
    setFilled(true);
  }

  function onEdit() {
    if (filled) {
      setMode(beforeFill.current.mode);
      setValue(beforeFill.current.value);
      setFilled(false);
    }
    setReading(null);
    setExtractError("");
    setSubmitMessage("");
    setSubmitError("");
    if (headlineRef.current) {
      headlineRef.current.focus();
    }
  }

  async function onSubmitReview() {
    if (!reading || !filled || reading.change_percent == null) {
      return;
    }
    setSubmitError("");
    setSubmitMessage("");
    setSubmitting(true);
    try {
      await api("/api/policies", {
        method: "POST",
        body: {
          headline_text: headline.trim(),
          direction: reading.direction,
          value: reading.value,
          unit: reading.unit,
          change_percent: reading.change_percent,
          effective_date: reading.effective_date,
        },
      });
      setSubmitMessage("Submitted for review.");
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setSubmitError(err.message || "Could not submit the reading.");
    } finally {
      setSubmitting(false);
    }
  }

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
      await loadSimilar(petrol.change_percent);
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
      <form onSubmit={onExtract}>
        <label htmlFor="headline">News headline</label>
        <textarea
          id="headline"
          ref={headlineRef}
          className="headline"
          maxLength={500}
          rows={3}
          value={headline}
          onChange={(event) => {
            setHeadline(event.target.value);
            setReading(null);
            setExtractError("");
            setSubmitMessage("");
            setSubmitError("");
          }}
          placeholder="Paste a petrol price headline"
        />
        {extractError ? (
          <p className="error" role="alert">{extractError}</p>
        ) : null}
        <button type="submit" disabled={extracting || headline.trim() === ""}>
          {extracting ? "Extracting…" : "Extract"}
        </button>
      </form>

      {reading && reading.status === "unclear" ? (
        <p className="error" role="status">{reading.message}</p>
      ) : null}

      {reading && reading.status === "ok" ? (
        <div className="reading">
          <p>Direction: <strong>{reading.direction}</strong></p>
          <p>Value: <strong>{reading.value}</strong></p>
          <p>Unit: <strong>{UNIT_LABEL[reading.unit] || reading.unit}</strong></p>
          <p>
            Percent:{" "}
            <strong>
              {reading.change_percent == null ? "not available" : `${reading.change_percent}%`}
            </strong>
          </p>
          {reading.effective_date ? (
            <p>Effective date: <strong>{reading.effective_date}</strong></p>
          ) : null}
          <p className="hint">{reading.message}</p>
          {reading.price_note ? <p className="hint">{reading.price_note}</p> : null}
          {filled ? (
            <p className="ok" role="status">The percent field shows this change. You can still edit it.</p>
          ) : null}
          {submitMessage ? <p className="ok" role="status">{submitMessage}</p> : null}
          {submitError ? <p className="error" role="alert">{submitError}</p> : null}
          <div className="reading-actions">
            {reading.change_percent != null ? (
              <button type="button" onClick={onConfirm}>Confirm</button>
            ) : null}
            {filled ? (
              <button type="button" onClick={onSubmitReview} disabled={submitting}>
                {submitting ? "Submitting…" : "Submit for review"}
              </button>
            ) : null}
            <button type="button" className="secondary" onClick={onEdit}>Edit</button>
          </div>
        </div>
      ) : null}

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
          <SimilarChangeCard similar={similar} />
        </div>
      ) : null}
    </section>
  );
}
