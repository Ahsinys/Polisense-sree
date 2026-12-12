import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

function formatWhen(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString();
}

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

export default function HistoryPage() {
  const { setUser } = useAuth();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [pendingId, setPendingId] = useState(null);
  const [published, setPublished] = useState([]);
  const [publishedError, setPublishedError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api("/api/analyses")
      .then((data) => {
        if (!cancelled) {
          setRows(data.analyses || []);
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
        setError(err.message || "Could not load your analyses.");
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

  useEffect(() => {
    let cancelled = false;
    api("/api/policies/public")
      .then((data) => {
        if (!cancelled) {
          setPublished(data.policies || []);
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
        setPublishedError(err.message || "Could not load published policies.");
      });
    return () => {
      cancelled = true;
    };
  }, [setUser]);

  async function onDelete(id) {
    setError("");
    setPendingId(id);
    try {
      await api(`/api/analyses/${id}`, { method: "DELETE" });
      setRows((current) => current.filter((row) => row.id !== id));
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setError(err.message || "Could not delete the analysis.");
    } finally {
      setPendingId(null);
    }
  }

  return (
    <>
    <section className="card wide">
      <h1>Past analyses</h1>
      {loading ? <p className="status">Loading your analyses…</p> : null}
      {error ? <p className="error" role="alert">{error}</p> : null}
      {loading ? null : rows.length === 0 ? (
        <p>
          You have no saved analyses yet. <Link to="/analyse">Calculate an impact</Link>
        </p>
      ) : (
        <ul className="history">
          {rows.map((row) => (
            <li key={row.id}>
              <p className="hint">{formatWhen(row.created_at)}</p>
              <p>Petrol change: <strong>{row.change_percent}%</strong></p>
              <ul className="impacts">
                <li>Transport: {formatRupees(row.transport_impact)}</li>
                <li>Food: {formatRupees(row.food_impact)}</li>
                <li>Fuel: {formatRupees(row.fuel_impact)}</li>
              </ul>
              <p className="total">Total: {formatRupees(row.total_impact)}</p>
              <p>
                Severity:{" "}
                <span className={`severity severity-${String(row.severity).toLowerCase()}`}>
                  {row.severity}
                </span>
              </p>
              <button
                type="button"
                onClick={() => onDelete(row.id)}
                disabled={pendingId === row.id}
              >
                {pendingId === row.id ? "Deleting…" : "Delete"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
    <section className="card wide">
      <h2>Published petrol changes</h2>
      <p className="hint">Approved and corrected headline readings.</p>
      {publishedError ? <p className="error" role="alert">{publishedError}</p> : null}
      {published.length === 0 ? (
        <p>No published petrol changes yet.</p>
      ) : (
        <ul className="history">
          {published.map((row) => (
            <li key={row.id}>
              <p>{row.headline_text}</p>
              <p>
                {row.direction} of <strong>{row.value}</strong>{" "}
                {row.unit === "percent" ? "percent" : "rupees per litre"}
                {" "}({row.change_percent}%)
              </p>
              <p className="hint">{row.state}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
    </>
  );
}
