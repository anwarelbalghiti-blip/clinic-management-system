import { Bell, Database, Moon, ShieldCheck } from "lucide-react";

const settings = [
  { icon: Moon, label: "Interface sombre", enabled: true },
  { icon: Bell, label: "Notifications planning", enabled: true },
  { icon: ShieldCheck, label: "Accès par rôle", enabled: true },
  { icon: Database, label: "Données", enabled: true },
];

function Settings({ account }) {
  return (
    <main className="page settings-page">
      <header className="page-header">
        <div>
          <h1>Paramètres</h1>
        </div>
      </header>

      <section className="settings-grid">
        {settings.map((item) => {
          const Icon = item.icon;
          return (
            <article className="panel settings-card" key={item.label}>
              <span className="settings-icon"><Icon size={18} /></span>
              <div>
                <h2>{item.label}</h2>
              </div>
              <span className={`settings-toggle ${item.enabled ? "active" : ""}`} aria-label={item.enabled ? "Activé" : "Désactivé"}>
                <i />
              </span>
            </article>
          );
        })}
      </section>
    </main>
  );
}

export default Settings;
