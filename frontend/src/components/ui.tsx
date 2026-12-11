import { useState, type ReactNode } from "react";

import { useConfig } from "../app/useConfig";
import { OUTCOME_LABEL, OUTCOME_SHORT, short } from "../lib/format";

export function Card({ title, aside, children, pad = true, testId }: {
  title?: ReactNode; aside?: ReactNode; children: ReactNode; pad?: boolean; testId?: string;
}) {
  return (
    <section className="card" data-testid={testId}>
      {title !== undefined && <div className="card-head"><h2>{title}</h2>{aside}</div>}
      {pad ? <div className="card-pad">{children}</div> : children}
    </section>
  );
}

/** compact: chỉ chữ tiếng Việt (bảng hẹp); mặc định kèm tên trạng thái trong contract. */
export function OutcomePill({ outcome, compact = false }: { outcome: string | null; compact?: boolean }) {
  if (!outcome) return <span className="pill neutral">Chưa công bố</span>;
  const label = (compact ? OUTCOME_SHORT : OUTCOME_LABEL)[outcome] ?? outcome;
  return <span className={`pill ${outcome}`} title={outcome}>{label}</span>;
}

/** Ô màu sinh từ địa chỉ, giúp phân biệt ví bằng mắt. */
export function Avatar({ address }: { address: string }) {
  const h = parseInt(address.slice(2, 8), 16) % 360;
  const h2 = (h + 60) % 360;
  return <span className="avatar" style={{ background: `linear-gradient(135deg, hsl(${h} 70% 55%), hsl(${h2} 70% 45%))` }} />;
}

/** Địa chỉ rút gọn: bấm để chép, có link explorer nếu mạng có. */
export function Address({ value, full = false }: { value: string | null | undefined; full?: boolean }) {
  const cfg = useConfig();
  const [copied, setCopied] = useState(false);
  if (!value) return <span className="muted">—</span>;
  const text = full ? value : short(value);
  const copy = () => {
    navigator.clipboard?.writeText(value).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1200); }, () => {});
  };
  return (
    <span className="addr-chip mono" title={value}>
      {cfg?.explorer ? <a href={`${cfg.explorer}/address/${value}`} target="_blank" rel="noopener">{text}</a> : <span className="break">{text}</span>}
      <button type="button" className="icon-btn" style={{ width: 24, height: 24, fontSize: ".75rem" }} onClick={copy}
        aria-label="Chép địa chỉ">{copied ? "✓" : "⧉"}</button>
    </span>
  );
}

export function TxLink({ hash, url }: { hash: string; url: string | null }) {
  return url ? <a className="mono tx-link" href={url} target="_blank" rel="noopener">{short(hash, 10, 6)} ↗</a>
    : <span className="mono tx-link" title={hash}>{short(hash, 10, 6)}</span>;
}

export function ErrorBox({ error }: { error: unknown }) {
  return <div className="callout bad" role="alert">{error instanceof Error ? error.message : String(error)}</div>;
}

export function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="card-pad" style={{ display: "grid", gap: 10 }} aria-busy="true">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton" style={{ width: `${90 - i * 12}%` }} />)}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}

/** Nút ⓘ: lời giải thích dài để ở đây thay vì trên trang. Rê chuột / focus / bấm đều mở. */
export function Info({ children, label = "Giải thích" }: { children: ReactNode; label?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="info" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" className="info-btn" aria-label={label} aria-expanded={open}
        onClick={() => setOpen((o) => !o)} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}>i</button>
      {open && <span className="info-pop" role="tooltip">{children}</span>}
    </span>
  );
}
