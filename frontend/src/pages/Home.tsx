import { Link } from "react-router-dom";
import { useMe } from "../auth.ts";
import { ErrorMessage, formatPercent, QualityNotice, QueryState, RecipeCard, Tile } from "../components.tsx";
import { Icon } from "../icons.tsx";
import { INSIGHTS } from "../navigation.ts";
import { useAnalytics, useCountries, useRecipes } from "../queries.ts";
import { MapArt } from "../WorldMap.tsx";

const RECIPES = 4;

// Home page: way into the map, figures, four recipes that change every day and the list of analyses.
export default function Home() {
  const me = useMe();
  const countries = useCountries();
  const ingredients = useAnalytics<{ distinct_ingredients: number }>("ingredients/top", { limit: 1 });
  const summary = countries.data?.data.summary;
  const pages = Math.max(Math.floor((summary?.total_recipes ?? 0) / RECIPES), 1);
  const today = Math.floor(Date.now() / 86_400_000);
  const recipes = useRecipes({ limit: RECIPES, page: (today % pages) + 1 }, summary !== undefined);
  return (
    <>
      <title>Mappetit</title>
      <section className="hero">
        <MapArt />
        <p>Hello, {me.data?.username}</p>
        <h1>What does the world cook?</h1>
        <p>Recipes from TheMealDB, country by country, compared with the data of REST Countries.</p>
        <Link className="button" to="/map">Open the world map <Icon name="arrow" /></Link>
      </section>
      <ErrorMessage error={countries.error} />
      {summary && (
        <div className="tiles">
          <Tile label="Recipes" value={summary.total_recipes.toLocaleString("en")} />
          <Tile label="Countries with recipes" value={String(summary.countries_with_recipes)} note={`${formatPercent(summary.country_coverage)} of ${summary.countries}`} />
          <Tile label="Different ingredients" value={ingredients.data?.data.distinct_ingredients.toLocaleString("en") ?? "…"} />
        </div>
      )}
      <h2>Recipes of the day</h2>
      {!countries.error && (
        <QueryState query={recipes} empty={recipes.data?.data.length === 0} emptyText="There are no recipes yet. An admin can load them in Data sources." height={260}>
          <div className="recipe-grid">{recipes.data?.data.map((r) => <RecipeCard key={r.id} recipe={r} />)}</div>
        </QueryState>
      )}
      <h2>Questions the data answers</h2>
      <ul className="questions">{INSIGHTS.map((i) => <li key={i.to}><Link to={i.to}><Icon name={i.icon} /><strong>{i.question}</strong><span>{i.label}</span></Link></li>)}</ul>
      {countries.data && <QualityNotice quality={countries.data.quality} />}
    </>
  );
}
