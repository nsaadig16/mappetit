import { countRecipes, PageHeader, Pager, QueryState, RecipeCard, Select } from "../components.tsx";
import { useAnalytics, useCountries, useFilters, useRecipes } from "../queries.ts";

// All the recipes, with a search by name and filters by category and country.
export default function Recipes() {
  const filters = useFilters();
  const [q, category, country] = ["q", "category", "country"].map(filters.get);
  const recipes = useRecipes({ q: q || undefined, category: category || undefined, country: country || undefined, page: filters.page, limit: 24 });
  const categories = useAnalytics<{ items: { category: string }[] }>("catalog/categories").data?.data.items.map((c) => c.category).sort() ?? [];
  const countries = (useCountries().data?.data.items ?? []).map((c): [string, string] => [c.cca3, c.name]).sort((a, b) => a[1].localeCompare(b[1]));
  return (
    <>
      <PageHeader title="Recipes">{recipes.data ? `${countRecipes(recipes.data.meta.total)} found.` : "Search by name, category or country."}</PageHeader>
      <div className="filters">
        {/* The key empties the box if the search is removed with the back button. */}
        <form key={q} role="search" onSubmit={(e) => { e.preventDefault(); filters.setFilter("q", String(new FormData(e.currentTarget).get("q")).trim()); }}>
          <label>Name<input type="search" name="q" defaultValue={q} maxLength={100} placeholder="Curry, soup…" /></label>
          <button>Search</button>
        </form>
        <Select label="Category" value={category} options={[["", "All"], ...categories]} onChange={(v) => filters.setFilter("category", v)} />
        <Select label="Country" value={country} options={[["", "All"], ...countries]} onChange={(v) => filters.setFilter("country", v)} />
      </div>
      <QueryState query={recipes} empty={recipes.data?.data.length === 0} emptyText="No recipe matches this search. Remove a filter or try another word." height={640}>
        <div className="recipe-grid">{recipes.data?.data.map((r) => <RecipeCard key={r.id} recipe={r} />)}</div>
        <Pager page={filters.page} meta={recipes.data?.meta} unit="recipes" onChange={(p) => { filters.setFilter("page", p); scrollTo(0, 0); }} />
      </QueryState>
    </>
  );
}
