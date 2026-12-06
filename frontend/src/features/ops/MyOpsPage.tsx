import { useQuery } from "@tanstack/react-query";

import { Card, Empty, ErrorBox, Loading, TxLink } from "../../components/ui";
import { api, type Operation } from "../../lib/api";
import { short, utc } from "../../lib/format";
import { useAuth } from "../auth/AuthProvider";
import { KIND_LABEL, STATUS_LABEL } from "./OpsProvider";

const STATUS_CLASS: Record<string, string> = {
  SUCCEEDED: "ok", FAILED: "ConfirmedDepeg", CANCELLED: "neutral", EXPIRED: "neutral",
  PREPARED: "Pending", SUBMITTED: "Pending", CONFIRMING: "Pending", STALE: "Pending",
};

function summary(o: Operation): string {
  const p = o.params as Record<string, any>;
  switch (o.kind) {
    case "publish": return `${p.coin} ${p.horizonH}h · dòng mẫu ${p.localId}`;
    case "attest": return `#${p.alertId} · ${p.realizedDevBps} bps → ${p.expectedOutcome}`;
    case "mint": return `cảnh báo #${p.alertId} → ${short(p.to)}`;
    case "transfer": return `NFT #${p.tokenId} → ${short(p.to)}`;
    default: return `${p.role} · ${p.contract === "registry" ? "Registry" : "Certificate"} · ${short(p.account)}`;
  }
}

export function MyOpsPage() {
  const auth = useAuth();
  const q = useQuery({
    queryKey: ["my-ops", auth.me?.address], queryFn: () => api<Operation[]>("/operations?mine=1"), enabled: !!auth.me,
    // còn thao tác đang chạy thì tự làm mới (mỗi lần đọc, backend đối soát lại với chuỗi)
    refetchInterval: (query) => (query.state.data ?? []).some((o) => !["SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED"].includes(o.status)) ? 3000 : false,
  });

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Giao dịch của tôi</h1>
          <p className="lead">Các thao tác ví đang đăng nhập đã dựng. Backend kiểm từng giao dịch với chuỗi (đúng ví, đúng contract, đúng từng byte calldata) trước khi ghi nhận thành công.</p>
        </div>
      </div>
      {!auth.me ? <section className="card"><Empty>Đăng nhập bằng ví (góc phải) để xem.</Empty></section> : (
        <Card title={`Ví ${short(auth.me.address)}`} aside={<span className="tag">50 thao tác gần nhất</span>} pad={false} testId="my-ops">
          {q.isLoading ? <Loading /> : q.isError ? <div className="card-pad"><ErrorBox error={q.error} /></div>
            : !q.data?.length ? <Empty>Chưa có thao tác nào.</Empty> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>#</th><th>Việc</th><th>Chi tiết</th><th>Trạng thái</th><th>Giao dịch</th><th>Lúc tạo (UTC)</th></tr></thead>
                  <tbody>
                    {q.data.map((o) => (
                      <tr key={o.opId} data-testid="my-op-row">
                        <td className="num">{o.opId}</td>
                        <td><b>{KIND_LABEL[o.kind]}</b></td>
                        <td className="small">{summary(o)}{o.error && <div className="err-text">{o.error}</div>}</td>
                        <td><span className={`pill ${STATUS_CLASS[o.status]}`}>{STATUS_LABEL[o.status]}</span></td>
                        <td>{o.txHash ? <TxLink hash={o.txHash} url={o.txUrl} /> : <span className="muted">—</span>}</td>
                        <td className="small nowrap">{utc(o.createdAt.replace(/(\.\d+)?$/, "Z"))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
        </Card>
      )}
    </>
  );
}
