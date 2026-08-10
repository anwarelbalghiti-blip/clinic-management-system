import { useEffect, useMemo, useState } from "react";
import { Download, RefreshCw } from "lucide-react";

import { api } from "../api/client";
import DataTable from "../components/DataTable";
import ModalForm from "../components/ModalForm";

const bureauEmpty = { nom: "Bureau Consultation Generale", numero: "", etage: "", superficie: "0", type: "consultation", prix_mensuel: "0", etat: "disponible", description: "" };
const locationEmpty = { medecin: "", bureau: "", date_debut: "", date_fin: "", montant_mensuel: "0", caution: "0", statut: "actif", observations: "" };
const paiementEmpty = { contrat: "", mois: "", montant: "0", date_paiement: "", mode_paiement: "virement", statut: "en_attente" };

const bureauNameOptions = [
  { value: "Bureau Consultation Generale", label: "Bureau Consultation Generale" },
  { value: "Bureau Cardiologie", label: "Bureau Cardiologie" },
  { value: "Bureau Dermatologie", label: "Bureau Dermatologie" },
  { value: "Bureau Pediatrie", label: "Bureau Pediatrie" },
  { value: "Bureau Gynecologie", label: "Bureau Gynecologie" },
  { value: "Bureau ORL", label: "Bureau ORL" },
  { value: "Bureau Ophtalmologie", label: "Bureau Ophtalmologie" },
  { value: "Bureau Psychologie", label: "Bureau Psychologie" },
  { value: "Bureau Kinesitherapie", label: "Bureau Kinesitherapie" },
  { value: "Bureau Medecine Interne", label: "Bureau Medecine Interne" },
  { value: "Bureau Administratif", label: "Bureau Administratif" },
  { value: "Bureau Polyvalent", label: "Bureau Polyvalent" },
];

function LocationBureaux({ account }) {
  const [activeTab, setActiveTab] = useState("bureaux");
  const [bureaux, setBureaux] = useState([]);
  const [availableBureaux, setAvailableBureaux] = useState([]);
  const [locations, setLocations] = useState([]);
  const [paiements, setPaiements] = useState([]);
  const [medecins, setMedecins] = useState([]);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({});
  const [editingId, setEditingId] = useState(null);
  const [message, setMessage] = useState("");
  const [modalError, setModalError] = useState("");
  const isAdmin = account.role === "admin";

  async function loadAll() {
    try {
      const [nextBureaux, nextLocations, nextPaiements] = await Promise.all([
        api.locationBureaux.bureaux.list(account.id),
        api.locationBureaux.locations.list(account.id),
        api.locationBureaux.paiements.list(account.id),
      ]);
      setBureaux(nextBureaux);
      setAvailableBureaux(nextBureaux);
      setLocations(nextLocations);
      setPaiements(nextPaiements);
      if (isAdmin) setMedecins(await api.medecins.list());
      setMessage("");
    } catch (error) {
      setMessage(error.message);
    }
  }

  useEffect(() => {
    loadAll();
  }, [account.id]);

  const bureauOptions = useMemo(() => availableBureaux.map((b) => ({ value: b.id, label: `${b.nom} (${b.numero})` })), [availableBureaux]);
  const medecinOptions = useMemo(() => medecins.map((m) => ({ value: m.id, label: `Dr ${m.prenom} ${m.nom}` })), [medecins]);
  const contratOptions = useMemo(() => locations.map((l) => ({ value: l.id, label: `${l.medecin_label} - ${l.bureau_label}` })), [locations]);

  const config = {
    bureaux: {
      title: "Bureaux",
      rows: bureaux,
      empty: bureauEmpty,
      columns: [
        { key: "numero", label: "Numero" },
        { key: "nom", label: "Nom" },
        { key: "etage", label: "Etage" },
        { key: "type_label", label: "Type" },
        { key: "prix_mensuel", label: "Prix mensuel" },
        { key: "etat_label", label: "Etat", type: "status" },
      ],
      fields: [
        { name: "nom", label: "Nom", type: "select", options: bureauNameOptions, required: true },
        { name: "numero", label: "Numero", required: true },
        { name: "etage", label: "Etage" },
        { name: "superficie", label: "Superficie", type: "number", required: true },
        { name: "type", label: "Type", type: "select", options: [
          { value: "consultation", label: "Bureau de consultation" },
          { value: "administratif", label: "Bureau administratif" },
          { value: "polyvalent", label: "Bureau polyvalent" },
          { value: "specialise", label: "Bureau specialise" },
        ] },
        { name: "prix_mensuel", label: "Prix mensuel", type: "number", required: true },
        { name: "etat", label: "Etat", type: "select", options: [
          { value: "disponible", label: "Disponible" },
          { value: "reserve", label: "Reserve" },
          { value: "occupe", label: "Occupe" },
          { value: "maintenance", label: "Maintenance" },
        ] },
        { name: "description", label: "Description", type: "textarea" },
      ],
    },
    locations: {
      title: "Contrats",
      rows: locations,
      empty: locationEmpty,
      columns: [
        { key: "medecin_label", label: "Medecin" },
        { key: "bureau_label", label: "Bureau" },
        { key: "date_debut", label: "Debut" },
        { key: "date_fin", label: "Fin" },
        { key: "montant_mensuel", label: "Mensuel" },
        { key: "statut_label", label: "Statut", type: "status" },
      ],
      fields: [
        { name: "medecin", label: "Medecin", type: "select", options: medecinOptions, required: true },
        { name: "bureau", label: "Bureau", type: "select", options: bureauOptions, required: true },
        { name: "date_debut", label: "Date debut", type: "date", required: true },
        { name: "date_fin", label: "Date fin", type: "date", required: true },
        { name: "montant_mensuel", label: "Montant mensuel", type: "number", required: true },
        { name: "caution", label: "Caution", type: "number" },
        { name: "statut", label: "Statut", type: "select", options: [
          { value: "actif", label: "Actif" },
          { value: "termine", label: "Termine" },
          { value: "annule", label: "Annule" },
        ] },
        { name: "observations", label: "Observations", type: "textarea" },
      ],
    },
    paiements: {
      title: "Paiements",
      rows: paiements,
      empty: paiementEmpty,
      columns: [
        { key: "medecin_label", label: "Medecin" },
        { key: "bureau_label", label: "Bureau" },
        { key: "mois", label: "Mois" },
        { key: "montant", label: "Montant" },
        { key: "mode_paiement_label", label: "Mode" },
        { key: "statut_label", label: "Statut", type: "status" },
      ],
      fields: [
        { name: "contrat", label: "Contrat", type: "select", options: contratOptions, required: true },
        { name: "mois", label: "Mois", type: "date", required: true },
        { name: "montant", label: "Montant", type: "number", required: true },
        { name: "date_paiement", label: "Date paiement", type: "date" },
        { name: "mode_paiement", label: "Mode paiement", type: "select", options: [
          { value: "especes", label: "Especes" },
          { value: "virement", label: "Virement" },
          { value: "cheque", label: "Cheque" },
          { value: "carte", label: "Carte" },
        ] },
        { name: "statut", label: "Statut", type: "select", options: [
          { value: "paye", label: "Paye" },
          { value: "en_attente", label: "En attente" },
          { value: "retard", label: "Retard" },
        ] },
      ],
    },
  };

  const current = config[activeTab];

  function withDefaultSelectValues(type, draft) {
    const nextForm = { ...draft };
    config[type].fields.forEach((field) => {
      if (field.type === "select" && !nextForm[field.name] && field.options?.length) {
        nextForm[field.name] = String(field.options[0].value);
      }
    });
    return nextForm;
  }

  async function refreshAvailableBureaux(nextForm = form, nextEditingId = editingId) {
    if (!nextForm.date_debut || !nextForm.date_fin) {
      setAvailableBureaux(bureaux);
      return;
    }

    try {
      const result = await api.locationBureaux.bureaux.disponibles({
        account_id: account.id,
        date_debut: nextForm.date_debut,
        date_fin: nextForm.date_fin,
        exclude_location_id: nextEditingId || "",
      });
      setAvailableBureaux(result);
      setForm((currentForm) => {
        if (result.length === 0) return { ...currentForm, bureau: "" };
        const bureauStillAvailable = result.some((bureau) => String(bureau.id) === String(currentForm.bureau));
        return bureauStillAvailable ? currentForm : { ...currentForm, bureau: String(result[0].id) };
      });
      setModalError(result.length === 0 ? "Aucun bureau disponible pour cette periode." : "");
    } catch (error) {
      setModalError(error.message);
    }
  }

  function openCreate(type) {
    setMessage("");
    setModalError("");

    if (type === "locations" && medecins.length === 0) {
      setMessage("Ajoute d'abord au moins un medecin avant de creer un contrat.");
      return;
    }

    if (type === "locations" && bureaux.length === 0) {
      setMessage("Ajoute d'abord au moins un bureau avant de creer un contrat.");
      return;
    }

    if (type === "paiements" && locations.length === 0) {
      setMessage("Cree d'abord un contrat avant d'ajouter un paiement.");
      return;
    }

    setModal(type);
    setEditingId(null);
    const nextForm = withDefaultSelectValues(type, { ...config[type].empty, account_id: account.id });
    setForm(nextForm);
    if (type === "locations") refreshAvailableBureaux(nextForm, null);
  }

  function openEdit(type, row) {
    setMessage("");
    setModalError("");
    setModal(type);
    setEditingId(row.id);
    const nextForm = withDefaultSelectValues(type, { ...config[type].empty, ...row, account_id: account.id });
    setForm(nextForm);
    if (type === "locations") refreshAvailableBureaux(nextForm, row.id);
  }

  async function saveForm(event) {
    event.preventDefault();
    setModalError("");

    const missingField = (config[modal]?.fields || []).find((field) => field.required && !form[field.name]);
    if (missingField) {
      setModalError(`Champ obligatoire : ${missingField.label}.`);
      return;
    }

    try {
      const moduleApi = api.locationBureaux[modal];
      if (editingId) await moduleApi.update(editingId, form);
      else await moduleApi.create(form);
      setModal(null);
      await loadAll();
    } catch (error) {
      setModalError(error.message);
    }
  }

  async function remove(type, id) {
    if (!window.confirm("Confirmer la suppression ?")) return;
    try {
      await api.locationBureaux[type].remove(id, account.id);
      await loadAll();
    } catch (error) {
      setMessage(error.message);
    }
  }

  function updateField(name, value) {
    setModalError("");
    const nextForm = { ...form, [name]: value };
    setForm(nextForm);

    if (modal === "locations" && ["date_debut", "date_fin"].includes(name)) {
      refreshAvailableBureaux(nextForm, editingId);
    }
  }

  return (
    <main className="page">
      <header className="page-header">
        <div>
          <h1>Location des bureaux</h1>
          <p>Module independant pour la location des bureaux aux medecins.</p>
        </div>
        <button type="button" className="secondary-button" onClick={loadAll}><RefreshCw size={17} /> Recharger</button>
      </header>

      {message && <p className="message message-error">{message}</p>}

      <div className="tabs-bar">
        {Object.entries(config).map(([key, value]) => (
          <button type="button" key={key} className={activeTab === key ? "active" : ""} onClick={() => setActiveTab(key)}>
            {value.title}
          </button>
        ))}
      </div>

      <section className="panel">
        <div className="header-actions location-actions">
          <h2>{current.title}</h2>
          {isAdmin && <button type="button" onClick={() => openCreate(activeTab)}>{activeTab === "bureaux" ? "Ajouter bureau" : activeTab === "locations" ? "Ajouter contrat" : "Ajouter paiement"}</button>}
        </div>
        <DataTable
          columns={current.columns}
          rows={current.rows}
          canEdit={isAdmin}
          canDelete={isAdmin}
          onEdit={(row) => openEdit(activeTab, row)}
          onDelete={(id) => remove(activeTab, id)}
        />
        {activeTab === "locations" && (
          <div className="download-list">
            {locations.map((location) => (
              <a key={location.id} className="secondary-button" href={api.locationBureaux.locations.pdfUrl(location.id, account.id)} target="_blank" rel="noreferrer">
                <Download size={16} /> Contrat PDF - {location.bureau_label}
              </a>
            ))}
          </div>
        )}
      </section>

      <ModalForm
        open={Boolean(modal)}
        title={editingId ? `Modifier ${config[modal]?.title}` : `Ajouter ${config[modal]?.title}`}
        fields={config[modal]?.fields || []}
        form={form}
        formError={modalError}
        onChange={updateField}
        onSubmit={saveForm}
        onClose={() => setModal(null)}
        submitLabel={editingId ? "Enregistrer" : "Ajouter"}
      />
    </main>
  );
}

export default LocationBureaux;
