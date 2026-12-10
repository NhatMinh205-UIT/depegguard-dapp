import pytest

from depegguard.infra import crypto, vault

PW = "mat-khau-test"


@pytest.fixture(scope="module")
def keys(tmp_path_factory):
    d = tmp_path_factory.mktemp("vault")
    rec = tmp_path_factory.mktemp("recovery")
    kid = vault.generate_key(d, PW)
    rid = vault.generate_key(rec, PW)  # giả lập T1 sinh recovery offline
    return d, kid, rec / f"{rid}.pub.pem", rid


def test_key_id_dinh_dang(keys):
    _, kid, _, _ = keys
    assert len(kid) == 16 and int(kid, 16) >= 0


def test_nap_khoa_dung_mat_khau(keys):
    d, kid, _, _ = keys
    v = vault.Vault(d, PW)
    assert v.key_ids == [kid] and v.active_key_id == kid


def test_sai_mat_khau(keys):
    d, *_ = keys
    with pytest.raises(vault.VaultError):
        vault.Vault(d, "sai-mat-khau")


def test_thieu_mat_khau(keys):
    d, *_ = keys
    with pytest.raises(vault.VaultError):
        vault.Vault(d, "")


def test_vong_tron_vault_va_recovery(keys, tmp_path):
    d, kid, rec_pub, rid = keys
    v = vault.Vault(d, PW)
    src = tmp_path / "audit_report.pdf"
    src.write_bytes(b"%PDF-1.4 noi dung bi mat")
    bundle = crypto.encrypt_alert_bundle([src], v.recipients(rec_pub), tmp_path / "enc")
    wk = bundle["wrappedKeys"]
    assert set(wk) == {kid, rid}
    blob = (tmp_path / "enc" / "audit_report.pdf.enc").read_bytes()
    assert v.decrypt_file(blob, wk) == src.read_bytes()


def test_khong_co_keyid_kha_dung(keys, tmp_path):
    d, *_ = keys
    v = vault.Vault(d, PW)
    with pytest.raises(vault.VaultError):
        v.unwrap_aes_key({"0000000000000000": "AAAA"})


def test_sua_1_byte_bi_chan(keys, tmp_path):
    d, _, rec_pub, _ = keys
    v = vault.Vault(d, PW)
    src = tmp_path / "x.json"
    src.write_bytes(b"{}")
    b = crypto.encrypt_alert_bundle([src], v.recipients(rec_pub), tmp_path / "enc")
    blob = bytearray((tmp_path / "enc" / "x.json.enc").read_bytes())
    blob[-1] ^= 1
    with pytest.raises(crypto.DecryptionError):
        v.decrypt_file(bytes(blob), b["wrappedKeys"])
