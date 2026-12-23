import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./errors";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        // Try once more after a network or server problem, but not after a clear answer such as 404.
        retry: (failures, error) => failures < 1 && !(error instanceof ApiError && (error.status ?? 500) < 500),
      },
    },
  });
}
