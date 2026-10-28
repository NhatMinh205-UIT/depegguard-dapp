"""IPFS (KHUNG - chưa cài đặt).

Rubric mục 3: >=3 loại dữ liệu (vd PDF, ảnh, JSON), >=2 thao tác (upload + retrieve).
Dịch vụ dự kiến: Pinata (đề xuất, chưa chốt).
"""


def pin_file(path: str) -> str:
    """TODO: upload file nhị phân (PDF/PNG), trả CID."""
    raise NotImplementedError


def pin_json(obj: dict) -> str:
    """TODO: upload metadata JSON, trả CID."""
    raise NotImplementedError


def fetch(cid: str) -> bytes:
    """TODO: lấy nội dung theo CID qua gateway."""
    raise NotImplementedError
