"""EQ1, EQ2 của G0 (docs/KE_HOACH_CHOT_2026-11-14.md §C.4): pipeline Hardhat 3 tương đương scripts/compile.py.

Chỉ chạy khi có cờ:   python -m pytest tests/test_eq_pipeline.py --eq -v
Cần cả hai đầu ra của CÙNG mã nguồn v1:
    build/<Tên>.json            (python scripts/compile.py)
    build-hh/export/            (npm run artifacts:build)
Test này cố ý đọc trực tiếp cả hai nguồn (không qua ARTIFACT_SOURCE) để so sánh. Thiếu nguồn nào thì THẤT BẠI.

EQ1  ABI giống hệt: so từng mục ABI sau khi chuẩn hoá thứ tự khoá trong mỗi mục; thứ tự các mục giữ nguyên.
EQ2  Bytecode tương đương: deploy cả hai bản lên eth-tester, so runtime bytecode (eth_getCode) sau khi bỏ ĐÚNG khối
     metadata CBOR do solc nối ở cuối (độ dài ghi ở 2 byte cuối, nội dung giải mã được thành {ipfs, solc}).
     So thêm creation bytecode theo cùng cách. Báo cáo ghi vào build-hh/eq_report.json.
"""
import importlib.util
import json
from pathlib import Path

import pytest
from web3 import Web3

pytestmark = pytest.mark.eq

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ("DepegRegistry", "DepegEventCertificate")
LEGACY_BUILD = ROOT / "build"
COMMITTED_ABI = ROOT / "deployments" / "abi"
HH_EXPORT = ROOT / "build-hh" / "export"
REPORT = ROOT / "build-hh" / "eq_report.json"

_spec = importlib.util.spec_from_file_location("compile_script", ROOT / "scripts" / "compile.py")
compile_script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compile_script)

_report: dict = {}


def _read(path: Path):
    if not path.exists():
        pytest.fail(f"Thiếu {path.relative_to(ROOT).as_posix()} (EQ cần cả build/ và build-hh/export/)", pytrace=False)
    return json.loads(path.read_text(encoding="utf-8"))


def _canon_entry(entry) -> str:
    return json.dumps(entry, sort_keys=True, separators=(",", ":"))


# --- CBOR metadata của solc ---------------------------------------------------------------------------

def _cbor_text_or_bytes(buf: bytes, i: int):
    """Giải mã một mục CBOR kiểu text (major 3) hoặc bytes (major 2), độ dài ≤ 0xff. Trả (giá trị, vị trí kế)."""
    head = buf[i]
    major, info = head >> 5, head & 0x1F
    if major not in (2, 3):
        raise ValueError(f"mục CBOR kiểu {major} không mong đợi tại {i}")
    i += 1
    if info < 24:
        length = info
    elif info == 24:
        length, i = buf[i], i + 1
    else:
        raise ValueError("độ dài CBOR quá lớn")
    raw = buf[i:i + length]
    if len(raw) != length:
        raise ValueError("CBOR bị cắt cụt")
    return (raw.decode() if major == 3 else raw), i + length


def split_metadata(code: bytes):
    """Tách (phần thân, metadata dict, độ dài khối metadata kể cả 2 byte độ dài).

    solc nối ở cuối bytecode: CBOR map + 2 byte big-endian là độ dài CBOR. Chỉ bỏ khối này khi giải mã được thành
    map đúng cấu trúc {"ipfs": 34 byte, "solc": 3 byte}; không cắt byte tùy ý."""
    if len(code) < 2:
        raise ValueError("bytecode quá ngắn")
    n = int.from_bytes(code[-2:], "big")
    cbor = code[-2 - n:-2]
    if len(cbor) != n or not cbor or cbor[0] >> 5 != 5:
        raise ValueError("không thấy CBOR map ở cuối bytecode")
    count = cbor[0] & 0x1F
    i, meta = 1, {}
    for _ in range(count):
        key, i = _cbor_text_or_bytes(cbor, i)
        val, i = _cbor_text_or_bytes(cbor, i)
        meta[key] = val
    if i != len(cbor):
        raise ValueError("CBOR còn dư byte")
    if set(meta) != {"ipfs", "solc"} or len(meta["ipfs"]) != 34 or len(meta["solc"]) != 3:
        raise ValueError(f"metadata không đúng cấu trúc solc mong đợi: {sorted(meta)}")
    return code[:-2 - n], meta, n + 2


def _solc_version(meta) -> str:
    return ".".join(str(b) for b in meta["solc"])


# --- dữ liệu ------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def hh_build():
    return _read(HH_EXPORT / "build.json")


@pytest.fixture(scope="module", params=CONTRACTS)
def pair(request):
    name = request.param
    legacy = _read(LEGACY_BUILD / f"{name}.json")
    hh = _read(HH_EXPORT / f"{name}.artifact.json")
    return name, legacy, hh


# Init code tối thiểu: trả về 1 byte code (0x00). Đủ để qua kiểm `code.length > 0` (Certificate NC4: constructor(address)).
_STUB_INIT = "0x6001" "6000" "f3"   # PUSH1 1, PUSH1 0, RETURN


def _ctor_args(w3, abi: list) -> list:
    """Tham số constructor đọc từ ABI. Hỗ trợ: không tham số, hoặc một address (deploy contract giả có code).
    Contract giả luôn là giao dịch đầu tiên của accounts[0] nên có cùng địa chỉ trên mọi chuỗi eth-tester mới:
    giá trị immutable giống nhau giữa hai pipeline."""
    ctor = next((x for x in abi if x["type"] == "constructor"), {"inputs": []})
    types = [i["type"] for i in ctor["inputs"]]
    if not types:
        return []
    assert types == ["address"], f"constructor có chữ ký chưa hỗ trợ: {types}"
    rc = w3.eth.wait_for_transaction_receipt(w3.eth.send_transaction({"from": w3.eth.accounts[0], "data": _STUB_INIT}))
    assert rc["status"] == 1 and w3.eth.get_code(rc["contractAddress"])
    return [rc["contractAddress"]]


def _deploy_runtime(bytecode: str, abi: list) -> bytes:
    w3 = Web3(Web3.EthereumTesterProvider())
    factory = w3.eth.contract(abi=abi, bytecode=bytecode)
    args = _ctor_args(w3, abi)
    rc = w3.eth.wait_for_transaction_receipt(factory.constructor(*args).transact({"from": w3.eth.accounts[0]}))
    assert rc["status"] == 1
    return bytes(w3.eth.get_code(rc["contractAddress"]))


def mask_immutables(code: bytes, refs: dict) -> bytes:
    """Thay các vùng immutable (theo immutableReferences của solc) bằng 0, như trong deployedBytecode của artifact."""
    out = bytearray(code)
    for ranges in refs.values():
        for r in ranges:
            start, length = r["start"], r["length"]
            assert start + length <= len(out), "immutableReferences vượt quá độ dài runtime"
            out[start:start + length] = bytes(length)
    return bytes(out)


@pytest.fixture(scope="module", autouse=True)
def _write_report():
    yield
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(_report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# --- cấu hình -----------------------------------------------------------------------------------------

def test_cau_hinh_compiler_khop_compile_py(hh_build):
    """Cùng compiler và mọi thiết lập ảnh hưởng bytecode như scripts/compile.py."""
    c = hh_build["compiler"]
    s = c["settings"]
    assert c["type"] == "solc" and c["version"] == compile_script.SOLC_VERSION
    assert s["optimizer"] == {"enabled": True, "runs": compile_script.OPTIMIZE_RUNS}
    assert s["evmVersion"] == compile_script.EVM_VERSION
    assert s["viaIR"] is False
    assert s["metadata"] == {"bytecodeHash": "ipfs", "appendCBOR": True}   # mặc định solc, compile.py không đổi
    oz = json.loads((ROOT / "node_modules" / "@openzeppelin" / "contracts" / "package.json").read_text(encoding="utf-8"))
    assert hh_build["dependencies"]["@openzeppelin/contracts"] == oz["version"] == "5.0.2"
    _report["compiler"] = {"hardhat": c, "compile_py": {"version": compile_script.SOLC_VERSION,
                                                       "optimizeRuns": compile_script.OPTIMIZE_RUNS,
                                                       "evmVersion": compile_script.EVM_VERSION}}


def test_export_dung_nguon_hien_tai(hh_build):
    """Export được build từ đúng nội dung contracts/*.sol đang có (không phải bản cũ)."""
    import artifact_source
    artifact_source.check_sources_fresh(hh_build)


# --- EQ1 ----------------------------------------------------------------------------------------------

def test_eq1_abi(pair):
    name, legacy, hh = pair
    hh_abi_file = _read(HH_EXPORT / f"{name}.json")
    committed = _read(COMMITTED_ABI / f"{name}.json")
    legacy_c = [_canon_entry(e) for e in legacy["abi"]]
    committed_c = [_canon_entry(e) for e in committed]
    hh_c = [_canon_entry(e) for e in hh["abi"]]
    hh_file_c = [_canon_entry(e) for e in hh_abi_file]
    only_legacy = sorted(set(legacy_c) - set(hh_c))
    only_hh = sorted(set(hh_c) - set(legacy_c))
    _report.setdefault(name, {})["eq1"] = {
        "entries": len(hh_c), "sameAsBuild": hh_c == legacy_c, "sameAsCommittedAbi": hh_c == committed_c,
        "abiFileSameAsArtifact": hh_file_c == hh_c, "onlyLegacy": only_legacy, "onlyHardhat": only_hh,
    }
    assert not only_legacy and not only_hh, f"{name}: ABI khác nội dung. Chỉ legacy: {only_legacy}; chỉ Hardhat: {only_hh}"
    assert hh_c == legacy_c, f"{name}: cùng mục ABI nhưng khác thứ tự"
    assert hh_c == committed_c, f"{name}: khác deployments/abi/{name}.json đã commit"
    assert hh_file_c == hh_c, f"{name}: build-hh/export/{name}.json khác ABI trong artifact"


# --- EQ2 ----------------------------------------------------------------------------------------------

def test_eq2_runtime_bytecode(pair):
    name, legacy, hh = pair
    rt_legacy = _deploy_runtime(legacy["bytecode"], legacy["abi"])
    rt_hh = _deploy_runtime(hh["bytecode"], hh["abi"])
    assert "immutableReferences" in hh, f"{name}: export thiếu immutableReferences (chạy lại npm run artifacts:build)"
    assert mask_immutables(rt_hh, hh["immutableReferences"]) == bytes.fromhex(hh["deployedBytecode"][2:]), \
        f"{name}: runtime trên chuỗi khác deployedBytecode trong artifact Hardhat ngoài vùng immutable (có link?)"
    body_l, meta_l, len_l = split_metadata(rt_legacy)
    body_h, meta_h, len_h = split_metadata(rt_hh)
    first_diff = next((i for i, (a, b) in enumerate(zip(body_l, body_h)) if a != b), None)
    _report.setdefault(name, {})["eq2Runtime"] = {
        "runtimeBytes": {"legacy": len(rt_legacy), "hardhat": len(rt_hh)},
        "metadataBlockBytes": {"legacy": len_l, "hardhat": len_h},
        "bodyEqual": body_l == body_h, "fullEqual": rt_legacy == rt_hh,
        "firstDiffOffsetInBody": first_diff,
        "metadata": {"legacy": {"solc": _solc_version(meta_l), "ipfs": meta_l["ipfs"].hex()},
                     "hardhat": {"solc": _solc_version(meta_h), "ipfs": meta_h["ipfs"].hex()}},
    }
    assert _solc_version(meta_l) == _solc_version(meta_h) == compile_script.SOLC_VERSION
    assert len_l == len_h, f"{name}: khối metadata khác độ dài"
    assert body_l == body_h, f"{name}: runtime bytecode khác ngoài metadata, byte đầu tiên khác ở offset {first_diff}"


def strip_embedded_runtime_metadata(creation: bytes, runtime: bytes):
    """Bỏ khối metadata CBOR của runtime NẰM BÊN TRONG creation bytecode.

    Creation = mã khởi tạo + runtime (kết thúc bằng CBOR) + có thể thêm vùng dữ liệu của constructor phía sau
    (v2: 64 byte hằng PUBLISHER_ROLE, VERIFIER_ROLE cho mảng trong _grantRole). Vì vậy CBOR KHÔNG nhất thiết ở cuối
    creation: phải định vị runtime (lấy từ eth_getCode) trong creation, rồi chỉ bỏ đúng khối CBOR của nó.
    Trả (creation đã bỏ metadata, offset runtime, số byte phía sau runtime)."""
    pos = creation.find(runtime)
    assert pos >= 0, "không thấy runtime bên trong creation bytecode"
    assert creation.find(runtime, pos + 1) == -1, "runtime xuất hiện nhiều lần trong creation bytecode"
    _, _, meta_len = split_metadata(runtime)
    end = pos + len(runtime)
    return creation[:end - meta_len] + creation[end:], pos, len(creation) - end


def test_eq2_creation_bytecode(pair):
    name, legacy, hh = pair
    cl = bytes.fromhex(legacy["bytecode"][2:])
    ch = bytes.fromhex(hh["bytecode"][2:])
    # Trong creation, vùng immutable của runtime còn là 0 (constructor mới ghi giá trị), nên che 0 trước khi định vị.
    # build/ cũ không có immutableReferences: dùng của Hardhat (EQ2 runtime đã chứng minh bố cục hai bản giống nhau).
    refs = hh["immutableReferences"]
    rt_l = mask_immutables(_deploy_runtime(legacy["bytecode"], legacy["abi"]), refs)
    rt_h = mask_immutables(_deploy_runtime(hh["bytecode"], hh["abi"]), refs)
    body_l, pos_l, tail_l = strip_embedded_runtime_metadata(cl, rt_l)
    body_h, pos_h, tail_h = strip_embedded_runtime_metadata(ch, rt_h)
    _report.setdefault(name, {})["eq2Creation"] = {
        "bodyEqual": body_l == body_h, "fullEqual": cl == ch, "bytes": {"legacy": len(cl), "hardhat": len(ch)},
        "runtimeOffset": {"legacy": pos_l, "hardhat": pos_h}, "bytesAfterRuntime": {"legacy": tail_l, "hardhat": tail_h},
        "differingBytes": sum(1 for a, b in zip(cl, ch) if a != b),
    }
    assert (pos_l, tail_l) == (pos_h, tail_h), f"{name}: bố cục creation bytecode khác nhau"
    assert body_l == body_h, f"{name}: creation bytecode khác ngoài metadata của runtime"
