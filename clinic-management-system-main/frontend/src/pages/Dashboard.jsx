import { useEffect, useMemo, useState } from "react";
import {
  CalendarDays,
  ClipboardList,
  Plus,
  UsersRound,
} from "lucide-react";
import { api } from "../api/client";

const emptyStats = {
  patients: "-",
  rendezvous: "-",
  consultations: "-",
};

const kpis = [
  { label: "Planning", key: "rendezvous", description: "Rendez-vous à venir", icon: CalendarDays },
  { label: "Patients", key: "patients", description: "Patients actifs", icon: UsersRound },
  { label: "Consultations", key: "consultations", description: "Consultations enregistrées", icon: ClipboardList },
];

const quickActions = [
  { label: "Nouveau patient", target: "Patients", icon: Plus },
  { label: "Nouveau rendez-vous", target: "Rendez-vous", fallback: "Planning", icon: CalendarDays },
  { label: "Nouvelle consultation", target: "Consultations", icon: ClipboardList },
];

function formatTime(value) {
  if (!value) return "--:--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "--:--";
  return new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(date);
}

function sameDay(left, right) {
  return left.getFullYear() === right.getFullYear()
    && left.getMonth() === right.getMonth()
    && left.getDate() === right.getDate();
}

function Dashboard({ account, setActivePage }) {
  const [stats, setStats] = useState(emptyStats);
  const [rendezvousRows, setRendezvousRows] = useState([]);
  const [message, setMessage] = useState("");

  const medecinId = account.role === "medecin" ? account.medecin_id : undefined;

  async function loadStats() {
    try {
      const [patients, rendezvous, consultations] = await Promise.all([
        api.patients.list(),
        api.rendezvous.list(medecinId),
        api.consultations.list(medecinId),
      ]);

      setStats({
        ...emptyStats,
        patients: patients.length,
        rendezvous: rendezvous.length,
        consultations: consultations.length,
      });
      setRendezvousRows(rendezvous);
      setMessage("");
    } catch (error) {
      setMessage(`Impossible de charger les statistiques: ${error.message}`);
    }
  }

  function runAction(action) {
    const target = account.menu.includes(action.target) ? action.target : action.fallback || action.target;
    setActivePage(target);
  }

  useEffect(() => {
    loadStats();
  }, [account.id, account.role, account.medecin_id]);

  const today = new Date();
  const todayAppointments = useMemo(
    () => rendezvousRows.filter((rdv) => rdv.date_heure && sameDay(new Date(rdv.date_heure), today)),
    [rendezvousRows]
  );
  const upcomingAppointments = useMemo(
    () => [...rendezvousRows]
      .filter((rdv) => rdv.date_heure && new Date(rdv.date_heure).getTime() >= new Date().setHours(0, 0, 0, 0))
      .sort((a, b) => new Date(a.date_heure) - new Date(b.date_heure))
      .slice(0, 4),
    [rendezvousRows]
  );

  return (
    <main className="page dashboard-page dashboard-minimal">
      <header className="dashboard-header">
        <span>Tableau de bord médecin</span>
        <h1>Dashboard</h1>
      </header>

      {message && <p className="message">{message}</p>}

      <section className="kpi-grid">
        {kpis.map((card) => {
          const Icon = card.icon;
          return (
            <article className="card stat-card" key={card.label}>
              <div className="stat-card-icon"><Icon size={18} /></div>
              <span>{card.label}</span>
              <strong>{stats[card.key]}</strong>
              <small>{card.description}</small>
            </article>
          );
        })}
      </section>

      <section className="dashboard-grid">
        <article className="panel schedule-panel">
          <div className="panel-heading">
            <div>
              <h2>Planning du jour</h2>
              <p>{todayAppointments.length} rendez-vous aujourd'hui</p>
            </div>
          </div>
          <div className="schedule-list">
            {upcomingAppointments.map((rdv) => (
              <button type="button" className="schedule-item" key={rdv.id} onClick={() => setActivePage(account.role === "medecin" ? "Planning" : "Rendez-vous")}>
                <time>{formatTime(rdv.date_heure)}</time>
                <span>
                  <strong>{rdv.patient_nom || "Patient"}</strong>
                  <small>{rdv.motif || "Consultation"}</small>
                </span>
              </button>
            ))}
            {!upcomingAppointments.length && <p className="empty-state">Aucun rendez-vous à afficher.</p>}
          </div>
        </article>

        <article className="panel actions-panel">
          <div className="panel-heading">
            <div>
              <h2>Actions rapides</h2>
            </div>
          </div>
          <div className="action-list">
            {quickActions.map((action) => {
              const Icon = action.icon;
              return (
                <button type="button" key={action.label} onClick={() => runAction(action)}>
                  <Icon size={18} />
                  <strong>{action.label}</strong>
                </button>
              );
            })}
          </div>
        </article>
      </section>
    </main>
  );
}

export default Dashboard;
