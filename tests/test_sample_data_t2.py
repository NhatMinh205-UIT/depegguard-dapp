"""Kiểm tra dữ liệu mẫu T2 (Bảo): hai tệp audit_report.pdf (B2) và mẫu metadata NFT ERC-721 (B1)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "sample_data"


def test_audit_report_pdfs_exist_and_are_valid_pdf():
    data = json.loads((SAMPLE_DIR / "alerts.json").read_text(encoding="utf-8"))
    pdf_paths = {row["auditReportPdf"] for row in data["alerts"]}
    assert pdf_paths == {
        "sample_data/terra_2022_05/audit_report.pdf",
        "sample_data/svb_2023_03/audit_report.pdf",
    }
    for rel in sorted(pdf_paths):
        p = ROOT / rel
        assert p.is_file(), f"Thiếu {rel}"
        raw = p.read_bytes()
        assert raw.startswith(b"%PDF-"), f"{rel} không đúng định dạng PDF"
        assert b"%%EOF" in raw[-1024:], f"{rel} thiếu dấu kết thúc %%EOF"
        assert len(raw) > 5_000, f"{rel} quá nhỏ ({len(raw)} bytes)"


def test_nft_metadata_sample_matches_schema_and_first_ust_alert():
    meta_path = SAMPLE_DIR / "nft_metadata_sample.json"
    assert meta_path.is_file(), "Thiếu sample_data/nft_metadata_sample.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    assert isinstance(meta["name"], str) and meta["name"].strip()
    assert isinstance(meta["description"], str) and meta["description"].strip()
    assert isinstance(meta["attributes"], list)

    expected_traits = [
        "alertId", "coin", "horizonH", "dir", "outcome",
        "realizedDevBps", "evidenceCid", "registry", "chainId", "attestTx",
    ]
    traits = [a["trait_type"] for a in meta["attributes"]]
    assert traits == expected_traits

    by_trait = {a["trait_type"]: a["value"] for a in meta["attributes"]}
    first = json.loads((SAMPLE_DIR / "alerts.json").read_text(encoding="utf-8"))["alerts"][0]
    assert by_trait["alertId"] == 1
    assert by_trait["coin"] == first["coin"] == "UST"
    assert by_trait["horizonH"] == first["horizonH"] == 24
    assert by_trait["dir"] == "Down"
    assert by_trait["outcome"] == first["expectedOutcome"] == "ConfirmedDepeg"
    assert by_trait["realizedDevBps"] == first["realizedDevBps"] == -104
    assert by_trait["chainId"] == 11155111
