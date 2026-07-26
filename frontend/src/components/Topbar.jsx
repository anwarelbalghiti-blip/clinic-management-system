import { Bell, ShieldCheck, Sparkles } from "lucide-react";

function Topbar({ account }) {
  return (
    <header className="topbar">
      <div className="topbar-status">
        <Sparkles size={16} />
        <span>Application clinique</span>
      </div>
      <button type="button" className="topbar-icon" aria-label="Notifications">
        <Bell size={18} />
      </button>
      <div className="profile-chip">
        <span className="avatar">{account.name?.slice(0, 1) || account.title.slice(0, 1)}</span>
        <div>
          <strong>{account.name || account.title}</strong>
          <small><ShieldCheck size={13} /> {account.email}</small>
        </div>
      </div>
    </header>
  );
}

export default Topbar;
