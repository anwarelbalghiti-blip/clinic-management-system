import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const emptyForm = { nom: "", prenom: "", specialite: "generaliste", numero_ordre: "", telephone: "", email: "", password: "", adresse_cabinet: "" };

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
    { value: "radiologie", label: "Radiologie" },
    { value: "chirurgie", label: "Chirurgie" },
    { value: "orthopedie", label: "Orthopedie" },
    { value: "urologie", label: "Urologie" },
    { value: "dentiste", label: "Dentiste" },
  ] },
  { name: "numero_ordre", label: "Numero ordre", required: true },
  { name: "telephone", label: "Telephone" },
  { name: "email", label: "Email de connexion", type: "email", required: true },
  { name: "password", label: "Mot de passe du medecin", type: "password", required: false },
  { name: "adresse_cabinet", label: "Adresse cabinet", type: "textarea" },
];

const columns = [
  { key: "nom", label: "Nom" },
  { key: "prenom", label: "Prenom" },
  { key: "specialite", label: "Specialite" },
  { key: "email", label: "Email" },
  { key: "numero_ordre", label: "Numero ordre" },
];

function Medecins() {
  return (
    <CrudPage
      title="Medecins"
      description="Chaque medecin a son email, son mot de passe et son interface personnelle."
      apiModule={api.medecins}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
    />
  );
}

export default Medecins;
