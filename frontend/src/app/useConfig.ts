import { useQuery } from "@tanstack/react-query";

import { api, type Config } from "../lib/api";

/** Cấu hình từ backend (chain, địa chỉ contract, explorer). Không cần RPC nên luôn tải được. */
export function useConfigQuery() {
  return useQuery({ queryKey: ["config"], queryFn: () => api<Config>("/config"), staleTime: Infinity });
}

export function useConfig(): Config | undefined {
  return useConfigQuery().data;
}
