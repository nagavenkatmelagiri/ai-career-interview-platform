import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { createQueryClient } from "../api/queryClient";
import { App } from "../App";
import { AuthProvider } from "../auth/AuthProvider";
import { startSession } from "../auth/session";
import { ToastProvider } from "../components/ToastProvider";

/** Show the whole site at `path`, logged in unless told otherwise. */
export function renderApp(path: string, { loggedIn = true } = {}) {
  if (loggedIn) startSession({ access: "access-1", refresh: "refresh-1" });
  const queryClient = createQueryClient();
  queryClient.setDefaultOptions({ queries: { retry: false } });
  const view = render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}>
            <App />
          </MemoryRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>,
  );
  return { ...view, queryClient };
}
