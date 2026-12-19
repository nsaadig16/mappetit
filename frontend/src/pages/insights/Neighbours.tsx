import { BarList } from "../../charts.tsx";
import { formatPercent, RegionFilter } from "../../components.tsx";
import { useAnalytics, useFilters } from "../../queries.ts";
import Insight, { significance } from "./Insight.tsx";

type Group = { pairs: number; mean_jaccard: number | null };
type NeighbourData = {
  summary: { neighbours: Group; non_neighbours: Group; p_value: number | null };
  items: { a: { name: string }; b: { name: string }; jaccard: number; shared_ingredients: number }[];
};

// Whether countries with a common border (REST Countries) use more similar ingredients (TheMealDB).
export default function Neighbours() {
  const filters = useFilters();
  const region = filters.get("region");
  const neighbours = useAnalytics<NeighbourData>("neighbours", { limit: 15, region: region || undefined });
  const summary = neighbours.data?.data.summary;
  const items = neighbours.data?.data.items ?? [];
  const [near, far] = [summary?.neighbours.mean_jaccard, summary?.non_neighbours.mean_jaccard];
  return (
    <Insight
      query={neighbours} empty={items.length === 0}
      answer={near != null && far != null && <>Neighbours share {formatPercent(near)} of their ingredients and the rest of the countries {formatPercent(far)}. {significance(summary?.p_value)}</>}
      filters={<RegionFilter value={region} onChange={(v) => filters.setFilter("region", v)} />}
      help="Jaccard index: ingredients that both countries use, divided by the ones that at least one of them uses. Countries with fewer than 3 recipes are left out."
    >
      {summary && (
        <BarList rows={[
          { name: `Neighbours (${summary.neighbours.pairs} pairs)`, value: near ?? 0, text: formatPercent(near ?? null) },
          { name: `Not neighbours (${summary.non_neighbours.pairs} pairs)`, value: far ?? 0, text: formatPercent(far ?? null) },
        ]} />
      )}
      <h2>The most similar neighbours</h2>
      <BarList rows={items.map((p) => ({ name: `${p.a.name} – ${p.b.name}`, value: p.jaccard, text: formatPercent(p.jaccard), note: `${p.shared_ingredients} ingredients in common` }))} />
    </Insight>
  );
}
