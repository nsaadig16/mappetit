import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { api, type Envelope, type Page } from "./api.ts";

type Params = Record<string, string | number | undefined>;
export type CountryRow = { cca3: string; name: string; region: string | null; population: number; recipes: number; areas: string[] };
export type RegionRow = { region: string; population: number; recipes: number };
export type Coverage<T> = {
  summary: { total_recipes: number; countries: number; countries_with_recipes: number; country_coverage: number | null };
  items: T[];
};
export type Recipe = { id: number; name: string; category: string | null; area: string | null; thumbnail_url: string | null };
export type RecipeDetail = Recipe & {
  tags: string[]; ingredients: { name: string; measure: string | null }[]; instructions: string | null;
  youtube_url: string | null; source_url: string | null; countries: { cca3: string; name: string }[];
};

// The data only changes when an ETL runs, so moving between pages does not ask for it again for 5 minutes.
const staleTime = 5 * 60 * 1000;

export function useAnalytics<T>(path: string, params: Params = {}) {
  return useQuery({
    queryKey: ["analytics", path, params],
    queryFn: async () => (await api.get<Envelope<T>>(`/analytics/${path}`, { params })).data,
    placeholderData: keepPreviousData,
    staleTime,
  });
}

// Countries that have recipes, the one with the most first.
// shortcut: one page of 100 countries (there are 63 now), ask for more pages if there can be more.
export const useCountries = () => useAnalytics<Coverage<CountryRow>>("coverage", { min_recipes: 1, limit: 100 });
export const useRegions = () => useAnalytics<Coverage<RegionRow>>("coverage", { group_by: "region", limit: 100 });

export function useRecipes(params: Params, enabled = true) {
  return useQuery({
    queryKey: ["recipes", params],
    queryFn: async () => (await api.get<Page<Recipe>>("/recipes", { params })).data,
    placeholderData: keepPreviousData,
    staleTime,
    enabled,
  });
}

export function useRecipe(id: string) {
  return useQuery({
    queryKey: ["recipe", id],
    queryFn: async () => (await api.get<RecipeDetail>(`/recipes/${encodeURIComponent(id)}`)).data,
    staleTime,
  });
}

// Filters stored in the URL: they survive a reload, work with the back button and can be shared.
// Changing a filter goes back to the first page. An empty value removes the filter.
// clear is another filter to remove in the same change: two calls in a row would overwrite each other.
export function useFilters() {
  const [params, setParams] = useSearchParams();
  const page = Math.max(1, Math.floor(Number(params.get("page"))) || 1);
  function setFilter(name: string, value: string | number, clear?: string) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (name !== "page") next.delete("page");
      if (clear) next.delete(clear);
      if (value === "") next.delete(name);
      else next.set(name, String(value));
      return next;
    });
  }
  return { get: (name: string) => params.get(name) ?? "", page, setFilter };
}
