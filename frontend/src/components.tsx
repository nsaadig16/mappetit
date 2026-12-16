import type { InputHTMLAttributes } from "react";
import { errorText } from "./api.ts";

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
