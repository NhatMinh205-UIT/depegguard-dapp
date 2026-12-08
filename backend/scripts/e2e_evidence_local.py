"""Diễn tập trọn luồng BẰNG CHỨNG trên Hardhat node thật (BG-B6, cổng "sẵn sàng E2E").

Mục đích: chạy đúng các bước của buổi E2E Sepolia (E2E-2, 3, 4, 6, 7, 10) trên chuỗi local trước, để lỗi nào có
thì lộ ra ở đây chứ không phải lúc cả nhóm đang ký giao dịch thật.

Chuẩn bị (ở gốc repo, mỗi lệnh một cửa sổ):
    npm run node:local
    npm run deploy:local          # node MỚI: ví 0 admin, 1 publisher, 2 verifier, 3 minter
Chạy:
    python backend/scripts/e2e_evidence_local.py            # IPFS chạy khô (CID dryrun-…, không cần mạng)
    python backend/scripts/e2e_evidence_local.py --pinata   # ghim THẬT lên Pinata (JWT + gateway đọc từ backend/.env)

Luồng: tạo gói bằng chứng (PDF + PNG SHAP) -> tạo lại phải ra cùng CID -> manifest tải được, sha256 khớp tệp gốc ->
publish KHÔNG gửi CID (backend tự lấy từ gói) -> gói PUBLISHED, CID on-chain = CID manifest -> manifest khớp on-chain
(EV3) -> attest -> mint (metadata trỏ đúng gói, EV6) -> VERIFIER tải từng tệp, sha256 khớp tệp gốc, no-store (EV4, EV5)
-> chưa đăng nhập 401, ví không role 403 (E2E-7) -> cấp VERIFIER cho ví đó thì mở được, thu hồi thì 403 ngay (E2E-10)
-> audit_log ghi đủ.

An toàn: vault và khoá recovery là khoá TẠM sinh trong thư mục tạm (không đụng secrets/vault thật), mật khẩu tạm
sinh ngẫu nhiên, không in ra. JWT Pinata chỉ đọc từ backend/.env, không in ra. Không gửi giao dịch lên mạng nào
ngoài Hardhat node 31337. Thoát mã 1 nếu có LỖI.
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import secrets
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import requests  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from web3 import Web3  # noqa: E402

from depegguard.config import Settings, secret_value  # noqa: E402
from depegguard.infra import vault as vlt  # noqa: E402
from depegguard.infra.ipfs import IpfsClient, is_dry_cid  # noqa: E402
from depegguard.main import create_app  # noqa: E402
from depegguard.services import evidence as ev  # noqa: E402
from depegguard.services.certificates import decode_data_uri  # noqa: E402
from depegguard.store import migrate  # noqa: E402

RPC = "http://127.0.0.1:8545"
ORIGIN = "http://localhost:5173"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, bool(ok), detail))
    print(f"  {'OK ' if ok else 'LỖI'} {name}" + (f" ({detail})" if detail else ""), flush=True)
    return bool(ok)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):    # Windows + pipe (Git Bash) mặc định cp1252, không in được tiếng Việt
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pinata", action="store_true", help="ghim thật lên Pinata (JWT, gateway từ backend/.env)")
    args = ap.parse_args()

    w3 = Web3(Web3.HTTPProvider(RPC))
    if not w3.is_connected() or w3.eth.chain_id != 31337:
        print("Không thấy Hardhat node ở 127.0.0.1:8545 (chạy npm run node:local, rồi npm run deploy:local)")
        return 1
    admin, pub, ver, minter = w3.eth.accounts[:4]

    jwt, gateway = None, None
    if args.pinata:
        env = Settings()                       # chỉ lấy JWT + gateway từ backend/.env; chuỗi, DB, vault vẫn là bản tạm
        jwt, gateway = secret_value(env.pinata_jwt), env.pinata_gateway
        if not jwt:
            print("--pinata cần DG_PINATA_JWT trong backend/.env (xem backend/README.md, mục Gói bằng chứng)")
            return 1

    tmp = Path(tempfile.mkdtemp(prefix="dg-b6-"))
    pw_vault, pw_rec = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    vlt.generate_key(tmp / "vault", pw_vault)
    rec_id = vlt.generate_key(tmp / "recovery", pw_rec)
    settings = Settings(_env_file=None, chain_id=31337, rpc_url=RPC, database_url=f"sqlite:///{tmp / 'b6.db'}",
                        frontend_dist=tmp / "khong-co-dist", vault_dir=tmp / "vault", vault_key_passphrase=pw_vault,
                        recovery_pub_path=tmp / "recovery" / f"{rec_id}.pub.pem", pinata_jwt=jwt,
                        **({"pinata_gateway": gateway} if gateway else {}))
    migrate.upgrade(settings.database_url)
    app = create_app(settings)
    atexit.register(app.state.engine.dispose)  # TestClient không chạy lifespan nên tự đóng kết nối SQLite khi thoát
    if args.pinata:
        app.state.ipfs = IpfsClient.from_settings(settings)
    else:                                      # CID giả nằm trong thư mục tạm, không rơi vào build/ của repo
        app.state.ipfs = IpfsClient(dry_dir=tmp / "ipfs", chain_id=31337)
    ipfs: IpfsClient = app.state.ipfs
    print(f"Chế độ IPFS: {'Pinata THẬT' if args.pinata else 'chạy khô'} · vault tạm {tmp}")

    def login(addr: str) -> TestClient:
        c = TestClient(app)
        n = c.post("/api/auth/nonce", json={"address": addr, "chainId": 31337}, headers={"Origin": ORIGIN}).json()
        sig = w3.provider.make_request("personal_sign", [Web3.to_hex(text=n["message"]), addr])["result"]
        r = c.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sig}, headers={"Origin": ORIGIN})
        r.raise_for_status()
        c.headers.update({"Origin": ORIGIN, "X-CSRF-Token": r.json()["csrfToken"]})
        return c

    def run(c: TestClient, addr: str, label: str, **body) -> dict:
        r = c.post("/api/operations", json=body)
        if not check(f"{label}: dựng giao dịch", r.status_code == 200, r.text[:300] if r.status_code != 200 else ""):
            return {}
        p = r.json()
        h = Web3.to_hex(w3.eth.send_transaction({"from": addr, "to": p["to"], "data": p["data"],
                                                 "value": int(p["value"])}))
        s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h}).json()
        check(f"{label}: tx khớp §E.3, đủ xác nhận", s.get("status") == "SUCCEEDED", s.get("error") or s.get("status"))
        return s

    def db_rows(sql: str, *params) -> list[tuple]:
        with closing(sqlite3.connect(tmp / "b6.db")) as con:   # `with connect()` không tự đóng kết nối
            return con.execute(sql, params).fetchall()

    print("Đăng nhập SIWE bằng ví của node")
    pc, vc, mc, ac = login(pub), login(ver), login(minter), login(admin)

    # Ví thử: ví đầu tiên từ số 4 không giữ role nào (lượt chạy trước bị ngắt có thể để lại role cho ví cũ)
    probe, tc = None, None
    for addr in w3.eth.accounts[4:12]:
        c = login(addr)
        roles = c.get("/api/auth/me").json()["roles"]
        if not any(v for ledger in roles.values() if ledger for v in ledger.values()):
            probe, tc = addr, c
            break
    if probe is None:
        print("Không tìm được ví thử không role trong ví 4–11 của node: bật lại node, deploy lại rồi chạy")
        return 1

    alerts_json = json.loads((settings.repo_root / "sample_data" / "alerts.json").read_text(encoding="utf-8"))
    rows = {r["localId"]: r for r in alerts_json["alerts"]}
    samples = {s["localId"]: s for s in pc.get("/api/samples").json()}
    # Cảnh báo ConfirmedDepeg CÓ ảnh SHAP (gói đủ PDF + PNG, giống E2E-2), chưa công bố trên node này
    lid = next((i for i, r in sorted(rows.items()) if r.get("shapFigure") and r["expectedOutcome"] == "ConfirmedDepeg"
                and samples.get(i, {}).get("alertId") is None), None)
    if lid is None:
        print("Mọi dòng có ảnh SHAP đã công bố trên node này: bật lại node, deploy lại rồi chạy")
        return 1
    sources = {p.name: p for p in ev.collect_sources(rows[lid], settings.repo_root)}
    print(f"Chọn localId {lid} ({rows[lid]['coin']}, {len(sources)} tệp: {', '.join(sources)}); ví thử {probe}")

    print("1. Tạo gói bằng chứng (PUBLISHER): mã hoá, ghim IPFS")
    r = pc.post("/api/evidence/bundles", json={"localId": lid})
    if not check("POST /api/evidence/bundles: 200", r.status_code == 200, r.text[:300] if r.status_code != 200 else ""):
        return summary()
    b = r.json()
    cid = b["manifestCid"]
    check("gói có đủ PDF + PNG", sorted(f["name"] for f in b["files"]) == sorted(sources), str([f["name"] for f in b["files"]]))
    check("khoá AES bọc cho 2 người nhận (vault + recovery)", len(b["keyIds"]) == 2, str(b["keyIds"]))
    if args.pinata:
        check("CID là CID IPFS thật (không phải dryrun-)", not is_dry_cid(cid), cid)
    again = pc.post("/api/evidence/bundles", json={"localId": lid}).json()
    check("tạo lại gói: cùng CID, không mã hoá lại", again.get("manifestCid") == cid)
    vc_bundle = vc.post("/api/evidence/bundles", json={"localId": lid})
    check("VERIFIER không được tạo gói: 403", vc_bundle.status_code == 403, str(vc_bundle.status_code))

    print("2. Manifest tải được qua IPFS, sha256 khớp tệp gốc")
    manifest = json.loads(ipfs.fetch(cid))
    for f in manifest["files"]:
        check(f"manifest: sha256 bản rõ của {f['name']} khớp tệp gốc",
              f.get("sha256Plain") == sha256(sources[f["name"]].read_bytes()))
    check("manifest không chứa bản rõ hay khoá riêng",
          not any(k in json.dumps(manifest) for k in ("BEGIN RSA PRIVATE", "BEGIN PRIVATE KEY", "%PDF")))
    if args.pinata:
        g = requests.get(settings.pinata_gateway.rstrip("/") + "/" + cid, timeout=30)
        check("gateway riêng trả manifest (ai có CID cũng tải được bản mã hoá, EV1)",
              g.status_code == 200 and json.loads(g.content) == manifest, f"HTTP {g.status_code}")

    print("3. Công bố KHÔNG gửi CID (backend lấy CID từ gói, kiểm manifest trước khi dựng tx)")
    s = run(pc, pub, f"publish localId {lid}", kind="publish", localId=lid)
    alert_id = s.get("result", {}).get("alertId")
    if not alert_id:
        return summary()
    onchain = pc.get(f"/api/alerts/{alert_id}").json()
    check("CID on-chain = CID manifest của gói", onchain.get("evidenceCid") == cid)
    st = db_rows("SELECT status, alert_id FROM evidence_bundle WHERE manifest_cid = ?", cid)
    check("gói chuyển PUBLISHED, gắn alertId", st == [("PUBLISHED", alert_id)], str(st))
    m = TestClient(app).get(f"/api/alerts/{alert_id}/evidence")
    check("GET manifest công khai: 200, khớp cảnh báo + provenance on-chain (EV3)", m.status_code == 200
          and m.json()["manifest"] == manifest, f"HTTP {m.status_code}")

    print("4. Xác minh (VERIFIER)")
    a = run(vc, ver, f"attest cảnh báo #{alert_id}", kind="attest", alertId=alert_id)
    check("kết quả on-chain ConfirmedDepeg", a.get("result", {}).get("outcome") == "ConfirmedDepeg",
          str(a.get("result", {}).get("outcome")))

    print("5. Cấp NFT (MINTER): metadata trỏ đúng gói bằng chứng")
    mt = run(mc, minter, f"mint cảnh báo #{alert_id}", kind="mint", alertId=alert_id).get("result", {})
    token, uri = mt.get("tokenId"), mt.get("tokenURI", "")
    if token:
        if args.pinata:
            check("tokenURI là ipfs:// (metadata đã ghim Pinata)", uri.startswith("ipfs://"), uri[:80])
            meta = json.loads(ipfs.fetch(uri.removeprefix("ipfs://"))) if uri.startswith("ipfs://") else {}
        else:
            check("tokenURI là data URI (chạy khô, chỉ 31337)", uri.startswith("data:application/json"), uri[:40])
            meta = decode_data_uri(uri) if uri.startswith("data:") else {}
        attrs = {t["trait_type"]: t["value"] for t in meta.get("attributes", [])}
        check("metadata: alertId, evidenceCid, attestTx khớp chuỗi (EV6)",
              (attrs.get("alertId"), attrs.get("evidenceCid"), attrs.get("attestTx")) == (alert_id, cid, a.get("txHash")))
        cert = TestClient(app).get(f"/api/certificates/{token}").json()
        check("trang xác thực NFT: verified, metadata đã tải và khớp chuỗi", cert.get("verified") is True
              and cert.get("checks", {}).get("metadataMatches") is True, str(cert.get("checks")))

    print("6. VERIFIER mở bản gốc (E2E-6): giải mã, kiểm hash, không cache")
    for name, src in sources.items():
        f = vc.get(f"/api/alerts/{alert_id}/evidence/files/{name}")
        check(f"{name}: 200, sha256 khớp tệp gốc, Cache-Control no-store",
              f.status_code == 200 and sha256(f.content) == sha256(src.read_bytes())
              and f.headers.get("cache-control") == "no-store", f"HTTP {f.status_code}")

    print("7. Ví khác không mở được (E2E-7), thu hồi role có hiệu lực ngay (E2E-10)")
    one = next(iter(sources))
    url = f"/api/alerts/{alert_id}/evidence/files/{one}"
    check("chưa đăng nhập: 401", TestClient(app).get(url).status_code == 401)
    check("PUBLISHER (không giữ VERIFIER): 403", pc.get(url).status_code == 403)
    check("ví thử không role: 403", tc.get(url).status_code == 403)
    run(ac, admin, "ADMIN cấp VERIFIER cho ví thử", kind="grantRole", contract="registry", role="VERIFIER_ROLE",
        account=probe)
    check("ví thử vừa được cấp VERIFIER: 200 (không cần đăng nhập lại)", tc.get(url).status_code == 200)
    run(ac, admin, "ADMIN thu hồi VERIFIER của ví thử", kind="revokeRole", contract="registry",
        role="VERIFIER_ROLE", account=probe)
    check("ví thử sau khi bị thu hồi: 403 ngay (hasRole đọc mỗi request)", tc.get(url).status_code == 403)

    print("8. audit_log")
    reads = db_rows("SELECT COUNT(*) FROM audit_log WHERE action = 'evidence.read' AND result = 'ok' AND address = ?", ver)
    check(f"VERIFIER đọc {len(sources)} tệp: {len(sources)} dòng evidence.read ok", reads[0][0] == len(sources), str(reads))
    denied = db_rows("SELECT COUNT(*) FROM audit_log WHERE result = 'denied' AND address = ?", probe)
    check("ví thử bị từ chối 2 lần: 2 dòng denied", denied[0][0] == 2, str(denied))
    bundle_log = db_rows("SELECT COUNT(*) FROM audit_log WHERE action = 'evidence.bundle' AND result = 'ok'")
    check("tạo gói có ghi audit_log", bundle_log[0][0] >= 1, str(bundle_log))

    return summary()


def summary() -> int:
    bad = sum(1 for _, ok, _ in results if not ok)
    print(f"\n{len(results) - bad}/{len(results)} dòng kiểm OK" + ("" if not bad else f", {bad} LỖI"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
