import { useState } from "react";
import { ArrowRight, LockKeyhole, Mail, ShieldCheck } from "lucide-react";
import { api } from "../api/client";

function Login({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submitLogin(event) {
    event.preventDefault();
    setLoading(true);
    try {
      const account = await api.login(email.trim(), password);
      setError("");
      onLogin(account);
    } catch (err) {
      setError(err.message || "Email ou mot de passe incorrect.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-screen secure-login-screen">
      <section className="login-card secure-login-card">
        <div className="brand-mark">CP</div>
        <div className="secure-login-heading">
          <span><ShieldCheck size={16} /> Acces securise</span>
          <h2>Connexion</h2>
          <p>Connectez-vous avec votre compte clinique.</p>
        </div>

        {error && <div className="error-message">{error}</div>}

        <form onSubmit={submitLogin} autoComplete="on">
          <label htmlFor="login-email">Email</label>
          <div className="input-icon">
            <Mail size={18} />
            <input
              id="login-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="username"
              placeholder="email@clinique.ma"
              required
            />
          </div>

          <label htmlFor="login-password">Mot de passe</label>
          <div className="input-icon">
            <LockKeyhole size={18} />
            <input
              id="login-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              placeholder="Votre mot de passe"
              required
            />
          </div>

          <button type="submit" disabled={loading || !email.trim() || !password}>
            {loading ? "Verification..." : "Se connecter"} <ArrowRight size={18} />
          </button>
        </form>
      </section>
    </main>
  );
}

export default Login;