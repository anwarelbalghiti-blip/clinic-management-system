import { Activity, Menu, Moon, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { motion } from "framer-motion";
import LuxuryButton from "./LuxuryButton";

const links = ["Features", "Pricing", "Testimonials", "FAQ"];

function Navbar({ setPage }) {
  const [open, setOpen] = useState(false);

  return (
    <motion.header
      initial={{ y: -22, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      className="fixed left-1/2 top-4 z-50 w-[min(1120px,calc(100%-24px))] -translate-x-1/2 rounded-3xl border border-white/10 bg-night/70 px-4 py-3 shadow-glass backdrop-blur-2xl"
    >
      <nav className="flex items-center justify-between gap-4">
        <button onClick={() => setPage("home")} className="flex items-center gap-3 rounded-2xl text-white">
          <span className="grid h-10 w-10 place-items-center rounded-2xl bg-gradient-to-br from-primary to-accent shadow-glow">
            <Activity size={20} />
          </span>
          <span className="text-base font-semibold">Clinique Pro</span>
        </button>
        <div className="hidden items-center gap-7 lg:flex">
          {links.map((link) => (
            <a key={link} href={`#${link.toLowerCase()}`} className="text-sm font-medium text-slate-300 transition hover:text-white">
              {link}
            </a>
          ))}
        </div>
        <div className="hidden items-center gap-3 lg:flex">
          <span className="inline-flex items-center gap-2 rounded-2xl border border-white/10 bg-white/[.06] px-3 py-2 text-sm text-slate-300">
            <Moon size={15} /> Dark by default
          </span>
          <LuxuryButton variant="ghost" onClick={() => setPage("login")}>Login</LuxuryButton>
          <LuxuryButton onClick={() => setPage("dashboard")}><Sparkles size={17} /> Dashboard</LuxuryButton>
        </div>
        <button className="grid h-11 w-11 place-items-center rounded-2xl border border-white/10 bg-white/[.06] text-white lg:hidden" onClick={() => setOpen(!open)}>
          {open ? <X /> : <Menu />}
        </button>
      </nav>
      {open && (
        <div className="mt-4 grid gap-2 border-t border-white/10 pt-4 lg:hidden">
          {links.map((link) => <a key={link} href={`#${link.toLowerCase()}`} className="rounded-2xl px-3 py-3 text-slate-200 hover:bg-white/10">{link}</a>)}
          <LuxuryButton variant="ghost" onClick={() => setPage("login")}>Login</LuxuryButton>
          <LuxuryButton onClick={() => setPage("dashboard")}>Dashboard</LuxuryButton>
        </div>
      )}
    </motion.header>
  );
}

export default Navbar;
