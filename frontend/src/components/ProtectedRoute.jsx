import { Navigate } from "react-router-dom";

import { useAuth } from "../auth.jsx";

export default function ProtectedRoute({ children }) {
  const { user, ready, loadError } = useAuth();

  if (!ready) {
    return <p className="status">Checking your session…</p>;
  }
  if (loadError) {
    return <p className="error" role="alert">{loadError}</p>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return children;
}
