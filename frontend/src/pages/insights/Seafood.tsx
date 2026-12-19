import { BarList } from "../../charts.tsx";
import { formatPercent, RegionFilter } from "../../components.tsx";
import { useAnalytics, useFilters } from "../../queries.ts";
import Insight, { significance } from "./Insight.tsx";

type Group = { countries_with_recipes: number; recipes: number; seafood_recipes: number; seafood_share: number | null };
type SeafoodData = {
  summary: { landlocked: Group; coastal: Group; p_value: number | null };
  items: { cca3: string; name: string; landlocked: boolean; recipes: number; seafood_recipes: number; seafood_share: number | null }[];
};

// Share of fish and seafood recipes in countries with and without a coast.
export default function Seafood() {
  const filters = useFilters();
  const region = filters.get("region");
  const seafood = useAnalytics<SeafoodData>("landlocked-seafood", { limit: 15, region: region || undefined });
  const summary = seafood.data?.data.summary;
  const items = (seafood.data?.data.items ?? []).filter((c) => c.seafood_recipes > 0);
  const group = (name: string, g: Group) => ({
    name: `${name} (${g.countries_with_recipes} countries)`, value: g.seafood_share ?? 0, text: formatPercent(g.seafood_share), note: `${g.seafood_recipes} of ${g.recipes} recipes`,
  });
  return (
    <Insight
      query={seafood} empty={!summary || summary.coastal.recipes + summary.landlocked.recipes === 0}
      answer={summary && <>Fish or seafood is in {formatPercent(summary.coastal.seafood_share)} of the recipes of countries with a coast and in {formatPercent(summary.landlocked.seafood_share)} of the others. {significance(summary.p_value)}</>}
      filters={<RegionFilter value={region} onChange={(v) => filters.setFilter("region", v)} />}
      help="A recipe counts if its category is Seafood or it has fish or seafood among its ingredients. A country with very few recipes can have a high percentage by chance."
    >
      {summary && <BarList rows={[group("With a coast", summary.coastal), group("Without a coast", summary.landlocked)]} />}
      {items.length > 0 && <h2>Countries with the highest share</h2>}
      <BarList rows={items.map((c) => ({ name: c.name, value: c.seafood_share ?? 0, text: `${c.seafood_recipes} of ${c.recipes}`, note: formatPercent(c.seafood_share), to: `/map?country=${c.cca3}` }))} />
    </Insight>
  );
}
