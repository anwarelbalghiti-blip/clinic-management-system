import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import ErrorBoundary from "./components/ErrorBoundary";
import Sidebar from "./components/Sidebar";
import Topbar from "./components/Topbar";
import Assistant from "./pages/Assistant";
import Consultations from "./pages/Consultations";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Medecins from "./pages/Medecins";
import Patients from "./pages/Patients";
import RendezVous from "./pages/RendezVous";
import Salles from "./pages/Salles";

function AppContent() {
  const [account, setAccount] = useState(null);
  const [activePage, setActivePage] = useState("Dashboard");

  if (!account) {
    return <Login onLogin={(nextAccount) => { setAccount(nextAccount); setActivePage("Dashboard"); }} />;
  }

  return (
    <div className="app-shell">
      <Sidebar account={account} activePage={activePage} setActivePage={setActivePage} onLogout={() => setAccount(null)} />
      <section className="main-area">
        <Topbar account={account} />
        <AnimatePresence mode="wait">
          <motion.div
            key={activePage}
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.22 }}
          >
            {activePage === "Dashboard" && <Dashboard account={account} setActivePage={setActivePage} />}
            {activePage === "Patients" && (
              <Patients
                title={account.role === "medecin" ? "Dossiers patients" : "Patients"}
                canCreate={account.role !== "medecin"}
                canEdit={account.role !== "medecin"}
                canDelete={account.role !== "medecin"}
              />
            )}
            {activePage === "Medecins" && <Medecins />}
            {activePage === "Rendez-vous" && <RendezVous account={account} />}
            {activePage === "Salles" && <Salles />}
            {activePage === "Planning" && <RendezVous account={account} title="Mon planning" canCreate={false} canEdit={false} canDelete={false} />}
            {activePage === "Consultations" && <Consultations account={account} />}
            {activePage === "Assistant" && <Assistant account={account} />}
          </motion.div>
        </AnimatePresence>
      </section>
    </div>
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
