import { useEffect, useRef, useState } from "react";
import { Bot, Loader2, Send, RotateCcw } from "lucide-react";

import "../styles/assistant.css";
import { api } from "../api/client";

const QUICK_ACTIONS = {
  admin: ["aide", "resume", "chercher patient", "chercher medecin", "planning aujourd'hui", "salles disponibles"],
  reception: ["aide", "chercher patient", "planning aujourd'hui", "salles disponibles", "annuler rendez-vous"],
  medecin: ["aide", "planning aujourd'hui", "chercher patient", "resume"],
};

function Assistant({ account }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [error, setError] = useState("");
  const [messages, setMessages] = useState([{ from: "assistant", text: "Bonjour." }]);
  const messagesRef = useRef(null);
  useEffect(() => {
    let active = true;
    setHistoryLoading(true);
    api.chatbot.history().then(({ messages: history }) => {
      if (active) setMessages(history.length ? history.map((item) => ({ from: item.role, text: item.content })) : [{ from: "assistant", text: "Bonjour. Je peux vous aider a retrouver un patient, consulter le planning et preparer un rendez-vous. Que souhaitez-vous faire ?" }]);
    }).catch((err) => { if (active) setError(err.message); })
      .finally(() => { if (active) setHistoryLoading(false); });
    return () => { active = false; };
  }, [account.id]);

  async function clearConversation() {
    setLoading(true);
    try {
      await api.chatbot.clear();
      setMessages([{ from: "assistant", text: "Nouvelle conversation. Comment puis-je vous aider ?" }]);
      setError("");
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }

  useEffect(() => {
    if (!messagesRef.current) return;
    messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
  }, [messages, loading]);

  async function sendQuestion(customQuestion) {
    const text = (customQuestion || question).trim();
    if (!text || loading || historyLoading) return;
    setMessages((current) => [...current, { from: "user", text }]);
    setQuestion("");
    setLoading(true);
    setError("");
    try {
      const response = await api.chatbot.send(text);
      setMessages((current) => [...current, { from: "assistant", text: response.reply || "Aucune reponse disponible. Reformulez votre demande.", failed: response.success === false }]);
    } catch (error) {
      setError(error.message || "Connexion interrompue. Reessayez.");
      setQuestion(text);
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
          <p>Patients, planning et informations du cabinet.</p>
        </div>
        <button type="button" className="secondary-button" onClick={clearConversation} disabled={loading || historyLoading}><RotateCcw size={16} /> Nouvelle conversation</button>
      </header>
      <section className="panel assistant-panel">
        <div className="assistant-toolbar">
          {quickActions.map((action) => (
            <button key={action} type="button" className="ghost-button" onClick={() => sendQuestion(action)} disabled={loading || historyLoading}>{action}</button>
          ))}
        </div>
        <div className="assistant-conversation" ref={messagesRef} role="log" aria-live="polite" aria-label="Conversation">
          {messages.map((item, index) => (
            <div className={`assistant-bubble assistant-bubble-${item.from}${item.failed ? " assistant-bubble-error" : ""}`} key={`${item.from}-${index}`}>
              {item.from === "assistant" && <Bot size={16} />}
              <span>{item.text}</span>
            </div>
          ))}
          {(loading || historyLoading) && (
            <div className="assistant-bubble assistant-bubble-assistant">
              <Loader2 size={16} className="spin" />
              <span>Recherche en cours...</span>
            </div>
          )}
        </div>
        <form className="assistant-form" onSubmit={handleSubmit}>
          {error && <p className="message message-error" role="alert">{error}</p>}
          <textarea maxLength={4000} aria-label="Votre question" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ex. : Quel est le prochain rendez-vous de Hamza ?" disabled={loading || historyLoading} />
          <button type="submit" disabled={!question.trim() || loading || historyLoading}><Send size={18} /> Envoyer</button>
        </form>
      </section>
    </main>
  );
}

export default Assistant;
