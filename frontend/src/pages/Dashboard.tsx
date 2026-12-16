import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api, type Envelope } from "../api.ts";
import { useMe } from "../auth.ts";
import { CorrelationChart, DataTable, IngredientsChart, ShareChart, type Point } from "../charts.tsx";
import { ErrorMessage, formatPercent, QualityNotice, Tile } from "../components.tsx";

type CoverageItem = { name?: string; region: string | null; population: number; recipes: number };
type Coverage = {
  summary: { total_recipes: number; mapped_recipes: number; mapped_share: number | null; countries: number; countries_with_recipes: number; country_coverage: number | null };
  items: CoverageItem[];
};
type Ingredients = { recipes: number; distinct_ingredients: number; items: { ingredient: string; recipes: number; share: number | null }[] };
type Correlation = { rho: number | null; p_value: number | null; n: number; strength: string | null; interpretation: string; points: Point[] };

const X_LABELS = { population: "Population", area: "Area (km²)", density: "Inhabitants per km²", borders: "Number of borders" };
const MAX_COUNTRIES = 12;

function useAnalytics<T>(path: string, params: Record<string, string | number | undefined>) {
  return useQuery({
    queryKey: ["analytics", path, params],
    queryFn: async () => (await api.get<Envelope<T>>(`/analytics/${path}`, { params })).data,
    placeholderData: keepPreviousData,
  });
}

// Title and explanation of a chart; shows the error, the loading text or the empty text instead of the chart.
function ChartSection({ title, help, query, empty, children }: { title: string; help: string; query: { error: unknown; isPending: boolean }; empty: boolean; children: ReactNode }) {
  return (
    <section>
      <h2>{title}</h2>
      <p>{help}</p>
      {query.error ? <ErrorMessage error={query.error} /> : query.isPending ? <p>Loading…</p> : empty ? <p>There is no data yet.</p> : children}
    </section>
  );
}

// User dashboard: totals, data quality and charts that compare TheMealDB with REST Countries.
export default function Dashboard() {
  const me = useMe();
  const [region, setRegion] = useState("");
  const [x, setX] = useState<keyof typeof X_LABELS>("population");
  const filter = { region: region || undefined };
  const regions = useAnalytics<Coverage>("coverage", { group_by: "region", sort: "name", limit: 100 });
  // Without a filter there is one row per region; with it, one row per country of the region.
  const coverage = useAnalytics<Coverage>("coverage", { group_by: region ? "country" : "region", limit: 100, ...filter });
  const ingredients = useAnalytics<Ingredients>("ingredients/top", { limit: 10, ...filter });
  const correlation = useAnalytics<Correlation>("correlation", { x, y: "recipes", ...filter });

  const summary = coverage.data?.data.summary;
  const items = coverage.data?.data.items ?? [];
  const population = items.reduce((sum, i) => sum + i.population, 0);
  const recipes = items.reduce((sum, i) => sum + i.recipes, 0);
  // The percentages are over all the rows, also those not shown.
  const shares = items
    .filter((i) => i.recipes > 0 || !region)
    .slice(0, MAX_COUNTRIES)
    .map((i) => ({
      name: i.name ?? i.region ?? "Unknown",
      population: population ? (100 * i.population) / population : 0,
      recipes: recipes ? (100 * i.recipes) / recipes : 0,
    }));
  const top = ingredients.data?.data.items ?? [];
  // A logarithmic axis cannot show a 0; the number of borders is small, so it uses a linear one.
  const logX = x !== "borders";
  const allPoints = correlation.data?.data.points ?? [];
  const points = logX ? allPoints.filter((p) => p.x > 0) : allPoints;

  return (
    <>
      <h1>Hello, {me.data?.username}</h1>
      {coverage.data && <QualityNotice quality={coverage.data.quality} />}
      <label className="filter">
        Region
        <select value={region} onChange={(e) => setRegion(e.target.value)}>
          <option value="">All the world</option>
          {regions.data?.data.items.map((i) => i.region && <option key={i.region}>{i.region}</option>)}
        </select>
      </label>

      {summary && (
        <div className="tiles">
          <Tile label="Recipes with a known cuisine (world)" value={summary.total_recipes.toLocaleString()} note={`${formatPercent(summary.mapped_share)} linked to a country`} />
          <Tile label="Countries with recipes" value={`${summary.countries_with_recipes} of ${summary.countries}`} note={formatPercent(summary.country_coverage)} />
          <Tile label="Different ingredients" value={ingredients.data?.data.distinct_ingredients.toLocaleString() ?? "…"} note={`in ${ingredients.data?.data.recipes ?? "…"} recipes`} />
        </div>
      )}

      <ChartSection
        title={region ? `Recipes and population in ${region}` : "Recipes and population by region"}
        help={`If the orange bar is longer, the ${region ? "country" : "region"} has more recipes than its population would suggest.${region ? ` Up to ${MAX_COUNTRIES} countries, the ones with the most recipes; percentages of the whole region.` : ""}`}
        query={coverage} empty={recipes === 0}
      >
        <ShareChart rows={shares} />
        <DataTable head={[region ? "Country" : "Region", "% of population", "% of recipes"]} rows={shares.map((s) => [s.name, s.population.toFixed(1), s.recipes.toFixed(1)])} />
      </ChartSection>

      <ChartSection title="Do bigger countries have more recipes?" help="Each dot is a country with recipes. Horizontal: REST Countries. Vertical: TheMealDB." query={correlation} empty={points.length === 0}>
        <label className="filter">
          Compare recipes with
          <select value={x} onChange={(e) => setX(e.target.value as keyof typeof X_LABELS)}>
            {Object.entries(X_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <CorrelationChart points={points} xLabel={X_LABELS[x]} logX={logX} />
        <p>
          <strong>Spearman ρ = {correlation.data?.data.rho?.toFixed(2) ?? "—"}</strong> ({correlation.data?.data.n} countries). {correlation.data?.data.interpretation}
        </p>
        <DataTable head={["Country", X_LABELS[x], "Recipes"]} rows={points.map((p) => [p.name, p.x.toLocaleString(undefined, { maximumFractionDigits: 1 }), p.y])} />
      </ChartSection>

      <ChartSection title="Most used ingredients" help={`Number of recipes that use each ingredient${region ? ` in ${region}` : ""}.`} query={ingredients} empty={top.length === 0}>
        <IngredientsChart rows={top} />
        <DataTable head={["Ingredient", "Recipes", "% of recipes"]} rows={top.map((i) => [i.ingredient, i.recipes, formatPercent(i.share)])} />
      </ChartSection>
    </>
  );
}
