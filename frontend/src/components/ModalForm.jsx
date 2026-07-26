import { X } from "lucide-react";

function ModalForm({ open, title, fields, form, formError = "", onChange, onSubmit, onClose, submitLabel, submitDisabled = false }) {
  if (!open) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <section className="modal-card">
        <header className="modal-header">
          <div>
            <h2>{title}</h2>
            <p>Completez les informations puis enregistrez.</p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Fermer">
            <X size={18} />
          </button>
        </header>

        {formError && <p className="message message-error">{formError}</p>}

        <form className="modal-form" onSubmit={onSubmit}>
          {fields.map((field) => (
            <label key={field.name} className={field.type === "textarea" ? "field-wide" : ""}>
              <span>{field.label}{field.required ? " *" : ""}</span>
              {field.type === "select" ? (
                <select value={form[field.name] ?? ""} onChange={(event) => onChange(field.name, event.target.value)} required={field.required}>
                  {(field.options || []).map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}
                </select>
              ) : field.type === "textarea" ? (
                <textarea value={form[field.name] ?? ""} onChange={(event) => onChange(field.name, event.target.value)} required={field.required} />
              ) : (
                <input type={field.type || "text"} value={form[field.name] ?? ""} pattern={field.pattern} title={field.title} onChange={(event) => onChange(field.name, field.transform ? field.transform(event.target.value) : event.target.value)} required={field.required} />
              )}
              {field.name === "password" && <small>Minimum conseille: 8 caracteres. Laisse vide en modification pour garder l'ancien mot de passe.</small>}
            </label>
          ))}

          <div className="form-actions">
            <button type="submit" disabled={submitDisabled}>{submitLabel}</button>
            <button type="button" className="secondary-button" onClick={onClose}>Annuler</button>
          </div>
        </form>
      </section>
    </div>
  );
}

export default ModalForm;