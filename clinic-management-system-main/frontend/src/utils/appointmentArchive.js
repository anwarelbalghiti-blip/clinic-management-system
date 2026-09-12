export function isAppointmentArchived(appointment, now) {
  return appointment.archived === true || appointment.statut === "termine";
}

export function matchesAppointmentFilter(appointment, filter, now) {
  const archived = isAppointmentArchived(appointment, now);
  if (filter === "archive") return archived;
  if (filter === "tous") return true;
  if (filter === "actifs") {
    return !archived && !["termine", "annule", "absent"].includes(appointment.statut);
  }
  return appointment.statut === filter;
}
