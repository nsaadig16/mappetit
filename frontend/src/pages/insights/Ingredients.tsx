import { BarList } from "../../charts.tsx";
import { formatPercent, Pager, RegionFilter, Select } from "../../components.tsx";
import type { Page } from "../../api.ts";
import { useAnalytics, useCountries, useFilters } from "../../queries.ts";
import Insight from "./Insight.tsx";

type Ingredients = { recipes: number; items: { ingredient: string; recipes: number; share: number | null }[] };

// Most used ingredients, in the world, in a region or in a country.
export default function Ingredients() {
  const filters = useFilters();
  const [region, country] = ["region", "country"].map(filters.get);
  const all = useCountries().data?.data.items ?? [];
  const countries = all.filter((c) => !region || c.region === region).map((c): [string, string] => [c.cca3, c.name]).sort((a, b) => a[1].localeCompare(b[1]));
  const ingredients = useAnalytics<Ingredients>("ingredients/top", { limit: 20, page: filters.page, region: region || undefined, country: country || undefined });
  const items = ingredients.data?.data.items ?? [];
  const place = all.find((c) => c.cca3 === country)?.name ?? region;
  return (
    <Insight
      query={ingredients} empty={items.length === 0}
      answer={filters.page === 1 && items[0] && <>{items[0].ingredient[0].toUpperCase() + items[0].ingredient.slice(1)} is in {formatPercent(items[0].share)} of the {ingredients.data?.data.recipes} recipes{place && ` of ${place}`}.</>}
      filters={<>
        <RegionFilter value={region} onChange={(v) => filters.setFilter("region", v, "country")} />
        <Select label="Country" value={country} options={[["", "All"], ...countries]} onChange={(v) => filters.setFilter("country", v)} />
      </>}
      help="The number is how many recipes use the ingredient, once per recipe."
    >
      <BarList rows={items.map((i) => ({ name: i.ingredient, value: i.recipes, note: `${formatPercent(i.share)} of the recipes` }))} />
      <Pager page={filters.page} meta={ingredients.data?.meta as Page<unknown>["meta"] | undefined} unit="ingredients" onChange={(p) => filters.setFilter("page", p)} />
    </Insight>
  );
}
