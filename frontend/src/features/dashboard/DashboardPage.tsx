import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { useConfig } from "../../app/useConfig";
import { Address, Card, Empty, ErrorBox, Loading, OutcomePill, TxLink } from "../../components/ui";
import { api, type Activity, type Dashboard } from "../../lib/api";
import { EVENT_LABEL, pct } from "../../lib/format";

const KIND: Record<string, string> = { publish: "Công bố", attest: "Xác minh", mint: "Cấp NFT" };

export function DashboardPage() {
  const cfg = useConfig();
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api<Dashboard>("/dashboard") });
  const act = useQuery({ queryKey: ["activity"], queryFn: () => api<Activity>("/activity?limit=8") });
  const d = dash.data;
  const verified = d ? d.confirmed + d.noDepeg : 0;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Sổ cảnh báo depeg có kiểm chứng</h1>
          <p className="lead">
            Ghi lại cả cảnh báo đúng lẫn sai, neo vào mã nguồn và dữ liệu đã đóng băng. Mỗi cảnh báo đi hai pha:
            <b> công bố</b> trước khi biết kết quả, <b>xác minh</b> sau khi hết horizon.
          </p>
        </div>
        <Link className="btn" to="/alerts">Xem cảnh báo →</Link>
      </div>

      {dash.isError && <ErrorBox error={dash.error} />}

      <div className="kpis" data-testid="kpis">
        <Kpi label="Tổng cảnh báo" value={d?.total} sub="đã công bố on-chain" color="var(--accent)" testId="kpi-total" />
        <Kpi label="Chờ xác minh" value={d?.pending} sub="Pending" color="var(--warn)" testId="kpi-pending" />
        <Kpi label="Báo đúng" value={d?.confirmed} sub={d ? `ConfirmedDepeg · ${d.certificates} NFT đã cấp` : ""}
          color="var(--bad)" testId="kpi-confirmed" />
        <Kpi label="Báo sai" value={d?.noDepeg}
          sub={verified ? `NoDepeg · ${pct(d!.noDepeg, verified)}% số đã xác minh` : "NoDepeg · vẫn công khai"}
          color="var(--info)" testId="kpi-nodepeg" />
      </div>

      <div className="grid-2">
        <Card title="Kết quả xác minh" aside={<span className="tag">ngưỡng lệch 100 bps (1%)</span>}>
          {!d ? <Loading rows={2} /> : (
            <>
              <div className="bar" role="img" aria-label="Tỉ lệ kết quả">
                {d.total > 0 && <>
                  <i style={{ width: `${pct(d.confirmed, d.total)}%`, background: "var(--bad)" }} />
                  <i style={{ width: `${pct(d.noDepeg, d.total)}%`, background: "var(--info)" }} />
                  <i style={{ width: `${pct(d.pending, d.total)}%`, background: "var(--warn)" }} />
                </>}
              </div>
              <div className="legend">
                <div className="legend-row"><OutcomePill outcome="ConfirmedDepeg" />
                  <span className="muted">Hết horizon, lệch giá thực chạm ±1%. Cảnh báo đúng, được cấp NFT.</span><b className="num">{d.confirmed}</b></div>
                <div className="legend-row"><OutcomePill outcome="NoDepeg" />
                  <span className="muted">Lệch chưa tới 1%. Cảnh báo sai, vẫn ghi công khai, không xoá được.</span><b className="num">{d.noDepeg}</b></div>
                <div className="legend-row"><OutcomePill outcome="Pending" />
                  <span className="muted">Đã công bố, chờ ví VERIFIER xác minh sau horizon.</span><b className="num">{d.pending}</b></div>
              </div>
            </>
          )}
        </Card>

        <Card title="Theo coin" aside={<span className="tag">bấm để lọc</span>}>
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
        <Card title="Hoạt động gần đây" aside={<span className="tag">từ event on-chain</span>} pad={false} testId="activity">
          {act.isLoading ? <Loading /> : act.isError ? <div className="card-pad"><ErrorBox error={act.error} /></div>
            : !act.data?.items.length ? <Empty>Chưa có giao dịch nào trên Registry này.</Empty> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Thời gian (UTC)</th><th>Việc</th><th>Cảnh báo</th><th>Giao dịch</th></tr></thead>
                  <tbody>
                    {act.data.items.map((a) => (
                      <tr key={`${a.txHash}-${a.kind}`}>
                        <td className="nowrap small">{a.time.replace("T", " ").replace("Z", "")}<div className="muted">block {a.block}</div></td>
                        <td>{a.outcome ? <OutcomePill outcome={a.outcome} /> : <span className="pill neutral">{KIND[a.kind]}</span>}</td>
                        <td><Link to="/alerts">#{a.alertId}</Link><div className="muted small">{a.detail}</div></td>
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
            <dt>Mạng</dt><dd>{cfg ? `${cfg.network} (chain ${cfg.chainId})` : "…"}</dd>
            <dt>Registry</dt><dd><Address value={cfg?.registry} /></dd>
            <dt>Certificate</dt><dd><Address value={cfg?.certificate} /></dd>
            {act.data && <>
              <dt>Deploy ở block</dt><dd className="num">{act.data.contract.deployBlock ?? "—"}</dd>
              <dt>Event</dt><dd className="num">{act.data.contract.events} event / {act.data.contract.txCount} giao dịch</dd>
            </>}
            <dt>Phân quyền</dt><dd><Link to="/roles">2 sổ quyền →</Link></dd>
          </dl>
        </Card>
      </div>

      {d && (
        <Card title="Minh bạch học thuật" pad={false} testId="transparency"
          aside={d.provenance.match ? <span className="pill ok" data-testid="prov-status">Provenance on-chain khớp bản đóng băng</span>
            : d.provenance.onChain ? <span className="pill ConfirmedDepeg" data-testid="prov-status">Provenance on-chain KHÔNG khớp</span>
            : <span className="pill Pending" data-testid="prov-status">Chưa neo provenance on-chain</span>}>
          <dl className="facts">
            <dt>Mô hình</dt><dd>{d.provenance.frozen.model}<small>tag {d.provenance.frozen.freezeTag}</small></dd>
            <dt>code_tree_sha256</dt><dd className="mono break">{d.provenance.frozen.codeTreeSha256}</dd>
            <dt>xy_sha256</dt><dd className="mono break">{d.provenance.frozen.xySha256}</dd>
            {d.transparency.map((t) => (
              <Fact key={t.name} must={t.must} name={t.name} value={t.value} source={t.source} />
            ))}
            <dt>Phủ theo sự kiện</dt>
            <dd>{Object.entries(d.coverage.byEvent).map(([k, v]) => `${EVENT_LABEL[k] ?? k}: ${v}`).join(" · ")}</dd>
          </dl>
        </Card>
      )}

      {d && <div className="callout"><b>Phát lại sự kiện lịch sử.</b> {replayText}</div>}
    </>
  );
}

const replayText = "Các cảnh báo demo là sự kiện 2022/2023, nên điều kiện “chỉ xác minh sau khi hết horizon” luôn thoả ngay. " +
  "Ràng buộc này được chứng minh bằng test và giao dịch revert, không bằng bản demo.";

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
