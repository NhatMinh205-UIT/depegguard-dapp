import { useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { Address, Empty, ErrorBox, Info, Loading, OutcomePill } from "../../components/ui";
import { api, COINS, type Alert, type Sample } from "../../lib/api";
import { bps, EVENT_LABEL, ratio, score, utc } from "../../lib/format";
import { cidError } from "../../lib/validate";
import { CHAIN } from "../../lib/wagmi";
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
            <Info>Mỗi dòng là một cảnh báo đã ghi lên Registry: mô hình nói <i>coin X có thể lệch ≥ 1% trong H giờ</i>, kèm điểm,
              ngưỡng và CID gói bằng chứng. Kết quả do contract tự chấm khi ví VERIFIER ghi độ lệch thực. Bấm một dòng để xem chi tiết.</Info>
          </h1>
          <p className="lead">Mô hình báo trước, chuỗi chấm đúng sai.</p>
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
            {coin === "USDe" ? "Mô hình không phát cảnh báo nào cho USDe ở FPR 1% (ca không bắt được, phải nêu trong báo cáo)."
              : "Chưa có cảnh báo nào được công bố cho bộ lọc này."}
          </Empty>
        ) : (
          <div className="table-wrap">
            <table data-testid="alerts-table">
              <thead>
                <tr><th>#</th><th>Coin</th><th>Thời điểm dự báo</th><th>Horizon</th><th>Điểm / ngưỡng</th>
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
                            a.publisher === auth.me?.address ? <span className="muted small">không tự xác minh (RB9)</span>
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
  const auth = useAuth();
  const run = useRunOperation();
  const canPublish = auth.has("PUBLISHER");
  const local = CHAIN.id === 31337;
  const publish = (s: Sample) => run({
    title: `Công bố cảnh báo ${s.coin} ${s.horizonH}h (dòng mẫu ${s.localId})`,
    intro: "Ghi cảnh báo lên chuỗi TRƯỚC khi biết kết quả. Điểm, ngưỡng, thời điểm do backend lấy từ dữ liệu ML đã đóng băng; bạn chỉ cung cấp CID gói bằng chứng.",
    fields: [{
      name: "cid", label: "CID gói bằng chứng (IPFS)", initial: local ? `bafy-local-${s.localId}` : "",
      placeholder: "bafy… hoặc Qm…", validate: (v) => cidError(v, local),
      hint: local ? "Chain local nhận CID thử; trên Sepolia phải là CID thật của gói bằng chứng (EV1)." : "CID manifest gói bằng chứng đã ghim lên IPFS.",
    }],
    build: (v) => ({ kind: "publish", localId: s.localId, evidenceCid: v.cid }),
  });
  if (q.isLoading) return <Loading rows={5} />;
  if (q.isError) return <div className="card-pad"><ErrorBox error={q.error} /></div>;
  const rows = q.data ?? [];
  return (
    <>
      <div className="card-pad small muted">
        14 cảnh báo thật của mô hình (đóng băng 24/11)
        <Info>Mô hình M2 (LightGBM) trên 2 sự kiện Terra UST và SVB USDC. Cột <b>Kỳ vọng</b> tính từ độ lệch thực sau horizon.
          Một dòng chỉ công bố được một lần (khoá chống trùng RB5: coin, thời điểm, horizon, hướng).</Info>
      </div>
      <div className="table-wrap">
        <table data-testid="samples-table">
          <thead><tr><th>localId</th><th>Sự kiện</th><th>Coin</th><th>Trước sự kiện</th><th>Horizon</th><th>Điểm / ngưỡng</th>
            <th>Lệch thực</th><th>Kỳ vọng</th><th>Trên chuỗi</th>{canPublish && <th />}</tr></thead>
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
