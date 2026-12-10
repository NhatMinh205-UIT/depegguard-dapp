"""Lệnh quản lý khoá vault (B1, §D.5): backend/scripts/vault_keys.py, và bí mật trong Settings không lộ khi in."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from depegguard.config import Settings, secret_value
from depegguard.infra import crypto
from depegguard.infra import vault as vlt
from depegguard.infra.ipfs import IpfsClient

REPO = Path(__file__).resolve().parents[2]
PW = "mat-khau-vault-test"
RPW = "mat-khau-recovery-test"

_spec = importlib.util.spec_from_file_location("vault_keys", REPO / "backend" / "scripts" / "vault_keys.py")
vk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vk)


def _settings(tmp_path, **kw) -> Settings:
    base = {"vault_dir": tmp_path / "vault", "vault_key_passphrase": PW, "chain_id": 11155111}
    return Settings(_env_file=None, **{**base, **kw})


def test_new_vault_tao_khoa_nap_duoc_khong_in_khoa(tmp_path, capsys):
    s = _settings(tmp_path)
    kid = vk.new_vault(s)
    out = capsys.readouterr().out
    assert kid in out and "PRIVATE" not in out and PW not in out
    v = vlt.Vault(s.vault_dir, PW)
    assert v.key_ids == [kid]
    assert b"ENCRYPTED PRIVATE KEY" in (s.vault_dir / f"{kid}.pem").read_bytes()   # khoá riêng có mật khẩu


def test_new_vault_lan_hai_phai_cung_mat_khau(tmp_path):
    vk.new_vault(_settings(tmp_path))
    with pytest.raises(vk.KeyToolError, match="mật khẩu cũ"):
        vk.new_vault(_settings(tmp_path, vault_key_passphrase="mat-khau-khac-han"))
    vk.new_vault(_settings(tmp_path))                                           # thay khoá: khoá cũ vẫn giữ
    assert len(vlt.Vault(tmp_path / "vault", PW).key_ids) == 2


def test_tu_choi_vault_trong_repo_ma_khong_bi_gitignore(tmp_path):
    target = REPO / "docs" / "_vault_test_khong_duoc_tao"
    with pytest.raises(vk.KeyToolError, match="gitignore"):
        vk.new_vault(_settings(tmp_path, vault_dir=target))
    assert not target.exists()


def test_vault_mac_dinh_nam_trong_thu_muc_bi_gitignore():
    assert vk._ignored_by_git(Settings(_env_file=None).vault_dir / "kiem-tra-gitignore.txt")
    assert not vk._ignored_by_git(REPO / "docs" / "kiem-tra-gitignore.txt")


def test_mat_khau_ngan_hoac_thieu(tmp_path, monkeypatch):
    with pytest.raises(vk.KeyToolError, match="ít nhất"):
        vk.new_vault(_settings(tmp_path, vault_key_passphrase="ngan"))
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(vk.KeyToolError, match="Thiếu"):
        vk.new_vault(_settings(tmp_path, vault_key_passphrase=None))
    assert not (tmp_path / "vault").exists()


def test_new_recovery_khoa_rieng_ngoai_repo_chi_chep_khoa_cong_khai(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    vk.new_vault(s)
    monkeypatch.setenv("DG_RECOVERY_KEY_PASSPHRASE", RPW)
    with pytest.raises(vk.KeyToolError, match="NGOÀI repo"):
        vk.new_recovery(s, REPO / "secrets" / "recovery-test")
    out_dir = tmp_path / "usb"
    pub = vk.new_recovery(s, out_dir)
    assert f"DG_RECOVERY_PUB_PATH={pub.as_posix()}" in capsys.readouterr().out
    rkid = pub.name.removesuffix(".pub.pem")
    assert (out_dir / f"{rkid}.pem").is_file()                                  # khoá riêng ở ngoài
    assert [p.name for p in pub.parent.iterdir()] == [pub.name]                 # vault/recovery chỉ có khoá công khai
    v = vlt.Vault(s.vault_dir, PW)
    assert rkid not in v.key_ids                                                # máy backend không mở được bằng recovery

    aes = crypto.generate_aes_key()                                             # gói bọc cho vault + recovery
    wrapped = {k: crypto.wrap_key(aes, p) for k, p in v.recipients(pub).items()}
    assert set(wrapped) == {v.active_key_id, rkid}
    rec_priv = crypto.load_private_key(out_dir / f"{rkid}.pem", password=RPW.encode())
    assert crypto.unwrap_key(wrapped[rkid], rec_priv) == aes                    # mất vault vẫn mở được bằng recovery


def test_recovery_bao_ro_khi_khong_co_o_dia(tmp_path, monkeypatch):
    import os
    import string
    if os.name != "nt":
        pytest.skip("chỉ Windows có ký tự ổ")
    missing = next((c for c in reversed(string.ascii_uppercase) if not Path(f"{c}:\\").exists()), None)
    if missing is None:
        pytest.skip("máy dùng hết ký tự ổ")
    s = _settings(tmp_path)
    vk.new_vault(s)
    monkeypatch.setenv("DG_RECOVERY_KEY_PASSPHRASE", "mat-khau-recovery-khac")
    with pytest.raises(vk.KeyToolError, match="USB chưa cắm"):
        vk.new_recovery(s, Path(f"{missing}:\\depeg-recovery"))


def test_recovery_khong_duoc_trung_mat_khau_vault(tmp_path, monkeypatch):
    s = _settings(tmp_path)
    vk.new_vault(s)
    monkeypatch.setenv("DG_RECOVERY_KEY_PASSPHRASE", PW)
    with pytest.raises(vk.KeyToolError, match="khác mật khẩu vault"):
        vk.new_recovery(s, tmp_path / "usb")


def test_import_recovery_chi_nhan_tep_cong_khai(tmp_path):
    s = _settings(tmp_path)
    vk.new_vault(s)
    kid = vlt.generate_key(tmp_path / "may-khac", RPW)
    with pytest.raises(vk.KeyToolError, match="công khai"):
        vk.import_recovery(s, tmp_path / "may-khac" / f"{kid}.pem")
    dest = vk.import_recovery(s, tmp_path / "may-khac" / f"{kid}.pub.pem")
    assert dest == s.vault_dir / "recovery" / f"{kid}.pub.pem"
    vault_kid = vlt.Vault(s.vault_dir, PW).active_key_id                        # recovery trùng khoá vault: từ chối
    with pytest.raises(vk.KeyToolError, match="trùng"):
        vk.import_recovery(s, s.vault_dir / f"{vault_kid}.pub.pem")


def test_list_va_check(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    assert vk.main(["check"], s) == 1                                           # chưa có khoá
    kid = vk.new_vault(s)
    monkeypatch.setenv("DG_RECOVERY_KEY_PASSPHRASE", RPW)
    pub = vk.new_recovery(s, tmp_path / "usb")
    capsys.readouterr()

    assert vk.main(["list"], s) == 0
    out = capsys.readouterr().out
    assert kid in out and pub.name.removesuffix(".pub.pem") in out and "BEGIN" not in out

    assert vk.main(["check"], s) == 1                                           # Sepolia thiếu DG_RECOVERY_PUB_PATH
    assert "BẮT BUỘC" in capsys.readouterr().out
    assert vk.main(["check"], s.model_copy(update={"chain_id": 31337})) == 0    # local thì được
    ok = s.model_copy(update={"recovery_pub_path": pub})
    assert vk.main(["check"], ok) == 0
    assert "Vault sẵn sàng" in capsys.readouterr().out
    assert vk.main(["check"], _settings(tmp_path, vault_key_passphrase="mat-khau-sai-roi",
                                        recovery_pub_path=pub)) == 1


def test_bi_mat_trong_settings_khong_lo_khi_in():
    jwt = "eyJhbGciOiJIUzI1NiJ9.bi-mat-pinata"
    s = Settings(_env_file=None, pinata_jwt=jwt, vault_key_passphrase=PW, chain_id=11155111)
    assert jwt not in repr(s) and PW not in repr(s) and jwt not in str(s.model_dump())
    assert secret_value(s.pinata_jwt) == jwt and secret_value(s.vault_key_passphrase) == PW
    client = IpfsClient.from_settings(s)
    assert client.dry_run is False and client._jwt == jwt                      # IPFS vẫn nhận JWT thật


def test_new_vault_if_missing_khong_tao_them(tmp_path, capsys):
    s = _settings(tmp_path)
    kid = vk.new_vault(s, if_missing=True)
    assert vk.new_vault(s, if_missing=True) == kid and vk.main(["new-vault", "--if-missing"], s) == 0
    assert len(vlt.Vault(s.vault_dir, PW).key_ids) == 1 and "không tạo thêm" in capsys.readouterr().out


def test_config_chi_tra_gateway_khi_co_pinata(tmp_path):
    from fastapi.testclient import TestClient

    from depegguard.main import create_app
    base = {"database_url": f"sqlite:///{tmp_path / 'c.db'}", "frontend_dist": tmp_path / "khong-co"}
    with TestClient(create_app(Settings(_env_file=None, **base))) as c:
        assert c.get("/api/config").json()["ipfsGateway"] is None
    gw = "https://vidu.mypinata.cloud/ipfs/"
    with TestClient(create_app(Settings(_env_file=None, pinata_jwt="eyJ-x", pinata_gateway=gw, **base))) as c:
        body = c.get("/api/config").json()
        assert body["ipfsGateway"] == gw and "eyJ-x" not in str(body)
