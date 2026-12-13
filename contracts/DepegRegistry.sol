// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/access/extensions/AccessControlEnumerable.sol";

/// @title DepegRegistry v2 — sổ cảnh báo depeg hai pha (publishAlert -> attestOutcome)
/// @notice T1 - Minh. Thiết kế: docs/KE_HOACH_CHOT_2026-11-14.md §G.1, §H.1 (K2, K6 đã duyệt 29/11).
///         Chữ ký publishAlert/attestOutcome/getAlert/getAlertsByCoin/setProvenance/getProvenance, struct Alert,
///         event AlertPublished/OutcomeAttested GIỮ NGUYÊN so với v1. Hợp đồng KHÔNG chạy mô hình ML: chỉ lưu cảnh báo,
///         kết quả hậu nghiệm và băm của mã/dữ liệu đã đóng băng.
/// @dev Ràng buộc (mã theo §G.1):
///      RB1  role: PUBLISHER_ROLE (publishAlert), VERIFIER_ROLE (attestOutcome) - custom error của OpenZeppelin
///      RB2  publishAlert: scoreE9, thetaE9 <= SCORE_SCALE và scoreE9 >= thetaE9
///      RB3  publishAlert: horizonH thuộc {1, 6, 24}
///      RB4  publishAlert: coin thuộc {DAI, USDC, USDT, USDe, UST}
///      RB10 publishAlert: 1 <= độ dài evidenceCid <= MAX_CID_LENGTH                                  (v2)
///      RB5  publishAlert: không trùng (coin, predTs, horizonH, dir)
///      RB8  attestOutcome: cảnh báo tồn tại
///      RB7  attestOutcome: chỉ xác minh một lần
///      RB9  attestOutcome: người xác minh khác người công bố (kể cả khi người công bố sau đó được cấp VERIFIER) (v2)
///      RB6  attestOutcome: block.timestamp >= predTs + horizonH * 1 hours
///      RB12 một địa chỉ giữ tối đa một trong {DEFAULT_ADMIN_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE}; tách theo ĐỊA CHỈ,
///           không chứng minh hai địa chỉ thuộc hai người khác nhau (quy ước vận hành OP1)                    (v2)
///      PROV2 setProvenance chỉ một lần, hai băm khác 0, phát ProvenanceSet                                   (v2)
///      alertId bắt đầu từ 1; 0 nghĩa là không tồn tại.
contract DepegRegistry is AccessControlEnumerable {
    bytes32 public constant PUBLISHER_ROLE = keccak256("PUBLISHER_ROLE");
    bytes32 public constant VERIFIER_ROLE  = keccak256("VERIFIER_ROLE");
    uint16  public constant DEPEG_THRESHOLD_BPS = 100;   // 1,00% — nhãn R_n1_1pct
    uint64  public constant SCORE_SCALE = 1e9;           // thang của scoreE9 / thetaE9
    uint16  public constant MAX_CID_LENGTH = 100;        // RB10: CIDv0 46 ký tự, CIDv1 base32 ~59; chặn chuỗi dài vô lý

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
    /// @notice PROV2: provenance được neo (chỉ một lần trong đời contract).
    event ProvenanceSet(bytes32 codeTreeSha256, bytes32 xySha256, address indexed setBy);

    /// @notice RB12: `account` đang giữ `heldRole` nên không được cấp `requestedRole`.
    error ConflictingRole(address account, bytes32 heldRole, bytes32 requestedRole);

    // Trạng thái (private: đọc qua getAlert/getAlertsByCoin/getProvenance).
    mapping(uint256 => Alert) private _alerts;
    mapping(bytes32 => bool) private _seen;            // chống trùng: keccak256(coin, predTs, horizonH, dir)
    mapping(bytes32 => bool) private _validCoin;       // keccak256(bytes(coin)) của 5 coin hợp lệ
    mapping(bytes32 => uint256[]) private _byCoin;     // keccak256(bytes(coin)) => danh sách alertId
    mapping(bytes32 => uint64) internal _frozenThetaE9; // keccak256(coinHash, horizonH, dir) => ngưỡng của mô hình đóng băng
    mapping(bytes32 => bool) internal _frozenAlert;     // RB15: danh sách trắng các dòng cảnh báo của mô hình đóng băng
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

        // RB13: ngưỡng theta (FPR 1%) của mô hình đã đóng băng, cùng nguồn với provenance
        // (sample_data/alerts.json, cột thetaE9). Ô (coin, horizon, hướng) nào không có ở đây thì không công bố được.
        _frozenThetaE9[_cellKey(keccak256("UST"),  24, Direction.Down)] = 15_256;
        _frozenThetaE9[_cellKey(keccak256("UST"),   6, Direction.Down)] = 33_521;
        _frozenThetaE9[_cellKey(keccak256("USDC"), 24, Direction.Down)] = 29_810;
        _frozenThetaE9[_cellKey(keccak256("USDC"),  6, Direction.Down)] = 16_988;

        // RB15: 14 dòng cảnh báo do mô hình đóng băng sinh ra (sample_data/alerts.json). Publisher không tự bịa được
        // cảnh báo, kể cả khi đã biết kết quả: mọi trường do mô hình sinh ra phải khớp đúng một dòng ở đây.
        // evidenceCid không nằm trong khoá vì CID sinh ra lúc mã hoá bằng chứng khi công bố.
        _frozenAlert[_alertKey(keccak256("UST"), 1652022000, 24, Direction.Down, 4027313, 15256, -24)] = true; // localId 0
        _frozenAlert[_alertKey(keccak256("UST"), 1652065200, 24, Direction.Down, 206683, 15256, -49)] = true; // localId 1
        _frozenAlert[_alertKey(keccak256("UST"), 1652086800, 24, Direction.Down, 275424, 15256, -55)] = true; // localId 2
        _frozenAlert[_alertKey(keccak256("UST"), 1652097600, 24, Direction.Down, 327195, 15256, -55)] = true; // localId 3
        _frozenAlert[_alertKey(keccak256("UST"), 1652104800, 24, Direction.Down, 519434, 15256, -97)] = true; // localId 4
        _frozenAlert[_alertKey(keccak256("USDC"), 1678489200, 24, Direction.Down, 7512500, 29810, -67)] = true; // localId 5
        _frozenAlert[_alertKey(keccak256("USDC"), 1678496400, 24, Direction.Down, 14905040, 29810, -56)] = true; // localId 6
        _frozenAlert[_alertKey(keccak256("UST"), 1652022000, 6, Direction.Down, 70598, 33521, -24)] = true; // localId 7
        _frozenAlert[_alertKey(keccak256("UST"), 1652065200, 6, Direction.Down, 34337, 33521, -49)] = true; // localId 8
        _frozenAlert[_alertKey(keccak256("UST"), 1652086800, 6, Direction.Down, 122616, 33521, -55)] = true; // localId 9
        _frozenAlert[_alertKey(keccak256("UST"), 1652097600, 6, Direction.Down, 503056, 33521, -55)] = true; // localId 10
        _frozenAlert[_alertKey(keccak256("UST"), 1652104800, 6, Direction.Down, 373588, 33521, -97)] = true; // localId 11
        _frozenAlert[_alertKey(keccak256("USDC"), 1678489200, 6, Direction.Down, 3203788, 16988, -67)] = true; // localId 12
        _frozenAlert[_alertKey(keccak256("USDC"), 1678496400, 6, Direction.Down, 6724048, 16988, -56)] = true; // localId 13
    }

    /// @notice Công bố một cảnh báo (pha 1). Kết quả còn Pending cho tới khi attestOutcome.
    function publishAlert(
        string calldata coin, uint64 predTs, uint8 horizonH, Direction dir,
        uint64 scoreE9, uint64 thetaE9, int32 devSignedBps, string calldata evidenceCid
    ) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId) {
        bytes32 coinHash = keccak256(bytes(coin));
        require(_validCoin[coinHash], "coin khong hop le");
        require(horizonH == 1 || horizonH == 6 || horizonH == 24, "horizon phai la 1, 6 hoac 24");
        // RB14: mô hình dự báo theo giờ, predTs phải tròn giờ; đổi vài giây không lách được chống trùng (RB5).
        require(predTs % 1 hours == 0, "predTs phai tron gio");
        require(scoreE9 <= SCORE_SCALE && thetaE9 <= SCORE_SCALE, "diem hoac nguong vuot thang");
        _requireFrozenTheta(coinHash, horizonH, dir, thetaE9);
        require(scoreE9 >= thetaE9, "diem thap hon nguong");
        uint256 cidLength = bytes(evidenceCid).length;
        require(cidLength > 0 && cidLength <= MAX_CID_LENGTH, "evidenceCid khong hop le");
        _requireFrozenAlert(coinHash, predTs, horizonH, dir, scoreE9, thetaE9, devSignedBps);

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
        require(msg.sender != a.publisher, "khong tu xac minh");
        require(block.timestamp >= uint256(a.predTs) + uint256(a.horizonH) * 1 hours, "chua het horizon");

        int32 thr = int32(uint32(DEPEG_THRESHOLD_BPS));
        bool confirmed = (a.dir == Direction.Down) ? (realizedDevBps <= -thr) : (realizedDevBps >= thr);

        a.outcome = confirmed ? Outcome.ConfirmedDepeg : Outcome.NoDepeg;
        a.realizedDevBps = realizedDevBps;
        emit OutcomeAttested(alertId, a.outcome, realizedDevBps);
    }

    /// @dev RB13: publisher không tự chọn ngưỡng; thetaE9 phải đúng ngưỡng của mô hình đóng băng cho ô này.
    ///      Tách khỏi publishAlert để tránh "stack too deep".
    function _requireFrozenTheta(bytes32 coinHash, uint8 horizonH, Direction dir, uint64 thetaE9) private view {
        uint64 frozenTheta = _frozenThetaE9[_cellKey(coinHash, horizonH, dir)];
        require(frozenTheta != 0 && thetaE9 == frozenTheta, "nguong khong khop mo hinh");
    }

    /// @dev RB15: cảnh báo phải là một dòng của mô hình đóng băng. `virtual` chỉ để test thay bằng luật lỏng hơn
    ///      (DepegRegistryTestCells) khi thử các ràng buộc khác; contract deploy không ghi đè hàm này.
    function _requireFrozenAlert(
        bytes32 coinHash, uint64 predTs, uint8 horizonH, Direction dir, uint64 scoreE9, uint64 thetaE9, int32 devSignedBps
    ) internal view virtual {
        require(
            _frozenAlert[_alertKey(coinHash, predTs, horizonH, dir, scoreE9, thetaE9, devSignedBps)],
            "canh bao khong thuoc mo hinh"
        );
    }

    function _alertKey(
        bytes32 coinHash, uint64 predTs, uint8 horizonH, Direction dir, uint64 scoreE9, uint64 thetaE9, int32 devSignedBps
    ) internal pure returns (bytes32) {
        return keccak256(abi.encode(coinHash, predTs, horizonH, dir, scoreE9, thetaE9, devSignedBps));
    }

    function _cellKey(bytes32 coinHash, uint8 horizonH, Direction dir) internal pure returns (bytes32) {
        return keccak256(abi.encode(coinHash, horizonH, dir));
    }

    function getAlert(uint256 alertId) external view returns (Alert memory) {
        Alert storage a = _alerts[alertId];
        require(a.exists, "alert khong ton tai");
        return a;
    }

    function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory) {
        return _byCoin[keccak256(bytes(coin))];
    }

    /// @notice Neo băm của mã nguồn và dữ liệu nghiên cứu đã đóng băng lên chuỗi. PROV2: chỉ một lần, không ghi đè.
    function setProvenance(bytes32 codeTreeSha256, bytes32 xySha256) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(codeTreeSha256 != bytes32(0) && xySha256 != bytes32(0), "provenance rong");
        require(_codeTreeSha256 == bytes32(0), "provenance da dat");
        _codeTreeSha256 = codeTreeSha256;
        _xySha256 = xySha256;
        emit ProvenanceSet(codeTreeSha256, xySha256, msg.sender);
    }

    function getProvenance() external view returns (bytes32, bytes32) {
        return (_codeTreeSha256, _xySha256);
    }

    /// @dev RB12. Áp cho mọi đường cấp role (constructor, grantRole). Cấp lại đúng role đang giữ thì không lỗi
    ///      (super trả false, không phát event). Gọi super để AccessControlEnumerable cập nhật danh sách thành viên.
    function _grantRole(bytes32 role, address account) internal override returns (bool) {
        if (_isExclusive(role) && !hasRole(role, account)) {
            bytes32[3] memory exclusive = [DEFAULT_ADMIN_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE];
            for (uint256 i = 0; i < exclusive.length; i++) {
                if (exclusive[i] != role && hasRole(exclusive[i], account)) {
                    revert ConflictingRole(account, exclusive[i], role);
                }
            }
        }
        return super._grantRole(role, account);
    }

    function _isExclusive(bytes32 role) private pure returns (bool) {
        return role == DEFAULT_ADMIN_ROLE || role == PUBLISHER_ROLE || role == VERIFIER_ROLE;
    }
}
