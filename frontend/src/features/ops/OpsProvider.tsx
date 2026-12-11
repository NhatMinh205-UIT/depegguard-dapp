// Một hộp thoại cho MỌI thao tác ghi chuỗi (§E): nhập (nếu cần) -> backend dựng {to, data} + preflight -> người dùng
// xem trước -> ký trong MetaMask -> gửi tx hash cho backend kiểm (§E.3) -> theo dõi tới khi SUCCEEDED/FAILED.
// Frontend KHÔNG tự mã hoá tham số giao dịch: gửi nguyên văn {to, data, value} backend trả về (§B.1 nguyên tắc 4).
import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { BaseError } from "viem";
import { useConnection, useSendTransaction, useSwitchChain } from "wagmi";

import { Info, OutcomePill, TxLink } from "../../components/ui";
import { api, ApiError, type OpRequest, type Operation, type Prepared } from "../../lib/api";
import { bps, short } from "../../lib/format";
import { useAuth } from "../auth/AuthProvider";

export interface Field {
  name: string;
  label: string;
  placeholder?: string;
  initial?: string;
  hint?: string;
  options?: { value: string; label: string }[];
  /** Trả câu lỗi, hoặc null nếu hợp lệ */
  validate?: (v: string) => string | null;
}

export interface OpSpec {
  title: string;
  /** Một câu giải thích việc sắp làm, hiện trên đầu hộp thoại */
  intro: ReactNode;
  fields?: Field[];
  /** Việc chạy TRƯỚC khi dựng giao dịch (vd tạo gói bằng chứng). Trả nội dung hiện trên hộp thoại; lỗi thì dừng. */
  before?: { label: string; run: () => Promise<ReactNode> };
  build: (values: Record<string, string>) => OpRequest;
}

type Phase = "input" | "preparing" | "review" | "signing" | "submitting" | "tracking" | "done" | "error";
const TERMINAL = ["SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED"];

export const STATUS_LABEL: Record<string, string> = {
  PREPARED: "Chờ ký", SUBMITTED: "Đã gửi, chờ vào block", CONFIRMING: "Đang xác nhận", SUCCEEDED: "Thành công",
  FAILED: "Thất bại", CANCELLED: "Đã huỷ", EXPIRED: "Hết hạn", STALE: "Chậm, đang đối soát",
};
export const KIND_LABEL: Record<string, string> = {
  publish: "Công bố cảnh báo", attest: "Xác minh kết quả", mint: "Cấp NFT chứng nhận", transfer: "Chuyển NFT",
  grantRole: "Cấp role", revokeRole: "Thu hồi role", renounceRole: "Từ bỏ role",
};

const Ctx = createContext<(spec: OpSpec) => void>(() => {});

export function useRunOperation() {
  return useContext(Ctx);
}

export function OpsProvider({ children }: { children: ReactNode }) {
  // id cố định cấp MỘT lần lúc mở: trang vẽ lại không được tạo lại hộp thoại (nếu không sẽ dựng giao dịch hai lần)
  const [open, setOpen] = useState<{ id: number; spec: OpSpec } | null>(null);
  const seq = useRef(0);
  const start = useCallback((spec: OpSpec) => setOpen({ id: ++seq.current, spec }), []);
  return (
    <Ctx.Provider value={start}>
      {children}
      {open && <OperationDialog key={open.id} spec={open.spec} onClose={() => setOpen(null)} />}
    </Ctx.Provider>
  );
}

function errText(e: unknown): string {
  if (e instanceof BaseError) {
    if (e.walk((x) => (x as { name?: string }).name === "UserRejectedRequestError")) return "Bạn đã từ chối trong ví.";
    return e.shortMessage;
  }
  return e instanceof Error ? e.message : String(e);
}

function OperationDialog({ spec, onClose }: { spec: OpSpec; onClose: () => void }) {
  const qc = useQueryClient();
  const auth = useAuth();
  const { address, chainId } = useConnection();
  const switchChain = useSwitchChain();
  const send = useSendTransaction();
  const [values, setValues] = useState<Record<string, string>>(
    () => Object.fromEntries((spec.fields ?? []).map((f) => [f.name, f.initial ?? f.options?.[0]?.value ?? ""])));
  const [phase, setPhase] = useState<Phase>(spec.fields?.length ? "input" : "preparing");
  const [prepared, setPrepared] = useState<Prepared | null>(null);
  const [op, setOp] = useState<Operation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [beforeNote, setBeforeNote] = useState<ReactNode>(null);   // kết quả bước `before` (làm một lần)
  const [busyText, setBusyText] = useState<string | null>(null);
  const started = useRef(false);

  const fieldErrors = Object.fromEntries((spec.fields ?? []).map((f) => [f.name, f.validate?.(values[f.name] ?? "") ?? null]));
  const inputValid = Object.values(fieldErrors).every((e) => !e);

  const prepare = useCallback(async () => {
    // Đánh dấu TRƯỚC khi đổi phase: effect bên dưới thấy phase "preparing" sẽ không gọi prepare() lần nữa
    started.current = true;
    setError(null);
    setPhase("preparing");
    try {
      if (spec.before && beforeNote === null) {
        setBusyText(spec.before.label);
        setBeforeNote(await spec.before.run());
      }
      setBusyText(null);
      const p = await api<Prepared>("/operations", { method: "POST", body: spec.build(values), csrf: auth.me?.csrfToken });
      setPrepared(p);
      setPhase("review");
    } catch (e) {
      setBusyText(null);
      setError(e instanceof ApiError && e.status === 401 ? "Phiên đăng nhập đã hết, hãy đăng nhập lại." : errText(e));
      setPhase("error");
    }
  }, [spec, values, auth.me, beforeNote]);

  // Không có ô nhập thì dựng giao dịch ngay khi mở hộp thoại
  useEffect(() => {
    if (phase === "preparing" && !started.current) { started.current = true; void prepare(); }
  }, [phase, prepare]);

  const sign = async () => {
    if (!prepared) return;
    setError(null);
    if (address !== prepared.from) {
      setError(`Ví trong MetaMask (${short(address)}) khác ví đã đăng nhập (${short(prepared.from)}). Đổi lại ví rồi thử.`);
      return;
    }
    setPhase("signing");
    let hashSent = false;
    try {
      if (chainId !== prepared.chainId) await switchChain.mutateAsync({ chainId: prepared.chainId as never });
      const hash = await send.mutateAsync({ to: prepared.to, data: prepared.data, value: BigInt(prepared.value) });
      hashSent = true;
      setPhase("submitting");
      const o = await api<Operation>(`/operations/${prepared.opId}/submit`, { method: "POST", body: { txHash: hash }, csrf: auth.me?.csrfToken });
      setOp(o);
      setPhase(TERMINAL.includes(o.status) ? "done" : "tracking");
    } catch (e) {
      const msg = errText(e);
      if (!hashSent) {
        // Từ chối ký hoặc ví lỗi trước khi có tx hash: huỷ operation để không treo ở PREPARED.
        // Đã có hash thì KHÔNG huỷ: giao dịch có thể vẫn vào block, "Giao dịch của tôi" sẽ đối soát.
        await api(`/operations/${prepared.opId}/cancel`, { method: "POST", csrf: auth.me?.csrfToken }).catch(() => {});
      }
      setError(msg);
      setPhase("error");
    }
  };

  // Theo dõi: mỗi lần GET backend đối soát lại với chuỗi (không có tiến trình nền) -> poll 2 giây/lần
  useEffect(() => {
    if (phase !== "tracking" || !op) return;
    const t = setInterval(async () => {
      try {
        const o = await api<Operation>(`/operations/${op.opId}`);
        setOp(o);
        if (TERMINAL.includes(o.status)) setPhase("done");
      } catch { /* lỗi mạng tạm thời: thử lại lần sau */ }
    }, 2000);
    return () => clearInterval(t);
  }, [phase, op]);

  useEffect(() => {
    if (phase === "done" && op?.status === "SUCCEEDED") {
      for (const k of ["alerts", "samples", "dashboard", "activity", "roles", "certificates", "me", "my-ops", "lookup"]) {
        void qc.invalidateQueries({ queryKey: [k] });
      }
    }
  }, [phase, op, qc]);

  const close = async () => {
    if (phase === "review" && prepared) {
      await api(`/operations/${prepared.opId}/cancel`, { method: "POST", csrf: auth.me?.csrfToken }).catch(() => {});
    }
    onClose();
  };

  const busy = phase === "preparing" || phase === "signing" || phase === "submitting";
  const ok = phase === "done" && op?.status === "SUCCEEDED";

  return (
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget && !busy) void close(); }}>
      <div className="modal card" role="dialog" aria-modal="true" aria-labelledby="op-title" data-testid="op-dialog">
        <div className="card-head">
          <h2 id="op-title">{spec.title}<Info>{spec.intro}</Info></h2>
          <button className="icon-btn" onClick={() => void close()} disabled={busy} aria-label="Đóng">✕</button>
        </div>
        <div className="card-pad" style={{ display: "grid", gap: 16 }}>
          <Steps phase={phase} status={op?.status} />

          {phase === "input" && (
            <form onSubmit={(e) => { e.preventDefault(); if (inputValid) void prepare(); }} style={{ display: "grid", gap: 12 }}>
              {spec.fields!.map((f) => (
                <label key={f.name} className="field">
                  <span>{f.label}</span>
                  {f.options ? (
                    <select className="input" value={values[f.name]} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}
                      data-testid={`field-${f.name}`}>
                      {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </select>
                  ) : (
                    <input className="input mono" value={values[f.name]} placeholder={f.placeholder} spellCheck={false}
                      onChange={(e) => setValues({ ...values, [f.name]: e.target.value.trim() })} data-testid={`field-${f.name}`} />
                  )}
                  {values[f.name] && fieldErrors[f.name] ? <small className="err-text">{fieldErrors[f.name]}</small>
                    : f.hint ? <small className="muted">{f.hint}</small> : null}
                </label>
              ))}
              <div className="row-end">
                <button type="button" className="btn ghost" onClick={onClose}>Huỷ</button>
                <button className="btn" disabled={!inputValid} data-testid="op-prepare">Tiếp tục</button>
              </div>
            </form>
          )}

          {busyText && <div className="small muted" data-testid="op-busy"><span className="spin" /> {busyText}</div>}
          {beforeNote}

          {prepared && phase !== "input" && <Preview p={prepared} />}

          {op && (
            <dl className="kv small" data-testid="op-tx">
              <dt>Giao dịch</dt><dd>{op.txHash ? <TxLink hash={op.txHash} url={op.txUrl} /> : "—"}</dd>
              {op.blockNumber !== null && <><dt>Block</dt><dd className="num">{op.blockNumber}
                {op.confirmations !== null && <span className="muted"> · {Math.min(op.confirmations, op.requiredConfirmations)}/{op.requiredConfirmations} xác nhận</span>}</dd></>}
            </dl>
          )}

          {error && <div className="callout bad" role="alert" data-testid="op-error">{error}</div>}
          {phase === "done" && op && !ok && (
            <div className="callout bad" data-testid="op-error">{STATUS_LABEL[op.status]}{op.error ? `: ${op.error}` : ""}</div>
          )}
          {ok && <div className="callout ok" data-testid="op-success">✓ {KIND_LABEL[op!.kind]} thành công. Trang đã cập nhật theo dữ liệu trên chuỗi.</div>}

          {phase === "review" && (
            <div className="row-end">
              <button className="btn ghost" onClick={() => void close()}>Huỷ</button>
              <button className="btn" onClick={() => void sign()} data-testid="op-sign">Ký trong ví</button>
            </div>
          )}
          {(phase === "done" || phase === "error") && (
            <div className="row-end">
              {phase === "error" && spec.fields?.length ? <button className="btn ghost" onClick={() => { setError(null); setPrepared(null); setPhase("input"); }}>Sửa lại</button> : null}
              {/* Lỗi trước khi có giao dịch (vd IPFS/Pinata chậm): thử lại được, phần đã xong (gói bằng chứng) không làm lại */}
              {phase === "error" && !prepared && !spec.fields?.length ? <button className="btn ghost" onClick={() => void prepare()} data-testid="op-retry">Thử lại</button> : null}
              <button className="btn" onClick={onClose} data-testid="op-close">Đóng</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

const STEPS: { key: string; label: string }[] = [
  { key: "prepare", label: "Chuẩn bị" }, { key: "sign", label: "Ký trong ví" },
  { key: "chain", label: "Ghi lên chuỗi" }, { key: "done", label: "Hoàn tất" },
];

function Steps({ phase, status }: { phase: Phase; status?: string }) {
  const idx = phase === "input" || phase === "preparing" ? 0 : phase === "review" || phase === "signing" ? 1
    : phase === "submitting" || phase === "tracking" ? 2 : 3;
  const failed = phase === "error" || (phase === "done" && status !== "SUCCEEDED");
  return (
    <ol className="steps" data-testid="op-steps">
      {STEPS.map((s, i) => {
        const state = i < idx || (i === 3 && phase === "done" && !failed) ? "done" : i === idx ? (failed ? "fail" : "now") : "";
        return (
          <li key={s.key} className={state}>
            <span className="step-dot">{state === "done" ? "✓" : state === "fail" ? "!" : i + 1}</span>
            <span>{s.label}{i === idx && (phase === "preparing" || phase === "signing" || phase === "submitting" || phase === "tracking") && <span className="spin" />}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Xem trước điều sắp ghi lên chuỗi, bằng chữ thường thay vì calldata. */
function Preview({ p }: { p: Prepared }) {
  const v = p.preview as Record<string, any>;
  const rows: [string, ReactNode][] = [];
  switch (p.kind) {
    case "publish":
      rows.push(["Cảnh báo", `${v.coin} · ${v.horizonH}h · ${v.dir === "Down" ? "giảm" : "tăng"} (dòng mẫu ${v.localId})`],
        ["Điểm / ngưỡng", `${(v.scoreE9 / 1e9).toFixed(6)} / ${(v.thetaE9 / 1e9).toFixed(6)}`],
        ["Mã gói bằng chứng (CID)", <span className="mono break">{v.evidenceCid}</span>]);
      break;
    case "attest":
      rows.push(["Cảnh báo", `#${v.alertId} · ${v.coin} ${v.horizonH}h`], ["Lệch thực (từ dữ liệu ML)", bps(v.realizedDevBps)],
        ["Kết quả contract sẽ chấm", <OutcomePill outcome={v.expectedOutcome} />]);
      break;
    case "mint":
      rows.push(["Cảnh báo", `#${v.alertId}`], ["Người nhận (ví đã công bố cảnh báo)", <span className="mono break">{v.to}</span>],
        ["Tên NFT", v.metadata?.name ?? "—"]);
      break;
    case "transfer":
      rows.push(["NFT", `#${v.tokenId}`], ["Từ", <span className="mono break">{v.from}</span>], ["Sang", <span className="mono break">{v.to}</span>]);
      break;
    default:
      rows.push(["Sổ quyền", v.contract === "registry" ? "Sổ cảnh báo (Registry)" : "Sổ NFT (Certificate)"], ["Role", v.role],
        ["Ví", <span className="mono break">{v.account}</span>]);
  }
  return (
    <div className="preview" data-testid="op-preview">
      <div className="small" style={{ marginBottom: 8, color: "var(--ok)" }}>✓ Đã chạy thử: hợp đồng sẽ chấp nhận giao dịch này</div>
      <dl className="kv">{rows.map(([k, val]) => <Row key={k} k={k} v={val} />)}
        <dt>Ví ký</dt><dd className="mono">{short(p.from)}</dd>
        <dt>Phí</dt><dd>Chỉ phí gas (ETH thử nghiệm)</dd>
      </dl>
    </div>
  );
}

function Row({ k, v }: { k: string; v: ReactNode }) {
  return <><dt>{k}</dt><dd>{v}</dd></>;
}
