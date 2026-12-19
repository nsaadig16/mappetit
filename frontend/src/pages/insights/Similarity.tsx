import { BarList } from "../../charts.tsx";
import { formatPercent, Select } from "../../components.tsx";
import { useAnalytics, useFilters } from "../../queries.ts";
import Insight from "./Insight.tsx";

type Cuisines = { areas: { area: string }[]; matrix: number[][]; top_pairs: { a: string; b: string; jaccard: number; shared_ingredients: number }[] };

// Cuisines that share more ingredients: the most similar pairs, or the ones closest to a chosen cuisine.
export default function Similarity() {
  const filters = useFilters();
  const similarity = useAnalytics<Cuisines>("similarity", { top: 15 });
  const data = similarity.data?.data;
  const areas = data?.areas.map((a) => a.area) ?? [];
  const chosen = areas.indexOf(filters.get("cuisine"));
  const rows = chosen >= 0
    ? areas.map((name, i) => ({ name, value: data!.matrix[chosen][i] })).filter((_, i) => i !== chosen).sort((a, b) => b.value - a.value).slice(0, 15)
    : (data?.top_pairs ?? []).map((p) => ({ name: `${p.a} – ${p.b}`, value: p.jaccard, note: `${p.shared_ingredients} ingredients in common` }));
  return (
    <Insight
      query={similarity} empty={rows.length === 0}
      answer={rows[0] && (chosen >= 0
        ? <>The cuisine most similar to {areas[chosen]} is {rows[0].name}: they share {formatPercent(rows[0].value)} of their ingredients.</>
        : <>The most similar ones are {rows[0].name.replace(" – ", " and ")}: they share {formatPercent(rows[0].value)} of their ingredients.</>)}
      filters={<Select label="Cuisine" value={chosen >= 0 ? areas[chosen] : ""} options={[["", "The most similar pairs"], ...areas]} onChange={(v) => filters.setFilter("cuisine", v)} />}
      help="Jaccard index: ingredients that both cuisines use, divided by the ones that at least one of them uses. 100% would be exactly the same ingredients. Only the 30 cuisines with the most recipes are compared."
    >
      <BarList rows={rows.map((r) => ({ ...r, text: formatPercent(r.value) }))} />
    </Insight>
  );
}
