const configuredApiUrl = import.meta.env?.VITE_API_URL?.replace(/\/$/, "");
const API_HOST = window.location.hostname === "localhost" ? "localhost" : "127.0.0.1";
const API_URL = configuredApiUrl || `http://${API_HOST}:8000/api`;

function cleanHtmlError(text) {
  if (!text) return "Erreur inconnue.";
  if (!text.trim().startsWith("<")) return text;

  const title = text.match(/<title>(.*?)<\/title>/i)?.[1];
  const exception = text.match(/<pre class="exception_value">(.*?)<\/pre>/i)?.[1];
  const compact = [title, exception]
    .filter(Boolean)
    .map((value) => value.replaceAll("&quot;", '"').replaceAll("&#x27;", "'").replace(/\s+/g, " ").trim())
    .join(" - ");

  return compact || "Erreur serveur Django. Consulte le terminal Django pour le traceback.";
}

function queryString(params = {}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") search.set(key, value);
  });
  const value = search.toString();
  return value ? `?${value}` : "";
}

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length !== 2) return "";
  return decodeURIComponent(parts.pop().split(";").shift() || "");
}

function csrfToken() {
  return getCookie("csrftoken");
}

async function request(path, options = {}) {
  let response;
  const method = (options.method || "GET").toUpperCase();
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const unsafeMethod = !["GET", "HEAD", "OPTIONS", "TRACE"].includes(method);

  if (unsafeMethod) {
    const token = csrfToken();
    if (token) headers["X-CSRFToken"] = token;
  }

  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      credentials: "include",
      headers,
    });
  } catch {
    throw new Error("Django n'est pas joignable. Lance d'abord python manage.py runserver.");
  }

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text();

  if (!response.ok) {
    if (payload && typeof payload === "object") {
      throw new Error(payload.error || payload.detail || payload.reply || `Erreur HTTP ${response.status}`);
    }
    throw new Error(cleanHtmlError(payload) || `Erreur HTTP ${response.status}`);
  }

  return payload;
}

function withMedecinFilter(path, medecinId) {
  return medecinId ? `${path}?medecin_id=${medecinId}` : path;
}

export const api = {
  login: (email, password) => request("/accounts/login/", { method: "POST", body: JSON.stringify({ email, password }) }),
  session: () => request("/accounts/session/"),
  patients: {
    list: () => request("/patients/"),
    create: (data) => request("/patients/", { method: "POST", body: JSON.stringify(data) }),
    update: (id, data) => request(`/patients/${id}/`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id) => request(`/patients/${id}/`, { method: "DELETE" }),
  },
  receptionnistes: {
    list: () => request("/accounts/receptionnistes/"),
    create: (data) => request("/accounts/receptionnistes/", { method: "POST", body: JSON.stringify(data) }),
    update: (id, data) => request(`/accounts/receptionnistes/${id}/`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id) => request(`/accounts/receptionnistes/${id}/`, { method: "DELETE" }),
  },
  medecins: {
    list: () => request("/medecins/"),
    create: (data) => request("/medecins/", { method: "POST", body: JSON.stringify(data) }),
    update: (id, data) => request(`/medecins/${id}/`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id) => request(`/medecins/${id}/`, { method: "DELETE" }),
  },
  salles: {
    list: () => request("/salles/"),
    disponibles: (params) => request(`/salles/disponibles/${queryString(params)}`),
    create: (data) => request("/salles/", { method: "POST", body: JSON.stringify(data) }),
    update: (id, data) => request(`/salles/${id}/`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id) => request(`/salles/${id}/`, { method: "DELETE" }),
  },
  rendezvous: {
    list: (medecinId) => request(withMedecinFilter("/rendezvous/", medecinId)),
    verify: (params) => request(`/rendezvous/verifier/${queryString(params)}`),
    create: (data) => request("/rendezvous/", { method: "POST", body: JSON.stringify(data) }),
    update: (id, data) => request(`/rendezvous/${id}/`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id) => request(`/rendezvous/${id}/`, { method: "DELETE" }),
    action: (id, action) => request(`/rendezvous/${id}/${action}/`, { method: "POST" }),
  },
  consultations: {
    list: (medecinId) => request(withMedecinFilter("/consultations/", medecinId)),
    listByPatient: (patientId) => request(`/consultations/?patient_id=${patientId}`),
    create: (data) => request("/consultations/", { method: "POST", body: JSON.stringify(data) }),
    startFromRendezVous: (rdvId) => request(`/consultations/from-rendezvous/${rdvId}/`, { method: "POST" }),
    finish: (id, data) => request(`/consultations/${id}/terminer/`, { method: "POST", body: JSON.stringify(data) }),
    update: (id, data) => request(`/consultations/${id}/`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id) => request(`/consultations/${id}/`, { method: "DELETE" }),
  },
  chatbot: {
    history: () => request("/chatbot/"),
    clear: () => request("/chatbot/", { method: "DELETE" }),
    send: (message) => request("/chatbot/", { method: "POST", body: JSON.stringify({ message }) }),
  },
};
