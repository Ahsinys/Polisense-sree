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

  if (loading) {
    return <p className="status">Loading your analyses…</p>;
  }

  return (
    <section className="card wide">
      <h1>Past analyses</h1>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {rows.length === 0 ? (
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
  );
}
