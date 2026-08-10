import { useEffect, useRef, useState } from "react";
import { Bot, Loader2, Send } from "lucide-react";

import { api } from "../api/client";

const QUICK_ACTIONS = {
  admin: ["resume", "chercher patient", "chercher medecin", "planning aujourd'hui", "salles disponibles"],
  reception: ["chercher patient", "planning aujourd'hui", "salles disponibles", "annuler rendez-vous"],
  medecin: ["planning aujourd'hui", "chercher patient", "salles disponibles", "resume"],
};

const HELP_TEXT = {
  admin: "Assistant connecte a Django pour patients, medecins, planning, salles et resume d'activite.",
  reception: "Assistant connecte a Django pour chercher les patients, verifier le planning et preparer les rendez-vous.",
  medecin: "Assistant connecte a Django pour consulter votre planning et retrouver rapidement vos patients.",
};

function Assistant({ account }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      from: "assistant",
      text: HELP_TEXT[account.role] || "Assistant clinique connecte.",
    },
  ]);
  const messagesRef = useRef(null);

  useEffect(() => {
    if (!messagesRef.current) return;
    messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
  }, [messages, loading]);

  async function sendQuestion(customQuestion) {
    const text = (customQuestion || question).trim();
    if (!text || loading) return;

    setMessages((current) => [...current, { from: "user", text }]);
    setQuestion("");
    setLoading(true);

    try {
      const response = await api.chatbot.send({ message: text, account });
      setMessages((current) => [
        ...current,
        {
          from: "assistant",
          text: response.reply || "Action terminee.",
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          from: "assistant",
          text: error.message || "Erreur de connexion avec l'assistant.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendQuestion();
  }

  const quickActions = QUICK_ACTIONS[account.role] || QUICK_ACTIONS.reception;

  return (
    <main className="page assistant-page">
      <header className="page-header">
        <div>
          <h1>Assistant clinique</h1>
          <p>{HELP_TEXT[account.role] || "Assistant connecte a l'API Django."}</p>
        </div>
      </header>

      <section className="panel assistant-panel">
        <div className="assistant-toolbar">
          {quickActions.map((action) => (
            <button key={action} type="button" className="ghost-button" onClick={() => sendQuestion(action)} disabled={loading}>
              {action}
            </button>
          ))}
        </div>

        <div className="assistant-conversation" ref={messagesRef}>
          {messages.map((item, index) => (
            <div className={`assistant-bubble assistant-bubble-${item.from}`} key={`${item.from}-${index}`}>
              {item.from === "assistant" && <Bot size={16} />}
              <span>{item.text}</span>
            </div>
          ))}
          {loading && (
            <div className="assistant-bubble assistant-bubble-assistant">
              <Loader2 size={16} className="spin" />
              <span>Recherche en cours...</span>
            </div>
          )}
        </div>

        <form className="assistant-form" onSubmit={handleSubmit}>
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ex: chercher patient AB123, planning aujourd'hui, salles disponibles..."
            disabled={loading}
          />
          <button type="submit" disabled={!question.trim() || loading}>
            <Send size={18} />
            Envoyer
          </button>
        </form>
      </section>
    </main>
  );
}

export default Assistant;