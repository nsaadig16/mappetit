import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api.ts";
import { ErrorMessage, formatPercent, PageHeader, Tile } from "../../components.tsx";

type Counts = { requests: number; client_errors: number; server_errors: number; error_rate: number | null; avg_duration_ms: number | null };
type Report = {
  summary: Counts;
  by_endpoint: (Counts & { method: string; path: string })[];
  by_user: (Counts & { user_id: string | null; username: string | null })[];
};

function CountsTable({ label, rows }: { label: string; rows: (Counts & { key: string })[] }) {
  return (
    <div className="table">
      <table>
        <thead><tr><th>{label}</th><th className="num">Requests</th><th className="num">4xx</th><th className="num">5xx</th><th className="num">Error rate</th><th className="num">Average ms</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key}>
              <td>{r.key}</td><td className="num">{r.requests}</td><td className="num">{r.client_errors}</td><td className="num">{r.server_errors}</td>
              <td className="num">{formatPercent(r.error_rate)}</td><td className="num">{r.avg_duration_ms}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Admin page: requests per endpoint, per user and error rate.
export default function Usage() {
  const [days, setDays] = useState(7);
  const usage = useQuery({
    queryKey: ["usage", days],
    queryFn: async () => (await api.get<Report>("/admin/usage", { params: { days } })).data,
    placeholderData: keepPreviousData,
  });
  const summary = usage.data?.summary;
  return (
    <>
      <PageHeader title="API usage" />
      <label className="filter">
        Period
        <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={1}>Last 24 hours</option><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option>
        </select>
      </label>
      <ErrorMessage error={usage.error} />
      {usage.data && summary && (
        <>
          <div className="tiles">
            <Tile label="Requests" value={summary.requests.toLocaleString("en")} />
            <Tile label="Error rate" value={formatPercent(summary.error_rate)} note={`${summary.client_errors} client (4xx) · ${summary.server_errors} server (5xx)`} />
            <Tile label="Average time" value={summary.avg_duration_ms === null ? "—" : `${summary.avg_duration_ms} ms`} />
          </div>
          <section className="card">
            <h2>By endpoint</h2>
            <CountsTable label="Endpoint" rows={usage.data.by_endpoint.map((e) => ({ ...e, key: `${e.method} ${e.path}` }))} />
          </section>
          <section className="card">
            <h2>By user</h2>
            <CountsTable label="User" rows={usage.data.by_user.map((u) => ({ ...u, key: u.username ?? u.user_id ?? "(not logged in)" }))} />
          </section>
        </>
      )}
    </>
  );
}
