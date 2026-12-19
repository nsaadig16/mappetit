import { memo, useRef, useState, type PointerEvent } from "react";
import { countRecipes } from "./components.tsx";
import world from "./world.json";

export const mapCountries = world.countries;
// The frame is taller than the map (there is some sea above and below) so that a country has more room.
const W = world.width;
const H = 560;
const TOP = (H - world.height) / 2;
const MAX_ZOOM = 24;
// From few to many recipes: one color, from light to dark (checked: each step can be told apart).
const STEPS = [
  { from: 1, color: "#7cc4a5" }, { from: 6, color: "#4aa581" }, { from: 11, color: "#1f8460" },
  { from: 21, color: "#0f6045" }, { from: 41, color: "#083a2a" },
];
const stepLabel = (i: number) => (STEPS[i + 1] ? `${STEPS[i].from}–${STEPS[i + 1].from - 1}` : `${STEPS[i].from}+`);
const colorOf = (recipes: number) => STEPS.findLast((s) => recipes >= s.from)?.color;

type View = { k: number; x: number; y: number };
const WORLD: View = { k: 1, x: 0, y: 0 };

// Keeps the map inside its frame. x and y are the top left corner of what is seen.
function clamp(k: number, x: number, y: number): View {
  const zoom = Math.min(Math.max(k, 1), MAX_ZOOM);
  return { k: zoom, x: Math.min(Math.max(x, 0), W - W / zoom), y: Math.min(Math.max(y, 0), H - H / zoom) };
}

// Changes the zoom without moving the center.
const zoomBy = ({ k, x, y }: View, factor: number) => {
  const next = Math.min(Math.max(k * factor, 1), MAX_ZOOM);
  return clamp(next, x + W / k / 2 - W / next / 2, y + H / k / 2 - H / next / 2);
};

// Shows a country with some of its neighbours around it.
function viewOf(id: string): View {
  const box = mapCountries.find((c) => c.id === id)?.box;
  if (!box) return WORLD;
  const [x0, y0, x1, y1] = box;
  const k = Math.min(Math.max(Math.min(W / (x1 - x0), H / (y1 - y0)) * 0.4, 1), 10);
  return clamp(k, (x0 + x1) / 2 - W / k / 2, TOP + (y0 + y1) / 2 - H / k / 2);
}

// The countries are drawn once; moving the pointer or the map does not draw them again.
const Shapes = memo(function Shapes({ recipes, selected }: { recipes: Map<string, number>; selected: string }) {
  return (
    <>
      {mapCountries.map((c) => (
        <path key={c.name} d={c.d} data-id={c.id ?? undefined} data-name={c.name} fill={colorOf(recipes.get(c.id ?? "") ?? 0)} className={c.id === selected ? "selected" : undefined} />
      ))}
    </>
  );
});

// World map colored by number of recipes. It is for the mouse or the finger: the list of countries
// of the page does the same with the keyboard or a screen reader.
export default function WorldMap({ recipes, selected, onSelect }: { recipes: Map<string, number>; selected: string; onSelect: (id: string) => void }) {
  const [view, setView] = useState(() => viewOf(selected));
  const [shown, setShown] = useState(selected);
  const [tip, setTip] = useState<{ name: string; id?: string; x: number; y: number } | null>(null);
  const [dragging, setDragging] = useState(false);
  const drag = useRef<{ x: number; y: number; view: View; moved: boolean } | null>(null);

  // A new country was selected (here, in the list or with the back button): go to it.
  if (shown !== selected) {
    setShown(selected);
    setView(viewOf(selected));
  }

  function onPointerMove(e: PointerEvent<HTMLDivElement>) {
    const frame = e.currentTarget.getBoundingClientRect();
    const start = drag.current;
    if (start && view.k > 1 && (start.moved || Math.hypot(e.clientX - start.x, e.clientY - start.y) > 5)) {
      if (!start.moved) e.currentTarget.setPointerCapture(e.pointerId);
      start.moved = true;
      setDragging(true);
      setTip(null);
      const scale = W / frame.width / start.view.k;
      setView(clamp(start.view.k, start.view.x - (e.clientX - start.x) * scale, start.view.y - (e.clientY - start.y) * scale));
      return;
    }
    const { name, id } = (e.target as SVGElement).dataset;
    setTip(name && e.pointerType === "mouse" ? { name, id, x: e.clientX - frame.left, y: e.clientY - frame.top } : null);
  }

  const count = tip?.id ? (recipes.get(tip.id) ?? 0) : 0;
  return (
    <div className="map">
      <div
        className={`map-frame${dragging ? " dragging" : ""}${view.k > 1 ? " zoomed" : ""}`}
        onPointerDown={(e) => { if (e.button === 0) drag.current = { x: e.clientX, y: e.clientY, view, moved: false }; }}
        onPointerMove={onPointerMove}
        onPointerUp={() => { setDragging(false); if (!drag.current?.moved) drag.current = null; }}
        onPointerCancel={() => { setDragging(false); drag.current = null; }}
        onPointerLeave={() => { setTip(null); if (!drag.current?.moved) drag.current = null; }}
        onClick={(e) => {
          // The click at the end of a drag does not select a country.
          const { id } = (e.target as SVGElement).dataset;
          if (id && !drag.current?.moved) onSelect(id);
          drag.current = null;
        }}
      >
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="World map colored by number of recipes. Use the list of countries to choose one with the keyboard.">
          <g style={{ transform: `scale(${view.k}) translate(${-view.x}px, ${TOP - view.y}px)` }}>
            <Shapes recipes={recipes} selected={selected} />
            {/* Countries too small to see or touch get a dot. */}
            {mapCountries.filter((c) => c.id && recipes.has(c.id) && Math.max(c.box[2] - c.box[0], c.box[3] - c.box[1]) * view.k < 9).map((c) => (
              <circle key={c.name} cx={(c.box[0] + c.box[2]) / 2} cy={(c.box[1] + c.box[3]) / 2} r={4.5 / view.k} data-id={c.id!} data-name={c.name} fill={colorOf(recipes.get(c.id!)!)} className={c.id === selected ? "selected" : undefined} />
            ))}
          </g>
        </svg>
        {tip && <div className="tooltip map-tip" style={{ left: tip.x, top: tip.y }}><strong>{tip.name}</strong><br />{count ? countRecipes(count) : "No recipes yet"}</div>}
      </div>
      <div className="map-footer">
        <div className="map-controls">
          <button className="secondary" aria-label="Zoom in" disabled={view.k >= MAX_ZOOM} onClick={() => setView((v) => zoomBy(v, 1.8))}>+</button>
          <button className="secondary" aria-label="Zoom out" disabled={view.k <= 1} onClick={() => setView((v) => zoomBy(v, 1 / 1.8))}>−</button>
          <button className="secondary" disabled={view.k <= 1} onClick={() => setView(WORLD)}>Whole world</button>
        </div>
        <ul className="map-legend" aria-label="Recipes per country">
          <li><i style={{ background: "var(--land)" }} />None</li>
          {STEPS.map((s, i) => <li key={s.from}><i style={{ background: s.color }} />{stepLabel(i)}</li>)}
        </ul>
      </div>
    </div>
  );
}

// World made of dots, as decoration.
export function MapArt() {
  return <svg className="map-art" viewBox={`0 0 ${W} ${world.height}`} aria-hidden="true">
    <pattern id="dots" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="3.5" cy="3.5" r="2" /></pattern>
    <path fill="url(#dots)" d={mapCountries.map((c) => c.d).join("")} />
  </svg>;
}
