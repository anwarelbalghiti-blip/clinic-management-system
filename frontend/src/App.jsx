import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import ErrorBoundary from "./components/ErrorBoundary";
import Sidebar from "./components/Sidebar";
import Topbar from "./components/Topbar";
import ChatWidget from "./components/ChatWidget";
import Assistant from "./pages/Assistant";
import Consultations from "./pages/Consultations";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import LocationBureaux from "./pages/LocationBureaux";
import Medecins from "./pages/Medecins";
import Patients from "./pages/Patients";
import Receptionnistes from "./pages/Receptionnistes";
import RendezVous from "./pages/RendezVous";
import Salles from "./pages/Salles";

const SESSION_KEY = "clinique_account";

const pageRoutes = {
  Dashboard: "/dashboard",
  Patients: "/patients",
  Medecins: "/medecins",
  Receptionnistes: "/receptionnistes",
  "Rendez-vous": "/rendez-vous",
  Salles: "/salles",
  Planning: "/planning",
  Consultations: "/consultations",
  "Location bureaux": "/location-bureaux",
  Assistant: "/assistant",
};

const routePages = Object.fromEntries(Object.entries(pageRoutes).map(([page, path]) => [path, page]));

function readStoredAccount() {
  if (window.location.pathname === "/" || window.location.pathname === "/login") {
    localStorage.removeItem(SESSION_KEY);
    return null;
  }

  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
  } catch {
    localStorage.removeItem(SESSION_KEY);
    return null;
  }
}

function routeFor(page) {
  return pageRoutes[page] || "/dashboard";
}

function pageFor(pathname) {
  return routePages[pathname] || "Dashboard";
}

function AppShell({ account, activePage, setActivePage, onLogout, children }) {
  const navigate = useNavigate();

  return (
    <div className="app-shell">
      <Sidebar account={account} activePage={activePage} setActivePage={setActivePage} />
      <section className="main-area">
        <Topbar
          account={account}
          activePage={activePage}
          setActivePage={setActivePage}
          onBack={() => navigate(-1)}
          onRefresh={() => window.location.reload()}
          onLogout={onLogout}
        />
        {children}
      </section>
    </div>
  );
}

function AppContent() {
  const [account, setAccount] = useState(() => readStoredAccount());
  const navigate = useNavigate();
  const location = useLocation();

  const activePage = pageFor(location.pathname);
  const allowedPages = useMemo(() => account?.menu || [], [account]);
  const isAuthenticated = Boolean(account);
  const isLoginEntry = location.pathname === "/" || location.pathname === "/login";

  useEffect(() => {
    document.body.classList.add("theme-light");
    return () => document.body.classList.remove("theme-light");
  }, []);

  useEffect(() => {
    if (!isLoginEntry) return;
    localStorage.removeItem(SESSION_KEY);
    setAccount(null);
    if (location.pathname !== "/login") {
      navigate("/login", { replace: true });
    }
  }, [isLoginEntry, location.pathname, navigate]);

  useEffect(() => {
    if (!account) return;
    localStorage.setItem(SESSION_KEY, JSON.stringify(account));
  }, [account]);

  useEffect(() => {
    if (!isAuthenticated || isLoginEntry) return;
    if (!allowedPages.includes(activePage)) {
      navigate("/dashboard", { replace: true });
    }
  }, [isAuthenticated, isLoginEntry, allowedPages, activePage, navigate]);

  function setActivePage(nextPage) {
    navigate(routeFor(nextPage));
  }

  function handleLogin(nextAccount) {
    setAccount(nextAccount);
    localStorage.setItem(SESSION_KEY, JSON.stringify(nextAccount));
    navigate("/dashboard", { replace: true });
  }

  function handleLogout() {
    localStorage.removeItem(SESSION_KEY);
    setAccount(null);
    navigate("/login", { replace: true });
  }

  if (!isAuthenticated || isLoginEntry) {
    return (
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<Login onLogin={handleLogin} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <AppShell account={account} activePage={activePage} setActivePage={setActivePage} onLogout={handleLogout}>
      <AnimatePresence mode="wait">
        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.22 }}
        >
          <Routes>
            <Route path="/dashboard" element={<Dashboard account={account} setActivePage={setActivePage} />} />
            <Route
              path="/patients"
              element={(
                <Patients
                  title={account.role === "medecin" ? "Dossiers patients" : "Patients"}
                  canCreate={account.role !== "medecin"}
                  canEdit={account.role !== "medecin"}
                  canDelete={account.role !== "medecin"}
                />
              )}
            />
            <Route path="/medecins" element={<Medecins />} />
            <Route path="/receptionnistes" element={<Receptionnistes />} />
            <Route path="/rendez-vous" element={<RendezVous account={account} />} />
            <Route path="/salles" element={<Salles />} />
            <Route path="/planning" element={<RendezVous account={account} title="Mon planning" canCreate={false} canEdit={false} canDelete={false} />} />
            <Route path="/consultations" element={<Consultations account={account} />} />
            <Route path="/location-bureaux" element={<LocationBureaux account={account} />} />
            <Route path="/assistant" element={<Assistant account={account} />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </motion.div>
      </AnimatePresence>
    </AppShell>
  );
}

function App() {
  return (
    <ErrorBoundary>
      <AppContent />
    </ErrorBoundary>
  );
}

export default App;

