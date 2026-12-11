import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { KeyRound, LogOut, ShieldCheck, UserRound } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { PasswordForm } from "../../components/PasswordForm";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { PageHeader } from "../../components/ui/PageHeader";
import { RoleBadge } from "../../components/ui/RoleBadge";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, setAccessToken } from "../../lib/api";
import { formatDateTime } from "../../lib/format";

export function PlayerSettingsPage() {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [confirmLogout, setConfirmLogout] = useState(false);
  const logoutAll = useMutation({
    mutationFn: adminApi.logoutAll,
    onSuccess: () => {
      setAccessToken(null);
      navigate("/login", { replace: true });
    },
    onError: (error) => {
      setConfirmLogout(false);
      toast.error(apiErrorMessage(error));
    },
  });
  if (!user) return null;

  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="COMPTE" title="Paramètres" description="Sécurité de votre compte et sessions actives." />
      <div className="settings-grid">
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><UserRound size={17} /> Compte</h3><p>Rôle <RoleBadge role={user.role} /></p></div></div>
          <dl className="locked-grid">
            <div className="locked-row"><dt>Adresse e-mail</dt><dd>{user.email}</dd></div>
            <div className="locked-row"><dt>Dernière connexion</dt><dd>{user.last_login_at ? formatDateTime(user.last_login_at) : "—"}</dd></div>
            <div className="locked-row"><dt>Compte créé le</dt><dd>{formatDateTime(user.created_at)}</dd></div>
          </dl>
          <p className="muted-note">Vos informations personnelles se modifient depuis <Link to="/player/profil">Mon profil</Link>.</p>
        </section>
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><KeyRound size={17} /> Mot de passe</h3><p>10 caractères minimum, lettres et chiffres. Le changement ferme vos autres sessions.</p></div></div>
          <PasswordForm onDone={() => toast.success("Mot de passe modifié. Les autres sessions ont été fermées.")} />
        </section>
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><ShieldCheck size={17} /> Confidentialité</h3><p>Vos réponses de bien-être et vos RPE ne sont visibles que par vous et le staff habilité. Les autres joueurs n’y ont jamais accès.</p></div></div>
          <div className="panel-heading"><div><h3><LogOut size={17} /> Sessions</h3><p>Déconnecte tous vos appareils, y compris celui-ci.</p></div></div>
          <button type="button" className="btn btn-danger" onClick={() => setConfirmLogout(true)}><LogOut size={16} /> Se déconnecter de tous les appareils</button>
        </section>
      </div>
      <ConfirmDialog
        open={confirmLogout}
        title="Fermer toutes les sessions ?"
        message="Vous serez déconnecté de tous vos appareils, y compris celui-ci."
        confirmLabel="Tout déconnecter"
        pending={logoutAll.isPending}
        onClose={() => setConfirmLogout(false)}
        onConfirm={() => logoutAll.mutate()}
      />
    </div>
  );
}
