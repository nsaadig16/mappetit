// Pages of the menu. The questions are the titles of the analysis pages and appear on the home page.
export const EXPLORE = [
  { to: "/", label: "Home" },
  { to: "/map", label: "World map" },
  { to: "/recipes", label: "Recipes" },
];
export const INSIGHTS = [
  { to: "/insights/population", label: "Population", question: "Who has more recipes than expected?" },
  { to: "/insights/size", label: "Country size", question: "Do bigger countries have more recipes?" },
  { to: "/insights/ingredients", label: "Ingredients", question: "What does everybody cook with?" },
  { to: "/insights/categories", label: "Categories", question: "What kind of dishes are there?" },
  { to: "/insights/similarity", label: "Similar cuisines", question: "Which cuisines look alike?" },
  { to: "/insights/neighbours", label: "Neighbours", question: "Do neighbours cook the same?" },
  { to: "/insights/seafood", label: "Seafood", question: "Is fish only for countries with a coast?" },
];
export const ADMIN = [
  { to: "/admin/users", label: "Users" },
  { to: "/admin/etl", label: "Data sources" },
  { to: "/admin/usage", label: "API usage" },
  { to: "/admin/raw", label: "Raw data" },
];
