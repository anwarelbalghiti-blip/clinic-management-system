import { motion } from "framer-motion";
import { Bell, Database, Moon, ShieldCheck } from "lucide-react";
import GlassCard from "../components/GlassCard";

const settings = [
  { icon: Moon, label: "Dark mode", text: "Enabled by default for premium focus." },
  { icon: Bell, label: "Smart notifications", text: "Appointment and consultation signals." },
  { icon: ShieldCheck, label: "Role security", text: "Admin, reception and doctor access." },
  { icon: Database, label: "Data layer", text: "Ready for Django and PostgreSQL APIs." },
];

function Settings() {
  return (
    <motion.main initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="mx-auto max-w-6xl">
      <p className="text-sm font-semibold uppercase tracking-[.25em] text-accent">Settings</p>
      <h2 className="mt-3 text-4xl font-semibold md:text-5xl">Workspace preferences</h2>
      <div className="mt-8 grid gap-5 md:grid-cols-2">
        {settings.map((item, index) => {
          const Icon = item.icon;
          return (
            <GlassCard key={item.label} delay={index * .06} className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                <span className="grid h-12 w-12 place-items-center rounded-2xl bg-white/10 text-accent"><Icon /></span>
                <div>
                  <h3 className="font-semibold">{item.label}</h3>
                  <p className="mt-1 text-sm text-slate-400">{item.text}</p>
                </div>
              </div>
              <button className="h-8 w-14 rounded-full bg-gradient-to-r from-primary to-accent p-1">
                <span className="block h-6 w-6 translate-x-6 rounded-full bg-white" />
              </button>
            </GlassCard>
          );
        })}
      </div>
    </motion.main>
  );
}

export default Settings;
