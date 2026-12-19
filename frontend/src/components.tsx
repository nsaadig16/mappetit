import { Component, useState, type InputHTMLAttributes, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { errorText, SOURCE_NAMES, type Page, type Quality, type Source } from "./api.ts";
import { useRegions, type Recipe } from "./queries.ts";

// Title of a page, also shown in the browser tab.
export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="page-header">
      <title>{`${title} · Mappetit`}</title>
      <h1>{title}</h1>
      {children && <p className="lead">{children}</p>}
    </div>
  );
}

// If a page fails to load or to draw, shows a message instead of a blank screen.
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="card" role="alert">
        <h2>This page could not be shown</h2>
        <p>Reload it to get the latest version of the web.</p>
        <button onClick={() => location.reload()}>Reload</button>
      </div>
    );
  }
}

// Gray block with the size of the content that is loading.
export function Skeleton({ height }: { height: number }) {
  return <div className="skeleton" style={{ height }} role="status" aria-label="Loading" />;
}

// Shows the error, the loading block or the empty text of a query, or its content when there is data.
export function QueryState({ query, empty = false, emptyText = "There is no data for this filter.", height = 320, children }: {
  query: { error: unknown; isPending: boolean; isPlaceholderData: boolean };
  empty?: boolean; emptyText?: string; height?: number; children: ReactNode;
}) {
  if (query.error) return <ErrorMessage error={query.error} />;
  if (query.isPending) return <Skeleton height={height} />;
  if (empty) return <p className="empty">{emptyText}</p>;
  return <div className={query.isPlaceholderData ? "updating" : undefined} aria-busy={query.isPlaceholderData}>{children}</div>;
}

export function Select({ label, value, options, onChange }: { label: string; value: string; options: (string | [string, string])[]; onChange: (value: string) => void }) {
  return (
    <label className="filter">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => (typeof o === "string" ? <option key={o}>{o}</option> : <option key={o[0]} value={o[0]}>{o[1]}</option>))}
      </select>
    </label>
  );
}

export function RegionFilter({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const regions = useRegions().data?.data.items.filter((r) => r.recipes > 0).map((r) => r.region).sort() ?? [];
  // While the list loads, the region of the URL is already an option.
  const options = value && !regions.includes(value) ? [value, ...regions] : regions;
  return <Select label="Region" value={value} options={[["", "All the world"], ...options]} onChange={onChange} />;
}

// Photo of a recipe from TheMealDB, in the size that is needed. Without a photo (or if it fails) shows its initial.
export function RecipePhoto({ recipe, size, alt = "" }: { recipe: Recipe; size: "small" | "medium" | "large"; alt?: string }) {
  const [failed, setFailed] = useState(false);
  if (!recipe.thumbnail_url || failed) return <div className="photo no-photo" aria-hidden="true">{recipe.name[0]}</div>;
  return <img className="photo" src={`${recipe.thumbnail_url}/${size}`} alt={alt} loading="lazy" onError={() => setFailed(true)} />;
}

export function RecipeCard({ recipe }: { recipe: Recipe }) {
  return (
    <Link className="recipe-card" to={`/recipes/${recipe.id}`}>
      <div className="frame"><RecipePhoto key={recipe.id} recipe={recipe} size="medium" /></div>
      <strong>{recipe.name}</strong>
      <span>{[recipe.area, recipe.category].filter(Boolean).join(" · ")}</span>
    </Link>
  );
}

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

// State with a color and a text, so it never depends only on the color.
export function Badge({ tone, children }: { tone: "good" | "warn" | "bad" | "busy"; children: ReactNode }) {
  return <span className={`badge ${tone}`}>{children}</span>;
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

export const countRecipes = (n: number) => `${n.toLocaleString("en")} ${n === 1 ? "recipe" : "recipes"}`;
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
    <footer className={quality.degraded ? "notice warning" : "notice"} role={quality.degraded ? "alert" : undefined}>
      {quality.degraded && <p><strong>Degraded data.</strong> A source is failing or out of date. You are seeing the last data we saved.</p>}
      <p>{sources.map(([source, s]) => `${SOURCE_NAMES[source]}: ${formatAge(s.age_hours)}`).join(" · ")}</p>
      {quality.missing.length > 0 && (
        <details>
          <summary>What is missing ({quality.missing.length})</summary>
          <ul>{quality.missing.map((text) => <li key={text}>{text}</li>)}</ul>
        </details>
      )}
    </footer>
  );
}
