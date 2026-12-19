import { DataTable, ShareChart } from "../../charts.tsx";
import { RegionFilter } from "../../components.tsx";
import { useAnalytics, useFilters, type Coverage } from "../../queries.ts";
import Insight from "./Insight.tsx";

const MAX_ROWS = 12;
type Row = { name?: string; region: string | null; population: number; recipes: number };

// Share of the population (REST Countries) next to the share of the recipes (TheMealDB).
// Without a filter there is one row per region; with it, one per country of the region.
export default function Population() {
  const filters = useFilters();
  const region = filters.get("region");
  const coverage = useAnalytics<Coverage<Row>>("coverage", { group_by: region ? "country" : "region", limit: 100, region: region || undefined });
  const items = coverage.data?.data.items ?? [];
  const population = items.reduce((sum, i) => sum + i.population, 0);
  const recipes = items.reduce((sum, i) => sum + i.recipes, 0);
  // The percentages are over all the rows, also the ones not shown.
  const rows = items.filter((i) => i.recipes > 0).slice(0, MAX_ROWS).map((i) => ({
    name: i.name ?? i.region ?? "Unknown",
    population: population ? (100 * i.population) / population : 0,
    recipes: recipes ? (100 * i.recipes) / recipes : 0,
  }));
  const top = rows.reduce<(typeof rows)[number] | undefined>((a, b) => (a && a.recipes - a.population >= b.recipes - b.population ? a : b), undefined);
  return (
    <Insight
      query={coverage} empty={recipes === 0}
      answer={top && <>{top.name} has {top.population.toFixed(0)}% of the people and {top.recipes.toFixed(0)}% of the recipes{region && ` of ${region}`}.</>}
      filters={<RegionFilter value={region} onChange={(v) => filters.setFilter("region", v)} />}
      help={<>If the orange bar is longer than the blue one, there are more recipes than the population would suggest.{region && ` Up to ${MAX_ROWS} countries are shown, the ones with the most recipes.`}</>}
    >
      <ShareChart rows={rows} />
      <DataTable head={[region ? "Country" : "Region", "% of population", "% of recipes"]} rows={rows.map((r) => [r.name, r.population.toFixed(1), r.recipes.toFixed(1)])} />
    </Insight>
  );
}
