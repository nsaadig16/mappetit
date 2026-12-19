import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";

// One color per source, the same in all the charts (pair checked for color blindness).
export const COUNTRIES_COLOR = "#257de0";
const MEALDB_COLOR = "#f47230";
const GRID = "#e6e4dc";
const AXIS = { stroke: "#8a938e", tick: { fill: "#4d5a53", fontSize: 13 } };
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
const legendText = (value: string) => <span style={{ color: "#22302a" }}>{value}</span>;

// Data of a chart as a table, for whoever cannot read the chart.
export function DataTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <details>
      <summary>Show as a table</summary>
      <div className="table">
        <table>
          <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
          <tbody>{rows.map((row) => <tr key={row[0]}>{row.map((cell, i) => <td key={i}>{cell}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </details>
  );
}

export type ShareRow = { name: string; population: number; recipes: number };

// Both sources on the same axis: each value is a percentage of its own total, so they can be compared.
export function ShareChart({ rows }: { rows: ShareRow[] }) {
  return (
    <ResponsiveContainer width="100%" height={rows.length * 48 + 70}>
      <BarChart data={rows} layout="vertical" barGap={2} margin={{ left: 8, right: 24 }}>
        <CartesianGrid stroke={GRID} horizontal={false} />
        <XAxis type="number" tickFormatter={(v: number) => `${v}%`} {...AXIS} />
        <YAxis type="category" dataKey="name" width={120} interval={0} {...AXIS} />
        <Tooltip formatter={(v) => `${Number(v).toFixed(1)}%`} cursor={{ fill: "#f6f5f1" }} />
        <Legend formatter={legendText} verticalAlign="top" />
        <Bar dataKey="population" name="Population (REST Countries)" fill={COUNTRIES_COLOR} barSize={14} radius={[0, 4, 4, 0]} isAnimationActive={false} />
        <Bar dataKey="recipes" name="Recipes (TheMealDB)" fill={MEALDB_COLOR} barSize={14} radius={[0, 4, 4, 0]} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export type BarRow = { name: string; value: number; text?: string; note?: string; to?: string };

// Ranking as horizontal bars. It is a normal list, so it needs no separate table and adapts to any width.
export function BarList({ rows, color = MEALDB_COLOR }: { rows: BarRow[]; color?: string }) {
  const max = Math.max(...rows.map((r) => r.value)) || 1;
  return (
    <ol className="bars">
      {rows.map((r) => (
        <li key={r.name} title={r.note}>
          <span>{r.to ? <Link to={r.to}>{r.name}</Link> : r.name}</span>
          <div className="bar-track" aria-hidden="true"><div style={{ width: `${(100 * r.value) / max}%`, background: color }} /></div>
          <b>{r.text ?? r.value.toLocaleString("en")}</b>
        </li>
      ))}
    </ol>
  );
}

export type Point = { cca3: string; name: string; x: number; y: number };

// Powers of ten that cover all the values: readable marks for a logarithmic axis.
function powersOfTen(values: number[]): number[] {
  const first = Math.floor(Math.log10(Math.min(...values)));
  const last = Math.ceil(Math.log10(Math.max(...values)));
  return Array.from({ length: last - first + 1 }, (_, i) => 10 ** (first + i));
}

// One dot per country: x comes from REST Countries and y from TheMealDB.
export function CorrelationChart({ points, xLabel, logX }: { points: Point[]; xLabel: string; logX: boolean }) {
  const ticks = logX ? powersOfTen(points.map((p) => p.x)) : undefined;
  return (
    <ResponsiveContainer width="100%" height={340}>
      <ScatterChart margin={{ left: 8, right: 24, top: 8, bottom: 24 }}>
        <CartesianGrid stroke={GRID} />
        <XAxis
          type="number" dataKey="x" name={xLabel} scale={logX ? "log" : "linear"} domain={ticks ? [ticks[0], ticks[ticks.length - 1]] : [0, "auto"]} ticks={ticks}
          tickFormatter={(v: number) => compact.format(v)} {...AXIS}
          label={{ value: logX ? `${xLabel} (log scale)` : xLabel, position: "insideBottom", offset: -14, fill: "#4d5a53" }}
        />
        <YAxis type="number" dataKey="y" name="Recipes" width={60} {...AXIS} label={{ value: "Recipes", angle: -90, position: "insideLeft", fill: "#4d5a53" }} />
        <Tooltip
          cursor={{ strokeDasharray: "3 3" }}
          content={({ payload }) => {
            const point = payload?.[0]?.payload as Point | undefined;
            return point ? <div className="tooltip"><strong>{point.name}</strong><br />{xLabel}: {compact.format(point.x)}<br />Recipes: {point.y}</div> : null;
          }}
        />
        <Scatter data={points} fill={COUNTRIES_COLOR} fillOpacity={0.75} stroke="#fff" isAnimationActive={false} />
      </ScatterChart>
    </ResponsiveContainer>
  );
}
