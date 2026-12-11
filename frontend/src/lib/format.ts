export const short = (a?: string | null, head = 6, tail = 4) => (a ? `${a.slice(0, head)}…${a.slice(-tail)}` : "—");

export const score = (e9: number) => (e9 / 1e9).toFixed(6);

/** Điểm gấp bao nhiêu lần ngưỡng: cảnh báo phát khi ≥ 1. */
export const ratio = (s: number, t: number) => (t ? `${(s / t).toLocaleString("vi-VN", { maximumFractionDigits: 1 })}×` : "—");

export const bps = (v: number) => `${v > 0 ? "+" : ""}${v} bps`;

export const pct = (part: number, total: number) => (total ? Math.round((100 * part) / total) : 0);

export const utc = (iso: string) => iso.replace("T", " ").replace("Z", " UTC");

export const OUTCOME_LABEL: Record<string, string> = {
  Pending: "Chờ xác minh", ConfirmedDepeg: "Báo đúng · ConfirmedDepeg", NoDepeg: "Báo sai · NoDepeg",
};

/** Nhãn ngắn cho bảng dày; tên kỹ thuật vẫn hiện khi rê chuột (title). */
export const OUTCOME_SHORT: Record<string, string> = { Pending: "Chờ xác minh", ConfirmedDepeg: "Báo đúng", NoDepeg: "Báo sai" };

export const EVENT_LABEL: Record<string, string> = {
  Terra_UST: "Terra UST · 05/2022", SVB_USDC: "SVB USDC · 03/2023", USDe_Binance: "USDe · Binance",
};
