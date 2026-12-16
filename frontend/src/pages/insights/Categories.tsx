import { BarList } from "../../charts.tsx";
import { formatPercent, RegionFilter } from "../../components.tsx";
import { useAnalytics, useFilters } from "../../queries.ts";
import Insight from "./Insight.tsx";

type CategoryList = { recipes: number; items: { category: string; recipes: number; share: number | null }[] };

// Recipes of each TheMealDB category.
export default function Categories() {
  const filters = useFilters();
  const region = filters.get("region");
  const categories = useAnalytics<CategoryList>("catalog/categories", { region: region || undefined });
  const items = categories.data?.data.items ?? [];
  return (
    <Insight
      query={categories} empty={items.length === 0}
      answer={items[0] && <>{items[0].category} is the biggest category: {formatPercent(items[0].share)} of the {categories.data?.data.recipes} recipes{region && ` of ${region}`}.</>}
      filters={<RegionFilter value={region} onChange={(v) => filters.setFilter("region", v)} />}
      help="Each recipe has a single category, chosen by TheMealDB. Click on one to see its recipes from all the world."
    >
      <BarList rows={items.map((c) => ({ name: c.category, value: c.recipes, note: formatPercent(c.share), to: `/recipes?category=${encodeURIComponent(c.category)}` }))} />
    </Insight>
  );
}
