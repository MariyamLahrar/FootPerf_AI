import { useState, type FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { KeyRound, LogOut, UserRound } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { PasswordForm } from "../../components/PasswordForm";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Field, FormError, FormGrid, TextInput } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/PageHeader";
import { RoleBadge } from "../../components/ui/RoleBadge";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors, setAccessToken } from "../../lib/api";
import { formatDateTime } from "../../lib/format";

export function SettingsPage() {
  const { user, reloadUser } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({ first_name: user?.first_name ?? "", last_name: user?.last_name ?? "", email: user?.email ?? "" });
  const [confirmLogout, setConfirmLogout] = useState(false);

  const profile = useMutation({
    mutationFn: () => adminApi.updateMe({ first_name: form.first_name || null, last_name: form.last_name || null, email: form.email }),
    onSuccess: async () => {
      await reloadUser();
      toast.success("Profil mis à jour.");
    },
  });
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
  const errors = apiFieldErrors(profile.error);

  if (!user) return null;

  function submit(event: FormEvent) {
    event.preventDefault();
    profile.mutate();
  }

  return (
    <div className="module-page">
      <PageHeader eyebrow="ADMINISTRATION" title="Paramètres" description="Votre profil administrateur et la sécurité de votre compte." />
      <div className="settings-grid">
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><UserRound size={17} /> Profil</h3><p>Rôle <RoleBadge role={user.role} /> · dernière connexion {user.last_login_at ? formatDateTime(user.last_login_at) : "—"}</p></div></div>
          <form className="stack-form" onSubmit={submit}>
            <FormGrid>
              <Field label="Prénom" error={errors.first_name}><TextInput maxLength={80} value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></Field>
              <Field label="Nom" error={errors.last_name}><TextInput maxLength={80} value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></Field>
              <Field label="Adresse e-mail" required wide error={errors.email}><TextInput type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
            </FormGrid>
            <FormError message={profile.isError ? apiErrorMessage(profile.error) : null} />
            <button type="submit" className="btn btn-primary" disabled={profile.isPending}>{profile.isPending && <span className="button-spinner" />} Enregistrer le profil</button>
          </form>
        </section>
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><KeyRound size={17} /> Mot de passe</h3><p>Le changement déconnecte vos autres sessions.</p></div></div>
          <PasswordForm onDone={() => toast.success("Mot de passe modifié. Les autres sessions ont été fermées.")} />
        </section>
        <section className="panel-card settings-card">
          <div className="panel-heading"><div><h3><LogOut size={17} /> Sessions</h3><p>Révoque tous les jetons de rafraîchissement actifs, y compris celui de cet appareil.</p></div></div>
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
