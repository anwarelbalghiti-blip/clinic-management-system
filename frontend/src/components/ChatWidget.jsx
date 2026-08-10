import { useEffect, useRef, useState } from "react";
import { Bot, Loader2, Send, X } from "lucide-react";

import { api } from "../api/client";

function ChatWidget({ account }) {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      from: "assistant",
      text:
        "Bonjour. Je peux chercher un patient, consulter le planning, lister les salles disponibles ou annuler un rendez-vous selon votre role.",
    },
  ]);
  const messagesRef = useRef(null);

  useEffect(() => {
    if (!open || !messagesRef.current) return;
    messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
  }, [open, messages]);

  async function sendMessage(event) {
    event.preventDefault();
    const cleanMessage = message.trim();
    if (!cleanMessage || loading) return;

    setMessages((current) => [...current, { from: "user", text: cleanMessage }]);
    setMessage("");
    setLoading(true);

    try {
      const response = await api.chatbot.send({
        message: cleanMessage,
        account,
      });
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

  return (
    <>
      <button
        type="button"
        className="chat-floating-button"
        onClick={() => setOpen(true)}
        aria-label="Ouvrir l'assistant clinique"
        title="Assistant clinique"
      >
        <Bot size={22} />
      </button>

      {open && (
        <section className="chat-widget" aria-label="Assistant clinique">
          <header className="chat-header">
            <div>
              <strong>Assistant clinique</strong>
              <small>{account?.title || "Compte connecte"}</small>
            </div>
            <button type="button" className="chat-close" onClick={() => setOpen(false)} aria-label="Fermer">
              <X size={18} />
            </button>
          </header>

          <div className="chat-messages" ref={messagesRef}>
            {messages.map((item, index) => (
              <div className={`chat-message chat-message-${item.from}`} key={`${item.from}-${index}`}>
                {item.text}
              </div>
            ))}
            {loading && (
              <div className="chat-message chat-message-assistant chat-message-loading">
                <Loader2 size={16} className="spin" />
                Recherche en cours...
              </div>
            )}
          </div>

          <form className="chat-form" onSubmit={sendMessage}>
            <input
              type="text"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Ex: planning aujourd'hui"
              aria-label="Message a envoyer"
              disabled={loading}
            />
            <button type="submit" disabled={!message.trim() || loading} aria-label="Envoyer">
              <Send size={18} />
            </button>
          </form>
        </section>
      )}
    </>
  );
}

export default ChatWidget;