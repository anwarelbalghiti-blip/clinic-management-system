import { useEffect, useState } from "react";
import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const baseEmptyForm = {
  patient: "",
  medecin: "",
  salle: "",
  type_salle_requis: "consultation",
  date_heure: "",
  duree_minutes: "30",
  motif: "",
  statut: "planifie",
  notes: "",
};

function RendezVous({ account, title = "Rendez-vous", canCreate = true, canEdit = true, canDelete = true }) {
  const [patients, setPatients] = useState([]);
  const [medecins, setMedecins] = useState([]);
  const [salles, setSalles] = useState([]);
  const [availableSalles, setAvailableSalles] = useState([]);
  const [availabilityMessage, setAvailabilityMessage] = useState("");
  const [hasConflict, setHasConflict] = useState(false);
  const medecinId = account?.role === "medecin" ? account.medecin_id : null;
  const emptyForm = medecinId ? { ...baseEmptyForm, medecin: String(medecinId) } : baseEmptyForm;

  function filterConfiguredSalles(nextSalles, typeSalle) {
    return nextSalles.filter((salle) => salle.etat === "disponible" && salle.type_salle === typeSalle);
  }

  async function loadBaseData() {
    const [nextPatients, nextMedecins, nextSalles] = await Promise.all([
      api.patients.list().catch(() => []),
      api.medecins.list().catch(() => []),
      api.salles.list().catch(() => []),
    ]);
    setPatients(nextPatients);
    setMedecins(nextMedecins);
    setSalles(nextSalles);
    setAvailableSalles(filterConfiguredSalles(nextSalles, baseEmptyForm.type_salle_requis));
  }

  async function refreshAvailability(form, editingId) {
    const typeSalle = form.type_salle_requis || "consultation";
    const configuredSalles = filterConfiguredSalles(salles, typeSalle);

    if (!form.date_heure) {
      setAvailableSalles(configuredSalles);
      setAvailabilityMessage(
        configuredSalles.length
          ? "Choisis une date et une heure pour verifier les disponibilites."
          : "Aucune salle disponible configuree pour ce type. Ajoute une salle disponible dans le menu Salles."
      );
      setHasConflict(false);
      return;
    }

    try {
      const nextSalles = await api.salles.disponibles({
        date_heure: form.date_heure,
        duree_minutes: form.duree_minutes || 30,
        type_salle_requis: typeSalle,
        exclude_rdv_id: editingId,
      });
      setAvailableSalles(nextSalles);

      if (nextSalles.length === 0) {
        const message = configuredSalles.length
          ? "Aucune salle disponible pour ce creneau."
          : "Aucune salle disponible configuree pour ce type. Ajoute une salle disponible dans le menu Salles.";
        setAvailabilityMessage(message);
        setHasConflict(true);
        return;
      }

      if (!form.patient || !form.medecin || !form.salle) {
        setAvailabilityMessage("Salles disponibles trouvees. Choisis patient, medecin et salle pour terminer la verification.");
        setHasConflict(false);
        return;
      }

      const verification = await api.rendezvous.verify({
        patient: form.patient,
        medecin: form.medecin,
        salle: form.salle,
        date_heure: form.date_heure,
        duree_minutes: form.duree_minutes || 30,
        type_salle_requis: typeSalle,
        exclude_rdv_id: editingId,
      });

      setAvailabilityMessage(verification.error || "");
      setHasConflict(!verification.available);
    } catch (error) {
      setAvailabilityMessage(error.message);
      setHasConflict(true);
    }
  }

  useEffect(() => {
    loadBaseData();
  }, []);

  const patientOptions = [{ value: "", label: "Choisir un patient" }].concat(
    patients.map((patient) => ({ value: String(patient.id), label: `${patient.nom} ${patient.prenom}` }))
  );

  const availableMedecins = medecinId ? medecins.filter((medecin) => medecin.id === medecinId) : medecins;
  const medecinOptions = [{ value: "", label: "Choisir un medecin" }].concat(
    availableMedecins.map((medecin) => ({ value: String(medecin.id), label: `${medecin.nom} ${medecin.prenom} - ${medecin.specialite}` }))
  );

  const salleOptions = [{ value: "", label: availabilityMessage || "Choisir une salle disponible" }].concat(
    availableSalles.map((salle) => ({ value: String(salle.id), label: `${salle.nom} - ${salle.type_salle_label || salle.type_salle}` }))
  );

  const fields = [
    { name: "patient", label: "Patient", type: "select", required: true, options: patientOptions },
    { name: "medecin", label: "Medecin", type: "select", required: true, options: medecinOptions },
    { name: "type_salle_requis", label: "Type de salle requis", type: "select", required: true, options: [
      { value: "consultation", label: "Salle de consultation" },
      { value: "urgence", label: "Salle d'urgence" },
      { value: "imagerie", label: "Salle d'imagerie" },
      { value: "bloc_operatoire", label: "Bloc operatoire" },
      { value: "soins", label: "Salle de soins" },
    ] },
    { name: "date_heure", label: "Date et heure", type: "datetime-local", required: true },
    { name: "duree_minutes", label: "Duree minutes", type: "number", required: true },
    { name: "salle", label: "Salle disponible", type: "select", required: true, options: salleOptions },
    { name: "motif", label: "Motif", required: true },
    { name: "statut", label: "Statut", type: "select", options: [
      { value: "planifie", label: "Planifie" },
      { value: "confirme", label: "Confirme" },
      { value: "annule", label: "Annule" },
      { value: "termine", label: "Termine" },
      { value: "absent", label: "Absent" },
    ] },
    { name: "notes", label: "Notes", type: "textarea" },
  ];

  const columns = [
    { key: "patient_nom", label: "Patient" },
    { key: "medecin_nom", label: "Medecin" },
    { key: "salle_nom", label: "Salle" },
    { key: "type_salle_requis_label", label: "Type" },
    { key: "date_heure", label: "Date/heure" },
    { key: "motif", label: "Motif" },
    { key: "statut", label: "Statut", type: "status" },
  ];

  return (
    <CrudPage
      title={title}
      description={canCreate ? "Planification hospitaliere avec controle medecin, patient, salle et horaires." : "Planning personnel du medecin connecte."}
      apiModule={api.rendezvous}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
      canCreate={canCreate}
      canEdit={canEdit}
      canDelete={canDelete}
      listParam={medecinId}
      onFormChange={refreshAvailability}
      formError={availabilityMessage}
      submitDisabled={hasConflict}
    />
  );
}

export default RendezVous;