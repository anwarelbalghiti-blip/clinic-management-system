import CrudPage from "../components/CrudPage";
import { api } from "../api/client";

const emptyForm = {
  nom: "",
  type_salle: "consultation",
  capacite: "1",
  etat: "disponible",
  notes: "",
};

const fields = [
  { name: "nom", label: "Numero ou nom de salle", required: true },
  { name: "type_salle", label: "Type de salle", type: "select", required: true, options: [
    { value: "consultation", label: "Salle de consultation" },
    { value: "urgence", label: "Salle d'urgence" },
    { value: "imagerie", label: "Salle d'imagerie" },
    { value: "bloc_operatoire", label: "Bloc operatoire" },
    { value: "soins", label: "Salle de soins" },
  ] },
  { name: "capacite", label: "Capacite", type: "number", required: true },
  { name: "etat", label: "Etat", type: "select", required: true, options: [
    { value: "disponible", label: "Disponible" },
    { value: "occupee", label: "Occupee" },
    { value: "maintenance", label: "En maintenance" },
    { value: "fermee", label: "Fermee" },
  ] },
  { name: "notes", label: "Notes", type: "textarea" },
];

const columns = [
  { key: "nom", label: "Salle" },
  { key: "type_salle_label", label: "Type" },
  { key: "capacite", label: "Capacite" },
  { key: "etat_label", label: "Etat" },
];

function Salles() {
  return (
    <CrudPage
      title="Salles"
      description="Gestion des salles hospitalieres, statut et compatibilite rendez-vous."
      apiModule={api.salles}
      emptyForm={emptyForm}
      fields={fields}
      columns={columns}
    />
  );
}

export default Salles;