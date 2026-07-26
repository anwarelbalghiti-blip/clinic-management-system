import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const emptyForm = {
  nom: "",
  prenom: "",
  date_naissance: "",
  sexe: "M",
  telephone: "",
  email: "",
  numero_identite: "",
  groupe_sanguin: "",
  adresse: "",
  allergies: "",
  antecedents: "",
  traitements_en_cours: "",
};

const fields = [
  { name: "nom", label: "Nom", required: true },
  { name: "prenom", label: "Prenom", required: true },
  { name: "date_naissance", label: "Date naissance", type: "date", required: true },
  { name: "sexe", label: "Sexe", type: "select", required: true, options: [
    { value: "M", label: "Masculin" },
    { value: "F", label: "Feminin" },
    { value: "A", label: "Autre" },
  ] },
  { name: "telephone", label: "Telephone" },
  { name: "email", label: "Email", type: "email" },
  {
    name: "numero_identite",
    label: "CIN",
    required: true,
    transform: (value) => value.toUpperCase(),
    pattern: "^(?=.*[A-Za-z])(?=(?:.*\\d){2,})[A-Za-z0-9]+$",
    title: "Le CIN doit contenir au moins une lettre et au moins deux chiffres.",
  },
  { name: "groupe_sanguin", label: "Groupe sanguin", type: "select", options: [
    { value: "", label: "Non renseigne" },
    { value: "A+", label: "A+" },
    { value: "A-", label: "A-" },
    { value: "B+", label: "B+" },
    { value: "B-", label: "B-" },
    { value: "AB+", label: "AB+" },
    { value: "AB-", label: "AB-" },
    { value: "O+", label: "O+" },
    { value: "O-", label: "O-" },
  ] },
  { name: "adresse", label: "Adresse", type: "textarea" },
  { name: "allergies", label: "Allergies", type: "textarea" },
  { name: "antecedents", label: "Antecedents", type: "textarea" },
  { name: "traitements_en_cours", label: "Traitements en cours", type: "textarea" },
];

const columns = [
  { key: "nom", label: "Nom" },
  { key: "prenom", label: "Prenom" },
  { key: "numero_identite", label: "CIN" },
  { key: "date_naissance", label: "Naissance" },
  { key: "telephone", label: "Telephone" },
  { key: "groupe_sanguin", label: "Groupe" },
];

function Patients({ title = "Patients", canCreate = true, canEdit = true, canDelete = true }) {
  return (
    <CrudPage
      title={title}
      description={canCreate ? "Ajout, modification et suivi des dossiers patients." : "Consultation rapide des dossiers patients."}
      apiModule={api.patients}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
      canCreate={canCreate}
      canEdit={canEdit}
      canDelete={canDelete}
    />
  );
}

export default Patients;