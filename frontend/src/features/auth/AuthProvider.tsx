// Đăng nhập bằng ví (SIWE, §D.2): backend tạo thông điệp -> ví ký nguyên văn -> backend xác minh, đặt cookie HttpOnly.
// Role KHÔNG lưu ở frontend hay phiên: /api/auth/me đọc hasRole on-chain mỗi lần.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { BaseError } from "viem";
import { useConnection, useSignMessage } from "wagmi";

import { api, ApiError, type Me } from "../../lib/api";

interface AuthState {
  me: Me | null;
  loading: boolean;
  busy: boolean;
  error: string | null;
  login: () => Promise<void>;
  logout: () => Promise<void>;
  /** Tên các role đang giữ, vd ["PUBLISHER"] */
  held: string[];
  /** Đã đăng nhập và giữ role này ("PUBLISHER", "VERIFIER", "MINTER", "ADMIN Registry", "ADMIN Certificate") */
  has: (role: string) => boolean;
}

const Ctx = createContext<AuthState | null>(null);

const SHORT: Record<string, string> = {
  DEFAULT_ADMIN_ROLE: "ADMIN", PUBLISHER_ROLE: "PUBLISHER", VERIFIER_ROLE: "VERIFIER", MINTER_ROLE: "MINTER",
};

function heldRoles(me: Me | null): string[] {
  if (!me) return [];
  const out: string[] = [];
  for (const [ledger, roles] of Object.entries(me.roles)) {
    for (const [name, has] of Object.entries(roles ?? {})) {
      if (has) out.push(name === "DEFAULT_ADMIN_ROLE" ? `ADMIN ${ledger === "registry" ? "Registry" : "Certificate"}` : SHORT[name]);
    }
  }
  return out;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const { address, chainId, status } = useConnection();
  const sign = useSignMessage();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const meQuery = useQuery({
    queryKey: ["me"],
    queryFn: () => api<Me>("/auth/me").catch((e) => {
      if (e instanceof ApiError && e.status === 401) return null; // chưa đăng nhập
      throw e;
    }),
    retry: false,
  });
  const me = meQuery.data ?? null;

  const logout = useCallback(async () => {
    if (me) await api("/auth/logout", { method: "POST", csrf: me.csrfToken }).catch(() => {});
    qc.setQueryData(["me"], null);
  }, [me, qc]);

  // §D.3: ví đổi account hoặc chain, hay ngắt ví -> phiên cũ không còn đúng người -> đăng xuất
  useEffect(() => {
    if (!me || status === "connecting" || status === "reconnecting") return;
    if (me.address !== address || me.chainId !== chainId) void logout();
  }, [me, address, chainId, status, logout]);

  const login = useCallback(async () => {
    if (!address || !chainId) return;
    setError(null);
    setBusy(true);
    try {
      const n = await api<{ nonceId: string; message: string }>("/auth/nonce", { method: "POST", body: { address, chainId } });
      const signature = await sign.mutateAsync({ message: n.message });
      await api("/auth/verify", { method: "POST", body: { nonceId: n.nonceId, signature } });
      await qc.invalidateQueries({ queryKey: ["me"] });
    } catch (e) {
      if (e instanceof BaseError && e.walk((x) => (x as { name?: string }).name === "UserRejectedRequestError")) {
        setError("Bạn đã từ chối ký trong ví.");
      } else {
        setError(e instanceof BaseError ? e.shortMessage : (e as Error).message);
      }
    } finally {
      setBusy(false);
    }
  }, [address, chainId, sign, qc]);

  return (
    <Ctx.Provider value={{ me, loading: meQuery.isLoading, busy, error, login, logout, held: heldRoles(me),
      has: (r: string) => heldRoles(me).includes(r) }}>
      {children}
    </Ctx.Provider>
  );
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth phải nằm trong <AuthProvider>");
  return v;
}
