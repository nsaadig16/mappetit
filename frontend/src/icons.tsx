// Line icons of the web, drawn on a 24x24 grid.
const PATHS = {
  home: "M3 10.5 12 3l9 7.500V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  globe: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0zM3 12h18M12 3c2.500 2.600 3.800 5.700 3.800 9s-1.300 6.400-3.800 9c-2.500-2.600-3.800-5.700-3.800-9S9.500 5.600 12 3z",
  recipes: "M7 3v18M4 3v5a3 3 0 0 0 6 0V3M17 3c-1.700 0-3 2.500-3 6 0 2.800 1 4.500 3 4.500zM17 13.500V21",
  people: "M12.500 8a3.500 3.500 0 1 1-7 0 3.500 3.500 0 0 1 7 0zM2.500 20a6.500 6.500 0 0 1 13 0M16 4.800a3.500 3.500 0 0 1 0 6.400M18 14.200a6.500 6.500 0 0 1 3.500 5.800",
  size: "M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7",
  basket: "M4 9h16l-1.500 10.100a1 1 0 0 1-1 .9h-11a1 1 0 0 1-1-.9zM8 9l3-5M16 9l-3-5M10 13v3M14 13v3",
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  overlap: "M15 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0zM21 12a6 6 0 1 1-12 0 6 6 0 0 1 12 0z",
  borders: "M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2zM9 4v14M15 6v14",
  fish: "M7 12c2-3.700 4.700-5.500 8-5.500 2.600 0 4.700 1.800 6 5.500-1.300 3.700-3.400 5.500-6 5.500-3.300 0-6-1.800-8-5.500zM7 12 3 8v8zM16.500 11h.01",
  user: "M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0zM4 21a8 8 0 0 1 16 0",
  database: "M20 6c0 1.700-3.600 3-8 3S4 7.700 4 6s3.600-3 8-3 8 1.300 8 3zM4 6v12c0 1.700 3.600 3 8 3s8-1.300 8-3V6M4 12c0 1.700 3.600 3 8 3s8-1.300 8-3",
  activity: "M3 12h4l3-8 4 16 3-8h4",
  code: "M8 7l-5 5 5 5M16 7l5 5-5 5",
  logout: "M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M15 8l4 4-4 4M19 12H9",
  menu: "M4 7h16M4 12h16M4 17h16",
  arrow: "M5 12h14M13 6l6 6-6 6",
  back: "M19 12H5M11 6l-6 6 6 6",
};
export type IconName = keyof typeof PATHS;

// Always next to a text or inside a button with a label, so it is hidden from screen readers.
export function Icon({ name }: { name: IconName }) {
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>;
}

// Name of the web with its symbol: a fork inside a map pin.
export function Logo() {
  return (
    <>
      <svg className="logo" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" />
        <path d="M16 26.500c5-5.200 7.500-9.300 7.500-12.700a7.500 7.500 0 0 0-15 0c0 3.400 2.500 7.500 7.500 12.700zM13 10v2.500a3 3 0 0 0 6 0V10M16 10v9.500" />
      </svg>
      Mappetit
    </>
  );
}
