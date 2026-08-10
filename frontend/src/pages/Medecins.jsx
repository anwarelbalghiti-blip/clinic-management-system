import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const emptyForm = {
  nom: "",
  prenom: "",
  specialite: "generaliste",
  numero_ordre: "",
  telephone: "",
  email: "",
  password: "",
  password_confirm: "",
  adresse_cabinet: "",
};

const fields = [
  { name: "nom", label: "Nom", required: true },
  { name: "prenom", label: "Prenom", required: true },
  { name: "specialite", label: "Specialite", type: "select", required: true, options: [
    { value: "generaliste", label: "Medecine generale" },
    { value: "cardiologie", label: "Cardiologie" },
    { value: "dermatologie", label: "Dermatologie" },
    { value: "gynecologie", label: "Gynecologie" },
    { value: "pediatrie", label: "Pediatrie" },
    { value: "neurologie", label: "Neurologie" },
    { value: "orl", label: "ORL" },
    { value: "ophtalmologie", label: "Ophtalmologie" },
    { value: "psychiatrie", label: "Psychiatrie" },
    { value: "radiologie", label: "Radiologie" },
    { value: "chirurgie", label: "Chirurgie" },
    { value: "orthopedie", label: "Orthopedie" },
    { value: "urologie", label: "Urologie" },
    { value: "gastro_enterologie", label: "Gastro-enterologie" },
    { value: "endocrinologie", label: "Endocrinologie" },
    { value: "pneumologie", label: "Pneumologie" },
    { value: "rhumatologie", label: "Rhumatologie" },
    { value: "nephrologie", label: "Nephrologie" },
    { value: "hematologie", label: "Hematologie" },
    { value: "oncologie", label: "Oncologie" },
    { value: "anesthesie", label: "Anesthesie" },
    { value: "urgences", label: "Urgences" },
    { value: "dentiste", label: "Dentiste" },
    { value: "kinesitherapie", label: "Kinesitherapie" },
  ] },
  { name: "numero_ordre", label: "Numero ordre", required: true },
  { name: "telephone", label: "Telephone" },
  { name: "email", label: "Email de connexion", type: "email", required: true },
  {
    name: "password",
    label: "Mot de passe du medecin",
    type: "password",
    required: false,
    helper: "Obligatoire a l'ajout. Laisse vide en modification pour garder l'ancien mot de passe.",
  },
  {
    name: "password_confirm",
    label: "Confirmer le mot de passe",
    type: "password",
    required: false,
    helper: "Retape le meme mot de passe pour eviter les erreurs.",
  },
  { name: "adresse_cabinet", label: "Adresse cabinet", type: "textarea" },
];

const columns = [
  { key: "nom", label: "Nom" },
  { key: "prenom", label: "Prenom" },
  { key: "specialite", label: "Specialite" },
  { key: "email", label: "Email" },
  { key: "numero_ordre", label: "Numero ordre" },
  { key: "has_login", label: "Compte", render: (value) => value ? "Actif" : "A creer" },
];

function validateMedecinForm(form, editingId) {
  const password = (form.password || "").trim();
  const confirm = (form.password_confirm || "").trim();

  if (!editingId && !password) {
    return "Le mot de passe est obligatoire pour creer le compte du medecin.";
  }

  if (password || confirm) {
    if (password.length < 8) {
      return "Le mot de passe doit contenir au moins 8 caracteres.";
    }
    if (password !== confirm) {
      return "Les deux mots de passe ne correspondent pas.";
    }
  }

  return "";
}

function Medecins() {
  return (
    <CrudPage
      title="Medecins"
      description="Chaque medecin possede un compte de connexion personnel et securise."
      apiModule={api.medecins}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
      validateForm={validateMedecinForm}
    />
  );
}

export default Medecins;
