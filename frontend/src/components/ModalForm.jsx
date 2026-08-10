import { useState } from "react";
import { Eye, EyeOff, X } from "lucide-react";

function ModalForm({ open, title, fields, form, formError = "", onChange, onSubmit, onClose, submitLabel, submitDisabled = false }) {
  const [visiblePasswords, setVisiblePasswords] = useState({});

  if (!open) return null;

  function togglePassword(name) {
    setVisiblePasswords((current) => ({ ...current, [name]: !current[name] }));
  }

  function renderField(field) {
    if (field.type === "select") {
      return (
        <select value={form[field.name] ?? ""} onChange={(event) => onChange(field.name, event.target.value)} required={field.required}>
          {(field.options || []).map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}
        </select>
      );
    }

    if (field.type === "textarea") {
      return (
        <textarea value={form[field.name] ?? ""} onChange={(event) => onChange(field.name, event.target.value)} required={field.required} />
      );
    }

    if (field.type === "password") {
      const isVisible = Boolean(visiblePasswords[field.name]);
      return (
        <div className="password-input">
          <input
            type={isVisible ? "text" : "password"}
            value={form[field.name] ?? ""}
            pattern={field.pattern}
            title={field.title}
            onChange={(event) => onChange(field.name, field.transform ? field.transform(event.target.value) : event.target.value)}
            required={field.required}
            autoComplete="new-password"
          />
          <button
            type="button"
            className="password-toggle"
            onClick={() => togglePassword(field.name)}
            aria-label={isVisible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
            title={isVisible ? "Masquer" : "Afficher"}
          >
            {isVisible ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        </div>
      );
    }

    return (
      <input
        type={field.type || "text"}
        value={form[field.name] ?? ""}
        pattern={field.pattern}
        title={field.title}
        onChange={(event) => onChange(field.name, field.transform ? field.transform(event.target.value) : event.target.value)}
        required={field.required}
      />
    );
  }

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
              {renderField(field)}
              {field.helper && <small>{field.helper}</small>}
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
