import { useRef, useState } from "react";

import { ApiError } from "../api.js";
import { useAuth } from "../auth.jsx";

async function postImport(type, file) {
  const form = new FormData();
  form.append("type", type);
  form.append("file", file);
  const response = await fetch("/api/admin/import", {
    method: "POST",
    credentials: "include",
    body: form,
  });

  let data = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    const message =
      data && typeof data.error === "string"
        ? data.error
        : `The request could not be completed (${response.status}).`;
    throw new ApiError(message, response.status);
  }
  return data ?? {};
}

export default function ImportPage() {
  const { user, setUser } = useAuth();
  const fileRef = useRef(null);
  const [type, setType] = useState("petrol");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  if (user.role !== "admin") {
    return (
      <section className="card">
        <h1>Admins only</h1>
        <p>This page is for admin accounts.</p>
      </section>
    );
  }

  async function onSubmit(event) {
    event.preventDefault();
    setError("");
    setResult(null);
    const file = fileRef.current && fileRef.current.files && fileRef.current.files[0];
    if (!file) {
      setError("A CSV file is required.");
      return;
    }
    setBusy(true);
    try {
      const body = await postImport(type, file);
      setResult(body);
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        return;
      }
      setError(err.message || "Could not import the file.");
    } finally {
      setBusy(false);
    }
  }

  const rejected = result && Array.isArray(result.rejected) ? result.rejected : [];

  return (
    <section className="card wide">
      <h1>Import data</h1>
      <p className="hint">Upload a .csv of petrol prices or CPI indexes. The file can be up to 2 MB.</p>
      <form onSubmit={onSubmit}>
        <label htmlFor="import-type">Type</label>
        <select
          id="import-type"
          value={type}
          onChange={(event) => setType(event.target.value)}
        >
          <option value="petrol">Petrol prices</option>
          <option value="cpi">CPI</option>
        </select>
        <label htmlFor="import-file">CSV file</label>
        <input id="import-file" ref={fileRef} type="file" accept=".csv,text/csv" />
        {error ? <p className="error" role="alert">{error}</p> : null}
        <button type="submit" disabled={busy}>
          {busy ? "Uploading…" : "Upload"}
        </button>
      </form>

      {result ? (
        <div className="results">
          <p>Saved: <strong>{result.saved_count}</strong></p>
          <p>Rejected: <strong>{result.rejected_count}</strong></p>
          {rejected.length === 0 ? (
            <p className="hint">No rows were rejected.</p>
          ) : (
            <div className="table-wrap">
              <table className="rejected">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {rejected.map((item) => (
                    <tr key={item.row}>
                      <td>{item.row}</td>
                      <td>{item.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
