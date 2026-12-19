import { CorrelationChart, DataTable, type Point } from "../../charts.tsx";
import { RegionFilter, Select } from "../../components.tsx";
import { useAnalytics, useFilters } from "../../queries.ts";
import Insight from "./Insight.tsx";

const LABELS: Record<string, string> = { population: "Population", area: "Area (km²)", density: "Inhabitants per km²", borders: "Number of borders" };
type Correlation = { rho: number | null; n: number; interpretation: string; points: Point[] };

// Correlation between a variable of the country (REST Countries) and its recipes (TheMealDB).
export default function Size() {
  const filters = useFilters();
  const region = filters.get("region");
  const x = filters.get("x") in LABELS ? filters.get("x") : "population";
  const correlation = useAnalytics<Correlation>("correlation", { x, y: "recipes", region: region || undefined });
  // A logarithmic axis cannot show a 0; the number of borders is small, so it uses a linear one.
  const logX = x !== "borders";
  const points = (correlation.data?.data.points ?? []).filter((p) => !logX || p.x > 0);
  return (
    <Insight
      query={correlation} empty={points.length === 0}
      answer={correlation.data?.data.interpretation}
      filters={<>
        <Select label="Compare recipes with" value={x} options={Object.entries(LABELS)} onChange={(v) => filters.setFilter("x", v)} />
        <RegionFilter value={region} onChange={(v) => filters.setFilter("region", v)} />
      </>}
      help="Each dot is a country with recipes. Spearman's ρ goes from −1 to 1: near 0 there is no relation, near 1 both grow together."
    >
      <p className="figure"><strong>{correlation.data?.data.rho?.toFixed(2) ?? "—"}</strong> Spearman ρ · {correlation.data?.data.n} countries</p>
      <CorrelationChart points={points} xLabel={LABELS[x]} logX={logX} />
      <DataTable head={["Country", LABELS[x], "Recipes"]} rows={points.map((p) => [p.name, p.x.toLocaleString("en", { maximumFractionDigits: 1 }), p.y])} />
    </Insight>
  );
}
