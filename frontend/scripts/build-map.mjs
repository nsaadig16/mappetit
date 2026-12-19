// Generates src/world.json: the world map as ready-made SVG paths, so the web does not need any map library.
// Only needed to change the map. From frontend/:
//   npm install --no-save world-atlas topojson-client topojson-simplify d3-geo i18n-iso-countries
//   node scripts/build-map.mjs
// Source: Natural Earth 1:50m (public domain). Projection: Equal Earth, which keeps the real proportion of areas.
import { readFileSync, writeFileSync } from "node:fs";
import { geoEqualEarth, geoPath } from "d3-geo";
import iso from "i18n-iso-countries";
import { feature } from "topojson-client";
import { presimplify, quantile, simplify } from "topojson-simplify";

const WIDTH = 1000;
// Antarctica and tiny disputed or uninhabited territories that only add noise.
const SKIPPED = new Set(["Antarctica", "Ashmore and Cartier Is.", "Indian Ocean Ter.", "Siachen Glacier"]);
const atlas = JSON.parse(readFileSync("node_modules/world-atlas/countries-50m.json", "utf8"));
const weighted = presimplify(atlas);
const world = simplify(weighted, quantile(weighted, 0.2));
const features = feature(world, world.objects.countries).features.filter((f) => !SKIPPED.has(f.properties.name));

const projection = geoEqualEarth().fitWidth(WIDTH, { type: "FeatureCollection", features });
const path = geoPath(projection).digits(1);
const height = Math.ceil(path.bounds({ type: "FeatureCollection", features })[1][1]);

// Box of the biggest polygon: without it, zooming to France would also show French Guiana.
function mainBox({ geometry }) {
  const polygons = geometry.type === "MultiPolygon" ? geometry.coordinates : [geometry.coordinates];
  const shapes = polygons.map((coordinates) => ({ type: "Polygon", coordinates }));
  const main = shapes.reduce((a, b) => (path.area(b) > path.area(a) ? b : a));
  const [[x0, y0], [x1, y1]] = path.bounds(main);
  return [x0, y0, x1, y1].map((n) => Math.round(n * 10) / 10);
}

const countries = features
  .map((f) => ({ id: f.properties.name === "Kosovo" ? "XKX" : ((f.id && iso.numericToAlpha3(f.id)) || null), name: f.properties.name, box: mainBox(f), d: path(f) }))
  .filter((c) => c.d);
writeFileSync("src/world.json", JSON.stringify({ width: WIDTH, height, countries }));
console.log(`${countries.length} countries, height ${height}`);
