import { useState } from "react";

function Assistant({ account }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");

  const helper = {
    admin: "Je peux aider a retrouver un patient, verifier un medecin ou consulter l'activite.",
    reception: "Je peux aider a trouver un creneau et preparer une prise de rendez-vous.",
    medecin: "Je peux aider a retrouver un dossier patient ou le planning du jour.",
  }[account.role];

  function sendQuestion() {
    const text = question.trim();
    if (!text) {
      setAnswer("Veuillez saisir une demande.");
      return;
    }

    const response = {
      admin: "Action conseillee: verifiez les modules Patients, Medecins, Rendez-vous ou Consultations selon votre besoin.",
      reception: "Action conseillee: ouvrez Rendez-vous, choisissez l'ID patient, l'ID medecin, la date et le motif, puis cliquez sur Ajouter.",
      medecin: "Action conseillee: ouvrez Planning pour les rendez-vous, puis Consultations pour enregistrer le diagnostic et le traitement.",
    }[account.role];

    setAnswer(response);
  }

  return (
    <main className="page">
      <header className="page-header">
        <div>
          <h1>Assistant metier</h1>
          <p>{helper}</p>
        </div>
      </header>
      <section className="panel">
        <textarea value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ecrire une demande..." />
        <div className="form-actions"><button type="button" onClick={sendQuestion}>Envoyer</button></div>
        {answer && <p className="message">{answer}</p>}
      </section>
    </main>
  );
}

export default Assistant;
