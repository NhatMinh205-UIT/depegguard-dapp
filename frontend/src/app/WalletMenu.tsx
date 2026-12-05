import { useEffect, useRef, useState } from "react";
import { useConnect, useConnection, useConnectors, useDisconnect, useSwitchChain } from "wagmi";

import { Address, Avatar } from "../components/ui";
import { useAuth } from "../features/auth/AuthProvider";
import { short } from "../lib/format";
import { CHAIN } from "../lib/wagmi";

/** Nút ví ở góc phải: kết nối ví -> đúng mạng -> đăng nhập SIWE -> xem role, đăng xuất. */
export function WalletMenu() {
  const { address, chainId, status } = useConnection();
  const connectors = useConnectors();
  const connect = useConnect();
  const disconnect = useDisconnect();
  const switchChain = useSwitchChain();
  const auth = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const close = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  if (status !== "connected" || !address) {
    const c = connectors[0];
    const noWallet = c?.type === "injected" && !("ethereum" in window);
    return (
      <div className="wallet">
        <button className="btn" data-testid="connect" disabled={!c || connect.isPending || noWallet}
          title={noWallet ? "Chưa thấy MetaMask trong trình duyệt" : undefined}
          onClick={() => c && connect.mutate({ connector: c, chainId: CHAIN.id })}>
          {connect.isPending ? "Đang kết nối…" : noWallet ? "Chưa có MetaMask" : c?.type === "mock" ? "Kết nối ví test" : "Kết nối ví"}
        </button>
      </div>
    );
  }

  if (chainId !== CHAIN.id) {
    return (
      <button className="btn" onClick={() => switchChain.mutate({ chainId: CHAIN.id })}>
        Chuyển sang {CHAIN.name}
      </button>
    );
  }

  return (
    <div className="wallet" ref={ref}>
      <button className="btn ghost" data-testid="wallet" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <Avatar address={address} />
        <span className="mono">{short(address)}</span>
        {auth.me ? <span className="pill ok" data-testid="signed-in">Đã đăng nhập</span>
          : <span className="pill neutral">Chưa đăng nhập</span>}
      </button>
      {open && (
        <div className="card wallet-panel" data-testid="wallet-panel">
          <div>
            <div className="small muted">Ví đang kết nối · {CHAIN.name}</div>
            <Address value={address} full />
          </div>
          {auth.me ? (
            <>
              <div>
                <div className="small muted" style={{ marginBottom: 6 }}>Role đọc trực tiếp on-chain</div>
                <div className="chips" data-testid="my-roles">
                  {auth.held.length ? auth.held.map((r) => <span key={r} className="pill ok">{r}</span>)
                    : <span className="pill neutral">Không có role · chỉ xem</span>}
                </div>
              </div>
              <button className="btn ghost" data-testid="logout" onClick={() => auth.logout()}>Đăng xuất</button>
            </>
          ) : (
            <>
              <p className="small muted" style={{ margin: 0 }}>
                Ký một thông điệp để chứng minh bạn là chủ ví. Không tốn gas, không gửi giao dịch.
              </p>
              <button className="btn" data-testid="login" disabled={auth.busy} onClick={() => auth.login()}>
                {auth.busy ? "Đang chờ ví ký…" : "Đăng nhập bằng ví (SIWE)"}
              </button>
            </>
          )}
          {auth.error && <div className="err-text" data-testid="login-error">{auth.error}</div>}
          <button className="btn ghost sm" onClick={() => { void auth.logout(); disconnect.mutate(); setOpen(false); }}>
            Ngắt kết nối ví
          </button>
        </div>
      )}
    </div>
  );
}
