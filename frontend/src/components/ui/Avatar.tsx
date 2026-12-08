import { initials } from "../../lib/format";

interface AvatarProps {
  name: string;
  src?: string | null;
  size?: "sm" | "md" | "lg" | "xl";
  square?: boolean;
}

export function Avatar({ name, src, size = "md", square = false }: AvatarProps) {
  const className = `avatar avatar-${size}${square ? " avatar-square" : ""}`;
  if (src) return <img className={`${className} avatar-img`} src={src} alt={name} />;
  return (
    <span className={className} aria-hidden="true">
      {initials(name)}
    </span>
  );
}
