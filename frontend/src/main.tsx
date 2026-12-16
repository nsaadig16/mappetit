import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import axios from "axios";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { getSession, subscribeSession } from "./api.ts";
import App from "./App.tsx";
import "@fontsource-variable/bricolage-grotesque";
import "./style.css";

// A 4xx will fail again, so only network and server errors are retried (once).
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (count, error) => count < 1 && !(axios.isAxiosError(error) && (error.response?.status ?? 500) < 500),
    },
  },
});

// Data of the previous user must not stay in memory after logging out.
subscribeSession(() => {
  if (!getSession()) queryClient.clear();
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
