import { useState } from "react";
import { ArrowRight, Crown, Eye, EyeOff, LockKeyhole, Mail, ShieldCheck } from "lucide-react";
import { api } from "../api/client";

function Login({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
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
      <section className="login-brand-panel" aria-label="Presentation Clinique Pro">
        <div className="brand-mark login-brand-mark"><Crown size={26} /></div>
        <h1>Clinique Pro</h1>
      </section>

      <section className="login-card secure-login-card login-card-centered">
        <div className="secure-login-heading login-heading-centered">
          <span><ShieldCheck size={15} /> Acces professionnel</span>
          <h2>Connexion</h2>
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
          <div className="input-icon login-password-field">
            <LockKeyhole size={18} />
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              placeholder="Votre mot de passe"
              required
            />
            <button
              type="button"
              className="login-password-toggle"
              onClick={() => setShowPassword((value) => !value)}
              aria-label={showPassword ? "Masquer le mot de passe" : "Afficher le mot de passe"}
              title={showPassword ? "Masquer" : "Afficher"}
            >
              {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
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
