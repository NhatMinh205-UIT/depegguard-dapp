"""Kết nối Web3.py (KHUNG - chưa cài đặt).

TODO: get_web3() đọc RPC_URL từ .env; load_registry()/load_certificate() nạp ABI từ build/
và địa chỉ từ .env; send_tx() ký + gửi + chờ receipt. Không hardcode khóa trong code.
"""


def get_web3():
    raise NotImplementedError


def load_registry(w3):
    raise NotImplementedError


def load_certificate(w3):
    raise NotImplementedError


def send_tx(w3, func, private_key):
    raise NotImplementedError
