import { useQuery } from "@tanstack/react-query";
import { publicApi } from "../api.ts";
import { useMe } from "../auth.ts";
import { ErrorMessage } from "../components.tsx";

// Home page. The charts of both sources go here when the /analytics endpoints exist.
export default function Dashboard() {
  const me = useMe();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async () => (await publicApi.get<{ status: string }>("/health")).data,
    refetchInterval: 30000,
  });
  return (
    <>
      <h1>Hello, {me.data?.username}</h1>
      <section>
        <h2>Service status</h2>
        {health.error ? <ErrorMessage error={health.error} /> : <p>API: <strong>{health.data?.status ?? "checking…"}</strong></p>}
      </section>
      <section>
        <h2>Recipes and countries</h2>
        <p>There are no analytics to show yet.</p>
      </section>
    </>
  );
}
