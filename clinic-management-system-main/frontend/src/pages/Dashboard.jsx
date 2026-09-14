import { useEffect, useMemo, useState } from "react";
import {
  ArrowUpRight,
  CalendarDays,
  ClipboardList,
  RefreshCw,
  UsersRound,
} from "lucide-react";
import "../styles/dashboard.css";
import { api } from "../api/client";
import { loadDashboardData, dashboardAppointments } from "../utils/dashboard.js";
import { useAppointmentNow } from "../hooks/useAppointmentTime";

const emptyStats = {
  patients: "-",
  rendezvous: "-",
  consultations: "-",
};

const quickActions = [
  { label: "Gerer les patients", target: "Patients", icon: UsersRound },
  { label: "Gerer les rendez-vous", target: "Rendez-vous", fallback: "Planning", icon: CalendarDays },
  { label: "Ouvrir les consultations", target: "Consultations", icon: ClipboardList },
];

function formatTime(value) {
  if (!value) return "--:--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "--:--";
  return new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(date);
}

function Dashboard({ account, setActivePage }) {
  const [stats, setStats] = useState(emptyStats);
  const [rendezvousRows, setRendezvousRows] = useState([]);
  const [message, setMessage] = useState("");

  const [loading, setLoading] = useState(false);
  const now = useAppointmentNow();
  const isReception = account.role === "reception";
  const kpis = [
    { label: "Planning", key: "rendezvous", description: "Rendez-vous actifs", icon: CalendarDays },
    { label: "Patients", key: "patients", description: "Patients enregistres", icon: UsersRound },
    isReception
      ? { label: "En attente", key: "waiting", description: "Patients arrives", icon: ClipboardList }
      : { label: "Consultations", key: "consultations", description: "Consultations enregistrees", icon: ClipboardList },
  ];

  async function loadStats() {
    setLoading(true);
    try {
      const { stats: nextStats, rendezvous } = await loadDashboardData(api, account);
      setStats(nextStats);
      setRendezvousRows(rendezvous);
      setMessage("");
    } catch (error) {
      setMessage(`Impossible de charger les statistiques: ${error.message}`);
    } finally {
      setLoading(false);
    }
  }

  function runAction(action) {
    const target = account.menu.includes(action.target) ? action.target : action.fallback || action.target;
    setActivePage(target);
  }

  useEffect(() => {
    loadStats();
  }, [account.id, account.role, account.medecin_id]);

  const todayAppointments = useMemo(() => dashboardAppointments(rendezvousRows, now), [rendezvousRows, now]);
  const upcomingAppointments = todayAppointments;
  const availableActions = quickActions.filter((action) => account.menu.includes(action.target) || (action.fallback && account.menu.includes(action.fallback)));

  return (
    <main className="page dashboard-page dashboard-minimal dashboard-professional">
      <header className="dashboard-header">
        <div className="dashboard-heading"><span>Tableau de bord {isReception ? "receptionniste" : account.role === "medecin" ? "medecin" : "administrateur"}</span>
        <h1>Vue d’ensemble</h1>
        <p>Votre activite, en un regard.</p></div>
        <div className="dashboard-header-tools"><time>{new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" }).format(now)}</time>
        <button type="button" className="secondary-button" onClick={loadStats} disabled={loading}><RefreshCw className={loading ? "spin" : undefined} size={17} /> {loading ? "Chargement..." : "Actualiser"}</button></div>
      </header>

      {message && <p className="message">{message}</p>}

      <section className="kpi-grid">
        {kpis.map((card) => {
          const Icon = card.icon;
          return (
            <article className="card stat-card" key={card.label}>
              <div className="dashboard-stat-heading"><span>{card.label}</span><div className="stat-card-icon"><Icon size={20} /></div></div>
              <strong>{loading ? "..." : stats[card.key] ?? "-"}</strong>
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
              <p>{todayAppointments.length} rendez-vous actifs aujourd'hui</p>
            </div>
          </div>
          <div className="schedule-list" aria-busy={loading}>
            {loading && <p className="dashboard-loading" role="status">Chargement du planning...</p>}
            {upcomingAppointments.map((rdv) => (
              <button type="button" className="schedule-item" key={rdv.id} onClick={() => setActivePage(account.role === "medecin" ? "Planning" : "Rendez-vous")}>
                <time>{formatTime(rdv.date_heure)}</time>
                <span>
                  <strong>{rdv.patient_nom || "Patient"}</strong>
                  <small>{rdv.motif || "Consultation"}</small>
                </span>
                <span className={`dashboard-status dashboard-status-${rdv.statut}`}>{rdv.statut_label || rdv.statut}</span>
              </button>
            ))}
            {!loading && !message && !upcomingAppointments.length && <p className="empty-state">Aucun rendez-vous actif aujourd'hui.</p>}
          </div>
        </article>

        <article className="panel actions-panel">
          <div className="panel-heading">
            <div>
              <h2>Actions rapides</h2>
            </div>
          </div>
          <div className="action-list">
            {availableActions.map((action) => {
              const Icon = action.icon;
              return (
                <button type="button" key={action.label} onClick={() => runAction(action)}>
                  <Icon size={18} />
                  <strong>{action.label}</strong><ArrowUpRight className="dashboard-action-arrow" size={17} />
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
