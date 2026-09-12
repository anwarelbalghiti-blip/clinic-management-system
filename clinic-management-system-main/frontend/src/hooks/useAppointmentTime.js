import { useEffect, useState } from "react";

// Refresh eligibility while the page stays open; the API remains authoritative.
export function useAppointmentNow() {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}

export default function useAppointmentTime() {
  const now = useAppointmentNow();
  return (appointment) => new Date(appointment.date_heure).getTime() <= now;
}
