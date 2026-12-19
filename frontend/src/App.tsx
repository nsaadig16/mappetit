import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigationType } from "react-router-dom";
import { logout, useIsLoggedIn, useMe } from "./auth.ts";
import { ErrorBoundary, ErrorMessage, Skeleton } from "./components.tsx";
import { Icon, Logo } from "./icons.tsx";
import { ADMIN, EXPLORE, INSIGHTS, type MenuLink } from "./navigation.ts";
import Login from "./pages/Login.tsx";
import Register from "./pages/Register.tsx";

// Each page is downloaded the first time it is opened, so the web starts faster.
const Home = lazy(() => import("./pages/Home.tsx"));
const MapPage = lazy(() => import("./pages/MapPage.tsx"));
const Recipes = lazy(() => import("./pages/Recipes.tsx"));
const Recipe = lazy(() => import("./pages/Recipe.tsx"));
const Profile = lazy(() => import("./pages/Profile.tsx"));
const Population = lazy(() => import("./pages/insights/Population.tsx"));
const Size = lazy(() => import("./pages/insights/Size.tsx"));
const Ingredients = lazy(() => import("./pages/insights/Ingredients.tsx"));
const Categories = lazy(() => import("./pages/insights/Categories.tsx"));
const Similarity = lazy(() => import("./pages/insights/Similarity.tsx"));
const Neighbours = lazy(() => import("./pages/insights/Neighbours.tsx"));
const Seafood = lazy(() => import("./pages/insights/Seafood.tsx"));
const Users = lazy(() => import("./pages/admin/Users.tsx"));
const Etl = lazy(() => import("./pages/admin/Etl.tsx"));
const Usage = lazy(() => import("./pages/admin/Usage.tsx"));
const RawData = lazy(() => import("./pages/admin/RawData.tsx"));

// Login and register: whoever is already logged in goes to the home page.
function PublicOnly() {
  return useIsLoggedIn() ? <Navigate to="/" replace /> : <Outlet />;
}

function MenuGroup({ title, links }: { title: string; links: MenuLink[] }) {
  return (
    <div className="menu-group">
      <h2>{title}</h2>
      {links.map((l) => <NavLink key={l.to} to={l.to} end={l.to === "/"}><Icon name={l.icon} />{l.label}</NavLink>)}
    </div>
  );
}

// Menu and content of the private pages; without a session it goes to the login.
function PrivateLayout() {
  const loggedIn = useIsLoggedIn();
  const me = useMe();
  const { pathname } = useLocation();
  const navigation = useNavigationType();
  const [menuOpen, setMenuOpen] = useState(false);
  // A new page starts at the top; going back keeps the position that the browser restores.
  useEffect(() => {
    setMenuOpen(false);
    if (navigation !== "POP") scrollTo(0, 0);
  }, [pathname, navigation]);

  if (!loggedIn) return <Navigate to="/login" replace />;
  return (
    <div className="layout">
      <a className="skip" href="#content">Skip to the content</a>
      <header className="sidebar">
        <NavLink className="brand" to="/"><Logo /></NavLink>
        <button className="menu-button" aria-expanded={menuOpen} aria-controls="menu" onClick={() => setMenuOpen(!menuOpen)}><Icon name="menu" />Menu</button>
        <div id="menu" className={menuOpen ? "open" : undefined}>
          <nav aria-label="Main">
            <MenuGroup title="Explore" links={EXPLORE} />
            <MenuGroup title="Analysis" links={INSIGHTS} />
            {me.data?.role === "admin" && <MenuGroup title="Admin" links={ADMIN} />}
          </nav>
          <div className="account">
            <NavLink to="/profile"><span className="avatar" aria-hidden="true">{me.data?.username[0]}</span><span>{me.data?.username ?? "Profile"}</span></NavLink>
            <button aria-label="Log out" title="Log out" onClick={logout}><Icon name="logout" /></button>
          </div>
        </div>
      </header>
      <main id="content" tabIndex={-1}>
        {me.data ? (
          <ErrorBoundary key={pathname}><Suspense fallback={<Skeleton height={480} />}><Outlet /></Suspense></ErrorBoundary>
        ) : me.error ? <ErrorMessage error={me.error} /> : <Skeleton height={480} />}
        <p className="credits">Recipes and photos: <a href="https://www.themealdb.com" target="_blank" rel="noreferrer">TheMealDB</a> · Countries: <a href="https://restcountries.com" target="_blank" rel="noreferrer">REST Countries</a> · Map: Natural Earth</p>
      </main>
    </div>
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
        <Route path="/" element={<Home />} />
        <Route path="/map" element={<MapPage />} />
        <Route path="/recipes" element={<Recipes />} />
        <Route path="/recipes/:id" element={<Recipe />} />
        <Route path="/insights/population" element={<Population />} />
        <Route path="/insights/size" element={<Size />} />
        <Route path="/insights/ingredients" element={<Ingredients />} />
        <Route path="/insights/categories" element={<Categories />} />
        <Route path="/insights/similarity" element={<Similarity />} />
        <Route path="/insights/neighbours" element={<Neighbours />} />
        <Route path="/insights/seafood" element={<Seafood />} />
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
