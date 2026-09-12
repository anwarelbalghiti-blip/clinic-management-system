import { Bell, CalendarClock, ChevronDown, Command, LogOut, Mail, Search, ShieldCheck, UserRound, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";

const roleLabels = {
  admin: "Administrateur",
  reception: "Réceptionniste",
  medecin: "Médecin",
};

function formatDate(value) {
  if (!value) return "Date non renseignée";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

function notificationTitle(rdv) {
  const patient = rdv.patient_nom || "Patient";
  const medecin = rdv.medecin_nom || "Médecin";
  return `${patient} avec ${medecin}`;
}

function Topbar({ account, activePage, setActivePage, onLogout }) {
  const [profileOpen, setProfileOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [rendezvous, setRendezvous] = useState([]);
  const [seenIds, setSeenIds] = useState([]);

  const displayName = account.name || account.title || "Utilisateur";
  const initial = displayName.slice(0, 1).toUpperCase();
  const roleLabel = roleLabels[account.role] || account.role || "Compte";
  const storageKey = `clinique_seen_rdv_${account?.id || account?.email || "guest"}`;
  const medecinId = account?.role === "medecin" ? account.medecin_id : null;

  useEffect(() => {
    try {
      setSeenIds(JSON.parse(localStorage.getItem(storageKey) || "[]"));
    } catch {
      setSeenIds([]);
    }
  }, [storageKey]);

  async function loadNotifications() {
    if (!account) return;
    try {
      const rows = await api.rendezvous.list(medecinId);
      const sortedRows = Array.isArray(rows)
        ? [...rows].sort((a, b) => new Date(b.date_heure) - new Date(a.date_heure)).slice(0, 8)
        : [];
      setRendezvous(sortedRows);
    } catch (error) {
      console.warn("[TOPBAR NOTIFICATIONS]", error.message);
      setRendezvous([]);
    }
  }

  useEffect(() => {
    loadNotifications();
    const timer = window.setInterval(loadNotifications, 30000);
    return () => window.clearInterval(timer);
  }, [account?.id, account?.email, medecinId]);

  const unreadCount = useMemo(
    () => rendezvous.filter((rdv) => !seenIds.includes(rdv.id)).length,
    [rendezvous, seenIds]
  );

  function toggleNotifications() {
    const nextOpen = !notificationsOpen;
    setNotificationsOpen(nextOpen);
    setProfileOpen(false);
    if (nextOpen) {
      const nextSeen = Array.from(new Set([...seenIds, ...rendezvous.map((rdv) => rdv.id)]));
      setSeenIds(nextSeen);
      localStorage.setItem(storageKey, JSON.stringify(nextSeen));
    }
  }

  function openTargetRendezVous() {
    setNotificationsOpen(false);
    setActivePage?.(account?.role === "medecin" ? "Planning" : "Rendez-vous");
  }

  return (
    <header className="topbar topbar-simple">
      <div className="topbar-context">
        <span>Clinique Pro / {roleLabel}</span>
        <strong>{activePage || "Dashboard"}</strong>
      </div>

      <label className="global-search">
        <Search size={17} />
        <input type="search" placeholder="Rechercher patient, rendez-vous, dossier..." aria-label="Recherche globale" />
        <kbd><Command size={12} /> K</kbd>
      </label>

      <div className="notification-wrap">
        <button
          type="button"
          className="topbar-icon notification-button notification-bell-right notif-hda-profil"
          onClick={toggleNotifications}
          aria-label="Notifications rendez-vous"
          title="Notifications"
        >
          <Bell size={18} />
          {unreadCount > 0 && <span className="notification-badge">{unreadCount}</span>}
        </button>

        {notificationsOpen && (
          <section className="notification-panel">
            <div className="notification-panel-head">
              <div>
                <strong>Notifications</strong>
                <small>{account.role === "medecin" ? "Votre planning" : "Rendez-vous ajoutés"}</small>
              </div>
              <button type="button" className="notification-close" onClick={() => setNotificationsOpen(false)} aria-label="Fermer">
                <X size={16} />
              </button>
            </div>

            <div className="notification-list">
              {rendezvous.length === 0 ? (
                <div className="notification-empty">Aucun rendez-vous récent.</div>
              ) : (
                rendezvous.map((rdv) => (
                  <button type="button" className="notification-item" key={rdv.id} onClick={openTargetRendezVous}>
                    <span className="notification-item-icon"><CalendarClock size={16} /></span>
                    <span>
                      <strong>{notificationTitle(rdv)}</strong>
                      <small>{formatDate(rdv.date_heure)} - {rdv.motif || "Motif non renseigné"}</small>
                    </span>
                  </button>
                ))
              )}
            </div>
          </section>
        )}
      </div>

      <div className="profile-menu">
        <button
          type="button"
          className="profile-chip profile-button"
          onClick={() => {
            setProfileOpen((value) => !value);
            setNotificationsOpen(false);
          }}
          aria-haspopup="menu"
          aria-expanded={profileOpen}
        >
          <span className="avatar">{initial}</span>
          <div>
            <strong>{displayName}</strong>
            <small><ShieldCheck size={13} /> {roleLabel}</small>
          </div>
          <ChevronDown size={16} className={profileOpen ? "chevron-open" : ""} />
        </button>

        {profileOpen && (
          <section className="profile-panel" role="menu">
            <div className="profile-panel-head">
              <span className="avatar avatar-large">{initial}</span>
              <div>
                <strong>{displayName}</strong>
                <small>{roleLabel}</small>
              </div>
            </div>

            <div className="profile-info">
              <span><Mail size={15} /> Email</span>
              <strong>{account.email || "Non renseigné"}</strong>
            </div>

            <div className="profile-info">
              <span><UserRound size={15} /> Interface</span>
              <strong>{account.title || roleLabel}</strong>
            </div>

            <button type="button" className="danger-button profile-logout" onClick={onLogout}>
              <LogOut size={17} /> Déconnexion
            </button>
          </section>
        )}
      </div>
    </header>
  );
}

export default Topbar;
