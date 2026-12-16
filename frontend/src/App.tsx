import { Navigate, NavLink, Outlet, Route, Routes } from "react-router-dom";
import { logout, useIsLoggedIn, useMe } from "./auth.ts";
import { ErrorMessage } from "./components.tsx";
import Dashboard from "./pages/Dashboard.tsx";
import Login from "./pages/Login.tsx";
import Profile from "./pages/Profile.tsx";
import Register from "./pages/Register.tsx";
import Users from "./pages/Users.tsx";

// Login and register: whoever is already logged in goes to the dashboard.
function PublicOnly() {
  return useIsLoggedIn() ? <Navigate to="/" replace /> : <Outlet />;
}

// Menu and content of the private pages; without a session it goes to the login.
function PrivateLayout() {
  const loggedIn = useIsLoggedIn();
  const me = useMe();
  if (!loggedIn) return <Navigate to="/login" replace />;
  return (
    <>
      <header>
        <strong>Mappetit</strong>
        <nav>
          <NavLink to="/" end>Dashboard</NavLink>
          <NavLink to="/profile">Profile</NavLink>
          {me.data?.role === "admin" && <NavLink to="/admin/users">Users</NavLink>}
        </nav>
        <span>{me.data?.username}</span>
        <button className="secondary" onClick={logout}>Log out</button>
      </header>
      <main>
        {me.data ? <Outlet /> : me.error ? <ErrorMessage error={me.error} /> : <p>Loading…</p>}
      </main>
    </>
  );
}

// Hides the admin pages from normal users; the real protection is the 403 of the API.
function AdminOnly() {
  return useMe().data?.role === "admin" ? <Outlet /> : <Navigate to="/" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<PublicOnly />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>
      <Route element={<PrivateLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/profile" element={<Profile />} />
        <Route element={<AdminOnly />}>
          <Route path="/admin/users" element={<Users />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
