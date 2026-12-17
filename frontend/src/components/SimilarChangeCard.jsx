const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

export function monthInWords(monthKey) {
  if (!monthKey || typeof monthKey !== "string") {
    return "";
  }
  const [yearText, monthText] = monthKey.split("-");
  const year = Number(yearText);
  const monthIndex = Number(monthText) - 1;
  if (!Number.isFinite(year) || monthIndex < 0 || monthIndex > 11) {
    return monthKey;
  }
  return `${MONTH_NAMES[monthIndex]} ${year}`;
}

export function formatSignedPercent(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  const rounded = Number(number.toFixed(2));
  return `${rounded}%`;
}

export default function SimilarChangeCard({ similar }) {
  if (!similar) {
    return null;
  }

  return (
    <div className="similar-change">
      <h2>Last similar petrol change</h2>
      {similar.found ? (
        <>
          <p>
            Month: <strong>{monthInWords(similar.month)}</strong>
          </p>
          <p>
            Petrol change:{" "}
            <strong>{formatSignedPercent(similar.petrol_change_pct)}</strong>
          </p>
          <p>
            CPI transport:{" "}
            <strong>
              {formatSignedPercent(similar.transport_cpi_change_pct)}
            </strong>
          </p>
          <p>
            CPI food:{" "}
            <strong>{formatSignedPercent(similar.food_cpi_change_pct)}</strong>
          </p>
          <p className="hint">
            This is what happened last time. It is not a forecast.
          </p>
        </>
      ) : (
        <p role="status">{similar.message}</p>
      )}
    </div>
  );
}
