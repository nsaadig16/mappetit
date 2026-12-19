import type { IconName } from "./icons.tsx";

export type MenuLink = { to: string; label: string; icon: IconName };

// Pages of the menu. The questions are the titles of the analysis pages and appear on the home page.
export const EXPLORE: MenuLink[] = [
  { to: "/", icon: "home", label: "Home" },
  { to: "/map", icon: "globe", label: "World map" },
  { to: "/recipes", icon: "recipes", label: "Recipes" },
];
export const INSIGHTS: (MenuLink & { question: string })[] = [
  { to: "/insights/population", icon: "people", label: "Population", question: "Who has more recipes than expected?" },
  { to: "/insights/size", icon: "size", label: "Country size", question: "Do bigger countries have more recipes?" },
  { to: "/insights/ingredients", icon: "basket", label: "Ingredients", question: "What does everybody cook with?" },
  { to: "/insights/categories", icon: "grid", label: "Categories", question: "What kind of dishes are there?" },
  { to: "/insights/similarity", icon: "overlap", label: "Similar cuisines", question: "Which cuisines look alike?" },
  { to: "/insights/neighbours", icon: "borders", label: "Neighbours", question: "Do neighbours cook the same?" },
  { to: "/insights/seafood", icon: "fish", label: "Seafood", question: "Is fish only for countries with a coast?" },
];
export const ADMIN: MenuLink[] = [
  { to: "/admin/users", icon: "user", label: "Users" },
  { to: "/admin/etl", icon: "database", label: "Data sources" },
  { to: "/admin/usage", icon: "activity", label: "API usage" },
  { to: "/admin/raw", icon: "code", label: "Raw data" },
];
