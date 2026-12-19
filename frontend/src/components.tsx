import type { InputHTMLAttributes } from "react";
import { errorText, SOURCE_NAMES, type Page, type Quality, type Source } from "./api.ts";

// Input with its label.
export function Field({ label, ...input }: { label: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label>
      {label}
      <input {...input} />
    </label>
  );
}

// New password with the same limits as the API (8 to 128 characters).
export function NewPasswordField({ label = "Password (min. 8 characters)", required = true }) {
  return (
    <Field label={label} name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required={required} />
  );
}

// New username with the same rules as the API.
export function NewUsernameField() {
  return (
    <Field label="Username" name="username" autoComplete="off" minLength={3} maxLength={50} pattern="[a-zA-Z0-9_.\-]+" title="Letters, numbers, dots, hyphens and underscores" required />
  );
}

export function ErrorMessage({ error }: { error: unknown }) {
  return error ? <p className="error" role="alert">{errorText(error)}</p> : null;
}

// Previous / next buttons of a paginated list.
export function Pager({ page, meta, unit, onChange }: { page: number; meta?: Page<unknown>["meta"]; unit: string; onChange: (page: number) => void }) {
  const pages = Math.max(meta?.pages ?? 1, 1);
  return (
    <div className="pager">
      <button className="secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>Previous</button>
      <span>Page {page} of {pages} · {meta?.total ?? 0} {unit}</span>
      <button className="secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next</button>
    </div>
  );
}

export function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="tile">
      <span>{label}</span>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </div>
  );
}

export const formatDate = (date: string | null) => (date ? new Date(date).toLocaleString() : "—");
export const formatPercent = (share: number | null) => (share === null ? "—" : `${(share * 100).toFixed(1)}%`);

export function formatAge(hours: number | null): string {
  if (hours === null) return "never loaded";
  if (hours < 1) return "updated less than 1 h ago";
  return hours < 48 ? `updated ${Math.round(hours)} h ago` : `updated ${Math.round(hours / 24)} days ago`;
}

// Age of the data of each source, with a visible warning when it is degraded, and what is missing.
export function QualityNotice({ quality }: { quality: Quality }) {
  const sources = Object.entries(quality.sources) as [Source, NonNullable<Quality["sources"][Source]>][];
  return (
    <div className={quality.degraded ? "notice warning" : "notice"} role={quality.degraded ? "alert" : undefined}>
      {quality.degraded && <p><strong>⚠ Degraded data.</strong> A source is failing or out of date. You are seeing the last data we saved.</p>}
      <p>{sources.map(([source, s]) => `${SOURCE_NAMES[source]}: ${formatAge(s.age_hours)}`).join(" · ")}</p>
      {quality.missing.length > 0 && (
        <details>
          <summary>What is missing ({quality.missing.length})</summary>
          <ul>{quality.missing.map((text) => <li key={text}>{text}</li>)}</ul>
        </details>
      )}
    </div>
  );
}
