import {
  Bot,
  Building2,
  CalendarDays,
  ClipboardList,
  LayoutDashboard,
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

function Sidebar({ account, activePage, setActivePage }) {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <span>CP</span>
        <div>
          <strong>Clinique Pro</strong>
          <small>{account.title}</small>
        </div>
      </div>

      <nav className="sidebar-nav" aria-label="Navigation principale">
        {account.menu.map((item) => {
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
    </aside>
  );
}

export default Sidebar;
