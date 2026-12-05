"""Hằng số khớp contract (DepegRegistry v2, DepegEventCertificate v2). Nguồn: contracts/*.sol."""
from __future__ import annotations

from web3 import Web3

COINS = ("DAI", "USDC", "USDT", "USDe", "UST")  # RB4
HORIZONS = (1, 6, 24)                          # RB3
DIRECTIONS = ("Down", "Up")                    # enum Direction
OUTCOMES = ("Pending", "ConfirmedDepeg", "NoDepeg")  # enum Outcome
SCORE_SCALE = 10**9
DEPEG_THRESHOLD_BPS = 100

# chain id -> (tên mạng, trang explorer hoặc None)
NETWORKS = {
    31337: ("Hardhat local", None),
    11155111: ("Sepolia", "https://sepolia.etherscan.io"),
    1: ("Ethereum Mainnet", "https://etherscan.io"),
}

ADMIN_ROLE = b"\x00" * 32
PUBLISHER_ROLE = bytes(Web3.keccak(text="PUBLISHER_ROLE"))
VERIFIER_ROLE = bytes(Web3.keccak(text="VERIFIER_ROLE"))
MINTER_ROLE = bytes(Web3.keccak(text="MINTER_ROLE"))

# Hai sổ quyền độc lập (§H.3): role nào nằm ở contract nào
REGISTRY_ROLES = {"DEFAULT_ADMIN_ROLE": ADMIN_ROLE, "PUBLISHER_ROLE": PUBLISHER_ROLE, "VERIFIER_ROLE": VERIFIER_ROLE}
CERTIFICATE_ROLES = {"DEFAULT_ADMIN_ROLE": ADMIN_ROLE, "MINTER_ROLE": MINTER_ROLE}
