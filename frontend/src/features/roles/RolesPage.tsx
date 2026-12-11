import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Address, Card, ErrorBox, Info, Loading } from "../../components/ui";
import { api, type Lookup, type Role, type Roles } from "../../lib/api";
import { addressError, checksum } from "../../lib/validate";
import { useAuth } from "../auth/AuthProvider";
import { useRunOperation } from "../ops/OpsProvider";

// Mô tả một dòng cho từng role; chi tiết đầy đủ (mã ràng buộc) ở nút ⓘ
const BRIEF: Record<string, string> = {
  "ADMIN Registry": "Cấp, thu hồi PUBLISHER và VERIFIER", PUBLISHER: "Công bố cảnh báo", VERIFIER: "Xác minh kết quả",
  "ADMIN Certificate": "Cấp, thu hồi MINTER", MINTER: "Cấp NFT chứng nhận",
};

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
          <h1>Vai trò
            <Info>Danh tính là <b>địa chỉ ví</b>, chứng minh bằng chữ ký (SIWE), không có tài khoản hay mật khẩu. Quyền là
              <b> role</b> lưu trong contract (OpenZeppelin AccessControl). Backend đọc hasRole mỗi lần, nên thu hồi role
              on-chain có hiệu lực ngay.</Info>
          </h1>
          <p className="lead">Ai được làm gì. Quyền gắn với địa chỉ ví và lưu trong hợp đồng thông minh, không phải trên server.</p>
        </div>
        {auth.me && (
          <span className="chips" data-testid="my-ledger">
            {auth.held.length ? auth.held.map((h) => <span key={h} className="pill ok">Bạn: {h}</span>)
              : <span className="pill neutral">Bạn: không có role</span>}
          </span>
        )}
      </div>

      <LookupCard />

      {roles.isLoading ? <section className="card"><Loading /></section> : roles.isError ? <ErrorBox error={roles.error} /> : (
        <>
          {roles.data!.ledgers.map((led) => (
            <Card key={led.contract} pad={false} testId={`ledger-${led.contract}`}
              title={<>{led.title}{led.contract === "DepegRegistry"
                ? <Info>Hai sổ quyền độc lập: ADMIN Registry không có quyền gì trên Certificate và ngược lại, dù cùng mã 0x00…00.
                    Trên Registry, một ví chỉ giữ được một trong ADMIN, PUBLISHER, VERIFIER (RB12).</Info>
                : <Info>MINTER trên Certificate độc lập với Registry. Mọi role do DEFAULT_ADMIN_ROLE của chính contract này quản lý.</Info>}</>}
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
                  <thead><tr><th>Role</th><th>Được làm gì</th><th>Đang giữ</th></tr></thead>
                  <tbody>
                    {led.roles.map((r) => (
                      <tr key={r.short}>
                        <td className="nowrap"><b>{r.short}</b></td>
                        <td className="role-brief">{BRIEF[r.short] ?? r.can}
                          <Info>{r.can}. Mã role: {r.idNote}. Role quản lý: {r.admin ?? "—"}.</Info></td>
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

          <Card title={<>Ai làm được gì<Info>Dấu ✓ là được phép. Phần lớn do chính hợp đồng thông minh chặn (onlyRole), nên server
            có bị tấn công cũng không vượt được. Riêng mở bản gốc bằng chứng do backend kiểm, nhưng hỏi lại hợp đồng mỗi lần.</Info></>} pad={false}>
            <div className="table-wrap">
              <table className="matrix">
                <thead>
                  <tr><th>Chức năng</th>{roles.data!.matrix.cols.map((c) => <th key={c} className="c">{c}</th>)}</tr>
                </thead>
                <tbody>
                  {roles.data!.matrix.rows.map((row) => (
                    <tr key={row.action}>
                      <td>{row.action}<div className="muted small">{row.where}</div></td>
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
