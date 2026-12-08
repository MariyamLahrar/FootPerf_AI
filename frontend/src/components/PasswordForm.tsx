import { useState, type FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import { setAccessToken, apiErrorMessage } from "../lib/api";
import { adminApi } from "../lib/adminApi";
import { Field, FormError, TextInput } from "./ui/Field";

/** Formulaire de changement de mot de passe (politique : 10 caracteres, lettres et chiffres). */
export function PasswordForm({ onDone, submitLabel = "Mettre à jour le mot de passe" }: { onDone?: () => void; submitLabel?: string }) {
  const { reloadUser } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => adminApi.changePassword({ current_password: current, new_password: next }),
    onSuccess: async (data) => {
      setAccessToken(data.access_token);
      setCurrent("");
      setNext("");
      setConfirm("");
      await reloadUser();
      onDone?.();
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    if (next.length < 10 || !/[a-zA-Z]/.test(next) || !/\d/.test(next)) {
      setLocalError("Le nouveau mot de passe doit contenir au moins 10 caractères, dont une lettre et un chiffre.");
      return;
    }
    if (next !== confirm) {
      setLocalError("La confirmation ne correspond pas au nouveau mot de passe.");
      return;
    }
    mutation.mutate();
  }

  return (
    <form className="stack-form" onSubmit={submit}>
      <Field label="Mot de passe actuel" required>
        <TextInput type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
      </Field>
      <Field label="Nouveau mot de passe" required hint="10 caractères minimum, avec au moins une lettre et un chiffre.">
        <TextInput type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} required />
      </Field>
      <Field label="Confirmer le nouveau mot de passe" required>
        <TextInput type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required />
      </Field>
      <FormError message={localError ?? (mutation.isError ? apiErrorMessage(mutation.error) : null)} />
      <button type="submit" className="btn btn-primary" disabled={mutation.isPending}>
        {mutation.isPending && <span className="button-spinner" />} {submitLabel}
      </button>
    </form>
  );
}
