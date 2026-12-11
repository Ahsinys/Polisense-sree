/** Turn the What If slider into the percent sent to /api/analysis/calculate. */

export const SLIDER_DEBOUNCE_MS = 150;

export function signedChangePercent(sliderValue, direction) {
  const amount = Number(sliderValue);
  if (!Number.isFinite(amount)) {
    return null;
  }
  const magnitude = Math.round(amount);
  if (magnitude < 0 || magnitude > 50) {
    return null;
  }
  if (direction !== "increase" && direction !== "decrease") {
    return null;
  }
  if (magnitude === 0 || direction === "increase") {
    return magnitude;
  }
  return -magnitude;
}

export function calculateRequest(sliderValue, direction) {
  const changePercent = signedChangePercent(sliderValue, direction);
  if (changePercent === null) {
    throw new Error("Choose a percent from 0 to 50.");
  }
  return { change_percent: changePercent };
}

export function impactResult(changePercent, impact) {
  return {
    changePercent,
    transport: impact.transport_impact,
    food: impact.food_impact,
    fuel: impact.fuel_impact,
    total: impact.total_impact,
    severity: impact.severity,
  };
}
