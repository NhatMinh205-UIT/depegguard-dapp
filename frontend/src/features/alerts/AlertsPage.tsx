import { useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { useConfig } from "../../app/useConfig";
import { Address, Empty, ErrorBox, Info, Loading, OutcomePill } from "../../components/ui";
import { api, ApiError, COINS, type Alert, type Bundle, type Evidence, type EvidenceFile, type Sample } from "../../lib/api";
import { bps, EVENT_LABEL, ratio, score, utc } from "../../lib/format";
import { useAuth } from "../auth/AuthProvider";
import { useRunOperation } from "../ops/OpsProvider";

export function AlertsPage() {
  const [params, setParams] = useSearchParams();
  const coin = params.get("coin") ?? "";
  const tab = params.get("tab") === "samples" ? "samples" : "chain";
  const set = (k: string, v: string) => {
    const p = new URLSearchParams(params);
    if (v) p.set(k, v); else p.delete(k);
    setParams(p, { replace: true });
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Cảnh báo
            <Info>Mỗi dòng là một cảnh báo đã ghi lên chuỗi: AI nói <i>"coin X có thể lệch giá từ 1% trở lên trong H giờ tới"</i>,
              kèm điểm nguy cơ, ngưỡng và mã bằng chứng trên IPFS (CID). Hết thời hạn, người xác minh nhập giá thực tế và hợp đồng
              tự chấm đúng sai. Bấm một dòng để xem chi tiết.</Info>
          </h1>
          <p className="lead">AI báo trước, hợp đồng thông minh chấm đúng sai sau khi hết thời hạn dự báo.</p>
        </div>
      </div>
      <section className="card">
        <div className="tabs" role="tablist">
          <button role="tab" className={`tab ${tab === "chain" ? "on" : ""}`} aria-selected={tab === "chain"}
            onClick={() => set("tab", "")}>Đã ghi lên chuỗi</button>
          <button role="tab" className={`tab ${tab === "samples" ? "on" : ""}`} aria-selected={tab === "samples"}
            data-testid="tab-samples" onClick={() => set("tab", "samples")}>Dữ liệu mẫu (14 dòng ML)</button>
        </div>
        {tab === "chain" ? <ChainAlerts coin={coin} setCoin={(c) => set("coin", c)} /> : <Samples />}
      </section>
    </>
  );
}

function ChainAlerts({ coin, setCoin }: { coin: string; setCoin: (c: string) => void }) {
  const all = useQuery({ queryKey: ["alerts"], queryFn: () => api<Alert[]>("/alerts") });
  const [open, setOpen] = useState<number | null>(null);
  const auth = useAuth();
  const run = useRunOperation();
  const canAct = auth.has("VERIFIER") || auth.has("MINTER");
  const attest = (a: Alert) => run({
    title: `Xác minh cảnh báo #${a.id}`,
    intro: "Ghi độ lệch giá thực sau horizon lên chuỗi; contract tự chấm ConfirmedDepeg hay NoDepeg theo ngưỡng 100 bps. Độ lệch lấy từ dữ liệu ML đã đóng băng, không nhập tay (DATA1).",
    build: () => ({ kind: "attest", alertId: a.id }),
  });
  const mint = (a: Alert) => run({
    title: `Cấp NFT cho cảnh báo #${a.id}`,
    intro: "NFT chứng nhận cảnh báo đã được xác nhận. Contract chỉ cho cấp cho ví đã công bố cảnh báo (NC8), mỗi cảnh báo một NFT (NC3).",
    build: () => ({ kind: "mint", alertId: a.id }),
  });
  const rows = (all.data ?? []).filter((a) => !coin || a.coin === coin);
  const count = (c: string) => (all.data ?? []).filter((a) => a.coin === c).length;

  return (
    <>
      <div className="card-pad chips" data-testid="coin-filter">
        <button className={`chip ${!coin ? "on" : ""}`} onClick={() => setCoin("")}>Tất cả<span className="n">{all.data?.length ?? ""}</span></button>
        {COINS.map((c) => (
          <button key={c} className={`chip ${coin === c ? "on" : ""}`} onClick={() => setCoin(c)}>{c}<span className="n">{count(c)}</span></button>
        ))}
      </div>
      {all.isLoading ? <Loading /> : all.isError ? <div className="card-pad"><ErrorBox error={all.error} /></div>
        : !rows.length ? (
          <Empty>
            {coin === "USDe" ? "AI không phát cảnh báo nào cho USDe ở mức báo động giả 1% (ca không bắt được, phải nêu trong báo cáo)."
              : "Chưa có cảnh báo nào được công bố cho bộ lọc này."}
          </Empty>
        ) : (
          <div className="table-wrap">
            <table data-testid="alerts-table">
              <thead>
                <tr><th>#</th><th>Coin</th><th>Thời điểm dự báo</th><th>Trong vòng</th><th>Điểm / ngưỡng</th>
                  <th>Kết quả</th><th>Lệch thực</th><th>NFT</th>{canAct && <th>Thao tác</th>}</tr>
              </thead>
              <tbody>
                {rows.map((a) => (
                  <Fragment key={a.id}>
                    <tr onClick={() => setOpen(open === a.id ? null : a.id)} style={{ cursor: "pointer" }} data-testid="alert-row">
                      <td className="num">#{a.id}</td>
                      <td><span className="coin">{a.coin}</span><div className="muted small">{a.event ? EVENT_LABEL[a.event] ?? a.event : ""}</div></td>
                      <td className="nowrap small">{utc(a.predTsUtc)}</td>
                      <td>{a.horizonH}h · {a.dir === "Down" ? "↓ giảm" : "↑ tăng"}</td>
                      <td className="num small">{score(a.scoreE9)} / {score(a.thetaE9)}<div className="muted">{ratio(a.scoreE9, a.thetaE9)} ngưỡng</div></td>
                      <td><OutcomePill outcome={a.outcome} /></td>
                      <td className="num">{a.outcome === "Pending" ? <span className="muted">—</span> : bps(a.realizedDevBps)}</td>
                      <td>{a.certificateTokenId ? <span className="pill ok">#{a.certificateTokenId}</span> : <span className="muted">—</span>}</td>
                      {canAct && (
                        <td onClick={(e) => e.stopPropagation()}>
                          {a.outcome === "Pending" && auth.has("VERIFIER") && (
                            a.publisher === auth.me?.address ? <span className="muted small" title="RB9">không được tự xác minh cảnh báo của mình</span>
                              : <button className="btn sm" onClick={() => attest(a)} data-testid={`attest-${a.id}`}>Xác minh</button>
                          )}
                          {a.outcome === "ConfirmedDepeg" && !a.certificateTokenId && auth.has("MINTER") && (
                            <button className="btn sm" onClick={() => mint(a)} data-testid={`mint-${a.id}`}>Cấp NFT</button>
                          )}
                        </td>
                      )}
                    </tr>
                    {open === a.id && (
                      <tr>
                        <td colSpan={canAct ? 9 : 8} style={{ background: "var(--surface-2)" }}>
                          <dl className="kv">
                            <dt>Ví công bố</dt><dd><Address value={a.publisher} full /></dd>
                            <dt>Gói bằng chứng (CID)</dt><dd className="mono break">{a.evidenceCid}</dd>
                            <dt>Độ lệch tại lúc dự báo</dt><dd>{bps(a.devSignedBps)}</dd>
                            <dt>Dòng dữ liệu mẫu</dt><dd>{a.localId !== null ? `Dòng ${a.localId}` : "không khớp dòng nào"}</dd>
                            <dt>Thời điểm ghi trên chuỗi</dt><dd><span className="mono">{a.predTs}</span><span className="muted small"> (giây Unix)</span></dd>
                          </dl>
                          <EvidencePanel alert={a} canDecrypt={auth.has("VERIFIER")} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </>
  );
}

function Samples() {
  const q = useQuery({ queryKey: ["samples"], queryFn: () => api<Sample[]>("/samples") });
  const auth = useAuth();
  const run = useRunOperation();
  const canPublish = auth.has("PUBLISHER");
  const publish = (s: Sample) => run({
    title: `Công bố cảnh báo ${s.coin} ${s.horizonH}h (dòng mẫu ${s.localId})`,
    intro: "Ghi cảnh báo lên chuỗi TRƯỚC khi biết kết quả. Bước 1: backend mã hoá PDF (và ảnh SHAP nếu có) bằng AES-256-GCM, " +
      "bọc khoá bằng RSA, ghim lên IPFS và lấy CID manifest (§F.3). Bước 2: dựng giao dịch với điểm, ngưỡng, thời điểm từ dữ liệu ML " +
      "đã đóng băng và đúng CID đó; bạn không phải nhập gì.",
    before: {
      label: "Đang mã hoá và ghim gói bằng chứng lên IPFS…",
      run: async () => <BundleNote b={await api<Bundle>("/evidence/bundles",
        { method: "POST", body: { localId: s.localId }, csrf: auth.me?.csrfToken })} />,
    },
    build: () => ({ kind: "publish", localId: s.localId }),
  });
  if (q.isLoading) return <Loading rows={5} />;
  if (q.isError) return <div className="card-pad"><ErrorBox error={q.error} /></div>;
  const rows = q.data ?? [];
  return (
    <>
      <div className="card-pad small muted">
        14 cảnh báo thật của mô hình (đóng băng 24/11)
        <Info>Kết quả của mô hình AI (M2, LightGBM) trên 2 sự kiện có thật: Terra UST (05/2022) và SVB USDC (03/2023).
          <b> Trước sự kiện</b>: AI báo sớm bao nhiêu giờ. <b>Kỳ vọng</b>: đúng hay sai, tính từ giá thực tế sau đó.
          Mỗi dòng chỉ công bố được một lần (hợp đồng chặn trùng, RB5).</Info>
      </div>
      <div className="table-wrap">
        <table data-testid="samples-table">
          <thead><tr><th>Dòng</th><th>Sự kiện</th><th>Coin</th><th>Trước sự kiện</th><th>Trong vòng</th><th>Điểm / ngưỡng</th>
            <th>Lệch thực</th><th>Kỳ vọng</th><th>Trên chuỗi</th>{canPublish && <th />}</tr></thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.localId}>
                <td className="num">{s.localId}</td>
                <td className="small nowrap">{EVENT_LABEL[s.event] ?? s.event}</td>
                <td className="coin">{s.coin}</td>
                <td className="num">{s.offsetHoursBeforeOnset !== null ? `${s.offsetHoursBeforeOnset}h` : "—"}</td>
                <td>{s.horizonH}h</td>
                <td className="num small">{ratio(s.scoreE9, s.thetaE9)}</td>
                <td className="num">{bps(s.realizedDevBps)}</td>
                <td><OutcomePill outcome={s.expectedOutcome} compact /></td>
                <td data-testid="sample-status">
                  {s.alertId ? <span className="nowrap">#{s.alertId} · <OutcomePill outcome={s.outcome} compact /></span> : <span className="pill neutral">Chưa công bố</span>}
                </td>
                {canPublish && (
                  <td>{!s.alertId && <button className="btn sm" onClick={() => publish(s)} data-testid={`publish-${s.localId}`}>Công bố</button>}</td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

const KIND: Record<string, string> = { "application/pdf": "PDF", "image/png": "Ảnh PNG", "application/json": "JSON" };
const kb = (n: number) => `${(n / 1024).toFixed(1)} KB`;

/** Kết quả bước tạo gói bằng chứng, hiện trong hộp thoại công bố trước khi ký. */
function BundleNote({ b }: { b: Bundle }) {
  return (
    <div className="callout ok small" data-testid="bundle-note">
      ✓ Đã mã hoá và đưa lên IPFS: {b.files.map((f) => f.name).join(", ")}
      <div className="muted" style={{ marginTop: 4 }}>{b.files.length} tệp, mã hoá AES-256-GCM, khoá giữ cho {b.keyIds.length} người nhận</div>
      <div className="mono break" style={{ marginTop: 6 }}>Mã gói (CID): {b.manifestCid}</div>
    </div>
  );
}

/** Câu dễ hiểu cho lỗi khi mở bản gốc (thay vì để tab mới hiện nguyên JSON {"detail": ...}). */
function fileError(status: number, detail: unknown): string {
  const d = typeof detail === "string" ? detail : "";
  if (status === 401) return "Phiên đăng nhập đã hết. Hãy đăng nhập lại bằng ví rồi mở lại.";
  if (status === 403) return "Ví đang đăng nhập không còn giữ VERIFIER trên Registry (kiểm on-chain mỗi lần mở), nên không mở được bản gốc.";
  if (status === 409 || status === 422) return `Tệp không khớp bằng chứng đã neo trên chuỗi, đã chặn không trả bản gốc. ${d}`.trim();
  if (status === 404) return "Gói bằng chứng không có tệp này.";
  if (status >= 500) return `IPFS hoặc vault tạm thời chưa sẵn sàng, thử lại sau. ${d}`.trim();
  return d || `Lỗi ${status}`;
}

/** Nút mở bản gốc (chỉ VERIFIER thấy). Tải qua API cùng cookie phiên: được thì hiện trong tab mới, lỗi thì báo ngay tại chỗ. */
function OpenOriginal({ alertId, file }: { alertId: number; file: EvidenceFile }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const url = `/api/alerts/${alertId}/evidence/files/${encodeURIComponent(file.name)}`;

  const open = async () => {
    // Mở tab NGAY lúc bấm: trình duyệt chặn cửa sổ mở sau một lệnh await (không còn tính là do người dùng bấm)
    const tab = window.open("", "_blank");
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch(url, { credentials: "same-origin" });
      if (!r.ok) throw new Error(fileError(r.status, (await r.json().catch(() => ({}))).detail));
      const blobUrl = URL.createObjectURL(await r.blob());   // giữ đúng kiểu tệp (PDF, PNG) để trình duyệt tự hiển thị
      if (tab) tab.location.href = blobUrl; else window.open(blobUrl, "_blank");
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60_000);
    } catch (e) {
      tab?.close();
      setErr(e instanceof TypeError ? "Không kết nối được backend." : (e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span style={{ display: "inline-flex", flexDirection: "column", alignItems: "flex-start", gap: 4 }}>
      <button type="button" className="btn sm" onClick={() => void open()} disabled={busy} data-testid={`evidence-open-${file.name}`}>
        {busy ? "Đang giải mã…" : "Mở bản gốc"}
      </button>
      {err && <span className="err-text small" role="alert" data-testid={`evidence-open-error-${file.name}`}>{err}</span>}
    </span>
  );
}

/** Bằng chứng của một cảnh báo (§F.6): manifest công khai (backend đã đối chiếu on-chain, EV3); tệp gốc chỉ VERIFIER mở được. */
function EvidencePanel({ alert, canDecrypt }: { alert: Alert; canDecrypt: boolean }) {
  const cfg = useConfig();
  const q = useQuery({
    queryKey: ["evidence", alert.id, alert.evidenceCid],
    queryFn: () => api<Evidence>(`/alerts/${alert.id}/evidence`),
    retry: false, staleTime: 60_000,
  });
  const gw = cfg?.ipfsGateway;
  return (
    <div style={{ marginTop: 14 }} data-testid="evidence-panel">
      <div style={{ fontWeight: 600, marginBottom: 8 }}>Bằng chứng
        <Info>PDF hậu kiểm và ảnh SHAP được mã hoá trước khi lên IPFS: ai cũng tải được bản mã và manifest, nhưng chỉ backend
          mở được khoá, và chỉ trả bản gốc cho ví đang giữ VERIFIER trên Registry (kiểm on-chain mỗi lần mở, có ghi nhật ký).</Info>
      </div>
      {q.isLoading ? <Loading rows={1} />
        : q.isError ? (
          <div className={`callout small ${q.error instanceof ApiError && q.error.status === 409 ? "bad" : ""}`} data-testid="evidence-error">
            {q.error instanceof ApiError && q.error.status === 409
              ? `Manifest KHÔNG khớp dữ liệu on-chain (EV3): ${q.error.message}`
              : `Chưa xem được gói bằng chứng: ${q.error instanceof Error ? q.error.message : String(q.error)}`}
          </div>
        ) : q.data && (
          <>
            <div className="small" style={{ color: "var(--ok)", marginBottom: 8 }} data-testid="evidence-ok">
              ✓ Gói bằng chứng khớp cảnh báo trên chuỗi và đúng mô hình AI đã đóng băng<span className="muted"> (EV3)</span>
              {gw && <> · <a href={`${gw}${q.data.evidenceCid}`} target="_blank" rel="noopener">xem danh mục gói trên IPFS</a></>}
            </div>
            <div style={{ display: "grid", gap: 6 }}>
              {q.data.manifest.files.map((f: EvidenceFile) => (
                <div key={f.name} className="small" style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                  <span className="pill neutral">{KIND[f.mime] ?? f.mime}</span>
                  <span className="mono">{f.name}</span>
                  <span className="muted">{kb(f.size)} · mã băm bản gốc {f.sha256Plain.slice(0, 12)}…</span>
                  {canDecrypt
                    ? <OpenOriginal alertId={alert.id} file={f} />
                    : <span className="muted">Chỉ VERIFIER mở được bản gốc</span>}
                </div>
              ))}
            </div>
            <div className="muted small" style={{ marginTop: 8 }}>
              Mã hoá {q.data.manifest.encryption} · khoá giữ ở {Object.keys(q.data.manifest.wrappedKeys).length} nơi (vault của hệ thống và khoá dự phòng)
            </div>
          </>
        )}
    </div>
  );
}
