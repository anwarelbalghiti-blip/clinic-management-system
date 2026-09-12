import {
  Bot,
  Building2,
  CalendarDays,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Settings,
  ShieldCheck,
  Stethoscope,
  UserCog,
  UserRound,
  UsersRound,
} from "lucide-react";

const icons = {
  Dashboard: LayoutDashboard,
  Patients: UsersRound,
  Medecins: Stethoscope,
  Receptionnistes: UserCog,
  "Rendez-vous": CalendarDays,
  Salles: Building2,
  Planning: CalendarDays,
  Consultations: ClipboardList,
  Assistant: Bot,
};

function Sidebar({ account, activePage, setActivePage, onLogout }) {
  const displayName = account.name || account.title || "Utilisateur";
  const initial = displayName.slice(0, 1).toUpperCase();

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <span><Stethoscope size={21} /></span>
        <div>
          <strong>Clinique Pro</strong>
          <small>Private medical suite</small>
        </div>
      </div>

      <div className="sidebar-role-card">
        <span className="avatar">{initial}</span>
        <div>
          <strong>{displayName}</strong>
          <small><ShieldCheck size={13} /> {account.title}</small>
        </div>
      </div>

      <nav className="sidebar-nav" aria-label="Navigation principale">
        {account.menu.filter((item) => Object.hasOwn(icons, item)).map((item) => {
          const Icon = icons[item] || UserRound;
          return (
            <button
              type="button"
              key={item}
              className={activePage === item ? "active" : ""}
              onClick={() => setActivePage(item)}
            >
              <Icon size={18} />
              <span>{item}</span>
            </button>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <button
          type="button"
          className={`sidebar-footer-button ${activePage === "Settings" ? "active" : ""}`}
          title="Paramètres du compte"
          onClick={() => setActivePage("Settings")}
        >
          <Settings size={17} />
          <span>Paramètres</span>
        </button>
        <button type="button" className="sidebar-footer-button logout-button" onClick={onLogout}>
          <LogOut size={17} />
          <span>Déconnexion</span>
        </button>
      </div>
    </aside>
  );
}

export default Sidebar;
