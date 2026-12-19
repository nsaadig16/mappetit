import { Navigate, NavLink, Outlet, Route, Routes } from "react-router-dom";
import { logout, useIsLoggedIn, useMe } from "./auth.ts";
import { ErrorMessage } from "./components.tsx";
import Dashboard from "./pages/Dashboard.tsx";
import Etl from "./pages/Etl.tsx";
import Login from "./pages/Login.tsx";
import Profile from "./pages/Profile.tsx";
import RawData from "./pages/RawData.tsx";
import Register from "./pages/Register.tsx";
import Usage from "./pages/Usage.tsx";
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
          {me.data?.role === "admin" && (
            <>
              <NavLink to="/admin/users">Users</NavLink>
              <NavLink to="/admin/etl">ETL</NavLink>
              <NavLink to="/admin/usage">Usage</NavLink>
              <NavLink to="/admin/raw">Raw data</NavLink>
            </>
          )}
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
          <Route path="/admin/etl" element={<Etl />} />
          <Route path="/admin/usage" element={<Usage />} />
          <Route path="/admin/raw" element={<RawData />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
