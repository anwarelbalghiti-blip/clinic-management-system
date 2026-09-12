import test from "node:test";
import assert from "node:assert/strict";
import { isAppointmentArchived, matchesAppointmentFilter } from "./appointmentArchive.js";

const start = Date.parse("2030-01-14T10:00:00+01:00");
const rdv = { date_heure: "2030-01-14T10:00:00+01:00", duree_minutes: 45, statut: "planifie" };

test("future open appointments stay out of Archive", () => {
  assert.equal(isAppointmentArchived(rdv, start - 1), false);
  assert.equal(isAppointmentArchived({ ...rdv, statut: "termine" }, start - 1), true);
});

test("the scheduled end does not archive an unfinished appointment", () => {
  const end = start + 45 * 60_000;
  assert.equal(matchesAppointmentFilter(rdv, "actifs", end - 1), true);
  assert.equal(matchesAppointmentFilter(rdv, "archive", end - 1), false);
  assert.equal(matchesAppointmentFilter(rdv, "actifs", end), true);
  assert.equal(matchesAppointmentFilter(rdv, "archive", end), false);
  assert.equal(matchesAppointmentFilter(rdv, "tous", end), true);
  assert.equal(rdv.statut, "planifie");
});

test("manual completion archives immediately and preserves original status", () => {
  const finished = { ...rdv, statut: "termine" };
  assert.equal(matchesAppointmentFilter(finished, "archive", start), true);
  assert.equal(matchesAppointmentFilter(finished, "actifs", start), false);
  assert.equal(matchesAppointmentFilter(finished, "termine", start), true);
});
