import { useEffect, useState } from "react";

import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

const UNIT_LABEL = {
  rupees_per_litre: "rupees per litre",
  percent: "percent",
};

function PolicyLines({ row }) {
  return (
    <>
      <p>{row.headline_text}</p>
      <p>Direction: <strong>{row.direction}</strong></p>
      <p>Value: <strong>{row.value}</strong></p>
      <p>Unit: <strong>{UNIT_LABEL[row.unit] || row.unit}</strong></p>
      <p>Percent: <strong>{row.change_percent}%</strong></p>
      {row.effective_date ? <p>Effective date: <strong>{row.effective_date}</strong></p> : null}
    </>
  );
}

export default function ReviewPage() {
  const { user, setUser } = useAuth();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [direction, setDirection] = useState("increase");
  const [value, setValue] = useState("");
  const [unit, setUnit] = useState("rupees_per_litre");

  async function load() {
    const data = await api("/api/admin/policies?state=Pending");
    setRows(data.policies || []);
  }

  useEffect(() => {
    if (user.role !== "admin") {
      setLoading(false);
      return undefined;
    }
    let cancelled = false;
    load()
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err.status === 401) {
          setUser(null);
          return;
        }
        setError(err.message || "Could not load policies.");
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [setUser, user.role]);

  if (user.role !== "admin") {
    return (
      <section className="card">
        <h1>Admins only</h1>
        <p>This page is for admin accounts.</p>
      </section>
    );
  }

  async function refreshAfter(id, action) {
    setError("");
    setBusyId(id);
    try {
      await action();
      setEditingId(null);
      await load();
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setError(err.message || "Could not update the policy.");
    } finally {
      setBusyId(null);
    }
  }

  function startEdit(row) {
    setEditingId(row.id);
    setDirection(row.direction);
    setValue(String(row.value));
    setUnit(row.unit);
    setError("");
  }

  if (loading) {
    return <p className="status">Loading policies…</p>;
  }

  return (
    <section className="card wide">
      <h1>Review policies</h1>
      <p className="hint">Pending headline readings. Approve, correct, or reject each one.</p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {rows.length === 0 ? (
        <p>No policies are waiting for review.</p>
      ) : (
        <ul className="history">
          {rows.map((row) => (
            <li key={row.id}>
              <PolicyLines row={row} />
              <div className="reading-actions">
                <button
                  type="button"
                  disabled={busyId === row.id}
                  onClick={() => refreshAfter(row.id, () => api(
                    `/api/admin/policies/${row.id}/approve`,
                    { method: "POST" },
                  ))}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={busyId === row.id}
                  onClick={() => startEdit(row)}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={busyId === row.id}
                  onClick={() => refreshAfter(row.id, () => api(
                    `/api/admin/policies/${row.id}/reject`,
                    { method: "POST" },
                  ))}
                >
                  Reject
                </button>
              </div>
              {editingId === row.id ? (
                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    refreshAfter(row.id, () => api(
                      `/api/admin/policies/${row.id}/correct`,
                      {
                        method: "POST",
                        body: { direction, value, unit },
                      },
                    ));
                  }}
                >
                  <label htmlFor={`direction-${row.id}`}>Direction</label>
                  <select
                    id={`direction-${row.id}`}
                    value={direction}
                    onChange={(event) => setDirection(event.target.value)}
                  >
                    <option value="increase">Increase</option>
                    <option value="decrease">Decrease</option>
                  </select>
                  <label htmlFor={`value-${row.id}`}>Value</label>
                  <input
                    id={`value-${row.id}`}
                    value={value}
                    onChange={(event) => setValue(event.target.value)}
                  />
                  <label htmlFor={`unit-${row.id}`}>Unit</label>
                  <select
                    id={`unit-${row.id}`}
                    value={unit}
                    onChange={(event) => setUnit(event.target.value)}
                  >
                    <option value="rupees_per_litre">Rupees per litre</option>
                    <option value="percent">Percent</option>
                  </select>
                  <button type="submit" disabled={busyId === row.id}>Save correction</button>
                </form>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
