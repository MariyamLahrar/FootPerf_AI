import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";

export function NotFoundPage() {
  return (
    <main className="not-found-page">
      <span className="not-found-code">404</span>
      <h1>Cette page n’existe pas</h1>
      <p>Le lien est invalide ou la page a été déplacée.</p>
      <Link to="/" className="not-found-link"><ArrowLeft size={17} /> Retour à l’accueil</Link>
    </main>
  );
}
