import { useEffect, useRef, useState } from "react";
import { Bot, Loader2, Send, X } from "lucide-react";

import { api } from "../api/client";

function ChatWidget({ account }) {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [messages, setMessages] = useState([
    { from: "assistant", text: "Bonjour. Comment puis-je vous aider ?" },
  ]);
  const messagesRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    let active = true;
    setHistoryLoading(true);
    api.chatbot.history()
      .then(({ messages: history }) => {
        if (!active) return;
        setMessages(history.length
          ? history.map((item) => ({ from: item.role, text: item.content }))
          : [{ from: "assistant", text: "Bonjour. Comment puis-je vous aider ?" }]);
      })
      .catch((error) => {
        if (active) setMessages([{ from: "assistant", text: error.message || "Impossible de charger la conversation." }]);
      })
      .finally(() => { if (active) setHistoryLoading(false); });
    return () => { active = false; };
  }, [open, account?.id]);

  useEffect(() => {
    if (!open || !messagesRef.current) return;
    messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
  }, [open, messages]);

  async function sendMessage(event) {
    event.preventDefault();
    const cleanMessage = message.trim();
    if (!cleanMessage || loading || historyLoading) return;
    setMessages((current) => [...current, { from: "user", text: cleanMessage }]);
    setMessage("");
    setLoading(true);
    try {
      const response = await api.chatbot.send(cleanMessage);
      setMessages((current) => [...current, { from: "assistant", text: response.reply || "Action terminee." }]);
    } catch (error) {
      setMessages((current) => [...current, { from: "assistant", text: error.message || "Erreur de connexion avec l'assistant." }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <button type="button" className="chat-floating-button" onClick={() => setOpen(true)} aria-label="Ouvrir l'assistant clinique" title="Assistant clinique"><Bot size={22} /></button>
      {open && (
        <section className="chat-widget" aria-label="Assistant clinique">
          <header className="chat-header">
            <div><strong>Assistant clinique</strong></div>
            <button type="button" className="chat-close" onClick={() => setOpen(false)} aria-label="Fermer"><X size={18} /></button>
          </header>
          <div className="chat-messages" ref={messagesRef}>
            {messages.map((item, index) => <div className={`chat-message chat-message-${item.from}`} key={`${item.from}-${index}`}>{item.text}</div>)}
            {(loading || historyLoading) && <div className="chat-message chat-message-assistant chat-message-loading"><Loader2 size={16} className="spin" /> {historyLoading ? "Chargement de la conversation..." : "Recherche en cours..."}</div>}
          </div>
          <form className="chat-form" onSubmit={sendMessage}>
            <input type="text" value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Message" aria-label="Message a envoyer" disabled={loading || historyLoading} />
            <button type="submit" disabled={!message.trim() || loading || historyLoading} aria-label="Envoyer"><Send size={18} /></button>
          </form>
        </section>
      )}
    </>
  );
}

export default ChatWidget;
