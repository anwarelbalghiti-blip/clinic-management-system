import test from "node:test";
import assert from "node:assert/strict";
import { loadDashboardData, dashboardAppointments } from "./dashboard.js";

test("reception dashboard loads without requesting forbidden consultations", async () => {
  const api = {
    patients: { list: async () => [{ id: 1 }] },
    rendezvous: { list: async () => [{ statut: "patient_arrive" }, { statut: "annule" }, { statut: "termine" }] },
    consultations: { list: async () => { throw new Error("Forbidden"); } },
  };
  const result = await loadDashboardData(api, { role: "reception" });
  assert.equal(result.stats.patients, 1);
  assert.equal(result.stats.rendezvous, 1);
  assert.equal(result.stats.waiting, 1);
});

test("doctor dashboard preserves scoped API requests", async () => {
  const ids = [];
  const api = {
    patients: { list: async () => [] },
    rendezvous: { list: async (id) => { ids.push(id); return []; } },
    consultations: { list: async (id) => { ids.push(id); return [{}]; } },
  };
  const result = await loadDashboardData(api, { role: "medecin", medecin_id: 7 });
  assert.deepEqual(ids, [7, 7]);
  assert.equal(result.stats.consultations, 1);
});

test("daily planning excludes other days and closed appointments and sorts by time", () => {
  const rows = [
    { id: 1, date_heure: "2030-01-14T11:00:00", statut: "patient_arrive" },
    { id: 2, date_heure: "2030-01-15T10:00:00", statut: "planifie" },
    { id: 3, date_heure: "2030-01-14T09:00:00", statut: "confirme" },
    ...["termine", "annule", "absent"].map((statut) => ({ date_heure: "2030-01-14T08:00:00", statut })),
  ];
  assert.deepEqual(dashboardAppointments(rows, new Date("2030-01-14T10:00:00")).map((row) => row.id), [3, 1]);
});
