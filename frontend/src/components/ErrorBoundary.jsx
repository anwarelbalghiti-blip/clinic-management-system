import { Component } from "react";
import { AlertTriangle, RefreshCcw } from "lucide-react";

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Erreur interface." };
  }

  componentDidCatch(error, info) {
    console.error("Erreur React:", error, info);
  }

  render() {
    if (!this.state.hasError) return this.props.children;

    return (
      <main className="crash-screen">
        <section className="crash-card">
          <AlertTriangle size={34} />
          <h1>Une erreur est survenue</h1>
          <p>{this.state.message}</p>
          <button type="button" onClick={() => window.location.reload()}>
            <RefreshCcw size={18} />
            Recharger l'application
          </button>
        </section>
      </main>
    );
  }
}

export default ErrorBoundary;
