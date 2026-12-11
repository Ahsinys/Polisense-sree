/** Choose the figures for the results dashboard.

A saved analysis from the backend is shown as it is. If that row is missing
its rupee impacts but still has a percent, the impacts are recalculated with
POST /api/analysis/calculate, which reads the saved expenses. No expenses,
or no analysis at all, is an empty dashboard.
*/

export async function loadDashboardResult(request) {
  const saved = pickLatestAnalysis(await readSaved(request));
  if (hasImpacts(saved)) {
    return { status: "ready", source: "saved", analysis: normalizeAnalysis(saved) };
  }

  let expensesPayload = null;
  try {
    expensesPayload = await request("/api/expenses");
  } catch (error) {
    if (error.status !== 404) {
      throw error;
    }
  }
  const expenses = expensesPayload && expensesPayload.expenses;
  if (!expenses) {
    return { status: "empty", reason: "expenses" };
  }

  const changePercent = saved ? saved.change_percent : null;
  if (changePercent === null || changePercent === undefined || changePercent === "") {
    return { status: "empty", reason: "analysis" };
  }

  try {
    const impact = await request("/api/analysis/calculate", {
      method: "POST",
      body: { change_percent: changePercent },
    });
    return {
      status: "ready",
      source: "calculated",
      analysis: normalizeAnalysis(impact),
    };
  } catch (error) {
    if (error.status === 400 && /expenses/i.test(error.message || "")) {
      return { status: "empty", reason: "expenses" };
    }
    throw error;
  }
}

async function readSaved(request) {
  try {
    return await request("/api/analysis");
  } catch (error) {
    if (error.status !== 404) {
      throw error;
    }
  }
  try {
    return await request("/api/analyses");
  } catch (error) {
    if (error.status === 404) {
      return null;
    }
    throw error;
  }
}

export function pickLatestAnalysis(payload) {
  if (!payload) {
    return null;
  }
  if (Array.isArray(payload)) {
    return newest(payload);
  }
  if (Array.isArray(payload.analyses)) {
    return newest(payload.analyses);
  }
  if (payload.analysis) {
    return payload.analysis;
  }
  if (payload.latest) {
    return payload.latest;
  }
  if (hasImpacts(payload) || hasChangePercent(payload)) {
    return payload;
  }
  return null;
}

export function chartRows(analysis) {
  return [
    { name: "Transport", rupees: analysis.transport, fill: "#1f6b4a" },
    { name: "Food", rupees: analysis.food, fill: "#c4a35a" },
    { name: "Fuel", rupees: analysis.fuel, fill: "#2f6f8f" },
  ];
}

export function pieRows(analysis) {
  return chartRows(analysis).map((row) => ({
    ...row,
    rupees: Math.abs(row.rupees),
    signed: row.rupees,
  }));
}

function newest(rows) {
  const list = rows.filter((row) => row && typeof row === "object");
  if (list.length === 0) {
    return null;
  }
  return list.reduce((best, row) => (rank(row) >= rank(best) ? row : best));
}

function rank(row) {
  const time = Date.parse(row.created_at);
  const id = Number(row.id);
  return (Number.isFinite(time) ? time : 0) * 1000000 + (Number.isFinite(id) ? id : 0);
}

function hasChangePercent(row) {
  return row.change_percent !== null && row.change_percent !== undefined && row.change_percent !== "";
}

function hasImpacts(row) {
  if (!row || typeof row !== "object") {
    return false;
  }
  return (
    numeric(row.transport_impact) !== null
    && numeric(row.food_impact) !== null
    && numeric(row.fuel_impact) !== null
    && numeric(row.total_impact) !== null
    && typeof row.severity === "string"
    && row.severity.trim() !== ""
  );
}

export function normalizeAnalysis(row) {
  return {
    transport: numeric(row.transport_impact),
    food: numeric(row.food_impact),
    fuel: numeric(row.fuel_impact),
    total: numeric(row.total_impact),
    severity: String(row.severity),
    changePercent: row.change_percent ?? null,
  };
}

function numeric(value) {
  if (typeof value === "number" && Number.isFinite(value)) {
    return value;
  }
  if (typeof value === "string" && value.trim() !== "" && Number.isFinite(Number(value))) {
    return Number(value);
  }
  return null;
}
