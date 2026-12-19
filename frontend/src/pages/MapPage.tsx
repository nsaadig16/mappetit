import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../icons.tsx";
import { countRecipes, PageHeader, Pager, QualityNotice, QueryState, RecipePhoto } from "../components.tsx";
import { useCountries, useFilters, useRecipes, type CountryRow } from "../queries.ts";
import WorldMap, { mapCountries } from "../WorldMap.tsx";

type Entry = { id: string; name: string; recipes: number };
// Search without accents or capital letters: "cote" finds "Côte d'Ivoire".
const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

// List of countries. Without a search, only the ones with recipes.
function CountryList({ entries, onSelect }: { entries: Entry[]; onSelect: (id: string) => void }) {
  const [search, setSearch] = useState("");
  const text = plain(search.trim());
  const found = entries.filter((e) => (text ? plain(e.name).includes(text) : e.recipes > 0));
  return (
    <>
      <label>
        Search a country
        <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Japan, Morocco…" />
      </label>
      {found.length === 0 && <p className="empty" role="status">No country matches “{search}”.</p>}
      <ul className="country-list">
        {found.map((e) => (
          <li key={e.id}><button onClick={() => onSelect(e.id)}><span>{e.name}</span><small>{e.recipes || "none"}</small></button></li>
        ))}
      </ul>
    </>
  );
}

// Data and recipes of the selected country.
function CountryPanel({ entry, row, page, onPage, onClose }: { entry: Entry; row?: CountryRow; page: number; onPage: (page: number) => void; onClose: () => void }) {
  const recipes = useRecipes({ country: entry.id, page, limit: 8 }, row !== undefined);
  return (
    <>
      <button className="link back" onClick={onClose}><Icon name="back" />All countries</button>
      <h2>{entry.name}</h2>
      {row ? (
        <>
          <p className="muted">{[row.region, `${row.population.toLocaleString("en")} people`, countRecipes(row.recipes)].filter(Boolean).join(" · ")}</p>
          <QueryState query={recipes} height={480}>
            <ul className="recipe-list">
              {recipes.data?.data.map((r) => (
                <li key={r.id}><Link to={`/recipes/${r.id}`}><RecipePhoto recipe={r} size="small" /><span><strong>{r.name}</strong><small>{r.category}</small></span></Link></li>
              ))}
            </ul>
            {(recipes.data?.meta.pages ?? 1) > 1 && <Pager page={page} meta={recipes.data?.meta} unit="recipes" onChange={onPage} />}
          </QueryState>
        </>
      ) : <p>TheMealDB has no recipes from this country yet. Try one of the green ones.</p>}
    </>
  );
}

// World map: choosing a country, on the map or in the list, shows its recipes.
export default function MapPage() {
  const countries = useCountries();
  const filters = useFilters();
  const rows = useMemo(() => new Map(countries.data?.data.items.map((c) => [c.cca3, c])), [countries.data]);
  const recipes = useMemo(() => new Map([...rows].map(([id, row]) => [id, row.recipes])), [rows]);
  const entries = useMemo<Entry[]>(() => {
    const others = mapCountries.filter((c) => c.id && !rows.has(c.id)).map((c) => ({ id: c.id!, name: c.name, recipes: 0 }));
    return [...[...rows.values()].map((c) => ({ id: c.cca3, name: c.name, recipes: c.recipes })), ...others.sort((a, b) => a.name.localeCompare(b.name))];
  }, [rows]);
  const selected = entries.find((e) => e.id === filters.get("country"));
  const select = (id: string) => filters.setFilter("country", id);

  return (
    <>
      <PageHeader title="World map">Choose a country to see what is cooked there.</PageHeader>
      <QueryState query={countries} height={560}>
        <div className="map-page">
          <WorldMap recipes={recipes} selected={selected?.id ?? ""} onSelect={select} />
          <section className="card map-panel" aria-label="Countries and recipes">
            {selected
              ? <CountryPanel key={selected.id} entry={selected} row={rows.get(selected.id)} page={filters.page} onPage={(p) => filters.setFilter("page", p)} onClose={() => select("")} />
              : <CountryList entries={entries} onSelect={select} />}
          </section>
        </div>
      </QueryState>
      {countries.data && <QualityNotice quality={countries.data.quality} />}
    </>
  );
}
