// So runtime bytecode trên chuỗi với artifact (EQ4). Dùng chung cho kiểm Registry và Certificate.
import type { Hex } from "viem";

/** Vị trí biến immutable trong deployedBytecode, theo định dạng immutableReferences của solc. */
export type ImmutableRefs = Readonly<Record<string, readonly { readonly start: number; readonly length: number }[]>>;

/** Bỏ khối metadata CBOR cuối runtime bytecode (độ dài ghi ở 2 byte cuối) để so phần thân. */
export function stripMetadata(code: Hex): Hex {
  const hex = code.slice(2);
  const len = parseInt(hex.slice(-4), 16);
  return `0x${hex.slice(0, hex.length - 4 - len * 2)}`;
}

/** Thay các vùng immutable bằng 0, như trong deployedBytecode của artifact (constructor mới ghi giá trị thật). */
export function maskImmutables(code: Hex, refs: ImmutableRefs | undefined): Hex {
  const bytes = code.slice(2).split("");
  for (const ranges of Object.values(refs ?? {})) {
    for (const { start, length } of ranges) {
      if ((start + length) * 2 > bytes.length) throw new Error("immutableReferences vượt quá độ dài runtime");
      for (let i = start * 2; i < (start + length) * 2; i++) bytes[i] = "0";
    }
  }
  return `0x${bytes.join("")}`;
}

/** Đọc một giá trị immutable kiểu address (32 byte, địa chỉ nằm ở 20 byte cuối) từ runtime trên chuỗi. */
export function readImmutableAddress(code: Hex, refs: ImmutableRefs | undefined): Hex[] {
  const out: Hex[] = [];
  for (const ranges of Object.values(refs ?? {})) {
    for (const { start, length } of ranges) {
      const word = code.slice(2 + start * 2, 2 + (start + length) * 2);
      out.push(`0x${word.slice(-40)}`);
    }
  }
  return out;
}

/** Runtime trên chuỗi khớp artifact: bằng nhau sau khi che immutable và bỏ metadata. */
export function runtimeMatches(onChain: Hex, deployedBytecode: Hex, refs: ImmutableRefs | undefined): boolean {
  if (onChain === "0x") return false;
  return stripMetadata(maskImmutables(onChain, refs)) === stripMetadata(deployedBytecode);
}
