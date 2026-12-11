import { describe, expect, it } from "vitest";

import { chartRows, loadDashboardResult, pieRows } from "./dashboard.js";

const SAVED = {
  id: 4,
  created_at: "2026-06-01T00:00:00Z",
  change_percent: "10.00",
  transport_impact: 300,
  food_impact: 400,
  fuel_impact: 500,
  total_impact: 1200,
  severity: "Low",
};

function requestFrom(handlers) {
  const calls = [];
  const request = async (path, options = {}) => {
    calls.push({ path, method: options.method || "GET", body: options.body });
    const key = `${options.method || "GET"} ${path}`;
    if (!Object.prototype.hasOwnProperty.call(handlers, key)) {
      const error = new Error(`The request could not be completed (404).`);
      error.status = 404;
      throw error;
    }
    const result = handlers[key];
    if (result instanceof Error) {
      throw result;
    }
    return result;
  };
  request.calls = calls;
  return request;
}

describe("dashboard result", () => {
  it("shows the latest saved analysis and does not recalculate", async () => {
    const request = requestFrom({
      "GET /api/analysis": {
        analyses: [
          { ...SAVED, id: 1, created_at: "2026-01-01T00:00:00Z", total_impact: 10, severity: "Low" },
          SAVED,
        ],
      },
    });

    const result = await loadDashboardResult(request);

    expect(result).toMatchObject({
      status: "ready",
      source: "saved",
      analysis: { transport: 300, food: 400, fuel: 500, total: 1200, severity: "Low" },
    });
    expect(request.calls.map((call) => call.path)).toEqual(["/api/analysis"]);
    expect(chartRows(result.analysis).map((row) => row.rupees)).toEqual([300, 400, 500]);
  });

  it("recalculates from saved expenses when the saved row has a percent but no impacts", async () => {
    const request = requestFrom({
      "GET /api/analysis": { analysis: { change_percent: "10.00" } },
      "GET /api/expenses": {
        expenses: { salary: "80000.00", food_cost: "20000.00", transport_cost: "10000.00", fuel_cost: "5000.00" },
      },
      "POST /api/analysis/calculate": {
        transport_impact: 300,
        food_impact: 400,
        fuel_impact: 500,
        total_impact: 1200,
        severity: "Low",
      },
    });

    const result = await loadDashboardResult(request);

    expect(request.calls[2]).toEqual({
      path: "/api/analysis/calculate",
      method: "POST",
      body: { change_percent: "10.00" },
    });
    expect(result).toMatchObject({
      status: "ready",
      source: "calculated",
      analysis: { transport: 300, food: 400, fuel: 500, total: 1200, severity: "Low" },
    });
  });

  it("asks for expenses when nothing is saved and no expenses exist", async () => {
    const request = requestFrom({
      "GET /api/analysis": { analysis: null },
      "GET /api/expenses": { expenses: null },
    });

    const result = await loadDashboardResult(request);

    expect(result).toEqual({ status: "empty", reason: "expenses" });
  });

  it("asks for an analysis when expenses exist but there is no saved percent", async () => {
    const request = requestFrom({
      "GET /api/analysis": { analysis: null },
      "GET /api/expenses": { expenses: { salary: "80000.00" } },
    });

    const result = await loadDashboardResult(request);

    expect(result).toEqual({ status: "empty", reason: "analysis" });
    expect(request.calls.some((call) => call.path === "/api/analysis/calculate")).toBe(false);
  });

  it("uses the absolute share for the pie chart", () => {
    const rows = pieRows({ transport: -300, food: 400, fuel: -500, total: -400, severity: "Medium" });
    expect(rows.map((row) => row.rupees)).toEqual([300, 400, 500]);
    expect(rows.map((row) => row.signed)).toEqual([-300, 400, -500]);
  });
});
