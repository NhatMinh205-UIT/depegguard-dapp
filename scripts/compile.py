"""Compile contract trong contracts/ bằng solc 0.8.24 (py-solc-x) + OpenZeppelin trong node_modules.

Đầu ra (chạy từ bất kỳ thư mục nào):
  build/<Tên>.json             {"abi": [...], "bytecode": "0x..."}  - cho deploy.py và test (không commit)
  deployments/abi/<Tên>.json   chỉ ABI, một danh sách JSON           - cho cả nhóm (có commit)

Chạy:  python scripts/compile.py
Kiểm chữ ký không đổi:  git diff deployments/abi/   (phải trống nếu không sửa chữ ký)
"""
import json
import os
import sys
from pathlib import Path

import requests
import solcx
import solcx.install

SOLC_VERSION = "0.8.24"
FALLBACK_HOST = "https://binaries.soliditylang.org"
OPTIMIZE_RUNS = 200
EVM_VERSION = "shanghai"  # ghi rõ để bytecode không phụ thuộc mặc định của solc
OZ_PREFIX = "@openzeppelin"

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_DIR = ROOT / "contracts"
BUILD_DIR = ROOT / "build"
ABI_DIR = ROOT / "deployments" / "abi"


def write_json(path: Path, data) -> None:
    """Ghi JSON thụt 2 ô, xuống dòng cuối, giữ thứ tự khoá của solc (để git diff ổn định).

    Xuống dòng theo hệ điều hành (CRLF trên Windows): với core.autocrlf=true, ghi LF sẽ làm git
    báo tệp ABI là 'M' dù nội dung không đổi và chặn `git pull --rebase`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def ensure_solc() -> None:
    """Cài solc nếu chưa có. py-solc-x 2.0.3 ghim solc-bin.ethereum.org; nếu tên miền này
    không vào được (DNS/chặn mạng) thì thử máy chủ chính thức binaries.soliditylang.org
    (cùng cấu trúc list.json, py-solc-x vẫn kiểm checksum như thường)."""
    if SOLC_VERSION in {str(v) for v in solcx.get_installed_solc_versions()}:
        return
    print(f"Cài solc {SOLC_VERSION} ...")
    try:
        solcx.install_solc(SOLC_VERSION)
    except requests.exceptions.ConnectionError:
        print(f"Không vào được {solcx.install.BINARY_DOWNLOAD_BASE.split('/{}')[0]}, thử {FALLBACK_HOST} ...")
        solcx.install.BINARY_DOWNLOAD_BASE = FALLBACK_HOST + "/{}-amd64/{}"
        solcx.install_solc(SOLC_VERSION)


def main() -> int:
    # Console Windows (cp1252) không in được tiếng Việt: thay ký tự lạ thay vì sập giữa chừng khi đang ghi tệp.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    # solc tìm file đầu vào theo thư mục làm việc hiện tại (không theo base_path), nên phải đứng ở gốc repo.
    os.chdir(ROOT)
    oz_dir = ROOT / "node_modules" / OZ_PREFIX
    if not oz_dir.is_dir():
        print("Thiếu node_modules/@openzeppelin. Chạy `npm install` trước.", file=sys.stderr)
        return 1

    sources = sorted(CONTRACTS_DIR.glob("*.sol"))
    if not sources:
        print("Không thấy file .sol nào trong contracts/", file=sys.stderr)
        return 1

    ensure_solc()

    # Dùng đường dẫn tương đối từ gốc repo: tên nguồn (và metadata trong bytecode) giống nhau trên mọi máy.
    rel_sources = [p.relative_to(ROOT).as_posix() for p in sources]
    out = solcx.compile_files(
        rel_sources,
        output_values=["abi", "bin"],
        solc_version=SOLC_VERSION,
        base_path=str(ROOT),
        allow_paths=str(ROOT),
        import_remappings={OZ_PREFIX: f"node_modules/{OZ_PREFIX}"},
        optimize=True,
        optimize_runs=OPTIMIZE_RUNS,
        evm_version=EVM_VERSION,
    )

    written = 0
    for key, art in sorted(out.items()):
        src, _, name = key.rpartition(":")
        if not src.startswith("contracts/"):  # bỏ qua contract của OpenZeppelin
            continue
        if not art["bin"]:  # interface / abstract: không có bytecode
            print(f"Bỏ qua {name}: không có bytecode (interface hoặc abstract)")
            continue
        bytecode = "0x" + art["bin"]
        write_json(BUILD_DIR / f"{name}.json", {"abi": art["abi"], "bytecode": bytecode})
        write_json(ABI_DIR / f"{name}.json", art["abi"])
        print(f"{name}: bytecode {(len(bytecode) - 2) // 2} byte, "
              f"{len(art['abi'])} mục ABI -> build/{name}.json, deployments/abi/{name}.json")
        written += 1

    if written == 0:
        print("Không ghi được contract nào.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
