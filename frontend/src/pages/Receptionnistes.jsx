import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const emptyForm = {
  nom: "",
  prenom: "",
  telephone: "",
  email: "",
  password: "",
  password_confirm: "",
  adresse: "",
  actif: true,
};

const fields = [
  { name: "nom", label: "Nom", required: true },
  { name: "prenom", label: "Prenom", required: true },
  { name: "telephone", label: "Telephone" },
  { name: "email", label: "Email de connexion", type: "email", required: true },
  {
    name: "password",
    label: "Mot de passe receptionniste",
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
  { name: "adresse", label: "Adresse", type: "textarea" },
];

const columns = [
  { key: "nom", label: "Nom" },
  { key: "prenom", label: "Prenom" },
  { key: "email", label: "Email" },
  { key: "telephone", label: "Telephone" },
  { key: "actif", label: "Compte", render: (value) => value ? "Actif" : "Desactive" },
];

function validateReceptionForm(form, editingId) {
  const password = (form.password || "").trim();
  const confirm = (form.password_confirm || "").trim();

  if (!editingId && !password) {
    return "Le mot de passe est obligatoire pour creer le compte receptionniste.";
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

function Receptionnistes() {
  return (
    <CrudPage
      title="Receptionnistes"
      description="Chaque receptionniste possede un compte de connexion personnel pour gerer les patients et les rendez-vous."
      apiModule={api.receptionnistes}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
      validateForm={validateReceptionForm}
    />
  );
}

export default Receptionnistes;
