import { KeyRound, LogOut } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { PasswordForm } from "../components/PasswordForm";
import { useToast } from "../components/ui/Toast";

/** Ecran impose apres creation de compte ou reinitialisation du mot de passe. */
export function ForcedPasswordChange() {
  const { user, signOut } = useAuth();
  const toast = useToast();
  return (
    <main className="forced-password-page">
      <section className="panel-card forced-password-card">
        <span className="login-heading-icon"><KeyRound size={20} /></span>
        <h1>Définissez votre mot de passe</h1>
        <p>
          Le compte <strong>{user?.email}</strong> utilise un mot de passe temporaire. Choisissez un mot de passe
          personnel pour accéder à votre espace.
        </p>
        <PasswordForm submitLabel="Enregistrer et continuer" onDone={() => toast.success("Mot de passe mis à jour.")} />
        <button type="button" className="text-button forced-signout" onClick={() => void signOut()}>
          <LogOut size={14} /> Se déconnecter
        </button>
      </section>
    </main>
  );
}
