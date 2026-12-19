import { lazy, Suspense, type ReactNode } from "react";
import { Logo } from "../icons.tsx";

const MapArt = lazy(() => import("../WorldMap.tsx").then((m) => ({ default: m.MapArt })));

// Common frame of the login and register pages. The form does not wait for the drawing of the map.
export default function AuthPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="auth">
      <title>{`${title} · Mappetit`}</title>
      <div className="auth-art">
        <strong className="brand"><Logo /></strong>
        <p>What does the world cook?</p>
        <Suspense fallback={null}><MapArt /></Suspense>
      </div>
      <main>
        <h1>{title}</h1>
        {children}
      </main>
    </div>
  );
}
