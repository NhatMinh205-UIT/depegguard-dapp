import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Address, Card, ErrorBox, Loading } from "../../components/ui";
import { api, type Lookup, type Roles } from "../../lib/api";
import { useAuth } from "../auth/AuthProvider";

export function RolesPage() {
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api<Roles>("/roles") });
  const auth = useAuth();

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Vai trò &amp; phân quyền</h1>
          <p className="lead">
            Danh tính là <b>địa chỉ ví</b>, chứng minh bằng chữ ký (SIWE), không có tài khoản hay mật khẩu. Quyền là
            <b> role</b> lưu trong contract (OpenZeppelin AccessControl). Backend đọc <code>hasRole</code> mỗi lần,
            nên thu hồi role on-chain có hiệu lực ngay.
          </p>
        </div>
      </div>

      {auth.me && (
        <div className="callout info" data-testid="my-ledger">
          Bạn đang đăng nhập bằng <span className="mono">{auth.me.address}</span>:{" "}
          {auth.held.length ? <b>{auth.held.join(", ")}</b> : "không giữ role nào (chỉ xem)."}
        </div>
      )}

      <LookupCard />

      <div className="callout info">
        <b>Hai sổ quyền độc lập.</b> Registry và Certificate mỗi contract tự quản role. ADMIN Registry không có quyền gì trên
        Certificate và ngược lại, dù cùng mã <code>0x00…00</code>. Trên Registry, một ví chỉ giữ được một trong ADMIN, PUBLISHER,
        VERIFIER (RB12).
      </div>

      {roles.isLoading ? <section className="card"><Loading /></section> : roles.isError ? <ErrorBox error={roles.error} /> : (
        <>
          {roles.data!.ledgers.map((led) => (
            <Card key={led.contract} title={led.title} pad={false} testId={`ledger-${led.contract}`}
              aside={led.address ? <Address value={led.address} /> : <span className="tag">chưa cấu hình</span>}>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Role</th><th>Được làm gì</th><th>Role quản lý</th><th>Đang giữ</th></tr></thead>
                  <tbody>
                    {led.roles.map((r) => (
                      <tr key={r.short}>
                        <td><b>{r.short}</b><div className="muted small mono">{r.idNote}</div></td>
                        <td className="small" style={{ maxWidth: 420 }}>{r.can}</td>
                        <td className="small mono">{r.admin ?? "—"}</td>
                        <td data-testid={`members-${r.short}`}>
                          {r.members.length ? r.members.map((m) => <div key={m}><Address value={m} /></div>)
                            : <span className="muted small">chưa ai</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ))}

          <Card title="Ma trận phân quyền" aside={<span className="tag">✓ = được phép</span>} pad={false}>
            <div className="table-wrap">
              <table className="matrix">
                <thead>
                  <tr><th>Chức năng</th><th>Thực thi ở</th>{roles.data!.matrix.cols.map((c) => <th key={c} className="c">{c}</th>)}</tr>
                </thead>
                <tbody>
                  {roles.data!.matrix.rows.map((row) => (
                    <tr key={row.action}>
                      <td>{row.action}</td><td className="small muted nowrap">{row.where}</td>
                      {row.allowed.map((ok, i) => <td key={i} className={ok ? "yes" : "no"}>{ok ? "✓" : "·"}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </>
  );
}

function LookupCard() {
  const [input, setInput] = useState("");
  const [addr, setAddr] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["lookup", addr], queryFn: () => api<Lookup>(`/roles/${addr}`), enabled: !!addr, retry: false });
  const submit = (e: FormEvent) => { e.preventDefault(); setAddr(input.trim() || null); };
  const held = q.data ? Object.entries(q.data.roles).filter(([, v]) => v).map(([k]) => k) : [];

  return (
    <Card title="Tra cứu một ví">
      <form onSubmit={submit} style={{ display: "flex", gap: 8, maxWidth: 640 }}>
        <input className="input mono" value={input} onChange={(e) => setInput(e.target.value)} placeholder="0x… địa chỉ ví cần kiểm"
          aria-label="Địa chỉ ví" spellCheck={false} data-testid="lookup-input" />
        <button className="btn" type="submit" data-testid="lookup-submit">Kiểm role</button>
      </form>
      <div style={{ marginTop: 12 }} data-testid="lookup-result">
        {q.isFetching ? <span className="muted">Đang đọc hasRole…</span>
          : q.isError ? <span className="err-text">{(q.error as Error).message}</span>
          : q.data ? (
            <div className="chips" style={{ alignItems: "center" }}>
              <Address value={q.data.address} />
              {held.length ? held.map((h) => <span key={h} className="pill ok">{h}</span>)
                : <span className="pill neutral">Không giữ role nào: chỉ đọc, mọi giao dịch ghi bị contract từ chối</span>}
            </div>
          ) : null}
      </div>
    </Card>
  );
}
