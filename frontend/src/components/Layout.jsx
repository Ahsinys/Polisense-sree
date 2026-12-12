import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth.jsx";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function onLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <>
      <header className="nav">
        <NavLink to={user ? "/expenses" : "/login"} className="brand">
          PoliSense
        </NavLink>
        <nav>
          {user ? (
            <>
              <NavLink to="/expenses">Expenses</NavLink>
              <NavLink to="/analyse">Analyse</NavLink>
              <NavLink to="/dashboard">Dashboard</NavLink>
              <NavLink to="/trends">Trends</NavLink>
              <NavLink to="/history">History</NavLink>
              {user.role === "admin" ? (
                <NavLink to="/admin/import">Import</NavLink>
              ) : null}
              {user.role === "admin" ? (
                <NavLink to="/admin/review">Review</NavLink>
              ) : null}
              <span className="who">{user.email}</span>
              <button type="button" onClick={onLogout}>
                Logout
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login">Login</NavLink>
              <NavLink to="/register">Register</NavLink>
            </>
          )}
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  );
}
