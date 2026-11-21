from unittest.mock import MagicMock

import pytest
from web3 import Web3

from app import rbac

ADDR = "0x" + "11" * 20


def _registry(result: bool):
    reg = MagicMock()
    reg.functions.hasRole.return_value.call.return_value = result
    return reg


def test_role_id_la_keccak():
    assert rbac.role_id("VERIFIER_ROLE") == Web3.keccak(text="VERIFIER_ROLE")
    assert rbac.role_id("DEFAULT_ADMIN_ROLE") == b"\x00" * 32


def test_has_role_true_false():
    assert rbac.has_role(_registry(True), "VERIFIER_ROLE", ADDR) is True
    assert rbac.has_role(_registry(False), "VERIFIER_ROLE", ADDR) is False


def test_require_role_chan_dung_nguoi():
    rbac.require_role(_registry(True), "VERIFIER_ROLE", ADDR)  # khong loi
    with pytest.raises(PermissionError):
        rbac.require_role(_registry(False), "VERIFIER_ROLE", ADDR)