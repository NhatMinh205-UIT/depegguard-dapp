import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { useConfig } from "../../app/useConfig";
import { Address, Card, Empty, ErrorBox, Info, Loading, OutcomePill, TxLink } from "../../components/ui";
import { api, type Activity, type Dashboard } from "../../lib/api";
import { EVENT_LABEL, pct } from "../../lib/format";

const KIND: Record<string, string> = { publish: "Công bố", attest: "Xác minh", mint: "Cấp NFT" };

export function DashboardPage() {
  const cfg = useConfig();
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api<Dashboard>("/dashboard") });
  const act = useQuery({ queryKey: ["activity"], queryFn: () => api<Activity>("/activity?limit=6") });
  const d = dash.data;
  const verified = d ? d.confirmed + d.noDepeg : 0;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Sổ cảnh báo depeg
            <Info>Mỗi cảnh báo đi hai pha: <b>công bố</b> lên chuỗi trước khi biết kết quả, rồi <b>xác minh</b> sau khi hết horizon.
              Cảnh báo sai vẫn nằm công khai, không xoá được.</Info>
          </h1>
          <p className="lead">Ghi cả cảnh báo đúng lẫn sai lên chuỗi, trước khi biết kết quả.</p>
        </div>
        <Link className="btn" to="/alerts">Xem cảnh báo →</Link>
      </div>

      {dash.isError && <ErrorBox error={dash.error} />}

      <div className="kpis" data-testid="kpis">
        <Kpi label="Tổng cảnh báo" value={d?.total} sub="on-chain" color="var(--accent)" testId="kpi-total" />
        <Kpi label="Chờ xác minh" value={d?.pending} sub="Pending" color="var(--warn)" testId="kpi-pending" />
        <Kpi label="Báo đúng" value={d?.confirmed} sub={d ? `${d.certificates} NFT đã cấp` : ""} color="var(--bad)" testId="kpi-confirmed" />
        <Kpi label="Báo sai" value={d?.noDepeg} sub={verified ? `${pct(d!.noDepeg, verified)}% số đã xác minh` : "vẫn công khai"}
          color="var(--info)" testId="kpi-nodepeg" />
      </div>

      <div className="grid-2">
        <Card title={<>Kết quả xác minh<Info>
          <b>ConfirmedDepeg</b>: hết horizon, lệch giá thực chạm 1% (100 bps), được cấp NFT.<br />
          <b>NoDepeg</b>: lệch chưa tới 1%, cảnh báo sai nhưng vẫn ghi công khai.<br />
          <b>Pending</b>: đã công bố, chờ ví VERIFIER xác minh.</Info></>}>
          {!d ? <Loading rows={2} /> : (
            <>
              <div className="bar" role="img" aria-label="Tỉ lệ kết quả">
                {d.total > 0 && <>
                  <i style={{ width: `${pct(d.confirmed, d.total)}%`, background: "var(--bad)" }} />
                  <i style={{ width: `${pct(d.noDepeg, d.total)}%`, background: "var(--info)" }} />
                  <i style={{ width: `${pct(d.pending, d.total)}%`, background: "var(--warn)" }} />
                </>}
              </div>
              <div className="legend-inline">
                <span><OutcomePill outcome="ConfirmedDepeg" /><b className="num">{d.confirmed}</b></span>
                <span><OutcomePill outcome="NoDepeg" /><b className="num">{d.noDepeg}</b></span>
                <span><OutcomePill outcome="Pending" /><b className="num">{d.pending}</b></span>
              </div>
              <div className="hit-rate" data-testid="hit-rate">
                <span className="k-value num">{verified ? `${pct(d.confirmed, verified)}%` : "–"}</span>
                <span className="muted small">báo đúng trên {verified} cảnh báo đã xác minh</span>
              </div>
            </>
          )}
        </Card>

        <Card title="Theo coin">
          {!d ? <Loading rows={4} /> : (() => {
            const max = Math.max(1, ...Object.values(d.byCoin));
            return Object.entries(d.byCoin).map(([c, n]) => (
              <div className="coin-row" key={c}>
                <Link className="coin" to={`/alerts?coin=${c}`}>{c}</Link>
                <div className="coin-track"><i style={{ width: `${(100 * n) / max}%` }} /></div>
                <span className="num">{n}</span>
              </div>
            ));
          })()}
        </Card>
      </div>

      <div className="grid-3">
        <Card title={<>Hoạt động gần đây<Info>Đọc từ event trên chuỗi (AlertPublished, OutcomeAttested, CertificateIssued). Chỉ để hiển thị, không dùng cấp quyền.</Info></>}
          pad={false} testId="activity">
          {act.isLoading ? <Loading /> : act.isError ? <div className="card-pad"><ErrorBox error={act.error} /></div>
            : !act.data?.items.length ? <Empty>Chưa có giao dịch nào.</Empty> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Thời gian (UTC)</th><th>Việc</th><th>Cảnh báo</th><th>Giao dịch</th></tr></thead>
                  <tbody>
                    {act.data.items.map((a) => (
                      <tr key={`${a.txHash}-${a.kind}`}>
                        <td className="nowrap small">{a.time.slice(5, 16).replace("T", " ")}</td>
                        <td>{a.outcome ? <OutcomePill outcome={a.outcome} /> : <span className="pill neutral">{KIND[a.kind]}</span>}</td>
                        <td><Link to="/alerts">#{a.alertId}</Link> <span className="muted small">{a.coin}</span></td>
                        <td><TxLink hash={a.txHash} url={a.txUrl} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
        </Card>

        <Card title="Hợp đồng">
          <dl className="kv">
            <dt>Mạng</dt><dd>{cfg ? cfg.network : "…"}</dd>
            <dt>Registry</dt><dd><Address value={cfg?.registry} /></dd>
            <dt>Certificate</dt><dd><Address value={cfg?.certificate} /></dd>
            {act.data && <><dt>Giao dịch</dt><dd className="num">{act.data.contract.txCount}</dd></>}
          </dl>
        </Card>
      </div>

      {d && <Transparency d={d} />}
    </>
  );
}

/** Minh bạch học thuật: hiện sẵn 2 dòng BẮT BUỘC nêu (giới hạn mẫu, ca không bắt được), còn lại bấm "Xem thêm". */
function Transparency({ d }: { d: Dashboard }) {
  const [more, setMore] = useState(false);
  const must = d.transparency.filter((t) => t.must);
  const rest = d.transparency.filter((t) => !t.must);
  return (
    <Card pad={false} testId="transparency"
      title={<>Minh bạch học thuật<Info>Băm mã nguồn và dữ liệu của mô hình đã đóng băng được neo lên Registry một lần (setProvenance).
        Trang so băm on-chain với bản trong dữ liệu mẫu.</Info></>}
      aside={d.provenance.match ? <span className="pill ok" data-testid="prov-status">Provenance khớp</span>
        : d.provenance.onChain ? <span className="pill ConfirmedDepeg" data-testid="prov-status">Provenance không khớp</span>
        : <span className="pill Pending" data-testid="prov-status">Chưa neo provenance</span>}>
      <dl className="facts">
        <dt>Mô hình</dt><dd>{d.provenance.frozen.model}<small>{d.provenance.frozen.freezeTag}</small></dd>
        {must.map((t) => <Fact key={t.name} must name={t.name} value={t.value} source={t.source} />)}
        {more && <>
          <dt>code_tree_sha256</dt><dd className="mono break">{d.provenance.frozen.codeTreeSha256}</dd>
          <dt>xy_sha256</dt><dd className="mono break">{d.provenance.frozen.xySha256}</dd>
          {rest.map((t) => <Fact key={t.name} name={t.name} value={t.value} source={t.source} />)}
          <dt>Phủ theo sự kiện</dt>
          <dd>{Object.entries(d.coverage.byEvent).map(([k, v]) => `${EVENT_LABEL[k] ?? k}: ${v}`).join(" · ")}</dd>
        </>}
      </dl>
      <button className="more-btn" onClick={() => setMore(!more)} aria-expanded={more} data-testid="transparency-more">
        {more ? "Thu gọn" : `Xem thêm (${rest.length + 3} dòng: băm, FPR, độ phủ)`}
      </button>
      <div className="foot-note">
        Demo phát lại sự kiện 2022–2023, nên ràng buộc "chỉ xác minh sau horizon" được chứng minh bằng test, không bằng demo.
      </div>
    </Card>
  );
}

function Fact({ name, value, source, must }: { name: string; value: string; source: string; must?: boolean }) {
  return <><dt className={must ? "must" : undefined}>{name}</dt><dd>{value}<small>{source}</small></dd></>;
}

function Kpi({ label, value, sub, color, testId }: { label: string; value?: number; sub: string; color: string; testId: string }) {
  return (
    <div className="card kpi" style={{ ["--k" as string]: color }}>
      <span className="k-label">{label}</span>
      <span className="k-value num" data-testid={testId}>{value ?? "–"}</span>
      <span className="k-sub">{sub}</span>
    </div>
  );
}
