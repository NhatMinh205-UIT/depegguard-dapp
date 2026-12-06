import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Address, Card, ErrorBox, Loading } from "../../components/ui";
import { api, type Lookup, type Role, type Roles } from "../../lib/api";
import { addressError, checksum } from "../../lib/validate";
import { useAuth } from "../auth/AuthProvider";
import { useRunOperation } from "../ops/OpsProvider";

// Role cấp/thu hồi được qua API theo từng sổ (ADMIN không đổi qua giao diện)
const MANAGED: Record<string, { key: "registry" | "certificate"; admin: string; roles: string[] }> = {
  DepegRegistry: { key: "registry", admin: "ADMIN Registry", roles: ["PUBLISHER_ROLE", "VERIFIER_ROLE"] },
  DepegEventCertificate: { key: "certificate", admin: "ADMIN Certificate", roles: ["MINTER_ROLE"] },
};

export function RolesPage() {
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api<Roles>("/roles") });
  const auth = useAuth();
  const run = useRunOperation();
  const ledgerName = (k: string) => (k === "registry" ? "Registry" : "Certificate");

  const grant = (contract: string) => {
    const m = MANAGED[contract];
    run({
      title: `Cấp role trên ${ledgerName(m.key)}`,
      intro: m.key === "registry"
        ? "Ví nhận không được đang giữ role khác trên Registry (RB12: một ví chỉ một trong ADMIN, PUBLISHER, VERIFIER)."
        : "MINTER trên Certificate độc lập với Registry.",
      fields: [
        { name: "role", label: "Role", options: m.roles.map((r) => ({ value: r, label: r })) },
        { name: "account", label: "Ví nhận role", placeholder: "0x…", validate: addressError },
      ],
      build: (v) => ({ kind: "grantRole", contract: m.key, role: v.role, account: checksum(v.account) }),
    });
  };
  const revoke = (contract: string, r: Role, account: string) => run({
    title: `Thu hồi ${r.short}`,
    intro: "Thu hồi có hiệu lực ngay ở giao dịch kế tiếp: backend đọc hasRole trực tiếp mỗi lần, không lưu role trong phiên.",
    build: () => ({ kind: "revokeRole", contract: MANAGED[contract].key, role: r.name, account }),
  });
  const renounce = (contract: string, r: Role) => run({
    title: `Từ bỏ ${r.short}`,
    intro: "Ví của bạn tự bỏ role này. Muốn có lại phải nhờ ADMIN cấp.",
    build: () => ({ kind: "renounceRole", contract: MANAGED[contract].key, role: r.name }),
  });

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
              aside={led.address ? (
                <span style={{ display: "flex", gap: 10, alignItems: "center" }}>
                  <Address value={led.address} />
                  {auth.has(MANAGED[led.contract].admin) && (
                    <button className="btn sm" onClick={() => grant(led.contract)} data-testid={`grant-${MANAGED[led.contract].key}`}>+ Cấp role</button>
                  )}
                </span>
              ) : <span className="tag">chưa cấu hình</span>}>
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
                          {r.members.length ? r.members.map((m) => {
                            const managed = MANAGED[led.contract].roles.includes(r.name);
                            return (
                              <div key={m} className="member">
                                <Address value={m} />
                                {managed && auth.has(MANAGED[led.contract].admin) && (
                                  <button className="btn ghost sm" onClick={() => revoke(led.contract, r, m)} data-testid={`revoke-${m}`}>Thu hồi</button>
                                )}
                                {managed && m === auth.me?.address && (
                                  <button className="btn ghost sm" onClick={() => renounce(led.contract, r)} data-testid={`renounce-${r.short}`}>Từ bỏ</button>
                                )}
                              </div>
                            );
                          }) : <span className="muted small">chưa ai</span>}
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
