"""Test mã hoá (T3): round-trip, sai khoá phải thất bại, dữ liệu bị sửa phải thất bại."""
import base64
import json
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import crypto  # noqa: E402
from app.crypto import DecryptionError  # noqa: E402

SHAP_DIR = ROOT / "sample_data" / "shap"


@pytest.fixture(scope="module")
def keypair():
    # 2048 bit cho test chạy nhanh; gen_keys.py dùng 3072
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


@pytest.fixture(scope="module")
def other_keypair():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


# --- AES-GCM -----------------------------------------------------------------

def test_aes_roundtrip():
    key = crypto.generate_aes_key()
    data = b"bang chung nhay cam \x00\xff" * 100
    blob = crypto.encrypt_bytes(data, key)
    assert blob != data
    assert len(blob) == crypto.NONCE_BYTES + len(data) + crypto.TAG_BYTES
    assert crypto.decrypt_bytes(blob, key) == data


def test_nonce_unique_each_call():
    key = crypto.generate_aes_key()
    a, b = crypto.encrypt_bytes(b"x", key), crypto.encrypt_bytes(b"x", key)
    assert a[:12] != b[:12] and a != b


def test_wrong_aes_key_fails():
    blob = crypto.encrypt_bytes(b"secret", crypto.generate_aes_key())
    with pytest.raises(DecryptionError):
        crypto.decrypt_bytes(blob, crypto.generate_aes_key())


@pytest.mark.parametrize("pos", [0, 20, -1])  # sửa nonce / ciphertext / tag
def test_tampered_ciphertext_fails(pos):
    key = crypto.generate_aes_key()
    blob = bytearray(crypto.encrypt_bytes(b"secret data here", key))
    blob[pos] ^= 0x01
    with pytest.raises(DecryptionError):
        crypto.decrypt_bytes(bytes(blob), key)


def test_bad_aes_key_length_rejected():
    with pytest.raises(ValueError):
        crypto.encrypt_bytes(b"x", b"short")


# --- RSA-OAEP bọc khoá ----------------------------------------------------------

def test_wrap_unwrap(keypair):
    priv, pub = keypair
    key = crypto.generate_aes_key()
    wrapped = crypto.wrap_key(key, pub)
    base64.b64decode(wrapped, validate=True)  # là base64 hợp lệ
    assert crypto.unwrap_key(wrapped, priv) == key


def test_unwrap_with_wrong_rsa_key_fails(keypair, other_keypair):
    _, pub = keypair
    wrong_priv, _ = other_keypair
    wrapped = crypto.wrap_key(crypto.generate_aes_key(), pub)
    with pytest.raises(DecryptionError):
        crypto.unwrap_key(wrapped, wrong_priv)


def test_unwrap_garbage_fails(keypair):
    priv, _ = keypair
    with pytest.raises(DecryptionError):
        crypto.unwrap_key("khong-phai-base64!!", priv)


def test_load_keys_from_pem_files(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_keys
    priv_p, pub_p = tmp_path / "v_priv.pem", tmp_path / "v_pub.pem"
    gen_keys.generate_keypair(priv_p, pub_p)
    with pytest.raises(FileExistsError):
        gen_keys.generate_keypair(priv_p, pub_p)  # không ghi đè khi thiếu --force
    key = crypto.generate_aes_key()
    assert crypto.unwrap_key(crypto.wrap_key(key, pub_p), priv_p) == key
    assert crypto.load_private_key(priv_p).key_size == gen_keys.KEY_SIZE


# --- Gói bằng chứng cho một cảnh báo (§0.2) ---------------------------------------

def _sample_files(tmp_path):
    png = sorted(SHAP_DIR.glob("*.png"))[0]       # ảnh SHAP thật
    pdf = tmp_path / "audit_report.pdf"
    pdf.write_bytes(b"%PDF-1.4\n% phieu ket qua gia lap\n")
    top10 = tmp_path / "shap_top10.json"
    top10.write_text(json.dumps({"A_dev_signed": 0.42}))
    return [pdf, png, top10]


def test_alert_bundle_roundtrip(tmp_path, keypair):
    priv, pub = keypair
    files = _sample_files(tmp_path)
    out = tmp_path / "bundle"
    bundle = crypto.encrypt_alert_bundle(files, {"verifier": pub}, out)

    assert set(bundle["wrappedKeys"]) == {"verifier"}
    assert len(bundle["files"]) == 3
    for src, entry in zip(files, bundle["files"]):
        enc_path = out / (src.name + ".enc")
        assert entry["encName"] == enc_path.name and enc_path.exists()
        enc = enc_path.read_bytes()
        assert crypto.sha256_hex(enc) == entry["sha256Enc"]
        assert src.read_bytes() not in enc            # không lộ bản rõ
        plain = crypto.decrypt_alert_file(enc, bundle["wrappedKeys"], priv)
        assert plain == src.read_bytes()
        assert crypto.sha256_hex(plain) == entry["sha256Plain"]


def test_alert_bundle_one_key_many_recipients(tmp_path, keypair, other_keypair):
    (p1, k1), (p2, k2) = keypair, other_keypair
    files = _sample_files(tmp_path)
    bundle = crypto.encrypt_alert_bundle(files, {"verifier": k1, "auditor": k2}, tmp_path / "b")
    enc = (tmp_path / "b" / files[0].name).with_suffix(files[0].suffix + ".enc").read_bytes()
    assert crypto.decrypt_alert_file(enc, bundle["wrappedKeys"], p1, "verifier") == files[0].read_bytes()
    assert crypto.decrypt_alert_file(enc, bundle["wrappedKeys"], p2, "auditor") == files[0].read_bytes()


def test_alert_bundle_wrong_recipient_key_fails(tmp_path, keypair, other_keypair):
    _, pub = keypair
    wrong_priv, _ = other_keypair
    files = _sample_files(tmp_path)
    bundle = crypto.encrypt_alert_bundle(files, {"verifier": pub}, tmp_path / "b")
    enc = (tmp_path / "b" / "audit_report.pdf.enc").read_bytes()
    with pytest.raises(DecryptionError):
        crypto.decrypt_alert_file(enc, bundle["wrappedKeys"], wrong_priv)
    with pytest.raises(DecryptionError):
        crypto.decrypt_alert_file(enc, bundle["wrappedKeys"], keypair[0], recipient="khong-co")


def test_public_manifest_part_strips_local_paths(tmp_path, keypair):
    bundle = crypto.encrypt_alert_bundle(_sample_files(tmp_path), {"verifier": keypair[1]}, tmp_path / "b")
    public = crypto.public_manifest_part(bundle)
    assert all("path" not in e for e in public["files"])
    assert all("path" in e for e in bundle["files"])  # bản gốc không bị sửa
    json.dumps(public)  # ghi được ra manifest.json


# --- Chữ ký §3.3 -------------------------------------------------------------------

def test_encrypt_bundle_roundtrip(keypair):
    priv, pub = keypair
    ct, wk, nonce = crypto.encrypt_bundle(b"du lieu", pub)
    assert len(nonce) == 12
    assert crypto.decrypt_bundle(ct, wk, nonce, priv) == b"du lieu"


def test_encrypt_bundle_wrong_key_fails(keypair, other_keypair):
    _, pub = keypair
    ct, wk, nonce = crypto.encrypt_bundle(b"du lieu", pub)
    with pytest.raises(DecryptionError):
        crypto.decrypt_bundle(ct, wk, nonce, other_keypair[0])


def test_legacy_names_still_work(tmp_path, keypair):
    priv, pub = keypair
    box = crypto.encrypt_sensitive(b"ghi chu", pub)
    assert crypto.decrypt_sensitive(box, priv) == b"ghi chu"
