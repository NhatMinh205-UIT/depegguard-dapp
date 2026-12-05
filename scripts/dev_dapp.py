"""Chạy DApp với DepegRegistry THẬT trên chuỗi giả eth-tester (T3) — để phát triển, không cần Sepolia.

Trong cùng một tiến trình:
  1. Deploy build/DepegRegistry.json (của T1) lên eth-tester
  2. Tạo 2 ví tạm (publisher, verifier), nạp ETH giả, cấp PUBLISHER_ROLE / VERIFIER_ROLE
  3. setProvenance với 2 băm đóng băng trong sample_data/alerts.json; deploy DepegEventCertificate
     trỏ vào Registry, cấp MINTER_ROLE cho một ví tạm thứ ba
  4. (tuỳ chọn --seed) publishAlert cả 14 dòng alerts.json, CHƯA attest
  5. Mở Flask ở http://127.0.0.1:<port>

Chuỗi mất khi tắt tiến trình. Ví tạm chỉ tồn tại trên eth-tester, KHÔNG dùng cho Sepolia.
Deploy Sepolia là scripts/deploy.py (T1).

Chạy:
  python scripts/compile.py          # nếu chưa có build/
  python scripts/dev_dapp.py         # rồi vào /publish để công bố, /alerts để xác minh
  python scripts/dev_dapp.py --seed  # nạp sẵn 14 cảnh báo
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def setup_chain(seed: bool = False):
    from eth_account import Account
    from web3 import Web3

    from app import alert_store as store
    from app import web3_client as wc

    sys.path.insert(0, str(ROOT / "scripts"))
    import artifact_source

    try:
        art = artifact_source.load("DepegRegistry")   # theo ARTIFACT_SOURCE, mặc định build/ (legacy)
    except artifact_source.ArtifactError as e:
        raise SystemExit(str(e))

    # Bỏ cấu hình Sepolia (nếu .env có) để chắc chắn chạy trên chuỗi giả
    for k in ("RPC_URL", "CHAIN_ID", "DEPLOYER_PRIVATE_KEY"):
        os.environ.pop(k, None)

    w3 = Web3(Web3.EthereumTesterProvider())
    admin = w3.eth.accounts[0]
    factory = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    rc = w3.eth.wait_for_transaction_receipt(factory.constructor().transact({"from": admin}))
    reg = w3.eth.contract(address=rc["contractAddress"], abi=art["abi"])

    publisher, verifier = Account.create(), Account.create()
    for acct, role in ((publisher, "PUBLISHER_ROLE"), (verifier, "VERIFIER_ROLE")):
        w3.eth.send_transaction({"from": admin, "to": acct.address, "value": 10**18})
        reg.functions.grantRole(wc.role_id(role), acct.address).transact({"from": admin})

    src = store.load_sample()["source"]
    reg.functions.setProvenance(bytes.fromhex(src["codeTreeSha256"]),
                                bytes.fromhex(src["xySha256"])).transact({"from": admin})

    # Certificate v2 (NFT) trỏ vào Registry, MINTER là một ví tạm riêng: trang Vai trò hiện đủ hai sổ quyền
    cert = None
    try:
        cart = artifact_source.load("DepegEventCertificate")
        cf = w3.eth.contract(abi=cart["abi"], bytecode=cart["bytecode"])
        crc = w3.eth.wait_for_transaction_receipt(cf.constructor(reg.address).transact({"from": admin}))
        cert = w3.eth.contract(address=crc["contractAddress"], abi=cart["abi"])
        minter = Account.create()
        cert.functions.grantRole(wc.role_id("MINTER_ROLE"), minter.address).transact({"from": admin})
        os.environ["CERTIFICATE_ADDRESS"] = cert.address
    except artifact_source.ArtifactError as e:
        print(f"Bỏ qua Certificate: {e}")

    os.environ["REGISTRY_ADDRESS"] = reg.address
    os.environ["PUBLISHER_PRIVATE_KEY"] = publisher.key.hex()   # ví tạm của eth-tester
    os.environ["VERIFIER_PRIVATE_KEY"] = verifier.key.hex()
    wc.set_web3(w3)

    print(f"DepegRegistry: {reg.address} (eth-tester, chain {w3.eth.chain_id})")
    print(f"  publisher: {publisher.address}")
    print(f"  verifier : {verifier.address}")
    if cert is not None:
        print(f"DepegEventCertificate: {cert.address}")
        print(f"  minter   : {minter.address}")

    if seed:
        for r in store.sample_rows():
            wc.send_tx(reg.functions.publishAlert, *store.to_publish_args(r, f"dev-local-{r['localId']}"),
                       role="publisher")
        print(f"  đã publish {len(store.sample_rows())} cảnh báo (Pending)")
    return reg


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Chạy DApp với DepegRegistry thật trên eth-tester")
    p.add_argument("--seed", action="store_true", help="publish sẵn 14 dòng alerts.json")
    p.add_argument("--port", type=int, default=5000)
    args = p.parse_args(argv)

    setup_chain(seed=args.seed)
    from app.routes import app
    print(f"Mở http://127.0.0.1:{args.port}")
    app.run(port=args.port, debug=False, use_reloader=False)  # reloader sẽ tạo tiến trình mới -> mất chuỗi
    return 0


if __name__ == "__main__":
    sys.exit(main())
