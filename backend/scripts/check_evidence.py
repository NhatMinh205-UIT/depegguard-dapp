"""Kiểm cấu hình máy demo trước buổi E2E Sepolia, CHỈ ĐỌC (BG-B6, cổng "sẵn sàng E2E").

Mục đích: trước khi cả nhóm ký giao dịch thật, chắc chắn máy chạy backend demo đã đủ mọi thứ phần bằng chứng cần:
Pinata, gateway riêng, vault + recovery, đúng contract, provenance đã neo, đúng ví giữ role và các ví đó có ETH.

Chạy (ở gốc repo):
    python backend/scripts/check_evidence.py --network sepolia
    python backend/scripts/check_evidence.py --network sepolia --rpc-url <RPC Sepolia>   # mặc định: DG_RPC_URL, rồi RPC công khai

Đọc vault, mật khẩu vault, khoá recovery, JWT và gateway Pinata từ backend/.env (chính cấu hình demo), chỉ ép chain
về Sepolia. KHÔNG gửi giao dịch nào, không in JWT, mật khẩu hay URL RPC (URL RPC thường chứa khoá Alchemy).
Ghi duy nhất: ghim một JSON thăm dò CỐ ĐỊNH lên Pinata (lần nào cũng ra cùng CID, Pinata không tạo thêm bản) để thử
quyền ghim và gateway riêng; bỏ bước này bằng --no-pin. Thoát mã 1 nếu có LỖI.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import requests  # noqa: E402
from web3 import Web3  # noqa: E402

from depegguard.config import Settings, secret_value  # noqa: E402
from depegguard.infra.chain import PUBLIC_LOG_RPC, Chain  # noqa: E402
from depegguard.infra.ipfs import IpfsClient, IpfsError, is_dry_cid  # noqa: E402
from depegguard.services.alerts import read_provenance  # noqa: E402

_spec = importlib.util.spec_from_file_location("vault_keys", BACKEND / "scripts" / "vault_keys.py")
vault_keys = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vault_keys)

# Bộ contract v2 đã deploy + verify trên Sepolia (06/12, docs/PHAN_VIEC_NHOM.md mục 0). So với địa chỉ backend
# thực sự dùng, để bắt trường hợp backend/.env đặt nhầm DG_REGISTRY_ADDRESS / DG_CERTIFICATE_ADDRESS.
NETWORKS = {"sepolia": {
    "chainId": 11155111,
    "registry": "0xfB30FE7F373a7849d30F6ff720035a294E37958e",
    "certificate": "0xEf28AC0c668C1E91C67736ED49EA725B15eAd541",
    "admin": "0xD0273a22fbED5ef1719b1755c710e2b132f24e88",    # ví deployer của Minh, ADMIN cả hai contract
}}
MIN_ETH = 0.005          # mỗi ví ký vài giao dịch trong buổi E2E; dưới mức này thì xin faucet trước
PROBE = {"app": "depegguard", "purpose": "check_evidence: thu quyen ghim va gateway rieng", "v": 1}
results: list[tuple[str, bool]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, bool(ok)))
    print(f"  {'OK ' if ok else 'LỖI'} {name}" + (f" ({detail})" if detail else ""), flush=True)
    return bool(ok)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):    # Windows + pipe (Git Bash) mặc định cp1252, không in được tiếng Việt
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--network", choices=sorted(NETWORKS), required=True)
    ap.add_argument("--rpc-url", help="RPC của mạng (mặc định DG_RPC_URL trong backend/.env nếu trỏ đúng mạng, "
                                      "không thì RPC công khai)")
    ap.add_argument("--no-pin", action="store_true", help="không ghim JSON thăm dò (bỏ kiểm quyền ghim + gateway)")
    args = ap.parse_args()
    net = NETWORKS[args.network]
    chain_id = net["chainId"]

    env = Settings()                            # cấu hình demo thật (backend/.env)
    rpc = args.rpc_url or env.rpc_url
    if not args.rpc_url and not _rpc_is(rpc, chain_id):
        rpc = PUBLIC_LOG_RPC[chain_id][0]       # DG_RPC_URL đang trỏ Hardhat local: dùng RPC công khai đầu tiên (đủ lịch sử)
    settings = Settings(chain_id=chain_id, rpc_url=rpc)
    print(f"Kiểm {args.network} (chain {chain_id}) qua RPC {urlsplit(rpc).hostname}. Không gửi giao dịch nào.")

    print("1. Pinata + gateway riêng")
    jwt = secret_value(settings.pinata_jwt)
    if check("có DG_PINATA_JWT", bool(jwt)):
        try:
            r = requests.get("https://api.pinata.cloud/data/testAuthentication",
                             headers={"Authorization": f"Bearer {jwt}"}, timeout=20)
            check("Pinata nhận JWT (testAuthentication)", r.status_code == 200, f"HTTP {r.status_code}")
        except requests.RequestException as e:
            check("Pinata nhận JWT (testAuthentication)", False, type(e).__name__)
    gw = settings.pinata_gateway
    check("DG_PINATA_GATEWAY là gateway riêng (*.mypinata.cloud/ipfs/), không phải gateway chung",
          (urlsplit(gw).hostname or "").endswith(".mypinata.cloud") and gw.rstrip("/").endswith("/ipfs"),
          urlsplit(gw).hostname or gw)
    try:
        ipfs = IpfsClient.from_settings(settings)
        check("IpfsClient ở chế độ ghim thật (chain này cấm CID giả)", not ipfs.dry_run)
    except IpfsError as e:
        ipfs = None
        check("IpfsClient ở chế độ ghim thật (chain này cấm CID giả)", False, str(e))
    if args.no_pin:
        print("  --  bỏ qua ghim thăm dò (--no-pin)")
    elif ipfs is not None and jwt:
        try:
            cid = ipfs.pin_json(PROBE)
            check("quyền ghim JSON (pinJSONToIPFS)", not is_dry_cid(cid), cid)
            g = requests.get(gw.rstrip("/") + "/" + cid, timeout=30)
            check("gateway riêng trả lại đúng nội dung vừa ghim", g.status_code == 200 and g.json() == PROBE,
                  f"HTTP {g.status_code}")
        except (IpfsError, requests.RequestException, ValueError) as e:
            check("ghim JSON thăm dò + tải qua gateway riêng", False, f"{type(e).__name__}: {e}"[:200])

    print("2. Vault + recovery (§D.5)")
    try:
        vault_keys._require_safe_vault_dir(Path(settings.vault_dir))
        check("thư mục vault bị .gitignore hoặc nằm ngoài repo", True)
    except vault_keys.KeyToolError as e:
        check("thư mục vault bị .gitignore hoặc nằm ngoài repo", False, str(e)[:200])
    check("vault nạp được, có recovery, bọc/mở khoá AES được (vault_keys check)", vault_keys.check(settings))

    print("3. Chuỗi: đúng mạng, đúng contract, provenance đã neo")
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
    try:
        actual = w3.eth.chain_id
    except Exception as e:                      # noqa: BLE001  lỗi mạng: không in URL (có thể chứa khoá)
        check("RPC trả lời", False, type(e).__name__)
        return summary()
    if not check(f"RPC đúng chain {chain_id}", actual == chain_id, f"chain {actual}"):
        return summary()
    chain = Chain.from_settings(settings)
    check("backend dùng đúng địa chỉ Registry", chain.registry_address == net["registry"], str(chain.registry_address))
    check("backend dùng đúng địa chỉ Certificate", chain.certificate_address == net["certificate"],
          str(chain.certificate_address))
    if chain.registry is None or chain.certificate is None:
        return summary()
    reg, cert = chain.registry, chain.certificate
    has_reg = check("Registry có bytecode", len(w3.eth.get_code(reg.address)) > 0)
    has_cert = check("Certificate có bytecode", len(w3.eth.get_code(cert.address)) > 0)
    if not (has_reg and has_cert):              # gọi hàm vào địa chỉ không có contract chỉ ra lỗi RPC khó hiểu
        print("  --  dừng phần chuỗi: sửa địa chỉ contract (DG_REGISTRY_ADDRESS / DG_CERTIFICATE_ADDRESS) trước")
        return summary()
    check("Certificate trỏ đúng Registry", cert.functions.registry().call() == reg.address)
    src = json.loads((settings.repo_root / "sample_data" / "alerts.json").read_text(encoding="utf-8"))["source"]
    prov = read_provenance(chain)
    check("provenance đã neo và khớp sample_data/alerts.json (EV3 cần)", prov is not None
          and prov == {"codeTreeSha256": src["codeTreeSha256"], "xySha256": src["xySha256"]})

    print(f"4. Ví giữ role (K3) và ETH (tối thiểu {MIN_ETH} ETH mỗi ví)")
    params = json.loads((settings.repo_root / "ignition" / "parameters" / f"{args.network}.json").read_text())
    expected = [
        ("Registry ADMIN", reg, reg.functions.DEFAULT_ADMIN_ROLE().call(), net["admin"]),
        ("Registry PUBLISHER", reg, reg.functions.PUBLISHER_ROLE().call(), params["DepegRegistryV2"]["publisher"]),
        ("Registry VERIFIER", reg, reg.functions.VERIFIER_ROLE().call(), params["DepegRegistryV2"]["verifier"]),
        ("Certificate ADMIN", cert, cert.functions.DEFAULT_ADMIN_ROLE().call(), net["admin"]),
        ("Certificate MINTER", cert, cert.functions.MINTER_ROLE().call(), params["DepegGuard"]["minter"]),
    ]
    for label, c, role, want in expected:
        n = c.functions.getRoleMemberCount(role).call()
        members = [c.functions.getRoleMember(role, i).call() for i in range(n)]
        check(f"{label}: chỉ có {want[:6]}…{want[-4:]}", members == [Web3.to_checksum_address(want)],
              ", ".join(members) or "trống")
    for addr in dict.fromkeys(w for *_, w in expected):  # 4 ví, giữ thứ tự
        eth = float(Web3.from_wei(w3.eth.get_balance(Web3.to_checksum_address(addr)), "ether"))
        check(f"ví {addr[:6]}…{addr[-4:]} có ETH", eth >= MIN_ETH, f"{eth:.4f} ETH")

    return summary()


def _rpc_is(url: str, chain_id: int) -> bool:
    try:
        return Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 5})).eth.chain_id == chain_id
    except Exception:                           # noqa: BLE001  không kết nối được thì coi như không đúng mạng
        return False


def summary() -> int:
    bad = sum(1 for _, ok in results if not ok)
    print(f"\n{len(results) - bad}/{len(results)} dòng kiểm OK" + ("" if not bad else f", {bad} LỖI"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
