import type { ReactNode } from "react";
import { useLocation } from "react-router-dom";
import type { Envelope } from "../../api.ts";
import { PageHeader, QualityNotice, QueryState } from "../../components.tsx";
import { INSIGHTS } from "../../navigation.ts";

// Common shape of the analysis pages: question, answer, filters, chart, how to read it and quality of the data.
export default function Insight({ answer, filters, query, empty, help, children }: {
  answer?: ReactNode; filters?: ReactNode; empty: boolean; help: ReactNode; children: ReactNode;
  query: { data?: Envelope<unknown>; error: unknown; isPending: boolean; isPlaceholderData: boolean };
}) {
  const { pathname } = useLocation();
  return (
    <>
      <PageHeader title={INSIGHTS.find((i) => i.to === pathname)?.question ?? ""}>{answer}</PageHeader>
      {filters && <div className="filters">{filters}</div>}
      <section className="card chart-card">
        <QueryState query={query} empty={empty}>{children}</QueryState>
        <p className="help"><strong>How to read it.</strong> {help}</p>
      </section>
      {query.data && <QualityNotice quality={query.data.quality} />}
    </>
  );
}

// Text for a p-value: whether a difference can be chance.
export function significance(p: number | null | undefined): string {
  if (p === null || p === undefined) return "There is not enough data to know if it is chance.";
  const value = p < 0.001 ? "p < 0.001" : `p = ${p.toFixed(3)}`;
  return p < 0.05 ? `It is unlikely to be chance (${value}).` : `It could be chance (${value}).`;
}
