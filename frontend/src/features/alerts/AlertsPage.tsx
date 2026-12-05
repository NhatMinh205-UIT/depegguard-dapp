import { useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { Address, Empty, ErrorBox, Loading, OutcomePill } from "../../components/ui";
import { api, COINS, type Alert, type Sample } from "../../lib/api";
import { bps, EVENT_LABEL, ratio, score, utc } from "../../lib/format";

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
          <h1>Cảnh báo</h1>
          <p className="lead">
            Mỗi dòng là một cảnh báo đã ghi lên Registry: mô hình nói <i>coin X có thể lệch ≥ 1% trong H giờ</i>, kèm điểm,
            ngưỡng và CID gói bằng chứng. Kết quả do contract tự chấm khi ví VERIFIER ghi độ lệch thực.
          </p>
        </div>
      </div>
      <section className="card">
        <div className="tabs" role="tablist">
          <button role="tab" className={`tab ${tab === "chain" ? "on" : ""}`} aria-selected={tab === "chain"}
            onClick={() => set("tab", "")}>On-chain</button>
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
            {coin === "USDe" ? "Mô hình không phát cảnh báo nào cho USDe ở FPR 1% (ca không bắt được, phải nêu trong báo cáo)."
              : "Chưa có cảnh báo nào được công bố cho bộ lọc này."}
          </Empty>
        ) : (
          <div className="table-wrap">
            <table data-testid="alerts-table">
              <thead>
                <tr><th>#</th><th>Coin</th><th>Thời điểm dự báo</th><th>Horizon</th><th>Điểm / ngưỡng</th>
                  <th>Kết quả</th><th>Lệch thực</th><th>NFT</th></tr>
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
                    </tr>
                    {open === a.id && (
                      <tr>
                        <td colSpan={8} style={{ background: "var(--surface-2)" }}>
                          <dl className="kv">
                            <dt>Publisher</dt><dd><Address value={a.publisher} full /></dd>
                            <dt>Gói bằng chứng (CID)</dt><dd className="mono break">{a.evidenceCid}</dd>
                            <dt>Độ lệch tại lúc dự báo</dt><dd>{bps(a.devSignedBps)}</dd>
                            <dt>Dòng dữ liệu mẫu</dt><dd>{a.localId !== null ? `localId ${a.localId}` : "không khớp dòng nào"}</dd>
                            <dt>Unix predTs</dt><dd className="mono">{a.predTs}</dd>
                          </dl>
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
  if (q.isLoading) return <Loading rows={5} />;
  if (q.isError) return <div className="card-pad"><ErrorBox error={q.error} /></div>;
  const rows = q.data ?? [];
  return (
    <>
      <div className="card-pad small muted">
        14 cảnh báo thật của mô hình M2 (LightGBM, đóng băng 24/11) trên 2 sự kiện. <b>Kỳ vọng</b> tính từ realizedDevBps;
        cột cuối cho biết dòng đã được công bố lên Registry hiện tại chưa (khoá chống trùng: coin, thời điểm, horizon, hướng).
      </div>
      <div className="table-wrap">
        <table data-testid="samples-table">
          <thead><tr><th>localId</th><th>Sự kiện</th><th>Coin</th><th>Trước sự kiện</th><th>Horizon</th><th>Điểm / ngưỡng</th>
            <th>Lệch thực</th><th>Kỳ vọng</th><th>Trên chuỗi</th></tr></thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.localId}>
                <td className="num">{s.localId}</td>
                <td className="small">{EVENT_LABEL[s.event] ?? s.event}</td>
                <td className="coin">{s.coin}</td>
                <td className="num">{s.offsetHoursBeforeOnset !== null ? `${s.offsetHoursBeforeOnset}h` : "—"}</td>
                <td>{s.horizonH}h</td>
                <td className="num small">{ratio(s.scoreE9, s.thetaE9)}</td>
                <td className="num">{bps(s.realizedDevBps)}</td>
                <td><OutcomePill outcome={s.expectedOutcome} /></td>
                <td data-testid="sample-status">
                  {s.alertId ? <span>#{s.alertId} · <OutcomePill outcome={s.outcome} /></span> : <span className="pill neutral">Chưa công bố</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
