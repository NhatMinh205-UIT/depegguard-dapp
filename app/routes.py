"""Flask DApp (T3) — 3 chức năng on-chain của rubric mục 2, cộng bước xác minh.

  GET  /                 trạng thái hệ thống + hộp "Minh bạch học thuật" (§7)      [đọc]
  GET  /alerts?coin=     danh sách cảnh báo: getAlertsByCoin -> getAlert          [đọc]
  GET  /publish          form công bố (chọn sẵn 1 trong 14 dòng alerts.json)
  POST /publish          mã hoá -> (IPFS) -> publishAlert, ví PUBLISHER           [ghi]
  POST /attest/<id>      attestOutcome(id, realizedDevBps), ví VERIFIER          [ghi]

Chưa có ABI/địa chỉ contract (T1 chưa xuất) -> các trang đọc sample_data/alerts.json và ghi
rõ "dữ liệu mẫu"; các thao tác ghi bị chặn với thông báo rõ ràng.

Chạy:  python -m flask --app app.routes run   ->  http://127.0.0.1:5000
"""
from __future__ import annotations

import os

from flask import Flask, flash, redirect, render_template, request, url_for
from web3 import Web3

from app import alert_store as store
from app import chain_log
from app import evidence
from app import roles as roles_mod
from app import web3_client as wc

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or os.urandom(16)


def _gateway(cid: str) -> str:
    base = os.getenv("PINATA_GATEWAY") or "https://gateway.pinata.cloud/ipfs/"
    return base.rstrip("/") + "/" + cid


def _short(addr) -> str:
    a = str(addr or "")
    return a if len(a) <= 14 else f"{a[:6]}…{a[-4:]}"


app.jinja_env.globals.update(gateway=_gateway, COINS=store.COINS, HORIZONS=store.HORIZONS)
app.jinja_env.filters["short"] = _short


def _source():
    """Nguồn dữ liệu cho request này. Lỗi kết nối chuỗi -> quay về dữ liệu mẫu, có cảnh báo."""
    try:
        return store.get_source()
    except Exception as e:  # RPC sập, địa chỉ sai, ABI hỏng...
        flash(wc.redact(f"Không đọc được contract ({e}). Đang hiện dữ liệu mẫu."), "error")
        return store.SampleSource()


@app.route("/")
def index():
    src = _source()
    alerts = src.alerts()
    try:
        prov = src.provenance()
    except Exception as e:
        flash(wc.redact(f"Không đọc được getProvenance(): {e}"), "error")
        prov = store.SampleSource().provenance()
    sample = store.load_sample()
    activity, chain_info, activity_error = [], None, None
    if src.mode == "chain":
        try:
            activity, chain_info = _activity(src, alerts)
        except Exception as e:  # RPC đọc event lỗi: dashboard vẫn hiện phần còn lại
            activity_error = wc.redact(e)
    return render_template(
        "index.html",
        source=src, total=len(alerts), stats=store.compute_stats(alerts),
        provenance=prov, transparency=store.TRANSPARENCY,
        coverage=sample["coverage"], replay_warning=sample["replayWarning"],
        activity=activity, chain_info=chain_info, activity_error=activity_error,
    )


def _tx_url(src, tx_hash: str):
    return f"{src.explorer}/tx/{tx_hash}" if src.explorer else None


def _activity(src, alerts: list[dict], limit: int = 8):
    """Hoạt động gần đây từ event AlertPublished / OutcomeAttested, mới nhất trước."""
    events = chain_log.scan(src.registry)
    by_id = {a["id"]: a for a in alerts}
    rows = []
    for e in reversed(events):
        if e["event"] not in ("AlertPublished", "OutcomeAttested"):
            continue
        aid = int(e["args"]["alertId"])
        a = by_id.get(aid, {})
        if e["event"] == "AlertPublished":
            kind, detail = "Công bố", f"{a.get('coin', '?')} {e['args']['horizonH']}h"
            outcome = None
        else:
            kind = "Xác minh"
            outcome = store.OUTCOMES[int(e["args"]["outcome"])]
            detail = f"{a.get('coin', '?')} · lệch thực {e['args']['realizedDevBps']} bps"
        rows.append({"kind": kind, "alertId": aid, "detail": detail, "outcome": outcome,
                     "block": e["block"], "txHash": e["txHash"], "txUrl": _tx_url(src, e["txHash"])})
        if len(rows) >= limit:
            break
    for r in rows:
        r["time"] = store._utc(chain_log.block_time(src.w3, r["block"]))
    info = {
        "deployBlock": chain_log.deploy_block(src.registry),
        "events": len(events),
        "txCount": len({e["txHash"] for e in events}),
    }
    return rows, info


@app.route("/roles")
def roles():
    """Vai trò & hồ sơ ví: role là gì, ai đang giữ, ví bất kỳ có quyền gì (đọc hasRole on-chain)."""
    src = _source()
    query = (request.args.get("address") or "").strip()
    lookup, wallets = None, []
    # Hai sổ quyền độc lập (§H.3): mỗi contract một bảng, ADMIN của contract nào chỉ có quyền trên contract đó.
    contracts = {}
    if src.mode == "chain":
        contracts["DepegRegistry"] = src.registry
        if wc.certificate_configured():
            try:
                contracts["DepegEventCertificate"] = wc.load_certificate(src.w3)
            except Exception as e:
                flash(wc.redact(f"Không nạp được contract Certificate: {e}"), "error")

    ledgers = []
    for led in roles_mod.LEDGERS:
        c = contracts.get(led["contract"])
        rows = []
        holders = {}
        if c is not None:
            try:
                holders = chain_log.role_holders(chain_log.scan(c))
            except Exception as e:
                flash(wc.redact(f"Không đọc được lịch sử cấp role ({led['contract']}): {e}"), "error")
        for r in roles_mod.roles_of(led["contract"]):
            admin = "—"
            if c is not None:
                try:
                    admin = roles_mod.role_name(wc.call(c.functions.getRoleAdmin, r["id"]))
                except Exception:
                    admin = "?"
            rows.append({**r, "admin": admin, "holders": holders.get(r["id"], [])})
        ledgers.append({**led, "address": c.address if c is not None else None, "roles": rows})

    def role_row(addr):
        """{nhãn role: có/không} trên mọi contract đã kết nối; nhãn tách ADMIN Registry / ADMIN Certificate."""
        out = {}
        for name, c in contracts.items():
            for r in roles_mod.roles_of(name):
                out[r["short"]] = wc.call(c.functions.hasRole, r["id"], addr)
        return out

    if contracts:
        for label, role in (("Ví publisher của DApp", "publisher"), ("Ví verifier của DApp", "verifier")):
            a = wc.address_for(role)
            if a:
                wallets.append({"label": label, "address": a, "roles": role_row(a)})
        if query:
            try:
                addr = Web3.to_checksum_address(query)
                lookup = {"address": addr, "roles": role_row(addr)}
            except ValueError:
                flash(f"'{query[:60]}' không phải địa chỉ Ethereum hợp lệ (0x + 40 ký tự hex).", "error")
    return render_template("roles.html", source=src, ledgers=ledgers, matrix=roles_mod.MATRIX,
                           matrix_cols=roles_mod.MATRIX_COLS, wallets=wallets, lookup=lookup, query=query)


@app.route("/alerts")
def alerts():
    coin = request.args.get("coin", "ALL")
    if coin not in store.COINS:
        coin = "ALL"
    src = _source()
    rows = src.alerts(coin)
    # Gợi ý realizedDevBps cho nút xác minh: lấy sẵn từ alerts.json (§0.1 bước 7)
    for r in rows:
        m = store.match_sample(r["coin"], r["predTs"], r["horizonH"], r["dir"])
        r["suggestedRealized"] = m["realizedDevBps"] if m else None
    return render_template("alerts.html", source=src, coin=coin, rows=rows)


def _form_int(name: str) -> int:
    v = (request.form.get(name) or "").strip()
    try:
        return int(v)
    except ValueError:
        raise ValueError(f"Trường '{name}' phải là số nguyên (nhận '{v}')")


@app.route("/publish", methods=["GET", "POST"])
def publish():
    src = _source()
    samples = store.sample_rows()
    selected = None
    if request.method == "GET":
        lid = request.args.get("localId")
        selected = store.sample_row(int(lid)) if lid and lid.isdigit() else None
        return render_template("publish.html", source=src, samples=samples, selected=selected, result=None)

    # ---- POST ----
    result = None
    try:
        local_id = request.form.get("local_id", "")
        selected = store.sample_row(int(local_id)) if local_id.isdigit() else None
        cid = (request.form.get("evidence_cid") or "").strip()

        if not cid and request.form.get("build_evidence") and selected:
            bundle = evidence.build_bundle(selected)
            d = bundle["dir"]
            shown = d.relative_to(evidence.ROOT) if d.is_relative_to(evidence.ROOT) else d
            msg = f"Đã mã hoá {len(bundle['encPaths'])} tệp vào {shown}"
            if bundle["missing"]:
                msg += f" (chưa có: {', '.join(bundle['missing'])})"
            flash(msg, "info")
            try:
                cid = evidence.pin_bundle(bundle)
                flash(f"Đã ghim lên IPFS, evidenceCid = {cid}", "info")
            except evidence.EvidenceNotReady as e:
                flash(wc.redact(str(e)), "error")

        args = (
            request.form.get("coin", ""),
            _form_int("pred_ts"),
            _form_int("horizon"),
            store.dir_index(request.form.get("direction", "0")),
            _form_int("score_e9"),
            _form_int("theta_e9"),
            _form_int("dev_signed_bps"),
            cid,
        )
        skip_checks = bool(request.form.get("skip_checks"))
        errs = [] if skip_checks else store.validate_publish_args(args)
        if errs:
            for e in errs:
                flash(wc.redact(e), "error")
        elif src.mode != "chain":
            flash("Chưa kết nối contract (thiếu deployments/abi/DepegRegistry.json hoặc REGISTRY_ADDRESS). "
                  "Dữ liệu hợp lệ, chưa gửi giao dịch.", "error")
        else:
            receipt = wc.send_tx(src.registry.functions.publishAlert, *args,
                                 role="publisher", preflight=not skip_checks)
            ev = wc.event_args(src.registry, receipt, "AlertPublished")
            result = {
                "txHash": receipt["txHash"], "explorerUrl": receipt["explorerUrl"],
                "alertId": ev[0]["alertId"] if ev else None, "gasUsed": receipt["gasUsed"],
                "block": receipt["blockNumber"],
            }
            flash(f"Đã công bố cảnh báo #{result['alertId']}", "ok")
    except wc.TxError as e:
        flash(f"Giao dịch lỗi: {e.reason}" + (f" (tx {e.tx_hash})" if e.tx_hash else ""), "error")
    except (ValueError, evidence.EvidenceNotReady) as e:
        flash(wc.redact(str(e)), "error")
    return render_template("publish.html", source=src, samples=samples, selected=selected, result=result,
                           form=request.form)


@app.route("/attest/<int:alert_id>", methods=["POST"])
def attest(alert_id: int):
    src = _source()
    coin = request.form.get("coin", "ALL")
    if src.mode != "chain":
        flash("Chưa kết nối contract — không xác minh được.", "error")
        return redirect(url_for("alerts", coin=coin))
    try:
        realized = _form_int("realized_dev_bps")
        receipt = wc.send_tx(src.registry.functions.attestOutcome, alert_id, realized, role="verifier")
        ev = wc.event_args(src.registry, receipt, "OutcomeAttested")
        outcome = store.OUTCOMES[ev[0]["outcome"]] if ev else "?"
        flash(f"Đã xác minh #{alert_id}: {outcome} (realizedDevBps = {realized}). Tx {receipt['txHash']}", "ok")
    except wc.TxError as e:
        flash(wc.redact(f"Xác minh #{alert_id} lỗi: {e.reason}"), "error")
    except ValueError as e:
        flash(wc.redact(str(e)), "error")
    return redirect(url_for("alerts", coin=coin))
