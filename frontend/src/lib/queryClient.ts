import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "@/api/errors";

// Shared cache for all server data. Don't retry 4xx errors (they won't fix themselves).
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count, err) => !(err instanceof ApiError && err.status >= 400 && err.status < 500) && count < 2,
    },
  },
});
