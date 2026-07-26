import { useEffect, useState } from "react";
import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const baseEmptyForm = {
  patient: "",
  medecin: "",
  date_consultation: "",
  motif: "",
  symptomes: "",
  diagnostic: "",
  tension_arterielle: "",
  temperature: "",
  poids: "",
  traitement: "",
  recommandations: "",
};

function Consultations({ account }) {
  const [patients, setPatients] = useState([]);
  const [medecins, setMedecins] = useState([]);
  const medecinId = account?.role === "medecin" ? account.medecin_id : null;
  const emptyForm = medecinId ? { ...baseEmptyForm, medecin: String(medecinId) } : baseEmptyForm;

  useEffect(() => {
    api.patients.list().then(setPatients).catch(() => setPatients([]));
    api.medecins.list().then(setMedecins).catch(() => setMedecins([]));
  }, []);

  const patientOptions = [{ value: "", label: "Choisir un patient" }].concat(
    patients.map((patient) => ({ value: String(patient.id), label: `${patient.nom} ${patient.prenom}` }))
  );

  const availableMedecins = medecinId ? medecins.filter((medecin) => medecin.id === medecinId) : medecins;
  const medecinOptions = [{ value: "", label: "Choisir un medecin" }].concat(
    availableMedecins.map((medecin) => ({ value: String(medecin.id), label: `${medecin.nom} ${medecin.prenom} - ${medecin.specialite}` }))
  );

  const fields = [
    { name: "patient", label: "Patient", type: "select", required: true, options: patientOptions },
    { name: "medecin", label: "Medecin", type: "select", required: true, options: medecinOptions },
    { name: "date_consultation", label: "Date consultation", type: "datetime-local", required: true },
    { name: "motif", label: "Motif", required: true },
    { name: "symptomes", label: "Symptomes", type: "textarea" },
    { name: "diagnostic", label: "Diagnostic", type: "textarea" },
    { name: "tension_arterielle", label: "Tension arterielle" },
    { name: "temperature", label: "Temperature", type: "number" },
    { name: "poids", label: "Poids", type: "number" },
    { name: "traitement", label: "Traitement", type: "textarea" },
    { name: "recommandations", label: "Recommandations", type: "textarea" },
  ];

  const columns = [
    { key: "patient_nom", label: "Patient" },
    { key: "medecin_nom", label: "Medecin" },
    { key: "date_consultation", label: "Date" },
    { key: "motif", label: "Motif" },
    { key: "diagnostic", label: "Diagnostic" },
  ];

  return (
    <CrudPage
      title="Consultations"
      description={medecinId ? "Consultations du medecin connecte." : "Enregistrement des consultations, diagnostic et traitement."}
      apiModule={api.consultations}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
      listParam={medecinId}
    />
  );
}

export default Consultations;
