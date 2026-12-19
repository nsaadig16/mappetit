import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, publicApi, SOURCE_NAMES, type Health, type Page, type Source } from "../../api.ts";
import { Badge, ErrorMessage, formatAge, formatDate, PageHeader, Pager } from "../../components.tsx";

type Run = {
  run_id: string; trigger: string; status: "running" | "success" | "failed"; started_at: string;
  duration_seconds: number | null; fetched: number; stored: number; skipped: number; error: string | null;
};
const STATES = { ok: ["good", "Up to date"], stale: ["warn", "Out of date"], failing: ["bad", "Failing"], no_data: ["warn", "No data yet"] } as const;
const RUN_TONES = { running: "busy", success: "good", failed: "bad" } as const;

// Health of a source, button to run its ETL and history. While it runs, it asks again every 2 seconds.
function SourcePanel({ source, health }: { source: Source; health?: Health["sources"][Source] }) {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const history = useQuery({
    queryKey: ["etl", source, page],
    queryFn: async () => (await api.get<Page<Run>>(`/etl/${source}/history`, { params: { page, limit: 5 } })).data,
    placeholderData: keepPreviousData,
    refetchInterval: (query) => (health?.running || query.state.data?.data.some((r) => r.status === "running") ? 2000 : 30000),
  });
  const run = useMutation({
    mutationFn: () => api.post(`/etl/${source}/run`),
    onSuccess: () => setPage(1),
    onSettled: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: ["etl", source] }),
      queryClient.invalidateQueries({ queryKey: ["health"] }),
    ]),
  });
  return (
    <section className="card">
      <div className="card-head">
        <h2>{SOURCE_NAMES[source]}</h2>
        {health && <Badge tone={STATES[health.status][0]}>{STATES[health.status][1]}</Badge>}
        <button disabled={run.isPending || health?.running} onClick={() => run.mutate()}>{health?.running ? "Running…" : "Run now"}</button>
      </div>
      {health && (
        <>
          <p className="muted">Data {formatAge(health.age_hours)} · next run: {formatDate(health.next_run)}</p>
          {health.last_error && <p className={health.status === "failing" ? "error" : "muted"}>Last error ({formatDate(health.last_error_at)}): {health.last_error}</p>}
        </>
      )}
      <ErrorMessage error={run.error ?? history.error} />
      <div className="table">
        <table>
          <thead><tr><th>Started</th><th>Trigger</th><th>Status</th><th className="num">Seconds</th><th className="num">Fetched</th><th className="num">Stored</th><th className="num">Skipped</th><th>Error</th></tr></thead>
          <tbody>
            {history.data?.data.map((r) => (
              <tr key={r.run_id}>
                <td>{formatDate(r.started_at)}</td><td>{r.trigger}</td>
                <td><Badge tone={RUN_TONES[r.status]}>{r.status}</Badge></td>
                <td className="num">{r.duration_seconds ?? "—"}</td><td className="num">{r.fetched}</td><td className="num">{r.stored}</td><td className="num">{r.skipped}</td><td>{r.error ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager page={page} meta={history.data?.meta} unit="runs" onChange={setPage} />
    </section>
  );
}

// Admin page: state of both sources and their ETLs.
export default function Etl() {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async () => (await publicApi.get<Health>("/health")).data,
    refetchInterval: (query) => (Object.values(query.state.data?.sources ?? {}).some((s) => s.running) ? 2000 : 15000),
  });
  return (
    <>
      <PageHeader title="Data sources" />
      <ErrorMessage error={health.error} />
      {(Object.keys(SOURCE_NAMES) as Source[]).map((source) => <SourcePanel key={source} source={source} health={health.data?.sources[source]} />)}
    </>
  );
}
