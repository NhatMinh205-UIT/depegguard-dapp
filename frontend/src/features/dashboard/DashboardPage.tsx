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
          <p className="lead">AI báo trước khi stablecoin mất giá. Mỗi cảnh báo được ghi lên blockchain trước khi biết kết quả,
            nên không ai sửa hay giấu được, kể cả khi AI báo sai.</p>
        </div>
        <Link className="btn" to="/alerts">Xem cảnh báo →</Link>
      </div>

      <Flow />

      {dash.isError && <ErrorBox error={dash.error} />}
      {d && d.total === 0 && (
        <div className="callout info" data-testid="empty-chain">
          Chưa có cảnh báo nào được ghi lên chuỗi, nên các số dưới đây đều bằng 0. 14 cảnh báo AI đã sinh đang chờ ở{" "}
          <Link to="/alerts?tab=samples">Cảnh báo → Dữ liệu mẫu</Link>.
        </div>
      )}

      <div className="kpis" data-testid="kpis">
        <Kpi label="Tổng cảnh báo" value={d?.total} sub="đã ghi lên chuỗi" color="var(--accent)" testId="kpi-total" />
        <Kpi label="Chờ xác minh" value={d?.pending} sub="chưa có kết quả" color="var(--warn)" testId="kpi-pending" />
        <Kpi label="Báo đúng" value={d?.confirmed} sub={d ? `${d.certificates} NFT đã cấp` : ""} color="var(--bad)" testId="kpi-confirmed" />
        <Kpi label="Báo sai" value={d?.noDepeg} sub={verified ? `${pct(d!.noDepeg, verified)}% số đã xác minh` : "vẫn công khai"}
          color="var(--info)" testId="kpi-nodepeg" />
      </div>

      <div className="grid-2">
        <Card title={<>Kết quả xác minh<Info>
          <b>Báo đúng (ConfirmedDepeg)</b>: hết thời hạn dự báo, giá thực sự lệch từ 1% (100 bps) trở lên, được cấp NFT.<br />
          <b>Báo sai (NoDepeg)</b>: giá lệch chưa tới 1%. Vẫn ghi công khai, không xoá được.<br />
          <b>Chờ xác minh (Pending)</b>: đã công bố, chờ người xác minh (VERIFIER) nhập giá thực tế.</Info></>}>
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
        <Card title={<>Hoạt động gần đây<Info>Các việc mới nhất đã ghi lên chuỗi: công bố, xác minh, cấp NFT. Bấm mã giao dịch để xem trên Etherscan.</Info></>}
          pad={false} testId="activity">
          {act.isLoading ? <Loading /> : act.isError ? <div className="card-pad"><ErrorBox error={act.error} /></div>
            : !act.data?.items.length ? <Empty>Chưa có cảnh báo nào được công bố, xác minh hay cấp NFT.</Empty> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Thời gian (UTC)</th><th>Việc</th><th>Cảnh báo</th><th>Giao dịch</th></tr></thead>
                  <tbody>
                    {act.data.items.map((a) => (
                      <tr key={`${a.txHash}-${a.kind}`}>
                        <td className="nowrap small">{a.time.slice(5, 16).replace("T", " ")}</td>
                        <td>{a.outcome ? <OutcomePill outcome={a.outcome} compact /> : <span className="pill neutral">{KIND[a.kind]}</span>}</td>
                        <td><Link to="/alerts">#{a.alertId}</Link> <span className="muted small">{a.coin}</span></td>
                        <td><TxLink hash={a.txHash} url={a.txUrl} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
        </Card>

        <Card title={<>Hợp đồng thông minh<Info>Hai chương trình nằm trên blockchain, giữ luật của hệ thống. Bấm địa chỉ để xem
          mã nguồn đã công khai trên Etherscan.</Info></>}>
          <dl className="kv">
            <dt>Mạng</dt><dd>{cfg ? cfg.network : "…"}</dd>
            <dt>Sổ cảnh báo</dt><dd><Address value={cfg?.registry} /><small className="muted"> Registry</small></dd>
            <dt>NFT chứng nhận</dt><dd><Address value={cfg?.certificate} /><small className="muted"> Certificate</small></dd>
            {act.data && <><dt>Giao dịch</dt><dd className="num">{act.data.contract.txCount}</dd></>}
          </dl>
        </Card>
      </div>

      {d && <Transparency d={d} />}
    </>
  );
}

/** 4 bước của một cảnh báo, cho người mới vào hiểu hệ thống làm gì. */
const STEPS: [string, string][] = [
  ["AI báo trước", "Mô hình AI (đã đóng băng) phát hiện nguy cơ một stablecoin sắp mất giá."],
  ["Ghi lên chuỗi", "Người công bố ký bằng ví. Từ lúc này cảnh báo không sửa, không xoá được."],
  ["Chấm đúng sai", "Hết thời hạn dự báo, người xác minh nhập giá thực tế; hợp đồng tự chấm."],
  ["Cấp NFT", "Cảnh báo nào đúng được cấp một NFT chứng nhận, ai cũng kiểm được."],
];

function Flow() {
  return (
    <ol className="flow" data-testid="flow">
      {STEPS.map(([t, d], i) => (
        <li key={t}><span className="flow-n">{i + 1}</span><div><b>{t}</b><p>{d}</p></div></li>
      ))}
    </ol>
  );
}

/** Minh bạch về mô hình AI: hiện sẵn 2 dòng BẮT BUỘC nêu (giới hạn mẫu, ca không bắt được), còn lại bấm "Xem thêm". */
function Transparency({ d }: { d: Dashboard }) {
  const [more, setMore] = useState(false);
  const must = d.transparency.filter((t) => t.must);
  const rest = d.transparency.filter((t) => !t.must);
  return (
    <Card pad={false} testId="transparency"
      title={<>Minh bạch về mô hình AI<Info>"Dấu vân tay" (mã băm SHA-256) của code và dữ liệu AI đã được ghi lên chuỗi một lần
        lúc triển khai. Trang so dấu vân tay trên chuỗi với bản đang dùng: khớp nghĩa là cảnh báo đến từ đúng mô hình đã đóng băng.</Info></>}
      aside={d.provenance.match ? <span className="pill ok" data-testid="prov-status">Provenance khớp</span>
        : d.provenance.onChain ? <span className="pill ConfirmedDepeg" data-testid="prov-status">Provenance không khớp</span>
        : <span className="pill Pending" data-testid="prov-status">Chưa neo provenance</span>}>
      <dl className="facts">
        <dt>Mô hình</dt><dd>{(d.provenance.frozen.model ?? "—").split(",")[0]}, đã đóng băng, không sửa nữa
          <small>{d.provenance.frozen.freezeTag}</small></dd>
        {must.map((t) => <Fact key={t.name} must name={t.name} value={t.value} source={t.source} />)}
        {more && <>
          <dt>Mã băm code AI</dt><dd className="mono break">{d.provenance.frozen.codeTreeSha256}</dd>
          <dt>Mã băm dữ liệu AI</dt><dd className="mono break">{d.provenance.frozen.xySha256}</dd>
          {rest.map((t) => <Fact key={t.name} name={t.name} value={t.value} source={t.source} />)}
          <dt>Số cảnh báo theo sự kiện</dt>
          <dd>{Object.entries(d.coverage.byEvent).map(([k, v]) => `${EVENT_LABEL[k] ?? k}: ${v}`).join(" · ")}</dd>
        </>}
      </dl>
      <button className="more-btn" onClick={() => setMore(!more)} aria-expanded={more} data-testid="transparency-more">
        {more ? "Thu gọn" : "Xem thêm số liệu (mã băm, tỉ lệ báo động giả, số cảnh báo)"}
      </button>
      <div className="foot-note">
        Dữ liệu là các sự kiện thật năm 2022–2023 được phát lại, nên luật "chỉ xác minh sau khi hết thời hạn dự báo"
        được chứng minh bằng test, không bằng demo.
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
