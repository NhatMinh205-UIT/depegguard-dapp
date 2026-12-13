"""Test các quy tắc mới của DepegRegistry v2 (docs/KE_HOACH_CHOT_2026-11-14.md §G.1; K2, K6 duyệt 29/11).

  RB9   người xác minh khác người công bố (kể cả khi người công bố sau đó được đổi sang VERIFIER)
  RB10  1 <= độ dài evidenceCid <= MAX_CID_LENGTH
  RB12  một địa chỉ giữ tối đa một trong {ADMIN, PUBLISHER, VERIFIER}; cấp lại cùng role không lỗi;
        override gọi super nên AccessControlEnumerable vẫn đúng
  PROV2 setProvenance một lần, hai băm khác 0, phát ProvenanceSet

Chạy trên eth-tester với artifact theo ARTIFACT_SOURCE (legacy hoặc hardhat).
"""
import pytest
from eth_abi import decode
from web3 import Web3

from test_contracts import (  # noqa: F401  (fixture dùng lại: w3, accounts, registry, registry_artifact)
    DEFAULT_ADMIN_ROLE, ERR_UNAUTHORIZED, PUBLISHER_ROLE, VALID, VERIFIER_ROLE, accounts, attest, block_now,
    error_selector, get_alert, publish, publish_fn, registry, registry_artifact, revert_data, reverts,
    sample_provenance, send, w3,
)
from eth_tester.exceptions import TransactionFailed

ERR_CONFLICT = "ConflictingRole(address,bytes32,bytes32)"
CONFIRMED, NO_DEPEG = 1, 2


def members(registry, role) -> list:
    n = registry.functions.getRoleMemberCount(role).call()
    return [registry.functions.getRoleMember(role, i).call() for i in range(n)]


def conflict_args(exc) -> tuple:
    reason, data = revert_data(exc)
    assert reason is None and data is not None and data[:4] == error_selector(ERR_CONFLICT), (reason, data)
    account, held, requested = decode(["address", "bytes32", "bytes32"], data[4:])
    return Web3.to_checksum_address(account), held, requested


# --- RB12: tách role theo địa chỉ ------------------------------------------------------------------------

@pytest.mark.parametrize("who, held, requested", [
    pytest.param("admin", DEFAULT_ADMIN_ROLE, PUBLISHER_ROLE, id="admin-nhan-publisher"),
    pytest.param("admin", DEFAULT_ADMIN_ROLE, VERIFIER_ROLE, id="admin-nhan-verifier"),
    pytest.param("publisher", PUBLISHER_ROLE, VERIFIER_ROLE, id="publisher-nhan-verifier"),
    pytest.param("publisher", PUBLISHER_ROLE, DEFAULT_ADMIN_ROLE, id="publisher-nhan-admin"),
    pytest.param("verifier", VERIFIER_ROLE, PUBLISHER_ROLE, id="verifier-nhan-publisher"),
    pytest.param("verifier", VERIFIER_ROLE, DEFAULT_ADMIN_ROLE, id="verifier-nhan-admin"),
])
def test_rb12_cap_role_xung_dot_bi_chan(w3, registry, accounts, who, held, requested):
    target = getattr(accounts, who)
    with pytest.raises(TransactionFailed) as info:
        send(w3, registry.functions.grantRole(requested, target), accounts.admin)
    assert conflict_args(info.value) == (target, held, requested)
    assert registry.functions.hasRole(requested, target).call() is False
    assert target not in members(registry, requested)


@pytest.mark.parametrize("role, who", [
    pytest.param(PUBLISHER_ROLE, "publisher", id="publisher"),
    pytest.param(VERIFIER_ROLE, "verifier", id="verifier"),
    pytest.param(DEFAULT_ADMIN_ROLE, "admin", id="admin"),
])
def test_rb12_cap_lai_cung_role_khong_loi_khong_event(w3, registry, accounts, role, who):
    target = getattr(accounts, who)
    before = members(registry, role)
    receipt = send(w3, registry.functions.grantRole(role, target), accounts.admin)
    assert receipt["status"] == 1
    assert registry.events.RoleGranted().process_receipt(receipt) == ()
    assert members(registry, role) == before


def test_rb12_thu_hoi_roi_cap_role_khac_duoc_phep_va_enumerable_dung(w3, registry, accounts):
    send(w3, registry.functions.revokeRole(PUBLISHER_ROLE, accounts.publisher), accounts.admin)
    assert members(registry, PUBLISHER_ROLE) == []
    send(w3, registry.functions.grantRole(VERIFIER_ROLE, accounts.publisher), accounts.admin)
    assert set(members(registry, VERIFIER_ROLE)) == {accounts.verifier, accounts.publisher}
    assert registry.functions.getRoleMemberCount(VERIFIER_ROLE).call() == 2


def test_rb12_tu_bo_role_roi_nhan_role_khac(w3, registry, accounts):
    send(w3, registry.functions.renounceRole(VERIFIER_ROLE, accounts.verifier), accounts.verifier)
    assert members(registry, VERIFIER_ROLE) == []
    send(w3, registry.functions.grantRole(PUBLISHER_ROLE, accounts.verifier), accounts.admin)
    assert set(members(registry, PUBLISHER_ROLE)) == {accounts.publisher, accounts.verifier}


def test_rb12_khong_ap_cho_role_ngoai_nhom(w3, registry, accounts):
    """Quy tắc chỉ áp cho ADMIN/PUBLISHER/VERIFIER; role khác (nếu admin tạo) không bị chặn."""
    other = Web3.keccak(text="OTHER_ROLE")
    send(w3, registry.functions.grantRole(other, accounts.publisher), accounts.admin)
    assert registry.functions.hasRole(other, accounts.publisher).call() is True


def test_enumerable_sau_deploy_va_fixture(registry, accounts):
    assert members(registry, DEFAULT_ADMIN_ROLE) == [accounts.admin]
    assert members(registry, PUBLISHER_ROLE) == [accounts.publisher]
    assert members(registry, VERIFIER_ROLE) == [accounts.verifier]


def test_enumerable_cap_moi_va_thu_hoi(w3, registry, accounts):
    send(w3, registry.functions.grantRole(PUBLISHER_ROLE, accounts.stranger), accounts.admin)
    assert members(registry, PUBLISHER_ROLE) == [accounts.publisher, accounts.stranger]
    send(w3, registry.functions.revokeRole(PUBLISHER_ROLE, accounts.publisher), accounts.admin)
    assert members(registry, PUBLISHER_ROLE) == [accounts.stranger]


def test_supports_interface_enumerable(registry):
    # IAccessControlEnumerable: getRoleMember(bytes32,uint256) ^ getRoleMemberCount(bytes32)
    iface = bytes(a ^ b for a, b in zip(Web3.keccak(text="getRoleMember(bytes32,uint256)")[:4],
                                         Web3.keccak(text="getRoleMemberCount(bytes32)")[:4]))
    assert registry.functions.supportsInterface(iface).call() is True


# --- RB9: không tự xác minh -------------------------------------------------------------------------------

def test_rb9_publisher_doi_sang_verifier_khong_tu_xac_minh_canh_bao_cu(w3, registry, accounts):
    alert_id = publish(w3, registry, accounts)
    send(w3, registry.functions.revokeRole(PUBLISHER_ROLE, accounts.publisher), accounts.admin)
    send(w3, registry.functions.grantRole(VERIFIER_ROLE, accounts.publisher), accounts.admin)
    with reverts(reason="khong tu xac minh"):
        send(w3, registry.functions.attestOutcome(alert_id, -150), accounts.publisher)
    assert get_alert(registry, alert_id)["outcome"] == 0
    # Verifier khác vẫn xác minh được
    attest(w3, registry, accounts, alert_id, -150)
    assert get_alert(registry, alert_id)["outcome"] == CONFIRMED


@pytest.mark.skip(reason="RB15: contract thật chỉ nhận 14 dòng lịch sử, horizon đã hết; RB6 kiểm ở test Solidity")
def test_rb9_kiem_truoc_rb6(w3, registry, accounts):
    """Thứ tự kiểm: tồn tại -> chưa xác minh -> không tự xác minh -> hết horizon."""
    alert_id = publish(w3, registry, accounts, predTs=(block_now(w3) + 1_000_000) // 3600 * 3600)
    send(w3, registry.functions.revokeRole(PUBLISHER_ROLE, accounts.publisher), accounts.admin)
    send(w3, registry.functions.grantRole(VERIFIER_ROLE, accounts.publisher), accounts.admin)
    with reverts(reason="khong tu xac minh"):
        send(w3, registry.functions.attestOutcome(alert_id, -150), accounts.publisher)
    with reverts(reason="chua het horizon"):
        send(w3, registry.functions.attestOutcome(alert_id, -150), accounts.verifier)


def test_rb9_verifier_khac_publisher_khong_bi_anh_huong(w3, registry, accounts):
    alert_id = publish(w3, registry, accounts)
    attest(w3, registry, accounts, alert_id, -50)
    assert get_alert(registry, alert_id)["outcome"] == NO_DEPEG


# --- RB10: evidenceCid ------------------------------------------------------------------------------------

def test_max_cid_length_la_100(registry):
    assert registry.functions.MAX_CID_LENGTH().call() == 100


@pytest.mark.parametrize("cid", [
    pytest.param("", id="rong"),
    pytest.param("b" * 101, id="101-ky-tu"),
])
def test_rb10_cid_khong_hop_le_bi_chan(w3, registry, accounts, cid):
    with reverts(reason="evidenceCid khong hop le"):
        send(w3, publish_fn(registry, evidenceCid=cid), accounts.publisher)
    assert registry.functions.getAlertsByCoin("UST").call() == []


@pytest.mark.parametrize("cid", [
    pytest.param("b", id="1-ky-tu"),
    pytest.param("Qm" + "a" * 44, id="cidv0-46"),
    pytest.param("bafy" + "b" * 55, id="cidv1-59"),
    pytest.param("b" * 100, id="100-ky-tu"),
])
def test_rb10_cid_hop_le_duoc_nhan(w3, registry, accounts, cid):
    alert_id = publish(w3, registry, accounts, evidenceCid=cid)
    assert get_alert(registry, alert_id)["evidenceCid"] == cid


def test_rb10_cid_rong_khong_chiem_khoa_chong_trung(w3, registry, accounts):
    """Publish lỗi vì CID rỗng không được đánh dấu khoá RB5: sửa CID rồi publish lại được."""
    with reverts(reason="evidenceCid khong hop le"):
        send(w3, publish_fn(registry, evidenceCid=""), accounts.publisher)
    assert publish(w3, registry, accounts) == 1


# --- PROV2: provenance một lần -----------------------------------------------------------------------------

def test_prov2_dat_mot_lan_phat_event(w3, registry, accounts):
    code_tree, xy = sample_provenance()
    receipt = send(w3, registry.functions.setProvenance(code_tree, xy), accounts.admin)
    (ev,) = registry.events.ProvenanceSet().process_receipt(receipt)
    assert (ev["args"]["codeTreeSha256"], ev["args"]["xySha256"], ev["args"]["setBy"]) == (code_tree, xy, accounts.admin)
    assert tuple(registry.functions.getProvenance().call()) == (code_tree, xy)


def test_prov2_khong_ghi_de(w3, registry, accounts):
    code_tree, xy = sample_provenance()
    send(w3, registry.functions.setProvenance(code_tree, xy), accounts.admin)
    with reverts(reason="provenance da dat"):
        send(w3, registry.functions.setProvenance(b"\x01" * 32, b"\x02" * 32), accounts.admin)
    with reverts(reason="provenance da dat"):
        send(w3, registry.functions.setProvenance(code_tree, xy), accounts.admin)   # kể cả cùng giá trị
    assert tuple(registry.functions.getProvenance().call()) == (code_tree, xy)


@pytest.mark.parametrize("values", [
    pytest.param((b"\x00" * 32, b"\x02" * 32), id="code-tree-0"),
    pytest.param((b"\x01" * 32, b"\x00" * 32), id="xy-0"),
    pytest.param((b"\x00" * 32, b"\x00" * 32), id="ca-hai-0"),
])
def test_prov2_bam_0_bi_chan(w3, registry, accounts, values):
    with reverts(reason="provenance rong"):
        send(w3, registry.functions.setProvenance(*values), accounts.admin)
    # vẫn đặt được giá trị hợp lệ sau đó
    send(w3, registry.functions.setProvenance(*sample_provenance()), accounts.admin)


def test_prov2_khong_phai_admin_van_bi_chan_bang_custom_error(w3, registry, accounts):
    with reverts(error=ERR_UNAUTHORIZED):
        send(w3, registry.functions.setProvenance(*sample_provenance()), accounts.publisher)


# --- tương thích v1 ----------------------------------------------------------------------------------------

def test_chu_ky_ham_v1_giu_nguyen(registry):
    """Hàm và event của v1 còn đủ, cùng kiểu tham số (T3/T4 không phải sửa ABI cũ)."""
    def sig(e):
        return (e["type"], e.get("name"), tuple(i["type"] for i in e.get("inputs", [])))
    have = {sig(e) for e in registry.abi}
    for expected in [
        ("function", "publishAlert", ("string", "uint64", "uint8", "uint8", "uint64", "uint64", "int32", "string")),
        ("function", "attestOutcome", ("uint256", "int32")),
        ("function", "getAlert", ("uint256",)),
        ("function", "getAlertsByCoin", ("string",)),
        ("function", "setProvenance", ("bytes32", "bytes32")),
        ("function", "getProvenance", ()),
        ("event", "AlertPublished", ("uint256", "string", "uint8", "uint64", "uint64", "string")),
        ("event", "OutcomeAttested", ("uint256", "uint8", "int32")),
    ]:
        assert expected in have, expected
    assert VALID  # VALID dùng chung với test_contracts
