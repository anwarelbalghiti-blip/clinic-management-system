import { useEffect, useMemo, useState } from "react";
import { Bot, Building2, CalendarDays, ClipboardList, Play, Stethoscope, UserCog, UsersRound } from "lucide-react";
import { api } from "../api/client";

const dashboardConfig = {
  admin: {
    title: "Tableau de bord administrateur",
    subtitle: "Vue globale de la clinique : patients, medecins, rendez-vous, consultations et location des bureaux.",
    cards: [
      { label: "Patients", key: "patients", note: "Dossiers enregistres" },
      { label: "Medecins", key: "medecins", note: "Medecins actifs" },
      { label: "Rendez-vous", key: "rendezvous", note: "Planning global" },
      { label: "Consultations", key: "consultations", note: "Historique medical" },
      { label: "Bureaux disponibles", key: "bureaux_disponibles", note: "Location bureaux" },
      { label: "Bureaux occupes", key: "bureaux_occupes", note: "Location bureaux" },
      { label: "Contrats actifs", key: "contrats_actifs", note: "Locations en cours" },
      { label: "Revenus mensuels", key: "revenus_mensuels", note: "MAD / mois" },
      { label: "Paiements en retard", key: "paiements_retard", note: "A suivre" },
    ],
    actions: [
      { label: "Gerer les patients", target: "Patients" },
      { label: "Gerer les medecins", target: "Medecins" },
      { label: "Gerer les receptionnistes", target: "Receptionnistes" },
      { label: "Superviser les rendez-vous", target: "Rendez-vous" },
      { label: "Voir les consultations", target: "Consultations" },
      { label: "Gerer les bureaux", target: "Location bureaux" },
      { label: "Ouvrir l'assistant", target: "Assistant" },
    ],
  },
  reception: {
    title: "Tableau de bord reception",
    subtitle: "Interface dediee a l'accueil, aux patients et a la prise de rendez-vous.",
    cards: [
      { label: "Patients", key: "patients", note: "Creation et recherche" },
      { label: "Rendez-vous", key: "rendezvous", note: "Planning reception" },
      { label: "Medecins", key: "medecins", note: "Disponibilites a verifier" },
    ],
    actions: [
      { label: "Ajouter un patient", target: "Patients" },
      { label: "Chercher un patient", target: "Patients" },
      { label: "Prendre un rendez-vous", target: "Rendez-vous" },
      { label: "Modifier un rendez-vous", target: "Rendez-vous" },
      { label: "Assistant prise RDV", target: "Assistant" },
    ],
  },
  medecin: {
    title: "Tableau de bord medecin",
    subtitle: "Acces rapide au planning, aux dossiers patients, aux consultations et au bureau loue.",
    cards: [
      { label: "Planning", key: "rendezvous", note: "Mes rendez-vous" },
      { label: "Patients", key: "patients", note: "Dossiers consultables" },
      { label: "Consultations", key: "consultations", note: "Mes consultations" },
      { label: "Contrats actifs", key: "contrats_actifs", note: "Mon bureau" },
      { label: "Paiements en retard", key: "paiements_retard", note: "Location bureau" },
    ],
    actions: [
      { label: "Consulter le planning", target: "Planning" },
      { label: "Voir un dossier patient", target: "Patients" },
      { label: "Creer une consultation", target: "Consultations" },
      { label: "Voir mon bureau", target: "Location bureaux" },
      { label: "Assistant information", target: "Assistant" },
    ],
  },
};

const actionIcons = {
  Patients: UsersRound,
  Medecins: Stethoscope,
  Receptionnistes: UserCog,
  "Rendez-vous": CalendarDays,
  Planning: CalendarDays,
  Consultations: ClipboardList,
  "Location bureaux": Building2,
  Assistant: Bot,
};

const actionStyles = ["cyan", "violet", "amber", "emerald", "blue", "rose", "teal"];

const emptyStats = {
  patients: "-",
  medecins: "-",
  rendezvous: "-",
  consultations: "-",
  bureaux_disponibles: "-",
  bureaux_occupes: "-",
  contrats_actifs: "-",
  revenus_mensuels: "-",
  paiements_retard: "-",
};

function Dashboard({ account, setActivePage }) {
  const config = dashboardConfig[account.role] || dashboardConfig.reception;
  const [stats, setStats] = useState(emptyStats);
  const [message, setMessage] = useState("");

  const canSeeLocationStats = account.role === "admin" || account.role === "medecin";
  const medecinId = account.role === "medecin" ? account.medecin_id : undefined;

  const visibleCards = useMemo(
    () => config.cards.filter((card) => stats[card.key] !== undefined),
    [config.cards, stats]
  );

  async function loadStats() {
    try {
      const [patients, medecins, rendezvous, consultations, locationStats] = await Promise.all([
        api.patients.list(),
        api.medecins.list(),
        api.rendezvous.list(medecinId),
        api.consultations.list(medecinId),
        canSeeLocationStats ? api.locationBureaux.dashboard(account.id) : Promise.resolve({}),
      ]);

      setStats({
        ...emptyStats,
        patients: patients.length,
        medecins: medecins.length,
        rendezvous: rendezvous.length,
        consultations: consultations.length,
        ...locationStats,
      });
      setMessage("");
    } catch (error) {
      setMessage(`Impossible de charger les statistiques: ${error.message}`);
    }
  }

  function runAction(action) {
    setActivePage(action.target);
  }

  useEffect(() => {
    loadStats();
  }, [account.id, account.role, account.medecin_id]);

  return (
    <main className="page">
      <header className="page-header">
        <div>
          <h1>{config.title}</h1>
          <p>{config.subtitle}</p>
        </div>
        <button type="button" className="secondary-button" onClick={loadStats}>Actualiser</button>
      </header>

      {message && <p className="message">{message}</p>}

      <section className="cards-grid">
        {visibleCards.map((card) => (
          <article className="card stat-card" key={card.label}>
            <span>{card.label}</span>
            <strong>{stats[card.key]}</strong>
            <small>{card.note}</small>
          </article>
        ))}
      </section>

      <section className="panel">
        <h2>Actions principales</h2>
        <div className="action-list">
          {config.actions.map((action) => (
            <button type="button" key={action.label} onClick={() => runAction(action)}>
              {action.label}
            </button>
          ))}
        </div>
      </section>
    </main>
  );
}

export default Dashboard;