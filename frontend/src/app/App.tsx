import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { PaginaPrincipal } from "../pages/PaginaPrincipal";

const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <PaginaPrincipal />
    </QueryClientProvider>
  );
}
