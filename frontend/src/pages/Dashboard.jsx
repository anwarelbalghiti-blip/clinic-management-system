import { useEffect, useState } from "react";
import { api } from "../api/client";

const dashboardConfig = {
  admin: {
    title: "Tableau de bord administrateur",
    subtitle: "Vue globale de la clinique : patients, medecins, rendez-vous et consultations.",
    cards: [
      { label: "Patients", key: "patients", note: "Dossiers enregistres" },
      { label: "Medecins", key: "medecins", note: "Medecins actifs" },
      { label: "Rendez-vous", key: "rendezvous", note: "Planning global" },
      { label: "Consultations", key: "consultations", note: "Historique medical" },
    ],
    actions: [
      { label: "Gerer les patients", target: "Patients" },
      { label: "Gerer les medecins", target: "Medecins" },
      { label: "Superviser les rendez-vous", target: "Rendez-vous" },
      { label: "Voir les consultations", target: "Consultations" },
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
    subtitle: "Acces rapide au planning, aux dossiers patients et aux consultations.",
    cards: [
      { label: "Planning", key: "rendezvous", note: "Rendez-vous a consulter" },
      { label: "Patients", key: "patients", note: "Dossiers consultables" },
      { label: "Consultations", key: "consultations", note: "Diagnostics et traitements" },
    ],
    actions: [
      { label: "Consulter le planning", target: "Planning" },
      { label: "Voir un dossier patient", target: "Patients" },
      { label: "Creer une consultation", target: "Consultations" },
      { label: "Assistant information", target: "Assistant" },
    ],
  },
};

function Dashboard({ account, setActivePage }) {
  const config = dashboardConfig[account.role];
  const [stats, setStats] = useState({
    patients: "-",
    medecins: "-",
    rendezvous: "-",
    consultations: "-",
  });
  const [message, setMessage] = useState("");

  async function loadStats() {
    try {
      const [patients, medecins, rendezvous, consultations] = await Promise.all([
        api.patients.list(),
        api.medecins.list(),
        api.rendezvous.list(),
        api.consultations.list(),
      ]);

      setStats({
        patients: patients.length,
        medecins: medecins.length,
        rendezvous: rendezvous.length,
        consultations: consultations.length,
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
  }, []);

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
        {config.cards.map((card) => (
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
