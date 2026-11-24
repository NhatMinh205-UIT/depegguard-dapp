// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/access/AccessControl.sol";

/// @title DepegRegistry — sổ cảnh báo depeg hai pha (publishAlert -> attestOutcome)
/// @notice T1 - Minh. Chữ ký hàm/struct/event đã ĐÓNG BĂNG theo docs/KE_HOACH_CHOT_2026-11-14.md §3.1;
///         muốn đổi phải báo cả nhóm vì T3/T4 đang dùng ABI. Hợp đồng KHÔNG chạy mô hình ML: chỉ lưu
///         cảnh báo, kết quả hậu nghiệm và băm của mã/dữ liệu đã đóng băng (setProvenance).
/// @dev Sáu ràng buộc:
///      1. role: PUBLISHER_ROLE (publishAlert), VERIFIER_ROLE (attestOutcome) - custom error của OpenZeppelin
///      2. publishAlert: scoreE9, thetaE9 <= SCORE_SCALE và scoreE9 >= thetaE9
///      3. publishAlert: horizonH thuộc {1, 6, 24}
///      4. publishAlert: coin thuộc {DAI, USDC, USDT, USDe, UST}
///      5. publishAlert: không trùng (coin, predTs, horizonH, dir)
///      6. attestOutcome: block.timestamp >= predTs + horizonH * 1 hours
///      alertId bắt đầu từ 1; 0 nghĩa là không tồn tại.
contract DepegRegistry is AccessControl {
    bytes32 public constant PUBLISHER_ROLE = keccak256("PUBLISHER_ROLE");
    bytes32 public constant VERIFIER_ROLE  = keccak256("VERIFIER_ROLE");
    uint16  public constant DEPEG_THRESHOLD_BPS = 100;   // 1,00% — nhãn R_n1_1pct
    uint64  public constant SCORE_SCALE = 1e9;           // thang của scoreE9 / thetaE9

    enum Direction { Down, Up }
    enum Outcome   { Pending, ConfirmedDepeg, NoDepeg }

    struct Alert {
        string    coin;            // "DAI" | "USDC" | "USDT" | "USDe" | "UST"
        uint64    predTs;          // prediction_time của XY v4.10 (unix UTC), KHÔNG phải onset
        uint8     horizonH;        // 1 | 6 | 24
        Direction dir;
        uint64    scoreE9;         // điểm đã hiệu chỉnh × 1e9
        uint64    thetaE9;         // ngưỡng × 1e9; cảnh báo khi scoreE9 >= thetaE9
        int32     devSignedBps;    // độ lệch giá có dấu tại predTs
        string    evidenceCid;     // CID gói bằng chứng trên IPFS
        Outcome   outcome;
        int32     realizedDevBps;  // điền khi attest
        address   publisher;
        bool      exists;
    }

    event AlertPublished(uint256 indexed alertId, string indexed coin, uint8 horizonH, uint64 scoreE9, uint64 thetaE9, string evidenceCid);
    event OutcomeAttested(uint256 indexed alertId, Outcome outcome, int32 realizedDevBps);

    // Trạng thái (private: ABI công khai không đổi; đọc qua getAlert/getAlertsByCoin/getProvenance).
    mapping(uint256 => Alert) private _alerts;
    mapping(bytes32 => bool) private _seen;            // chống trùng: keccak256(coin, predTs, horizonH, dir)
    mapping(bytes32 => bool) private _validCoin;       // keccak256(bytes(coin)) của 5 coin hợp lệ
    mapping(bytes32 => uint256[]) private _byCoin;     // keccak256(bytes(coin)) => danh sách alertId
    uint256 private _nextId = 1;                       // alertId đầu tiên là 1
    bytes32 private _codeTreeSha256;
    bytes32 private _xySha256;

    constructor() {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _validCoin[keccak256("DAI")]  = true;
        _validCoin[keccak256("USDC")] = true;
        _validCoin[keccak256("USDT")] = true;
        _validCoin[keccak256("USDe")] = true;
        _validCoin[keccak256("UST")]  = true;
    }

    /// @notice Công bố một cảnh báo (pha 1). Kết quả còn Pending cho tới khi attestOutcome.
    function publishAlert(
        string calldata coin, uint64 predTs, uint8 horizonH, Direction dir,
        uint64 scoreE9, uint64 thetaE9, int32 devSignedBps, string calldata evidenceCid
    ) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId) {
        bytes32 coinHash = keccak256(bytes(coin));
        require(_validCoin[coinHash], "coin khong hop le");
        require(horizonH == 1 || horizonH == 6 || horizonH == 24, "horizon phai la 1, 6 hoac 24");
        require(scoreE9 <= SCORE_SCALE && thetaE9 <= SCORE_SCALE, "diem hoac nguong vuot thang");
        require(scoreE9 >= thetaE9, "diem thap hon nguong");

        {
            bytes32 key = keccak256(abi.encode(coin, predTs, horizonH, dir));
            require(!_seen[key], "canh bao da ton tai");
            _seen[key] = true;
        }

        alertId = _nextId++;
        // Gán từng trường qua con trỏ storage (không dựng Alert(...) 12 tham số) để tránh "stack too deep".
        // outcome = Pending và realizedDevBps = 0 là giá trị mặc định của storage.
        Alert storage a = _alerts[alertId];
        a.coin = coin;
        a.predTs = predTs;
        a.horizonH = horizonH;
        a.dir = dir;
        a.scoreE9 = scoreE9;
        a.thetaE9 = thetaE9;
        a.devSignedBps = devSignedBps;
        a.evidenceCid = evidenceCid;
        a.publisher = msg.sender;
        a.exists = true;

        _byCoin[coinHash].push(alertId);
        emit AlertPublished(alertId, coin, horizonH, scoreE9, thetaE9, evidenceCid);
    }

    /// @notice Xác minh kết quả (pha 2) sau khi hết horizon. Chấm theo ngưỡng DEPEG_THRESHOLD_BPS:
    ///         Down -> ConfirmedDepeg nếu realizedDevBps <= -100; Up -> ConfirmedDepeg nếu >= +100.
    function attestOutcome(uint256 alertId, int32 realizedDevBps) external onlyRole(VERIFIER_ROLE) {
        Alert storage a = _alerts[alertId];
        require(a.exists, "alert khong ton tai");
        require(a.outcome == Outcome.Pending, "da xac minh roi");
        require(block.timestamp >= uint256(a.predTs) + uint256(a.horizonH) * 1 hours, "chua het horizon");

        int32 thr = int32(uint32(DEPEG_THRESHOLD_BPS));
        bool confirmed = (a.dir == Direction.Down) ? (realizedDevBps <= -thr) : (realizedDevBps >= thr);

        a.outcome = confirmed ? Outcome.ConfirmedDepeg : Outcome.NoDepeg;
        a.realizedDevBps = realizedDevBps;
        emit OutcomeAttested(alertId, a.outcome, realizedDevBps);
    }

    function getAlert(uint256 alertId) external view returns (Alert memory) {
        Alert storage a = _alerts[alertId];
        require(a.exists, "alert khong ton tai");
        return a;
    }

    function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory) {
        return _byCoin[keccak256(bytes(coin))];
    }

    /// @notice Neo băm của mã nguồn và dữ liệu nghiên cứu đã đóng băng lên chuỗi.
    function setProvenance(bytes32 codeTreeSha256, bytes32 xySha256) external onlyRole(DEFAULT_ADMIN_ROLE) {
        _codeTreeSha256 = codeTreeSha256;
        _xySha256 = xySha256;
    }

    function getProvenance() external view returns (bytes32, bytes32) {
        return (_codeTreeSha256, _xySha256);
    }
}
