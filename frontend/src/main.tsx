import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./components";
import "./styles.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count) => navigator.onLine && count < 1,
    },
    mutations: { retry: false },
  },
});
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
if ("serviceWorker" in navigator) {
  if (import.meta.env.PROD) {
    window.addEventListener("load", () =>
      navigator.serviceWorker.register("/sw.js").catch(() => undefined),
    );
  } else {
    navigator.serviceWorker
      .getRegistrations()
      .then((items) => Promise.all(items.map((item) => item.unregister())));
    if ("caches" in window)
      caches
        .keys()
        .then((keys) => Promise.all(keys.map((key) => caches.delete(key))));
  }
}
