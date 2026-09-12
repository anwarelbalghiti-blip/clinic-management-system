import test from "node:test";
import assert from "node:assert/strict";
import { accounts } from "../data/roles.js";

test("role menus retain core navigation without office rentals", () => {
  for (const account of Object.values(accounts)) {
    assert.equal(account.menu.includes("Location bureaux"), false);
    assert.ok(account.menu.includes("Patients"));
    assert.ok(account.menu.includes("Assistant"));
    assert.ok(account.menu.includes(account.role === "medecin" ? "Planning" : "Rendez-vous"));
  }
});

test("API client retains clinical and authentication functions without rental calls", async () => {
  globalThis.window = { location: { hostname: "localhost" } };
  try {
    const { api } = await import("../api/client.js");
    assert.equal("locationBureaux" in api, false);
    for (const name of ["patients", "medecins", "salles", "rendezvous", "consultations"]) {
      assert.equal(typeof api[name].list, "function");
    }
    assert.equal(typeof api.consultations.startFromRendezVous, "function");
    assert.equal(typeof api.consultations.finish, "function");
    assert.equal(typeof api.chatbot.send, "function");
  } finally {
    delete globalThis.window;
  }
});
