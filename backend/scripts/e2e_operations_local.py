"""Chạy hết vòng API dựng giao dịch trên Hardhat node THẬT (nghiệm thu N6–N7 §L.2: "operation publish chạy hết vòng").

Chuẩn bị (ở gốc repo, mỗi lệnh một cửa sổ):
    npm run node:local
    npm run deploy:local          # Registry v2 + Certificate v2 lên node MỚI (ví 0 admin, 1 publisher, 2 verifier, 3 minter)
Chạy:
    python backend/scripts/e2e_operations_local.py

Script không giữ khoá nào: ví của Hardhat node đã mở khoá sẵn, nên ký SIWE bằng `personal_sign` và gửi giao dịch bằng
`eth_sendTransaction` qua chính node, giống MetaMask ký rồi phát. Backend chạy trong tiến trình (TestClient), DB tạm.
Luồng: đăng nhập 4 ví -> publish 2 cảnh báo -> attest (ConfirmedDepeg + NoDepeg) -> mint NFT (tokenURI data URI,
vì chưa có IPFS) -> transfer NFT -> cấp rồi thu hồi VERIFIER -> gửi tx không khớp phải bị FAILED. Thoát mã 1 nếu có LỖI.
"""
from __future__ import annotations

import atexit
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402
from web3 import Web3  # noqa: E402

from depegguard.config import Settings  # noqa: E402
from depegguard.main import create_app  # noqa: E402
from depegguard.services.certificates import decode_data_uri  # noqa: E402
from depegguard.store import migrate  # noqa: E402

RPC = "http://127.0.0.1:8545"
ORIGIN = "http://localhost:5173"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, ok, detail))
    print(f"  {'OK ' if ok else 'LỖI'} {name}" + (f" ({detail})" if detail else ""), flush=True)
    return ok


def main() -> int:
    w3 = Web3(Web3.HTTPProvider(RPC))
    if not w3.is_connected() or w3.eth.chain_id != 31337:
        print("Không thấy Hardhat node ở 127.0.0.1:8545 (chạy npm run node:local, rồi npm run deploy:local)")
        return 1
    admin, pub, ver, minter, holder, newbie = w3.eth.accounts[:6]
    tmp = Path(tempfile.mkdtemp(prefix="dg-e2e-"))
    settings = Settings(_env_file=None, chain_id=31337, rpc_url=RPC, database_url=f"sqlite:///{tmp / 'e2e.db'}",
                        frontend_dist=tmp / "khong-co-dist")
    migrate.upgrade(settings.database_url)
    app = create_app(settings)
    atexit.register(app.state.engine.dispose)  # TestClient không chạy lifespan nên tự đóng kết nối SQLite khi thoát

    def login(addr: str) -> TestClient:
        c = TestClient(app)
        n = c.post("/api/auth/nonce", json={"address": addr, "chainId": 31337}, headers={"Origin": ORIGIN}).json()
        sig = w3.provider.make_request("personal_sign", [Web3.to_hex(text=n["message"]), addr])["result"]
        r = c.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sig}, headers={"Origin": ORIGIN})
        r.raise_for_status()
        c.headers.update({"Origin": ORIGIN, "X-CSRF-Token": r.json()["csrfToken"]})
        return c

    def send(addr: str, prepared: dict, **override) -> str:
        tx = {"from": addr, "to": prepared["to"], "data": prepared["data"], "value": int(prepared["value"]), **override}
        return Web3.to_hex(w3.eth.send_transaction(tx))

    def run(c: TestClient, addr: str, label: str, **body) -> dict:
        r = c.post("/api/operations", json=body)
        if not check(f"{label}: dựng giao dịch", r.status_code == 200, r.text if r.status_code != 200 else ""):
            return {}
        p = r.json()
        s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": send(addr, p)}).json()
        check(f"{label}: tx khớp §E.3, đủ xác nhận", s.get("status") == "SUCCEEDED", s.get("error") or s.get("status"))
        return s

    print("Đăng nhập SIWE bằng ví của node")
    pc, vc, mc, ac = login(pub), login(ver), login(minter), login(admin)
    samples = {r["localId"]: r for r in pc.get("/api/samples").json()}
    if samples[0]["alertId"] is not None:
        print("Node này đã có cảnh báo localId 0: tắt node, xoá ignition/deployments/chain-31337, deploy lại rồi chạy")
        return 1

    print("Công bố (PUBLISHER)")
    a0 = run(pc, pub, "publish localId 0", kind="publish", localId=0, evidenceCid="bafy-local-e2e-0").get("result", {})
    a7 = run(pc, pub, "publish localId 7", kind="publish", localId=7, evidenceCid="bafy-local-e2e-7").get("result", {})
    dup = pc.post("/api/operations", json={"kind": "publish", "localId": 0, "evidenceCid": "bafy-local-e2e-0"})
    check("publish lại: 409 kèm alertId sẵn có (RB5)", dup.status_code == 409
          and dup.json().get("alertId") == a0.get("alertId"))

    print("Xác minh (VERIFIER, realizedDevBps lấy từ alerts.json)")
    s0 = run(vc, ver, "attest cảnh báo localId 0", kind="attest", alertId=a0.get("alertId"))
    s7 = run(vc, ver, "attest cảnh báo localId 7", kind="attest", alertId=a7.get("alertId"))
    check("kết quả on-chain = expectedOutcome", (s0.get("result", {}).get("outcome"), s7.get("result", {}).get("outcome"))
          == (samples[0]["expectedOutcome"], samples[7]["expectedOutcome"]))

    print("Cấp NFT (MINTER)")
    nd = mc.post("/api/operations", json={"kind": "mint", "alertId": a7.get("alertId")})
    check("mint cảnh báo NoDepeg: 409 (NC2)", nd.status_code == 409)
    m = run(mc, minter, "mint cảnh báo ConfirmedDepeg", kind="mint", alertId=a0.get("alertId")).get("result", {})
    token = m.get("tokenId")
    if token:
        meta = {t["trait_type"]: t["value"] for t in decode_data_uri(m["tokenURI"])["attributes"]}
        check("NFT thuộc publisher (NC8)", m.get("owner") == pub)
        check("metadata: alertId, evidenceCid, attestTx khớp chuỗi (EV6)",
              (meta["alertId"], meta["evidenceCid"], meta["attestTx"]) ==
              (a0.get("alertId"), "bafy-local-e2e-0", s0.get("txHash")))

        print("Chuyển NFT (chủ NFT)")
        t = run(pc, pub, "transfer NFT", kind="transfer", tokenId=token, to=holder)
        check("chủ mới đúng ví nhận", t.get("result", {}).get("owner") == holder)

    print("Cấp / thu hồi role (ADMIN Registry)")
    run(ac, admin, "grantRole VERIFIER", kind="grantRole", contract="registry", role="VERIFIER_ROLE", account=newbie)
    rb12 = ac.post("/api/operations", json={"kind": "grantRole", "contract": "registry", "role": "VERIFIER_ROLE",
                                            "account": pub})
    check("cấp VERIFIER cho ví PUBLISHER: 400 RB12, không dựng tx", rb12.status_code == 400
          and "RB12" in rb12.json().get("detail", ""))
    run(ac, admin, "revokeRole VERIFIER", kind="revokeRole", contract="registry", role="VERIFIER_ROLE", account=newbie)

    print("Giao dịch không khớp operation (§E.3)")
    # Hardhat node từ chối luôn tx sẽ revert (không trả hash), nên dùng tx HỢP LỆ nhưng của operation khác:
    # ký calldata của B rồi gửi hash cho A -> A phải FAILED và nhả hash; gửi đúng hash đó cho B -> B SUCCEEDED.
    a = pc.post("/api/operations", json={"kind": "publish", "localId": 1, "evidenceCid": "bafy-local-e2e-1"}).json()
    b = pc.post("/api/operations", json={"kind": "publish", "localId": 2, "evidenceCid": "bafy-local-e2e-2"}).json()
    h = send(pub, b)
    s = pc.post(f"/api/operations/{a['opId']}/submit", json={"txHash": h}).json()
    check("tx của operation khác: FAILED vì calldata khác, không giữ hash", s.get("status") == "FAILED"
          and s.get("txHash") is None and "calldata" in (s.get("error") or ""))
    s = pc.post(f"/api/operations/{b['opId']}/submit", json={"txHash": h}).json()
    check("cùng hash gửi cho đúng operation: SUCCEEDED", s.get("status") == "SUCCEEDED", s.get("error") or "")
    again = pc.post(f"/api/operations/{a['opId']}/submit", json={"txHash": h})
    check("operation đã FAILED không nhận hash nữa: 409", again.status_code == 409)

    bad_count = sum(1 for _, ok, _ in results if not ok)
    print(f"\n{len(results) - bad_count}/{len(results)} dòng kiểm OK" + ("" if not bad_count else f", {bad_count} LỖI"))
    return 1 if bad_count else 0


if __name__ == "__main__":
    sys.exit(main())
