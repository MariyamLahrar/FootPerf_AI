import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Lock, Mail, Shield, UserRound } from "lucide-react";
import { useAuth } from "../../auth/AuthContext";
import { PasswordForm } from "../../components/PasswordForm";
import { AvailabilityBadge, PlayerQuery, SectionCard } from "../../components/player/PlayerUI";
import { Avatar } from "../../components/ui/Avatar";
import { DemoBadge } from "../../components/ui/Badge";
import { Field, FormError, FormGrid, TextInput } from "../../components/ui/Field";
import { ImageInput } from "../../components/ui/ImageInput";
import { PageHeader } from "../../components/ui/PageHeader";
import { useToast } from "../../components/ui/Toast";
import { adminApi } from "../../lib/adminApi";
import { apiErrorMessage, apiFieldErrors } from "../../lib/api";
import { footLabels, formatDate, positionLabels, sportStatusLabels } from "../../lib/format";
import { playerApi, type PlayerProfile } from "../../lib/playerApi";

export function PlayerProfilePage() {
  const query = useQuery({ queryKey: ["player", "profile"], queryFn: playerApi.profile });
  return (
    <div className="module-page player-page">
      <PageHeader eyebrow="MON ESPACE" title="Mon profil" description="Vos informations personnelles et votre fiche sportive officielle." />
      <PlayerQuery isLoading={query.isLoading} error={query.error} onRetry={() => void query.refetch()}>
        {query.data && <ProfileContent profile={query.data} />}
      </PlayerQuery>
    </div>
  );
}

function LockedRow({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="locked-row">
      <dt>{label}</dt>
      <dd>{value ?? "—"}</dd>
    </div>
  );
}

function ProfileContent({ profile }: { profile: PlayerProfile }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { user, reloadUser } = useAuth();
  const name = `${profile.first_name} ${profile.last_name}`;
  const [form, setForm] = useState({ photo: profile.photo, birth_date: profile.birth_date ?? "", nationality: profile.nationality ?? "" });
  const [email, setEmail] = useState(user?.email ?? "");

  useEffect(() => {
    setForm({ photo: profile.photo, birth_date: profile.birth_date ?? "", nationality: profile.nationality ?? "" });
  }, [profile]);

  const save = useMutation({
    mutationFn: () => playerApi.updateProfile({ photo: form.photo, birth_date: form.birth_date || null, nationality: form.nationality.trim() || null }),
    onSuccess: (data) => {
      queryClient.setQueryData(["player", "profile"], data);
      void queryClient.invalidateQueries({ queryKey: ["player", "dashboard"] });
      toast.success("Informations personnelles enregistrées.");
    },
  });
  const saveEmail = useMutation({
    mutationFn: () => adminApi.updateMe({ email: email.trim() }),
    onSuccess: async () => {
      await reloadUser();
      void queryClient.invalidateQueries({ queryKey: ["player", "profile"] });
      toast.success("Adresse e-mail mise à jour.");
    },
  });
  const errors = apiFieldErrors(save.error);
  const emailErrors = apiFieldErrors(saveEmail.error);
  const maxBirth = new Date(new Date().getFullYear() - 10, 11, 31).toISOString().slice(0, 10);

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  return (
    <div className="player-profile-layout">
      <section className="panel-card player-id-card">
        <div className="player-id-top">
          <Avatar name={name} src={profile.photo} size="xl" />
          {profile.jersey_number !== null && <span className="player-id-number">#{profile.jersey_number}</span>}
        </div>
        <h2>{name} {profile.is_demo && <DemoBadge />}</h2>
        <p>{positionLabels[profile.primary_position]} · {profile.team_name ?? "Sans équipe"}</p>
        <AvailabilityBadge availability={profile.availability} />
        <dl className="player-id-facts">
          <div><dt>Âge</dt><dd>{profile.age ?? "—"}</dd></div>
          <div><dt>Taille</dt><dd>{profile.height_cm ? `${profile.height_cm} cm` : "—"}</dd></div>
          <div><dt>Poids</dt><dd>{profile.weight_kg ? `${profile.weight_kg} kg` : "—"}</dd></div>
          <div><dt>Pied</dt><dd>{profile.strong_foot ? footLabels[profile.strong_foot] : "—"}</dd></div>
        </dl>
      </section>

      <div className="player-profile-forms">
        <SectionCard title="Informations personnelles" icon={<UserRound size={16} />} subtitle="Vous pouvez modifier votre photo, votre date de naissance et votre nationalité.">
          <form className="stack-form" onSubmit={submit}>
            <ImageInput value={form.photo} name={name} label="Photo de profil" onChange={(photo) => setForm({ ...form, photo })} />
            <FormGrid>
              <Field label="Prénom" hint="Modifiable par le club uniquement"><TextInput value={profile.first_name} disabled /></Field>
              <Field label="Nom" hint="Modifiable par le club uniquement"><TextInput value={profile.last_name} disabled /></Field>
              <Field label="Date de naissance" error={errors.birth_date}>
                <TextInput type="date" max={maxBirth} value={form.birth_date} onChange={(e) => setForm({ ...form, birth_date: e.target.value })} />
              </Field>
              <Field label="Nationalité" error={errors.nationality}>
                <TextInput maxLength={60} value={form.nationality} onChange={(e) => setForm({ ...form, nationality: e.target.value })} />
              </Field>
            </FormGrid>
            <FormError message={save.isError && !Object.keys(errors).length ? apiErrorMessage(save.error) : null} />
            <button type="submit" className="btn btn-primary" disabled={save.isPending}>{save.isPending && <span className="button-spinner" />} Enregistrer mes informations</button>
          </form>
        </SectionCard>

        <SectionCard title="Fiche sportive officielle" icon={<Shield size={16} />} subtitle="Gérée par le club : contactez le staff pour toute correction." actions={<span className="locked-tag"><Lock size={12} /> Verrouillée</span>}>
          <dl className="locked-grid">
            <LockedRow label="Équipe" value={profile.team_name} />
            <LockedRow label="Catégorie · saison" value={profile.team_category ? `${profile.team_category} · ${profile.team_season ?? "—"}` : null} />
            <LockedRow label="Numéro de maillot" value={profile.jersey_number} />
            <LockedRow label="Poste principal" value={positionLabels[profile.primary_position]} />
            <LockedRow label="Poste secondaire" value={profile.secondary_position ? positionLabels[profile.secondary_position] : null} />
            <LockedRow label="Pied fort" value={profile.strong_foot ? footLabels[profile.strong_foot] : null} />
            <LockedRow label="Taille" value={profile.height_cm ? `${profile.height_cm} cm` : null} />
            <LockedRow label="Poids" value={profile.weight_kg ? `${profile.weight_kg} kg` : null} />
            <LockedRow label="Arrivée au club" value={profile.joined_at ? formatDate(profile.joined_at) : null} />
            <LockedRow label="Statut sportif" value={sportStatusLabels[profile.sport_status]} />
            <LockedRow label="Disponibilité" value={<AvailabilityBadge availability={profile.availability} />} />
          </dl>
        </SectionCard>

        <div className="settings-grid player-settings-pair">
          <SectionCard title="Adresse e-mail" icon={<Mail size={16} />} subtitle="Identifiant de connexion">
            <form className="stack-form" onSubmit={(e) => { e.preventDefault(); saveEmail.mutate(); }}>
              <Field label="Adresse e-mail" required error={emailErrors.email}>
                <TextInput type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
              </Field>
              <FormError message={saveEmail.isError && !emailErrors.email ? apiErrorMessage(saveEmail.error) : null} />
              <button type="submit" className="btn btn-ghost" disabled={saveEmail.isPending || email.trim() === user?.email}>
                {saveEmail.isPending && <span className="button-spinner" />} Mettre à jour l’e-mail
              </button>
            </form>
          </SectionCard>
          <SectionCard title="Mot de passe" icon={<KeyRound size={16} />} subtitle="Le changement ferme vos autres sessions.">
            <PasswordForm onDone={() => toast.success("Mot de passe modifié.")} />
          </SectionCard>
        </div>
      </div>
    </div>
  );
}
