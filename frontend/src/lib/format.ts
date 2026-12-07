import type { User, UserRole } from "../types";

export const roleLabels: Record<UserRole, string> = {
  admin: "Administrateur",
  staff: "Staff technique",
  player: "Joueur",
};

export function displayName(user: Pick<User, "email">): string {
  return user.email.split("@")[0];
}

export function initials(email: string): string {
  return email.split("@")[0].slice(0, 2).toUpperCase();
}

const dateFormatter = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

const dateTimeFormatter = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export function formatDate(value: string): string {
  return dateFormatter.format(new Date(value));
}

export function formatDateTime(value: string): string {
  return dateTimeFormatter.format(new Date(value));
}
