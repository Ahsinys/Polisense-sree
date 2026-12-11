import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { useAuth } from "../auth.jsx";

export default function RegisterPage() {
  const { user, ready, register } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!ready) {
    return <p className="status">Loading…</p>;
  }
  if (user) {
    return <Navigate to="/expenses" replace />;
  }

  async function onSubmit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(email, password);
      navigate("/expenses", { replace: true });
    } catch (err) {
      setError(err.message || "Could not create the account.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h1>Create an account</h1>
      <form onSubmit={onSubmit}>
        <label htmlFor="email">Email</label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          aria-invalid={error.toLowerCase().includes("email") || undefined}
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          aria-invalid={error.toLowerCase().includes("password") || undefined}
        />
        <p className="hint">At least 8 characters, with a letter and a number.</p>
        {error ? (
          <p className="error" role="alert">{error}</p>
        ) : null}
        <button type="submit" disabled={busy}>
          {busy ? "Creating account…" : "Register"}
        </button>
      </form>
      <p className="aside">
        Already registered? <Link to="/login">Log in</Link>
      </p>
    </section>
  );
}
