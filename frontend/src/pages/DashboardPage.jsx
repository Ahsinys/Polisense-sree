import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { chartRows, loadDashboardResult, pieRows } from "../dashboard.js";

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

export default function DashboardPage() {
  const { setUser } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [view, setView] = useState(null);
  const [chart, setChart] = useState("bar");

  useEffect(() => {
    let cancelled = false;
    loadDashboardResult(api)
      .then((result) => {
        if (!cancelled) {
          setView(result);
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
        setError(err.message || "Could not load the dashboard.");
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

  if (loading) {
    return <p className="status">Loading your results…</p>;
  }
  if (error) {
    return <p className="error" role="alert">{error}</p>;
  }
  if (!view || view.status === "empty") {
    const reason = view && view.reason;
    const message = reason === "analysis"
      ? "There is no analysis to show yet. Save your monthly expenses, then calculate an impact."
      : "Save your monthly expenses before a result can be shown.";
    return (
      <section className="card">
        <h1>Results</h1>
        <p>{message}</p>
        <p>
          <Link to="/expenses">Enter expenses</Link>
        </p>
      </section>
    );
  }

  const analysis = view.analysis;
  const bars = chartRows(analysis);
  const slices = pieRows(analysis);
  const pieIsEmpty = slices.every((row) => row.rupees === 0);

  return (
    <section className="card wide">
      <h1>Results</h1>
      <p className="hint">
        {view.source === "saved"
          ? "Latest saved result."
          : "Calculated from your saved expenses."}
      </p>
      <ul className="impacts">
        {bars.map((row) => (
          <li key={row.name}>{row.name}: {formatRupees(row.rupees)}</li>
        ))}
      </ul>
      <p className="total">Total: {formatRupees(analysis.total)}</p>
      <p>
        Severity:{" "}
        <span className={`severity severity-${analysis.severity.toLowerCase()}`}>
          {analysis.severity}
        </span>
      </p>
      <div className="toggle" role="group" aria-label="Chart type">
        <button type="button" aria-pressed={chart === "bar"} onClick={() => setChart("bar")}>
          Bar chart
        </button>
        <button type="button" aria-pressed={chart === "pie"} onClick={() => setChart("pie")}>
          Pie chart
        </button>
      </div>
      <div className="chart">
        {chart === "bar" ? (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={bars} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis
                domain={[
                  (dataMin) => Math.min(0, dataMin),
                  (dataMax) => Math.max(0, dataMax),
                ]}
              />
              <Tooltip formatter={(amount) => formatRupees(amount)} />
              <Bar dataKey="rupees">
                {bars.map((row) => (
                  <Cell key={row.name} fill={row.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : null}
        {chart === "pie" && pieIsEmpty ? (
          <p className="hint">Each impact is 0 Rs, so there is nothing to split.</p>
        ) : null}
        {chart === "pie" && !pieIsEmpty ? (
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={slices} dataKey="rupees" nameKey="name" cx="50%" cy="50%" outerRadius={90}>
                {slices.map((row) => (
                  <Cell key={row.name} fill={row.fill} />
                ))}
              </Pie>
              <Tooltip formatter={(amount, name) => {
                const row = slices.find((item) => item.name === name);
                return formatRupees(row ? row.signed : amount);
              }} />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        ) : null}
      </div>
    </section>
  );
}
