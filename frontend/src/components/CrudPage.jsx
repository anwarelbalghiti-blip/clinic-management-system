import { useEffect, useMemo, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, Plus, RefreshCw } from "lucide-react";
import DataTable from "./DataTable";
import ModalForm from "./ModalForm";

function CrudPage({
  title,
  description = "Gestion connectee a Django et PostgreSQL.",
  apiModule,
  emptyForm,
  fields,
  columns,
  canCreate = true,
  canEdit = true,
  canDelete = true,
  listParam = null,
  onFormChange = null,
  formError = "",
  submitDisabled = false,
  validateForm = null,
}) {
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [localFormError, setLocalFormError] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const visibleFields = useMemo(
    () => fields.map((field) => ({
      ...field,
      required: ["password", "password_confirm"].includes(field.name) ? !editingId : field.required,
    })),
    [fields, editingId]
  );

  function showMessage(text, type = "info") {
    setMessage(text);
    setMessageType(type);
  }

  async function loadRows() {
    setLoading(true);
    try {
      setRows(await apiModule.list(listParam));
      setMessage("");
    } catch (error) {
      showMessage(error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm(emptyForm);
    setLocalFormError("");
    onFormChange?.(emptyForm, null);
    setModalOpen(true);
  }

  function openEdit(row) {
    const nextForm = { ...emptyForm, ...row, password: "", password_confirm: "" };
    setEditingId(row.id);
    setForm(nextForm);
    setLocalFormError("");
    onFormChange?.(nextForm, row.id);
    setModalOpen(true);
  }

  function closeModal() {
    setEditingId(null);
    setForm(emptyForm);
    setLocalFormError("");
    setModalOpen(false);
  }

  function updateField(name, value) {
    const nextForm = { ...form, [name]: value };
    setForm(nextForm);
    setLocalFormError("");
    onFormChange?.(nextForm, editingId);
  }

  async function submitForm(event) {
    event.preventDefault();
    if (submitDisabled) return;

    const validationError = validateForm?.(form, editingId) || "";
    if (validationError) {
      setLocalFormError(validationError);
      return;
    }

    setSaving(true);
    try {
      if (editingId) {
        await apiModule.update(editingId, form);
        showMessage(`${title}: modification enregistree.`, "success");
      } else {
        await apiModule.create(form);
        showMessage(`${title}: ajout enregistre.`, "success");
      }
      closeModal();
      await loadRows();
    } catch (error) {
      showMessage(error.message, "error");
      setLocalFormError(error.message);
    } finally {
      setSaving(false);
    }
  }

  async function deleteRow(id) {
    if (!window.confirm("Confirmer la suppression ?")) return;
    try {
      await apiModule.remove(id);
      showMessage(`${title}: suppression enregistree.`, "success");
      await loadRows();
    } catch (error) {
      showMessage(error.message, "error");
    }
  }

  useEffect(() => {
    loadRows();
  }, [listParam]);

  return (
    <main className="page page-enter">
      <header className="page-header">
        <div>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        <div className="header-actions">
          <button type="button" className="secondary-button" onClick={loadRows} disabled={loading}>
            <RefreshCw size={17} /> Recharger
          </button>
          {canCreate && (
            <button type="button" onClick={openCreate}>
              <Plus size={18} /> Nouveau
            </button>
          )}
        </div>
      </header>

      {message && (
        <p className={`message message-${messageType}`}>
          {messageType === "error" ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}
          {message}
        </p>
      )}
      {loading && <p className="loading-line"><Loader2 size={18} className="spin" /> Chargement des donnees...</p>}

      <DataTable columns={columns} rows={rows} onEdit={openEdit} onDelete={deleteRow} canEdit={canEdit} canDelete={canDelete} />

      <ModalForm
        open={modalOpen}
        title={editingId ? `Modifier ${title}` : `Ajouter ${title}`}
        fields={visibleFields}
        form={form}
        formError={localFormError || formError}
        onChange={updateField}
        onSubmit={submitForm}
        onClose={closeModal}
        submitDisabled={submitDisabled || saving}
        submitLabel={saving ? "Enregistrement..." : editingId ? "Enregistrer" : "Ajouter"}
      />
    </main>
  );
}

export default CrudPage;
