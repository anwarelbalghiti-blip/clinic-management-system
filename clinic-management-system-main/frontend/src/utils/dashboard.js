const closedStatuses = new Set(["termine", "annule", "absent"]);
const isActive = (rdv) => !rdv.archived && !closedStatuses.has(rdv.statut);

export async function loadDashboardData(api, account) {
  const medecinId = account.role === "medecin" ? account.medecin_id : undefined;
  const [patients, rendezvous, consultations] = await Promise.all([
    api.patients.list(),
    api.rendezvous.list(medecinId),
    account.role === "reception" ? Promise.resolve([]) : api.consultations.list(medecinId),
  ]);
  return {
    rendezvous,
    stats: {
      patients: patients.length,
      rendezvous: rendezvous.filter(isActive).length,
      waiting: rendezvous.filter((rdv) => isActive(rdv) && rdv.statut === "patient_arrive").length,
      consultations: consultations.length,
    },
  };
}

export function dashboardAppointments(rows, now) {
  const today = new Date(now).toDateString();
  return rows.filter((rdv) => isActive(rdv) && new Date(rdv.date_heure).toDateString() === today)
    .sort((a, b) => new Date(a.date_heure) - new Date(b.date_heure));
}
