import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

function trendPoints(prices, cpi, showCpi) {
  const byDate = new Map();
  for (const row of prices) {
    byDate.set(row.effective_date, {
      date: row.effective_date,
      petrol: Number(row.price_per_litre),
    });
  }
  if (showCpi) {
    for (const row of cpi) {
      const point = byDate.get(row.month) || { date: row.month };
      point.transport = Number(row.transport_index);
      point.food = Number(row.food_index);
      byDate.set(row.month, point);
    }
  }
  return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
}

function formatPoint(value, name) {
  const text = Number(value).toFixed(2);
  if (String(name).startsWith("Petrol")) {
    return [`${text} Rs`, name];
  }
  return [text, name];
}

export default function TrendsPage() {
  const { setUser } = useAuth();
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [showCpi, setShowCpi] = useState(false);
  const [prices, setPrices] = useState([]);
  const [cpi, setCpi] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams();
    if (from) {
      params.set("from", from);
    }
    if (to) {
      params.set("to", to);
    }
    const suffix = params.toString() ? `?${params.toString()}` : "";
    setError("");
    Promise.all([
      api(`/api/trends/petrol${suffix}`),
      api(`/api/trends/cpi${suffix}`),
    ])
      .then(([petrolBody, cpiBody]) => {
        if (cancelled) {
          return;
        }
        setPrices(petrolBody.prices || []);
        setCpi(cpiBody.cpi || []);
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err.status === 401) {
          setUser(null);
          return;
        }
        setPrices([]);
        setCpi([]);
        setError(err.message || "Could not load the trends.");
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [from, to, setUser]);

  const points = trendPoints(prices, cpi, showCpi);
  const petrolEmpty = prices.length === 0;
  const cpiEmpty = cpi.length === 0;
  const nothingToDraw = petrolEmpty && (!showCpi || cpiEmpty);

  return (
    <section className="card wide">
      <h1>Price trends</h1>
      <p className="hint">Petrol prices in rupees per litre. CPI is an index, on its own scale.</p>
      <div className="range">
        <div>
          <label htmlFor="from">From</label>
          <input
            id="from"
            type="date"
            value={from}
            onChange={(event) => {
              setLoading(true);
              setFrom(event.target.value);
            }}
          />
        </div>
        <div>
          <label htmlFor="to">To</label>
          <input
            id="to"
            type="date"
            value={to}
            onChange={(event) => {
              setLoading(true);
              setTo(event.target.value);
            }}
          />
        </div>
      </div>
      <label className="choice">
        <input
          type="checkbox"
          checked={showCpi}
          onChange={(event) => setShowCpi(event.target.checked)}
        />
        Show CPI transport and food
      </label>
      {loading ? <p className="status">Loading trends…</p> : null}
      {error ? <p className="error" role="alert">{error}</p> : null}
      {!loading && !error && nothingToDraw ? (
        <p className="status" role="status">No trend data is stored for this range.</p>
      ) : null}
      {!loading && !error && !nothingToDraw ? (
        <>
          {petrolEmpty ? (
            <p className="hint">No petrol prices are stored for this range.</p>
          ) : null}
          {showCpi && cpiEmpty ? (
            <p className="hint">No CPI data is stored for this range.</p>
          ) : null}
          <div className="chart">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fontSize: 12 }} minTickGap={16} />
                <YAxis yAxisId="petrol" domain={["auto", "auto"]} tick={{ fontSize: 12 }} width={48} />
                {showCpi ? (
                  <YAxis
                    yAxisId="cpi"
                    orientation="right"
                    domain={["auto", "auto"]}
                    tick={{ fontSize: 12 }}
                    width={48}
                  />
                ) : null}
                <Tooltip formatter={formatPoint} />
                <Legend />
                <Line
                  yAxisId="petrol"
                  type="monotone"
                  dataKey="petrol"
                  name="Petrol (Rs/L)"
                  stroke="#1f6b4a"
                  strokeWidth={2}
                  connectNulls
                  dot={{ r: 3 }}
                />
                {showCpi ? (
                  <Line
                    yAxisId="cpi"
                    type="monotone"
                    dataKey="transport"
                    name="CPI transport"
                    stroke="#2f6f8f"
                    strokeWidth={2}
                    connectNulls
                    dot={{ r: 3 }}
                  />
                ) : null}
                {showCpi ? (
                  <Line
                    yAxisId="cpi"
                    type="monotone"
                    dataKey="food"
                    name="CPI food"
                    stroke="#c4a35a"
                    strokeWidth={2}
                    connectNulls
                    dot={{ r: 3 }}
                  />
                ) : null}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </>
      ) : null}
    </section>
  );
}
