import { Link, useParams } from "react-router-dom";
import { PageHeader, QueryState, RecipePhoto } from "../components.tsx";
import { useRecipe, type RecipeDetail } from "../queries.ts";
import { parseSteps } from "../steps.ts";

function Detail({ recipe }: { recipe: RecipeDetail }) {
  const steps = parseSteps(recipe.instructions ?? "");
  return (
    <article className="recipe">
      <PageHeader title={recipe.name} />
      <p className="chips">
        {recipe.countries.map((c) => <Link key={c.cca3} to={`/map?country=${c.cca3}`}>{c.name}</Link>)}
        {recipe.category && <Link to={`/recipes?category=${encodeURIComponent(recipe.category)}`}>{recipe.category}</Link>}
        {recipe.tags.map((t) => <span key={t}>{t}</span>)}
      </p>
      <div className="recipe-top">
        <RecipePhoto recipe={recipe} size="large" alt={recipe.name} />
        <section className="card">
          <h2>Ingredients</h2>
          <ul className="ingredients">{recipe.ingredients.map((i) => <li key={i.name}><span>{i.name}</span><span>{i.measure}</span></li>)}</ul>
        </section>
      </div>
      <section className="card">
        <h2>Preparation</h2>
        {steps.length > 1 ? <ol className="steps">{steps.map((s, i) => <li key={i}>{s}</li>)}</ol> : <p>{steps[0] ?? "TheMealDB does not explain how to prepare it."}</p>}
        <p className="links">
          {recipe.youtube_url && <a href={recipe.youtube_url} target="_blank" rel="noreferrer">Watch the video on YouTube</a>}
          {recipe.source_url && <a href={recipe.source_url} target="_blank" rel="noreferrer">Original recipe</a>}
        </p>
      </section>
    </article>
  );
}

// Whole recipe: photo, ingredients with their measures and preparation.
export default function Recipe() {
  const { id = "" } = useParams();
  const recipe = useRecipe(id);
  return (
    <>
      <p><Link to="/recipes">← All recipes</Link></p>
      <QueryState query={recipe} height={560}>{recipe.data && <Detail recipe={recipe.data} />}</QueryState>
    </>
  );
}
