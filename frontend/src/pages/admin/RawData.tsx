import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Page } from "../../api.ts";
import { ErrorMessage, PageHeader, Pager } from "../../components.tsx";

const TABLES = { meals: "Recipes", countries: "Countries", area_country_map: "Area to country map", etl_runs: "ETL runs" };

// Admin page: stored documents, each one with its whole content as JSON.
export default function RawData() {
  const [table, setTable] = useState("meals");
  const [page, setPage] = useState(1);
  const raw = useQuery({
    queryKey: ["raw", table, page],
    queryFn: async () => (await api.get<Page<Record<string, unknown>>>(`/admin/raw/${table}`, { params: { page, limit: 10 } })).data,
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <PageHeader title="Raw data" />
      <section className="card">
        <label className="filter">
          Collection
          <select value={table} onChange={(e) => { setTable(e.target.value); setPage(1); }}>
            {Object.entries(TABLES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <ErrorMessage error={raw.error} />
        {raw.data?.data.map((doc) => (
          <details key={String(doc._id)}>
            <summary>{String(doc._id)} · {String(doc.name ?? doc.name_common ?? doc.area ?? doc.source ?? "")}</summary>
            <pre>{JSON.stringify(doc, null, 2)}</pre>
          </details>
        ))}
        <Pager page={page} meta={raw.data?.meta} unit="documents" onChange={setPage} />
      </section>
    </>
  );
}
