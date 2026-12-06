import { getAddress, isAddress } from "viem";

/** Địa chỉ ví hợp lệ (nhận cả chữ thường; sai checksum chữ hoa/thường thì báo). */
export function addressError(v: string): string | null {
  if (!v) return "Nhập địa chỉ ví";
  if (!isAddress(v, { strict: false })) return "Không phải địa chỉ Ethereum (0x + 40 ký tự hex)";
  // strict: toàn chữ thường thì nhận; trộn hoa/thường thì phải đúng checksum
  if (!isAddress(v, { strict: true })) return "Sai checksum EIP-55 (chữ hoa/thường không khớp)";
  if (/^0x0{40}$/i.test(v)) return "Không dùng địa chỉ 0";
  return null;
}

/** Đưa về dạng EIP-55 trước khi gửi backend. */
export const checksum = (v: string) => getAddress(v);

const CID_V0 = /^Qm[1-9A-HJ-NP-Za-km-z]{44}$/;
const CID_V1 = /^b[a-z2-7]{20,}$/;

/** RB10: 1–100 ký tự; ngoài chain local phải là CID IPFS thật (EV1), không dùng CID giả. */
export function cidError(v: string, local: boolean): string | null {
  if (!v) return "Nhập CID gói bằng chứng";
  if (v.length > 100) return "Tối đa 100 ký tự (RB10)";
  if (!local && (v.startsWith("dryrun-") || !(CID_V0.test(v) || CID_V1.test(v)))) {
    return "Trên mạng thật phải là CID IPFS (Qm… hoặc b…), không dùng CID thử";
  }
  return null;
}
