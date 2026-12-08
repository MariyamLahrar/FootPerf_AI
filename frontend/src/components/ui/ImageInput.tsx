import { useRef, useState } from "react";
import { ImagePlus, Trash2 } from "lucide-react";
import { readImage } from "../../lib/format";
import { Avatar } from "./Avatar";

interface ImageInputProps {
  value: string | null;
  name: string;
  onChange: (value: string | null) => void;
  label?: string;
}

export function ImageInput({ value, name, onChange, label = "Photo" }: ImageInputProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);

  return (
    <div className="image-input">
      <Avatar name={name || "?"} src={value} size="lg" square />
      <div>
        <span className="field-label">{label} (facultatif)</span>
        <div className="image-input-actions">
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => inputRef.current?.click()}>
            <ImagePlus size={15} /> Choisir une image
          </button>
          {value && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange(null)}>
              <Trash2 size={15} /> Retirer
            </button>
          )}
        </div>
        <small className={error ? "field-error" : "field-hint"}>{error ?? "PNG, JPEG ou WEBP — 400 Ko maximum."}</small>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif,image/svg+xml"
        hidden
        onChange={async (event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (!file) return;
          try {
            setError(null);
            onChange(await readImage(file));
          } catch (exc) {
            setError(exc instanceof Error ? exc.message : "Image invalide.");
          }
        }}
      />
    </div>
  );
}
