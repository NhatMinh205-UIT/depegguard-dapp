import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Address, Card, Empty, ErrorBox, Info, Loading } from "../../components/ui";
import { api, type Alert, type Certificate } from "../../lib/api";
import { bps, utc } from "../../lib/format";
import { addressError, checksum } from "../../lib/validate";
import { useAuth } from "../auth/AuthProvider";
import { useRunOperation } from "../ops/OpsProvider";

const CHECK_LABEL: Record<string, string> = {
  alertConfirmed: "Cảnh báo trên sổ đúng là Báo đúng (ConfirmedDepeg, NC2)",
  linkBack: "Sổ cảnh báo và NFT trỏ đúng nhau (certificateOf, NC5)",
  metadataMatches: "Thông tin NFT khớp dữ liệu trên chuỗi (cảnh báo, coin, kết quả)",
};

export function NftPage() {
  const certs = useQuery({ queryKey: ["certificates"], queryFn: () => api<Certificate[]>("/certificates") });
  const alerts = useQuery({ queryKey: ["alerts"], queryFn: () => api<Alert[]>("/alerts") });
  const auth = useAuth();
  const run = useRunOperation();
  const waiting = (alerts.data ?? []).filter((a) => a.outcome === "ConfirmedDepeg" && !a.certificateTokenId);

  const mint = (a: Alert) => run({
    title: `Cấp NFT cho cảnh báo #${a.id}`,
    intro: "NFT chứng nhận cảnh báo này đã báo đúng. Hợp đồng chỉ cho cấp cho ví đã công bố cảnh báo (NC8), mỗi cảnh báo một NFT (NC3).",
    build: () => ({ kind: "mint", alertId: a.id }),
  });

  return (
    <>
      <div className="page-head">
        <div>
          <h1>NFT chứng nhận
            <Info>Mỗi cảnh báo ConfirmedDepeg được cấp đúng một NFT (ERC-721) cho ví đã công bố nó (NC3, NC8). Ai cũng xác thực
              được: trang đối chiếu contract Certificate, Registry và metadata.</Info>
          </h1>
          <p className="lead">Cảnh báo nào báo đúng được cấp một NFT chứng nhận cho ví đã công bố nó. Ai cũng kiểm tra được.</p>
        </div>
      </div>

      {(waiting.length > 0 || auth.has("MINTER")) && (
        <Card title={`Chờ cấp NFT (${waiting.length})`} pad={false} testId="mint-queue">
          {!waiting.length ? <Empty>Mọi cảnh báo báo đúng đều đã có NFT.</Empty> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Cảnh báo</th><th>Coin</th><th>Lệch thực</th><th>Người nhận</th><th /></tr></thead>
                <tbody>
                  {waiting.map((a) => (
                    <tr key={a.id}>
                      <td className="num">#{a.id}</td><td className="coin">{a.coin} · {a.horizonH}h</td><td className="num">{bps(a.realizedDevBps)}</td>
                      <td><Address value={a.publisher} /></td>
                      <td className="c">
                        {auth.has("MINTER") ? <button className="btn sm" onClick={() => mint(a)} data-testid={`mint-${a.id}`}>Cấp NFT</button>
                          : <span className="muted small">cần ví giữ MINTER</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {certs.isLoading ? <section className="card"><Loading /></section> : certs.isError ? <ErrorBox error={certs.error} />
        : !certs.data?.length ? <section className="card"><Empty>Chưa cấp NFT nào.</Empty></section> : (
          <div className="nft-grid" data-testid="nft-grid">
            {certs.data.map((c) => <NftCard key={c.tokenId} c={c} />)}
          </div>
        )}
    </>
  );
}

function NftCard({ c }: { c: Certificate }) {
  const auth = useAuth();
  const run = useRunOperation();
  const [open, setOpen] = useState(false);
  const mine = auth.me?.address === c.owner;

  const transfer = () => run({
    title: `Chuyển NFT #${c.tokenId}`,
    intro: "Chuyển theo chuẩn ERC-721 (safeTransferFrom). Nội dung chứng nhận giữ nguyên; không ai cấp lại được NFT thứ hai cho cảnh báo này.",
    fields: [{ name: "to", label: "Ví nhận", placeholder: "0x…", validate: (v) => addressError(v) ?? (v.toLowerCase() === c.owner.toLowerCase() ? "Đây là ví đang giữ NFT" : null) }],
    build: (v) => ({ kind: "transfer", tokenId: c.tokenId, to: checksum(v.to) }),
  });

  return (
    <article className="card nft" data-testid={`nft-${c.tokenId}`}>
      <div className={`nft-art ${c.verified ? "" : "bad"}`}>
        <div className="nft-id">NFT #{c.tokenId}</div>
        <div className="nft-coin">{c.coin}</div>
        <div className="nft-sub">{c.dir === "Down" ? "Giảm giá" : "Tăng giá"} trong {c.horizonH}h · lệch thực {bps(c.realizedDevBps)}</div>
      </div>
      <div className="card-pad" style={{ display: "grid", gap: 12 }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "start" }}>
          <b>Chứng nhận cảnh báo #{c.alertId}</b>
          {c.verified ? <span className="pill ok" data-testid="nft-verified">Đã xác thực</span>
            : <span className="pill ConfirmedDepeg" data-testid="nft-verified">Không khớp</span>}
        </div>
        <dl className="kv small">
          <dt>Đang giữ</dt><dd><Address value={c.owner} />{mine && <span className="pill ok" style={{ marginLeft: 6 }}>Bạn</span>}</dd>
        </dl>
        <button className="link-btn" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "Ẩn chi tiết" : "Chi tiết"}</button>
        {open && (
          <div style={{ display: "grid", gap: 10 }}>
            <dl className="kv small">
              <dt>Cảnh báo</dt><dd><Link to="/alerts">#{c.alertId}</Link></dd>
              {c.metadata?.name && <><dt>Tên NFT</dt><dd>{c.metadata.name}</dd></>}
              {c.transferred && <><dt>Ví công bố gốc</dt><dd><Address value={c.publisher} /></dd></>}
              <dt>Ví cấp (MINTER)</dt><dd><Address value={c.issuer} /></dd>
              <dt>Cấp lúc</dt><dd>{utc(c.issuedAt)}</dd>
            </dl>
            <ul className="checks">
              {Object.entries(c.checks).map(([k, ok]) => <li key={k} className={ok ? "ok" : "bad"}>{ok ? "✓" : "✗"} {CHECK_LABEL[k] ?? k}</li>)}
              {!("metadataMatches" in c.checks) && <li className="muted">○ Thông tin NFT trên IPFS: mở link bên dưới để đối chiếu</li>}
            </ul>
            {c.metadata?.attributes && (
              <dl className="kv small">{c.metadata.attributes.map((t) => <Attr key={t.trait_type} k={t.trait_type} v={String(t.value)} />)}</dl>
            )}
            {c.metadataUrl && <a href={c.metadataUrl} target="_blank" rel="noopener" className="small">Mở thông tin NFT (metadata) trên IPFS ↗</a>}
          </div>
        )}
        {mine && <button className="btn ghost sm" onClick={transfer} data-testid={`transfer-${c.tokenId}`}>Chuyển NFT</button>}
      </div>
    </article>
  );
}

function Attr({ k, v }: { k: string; v: string }) {
  return <><dt>{k}</dt><dd className="mono break">{v || "—"}</dd></>;
}
