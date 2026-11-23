// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title MockDepegRegistry — CHỈ DÙNG TRONG TEST CỦA T3 (tests/test_web3_client.py)
/// @notice KHÔNG phải contract thật. Contract thật là contracts/DepegRegistry.sol (T1).
///         Bản giả này chỉ làm đúng CHỮ KÝ §3.1 của KE_HOACH_CHOT để T3 kiểm phần
///         Python (send_tx, call, routes) khi T1 chưa xuất ABI. Không dùng OpenZeppelin
///         để test chạy không cần node_modules. Khi có ABI thật thì test vẫn giữ để
///         kiểm lớp Python độc lập với logic contract.
contract MockDepegRegistry {
    bytes32 public constant DEFAULT_ADMIN_ROLE = 0x00;
    bytes32 public constant PUBLISHER_ROLE = keccak256("PUBLISHER_ROLE");
    bytes32 public constant VERIFIER_ROLE  = keccak256("VERIFIER_ROLE");
    uint16  public constant DEPEG_THRESHOLD_BPS = 100;
    uint64  public constant SCORE_SCALE = 1e9;

    enum Direction { Down, Up }
    enum Outcome   { Pending, ConfirmedDepeg, NoDepeg }

    struct Alert {
        string    coin;
        uint64    predTs;
        uint8     horizonH;
        Direction dir;
        uint64    scoreE9;
        uint64    thetaE9;
        int32     devSignedBps;
        string    evidenceCid;
        Outcome   outcome;
        int32     realizedDevBps;
        address   publisher;
        bool      exists;
    }

    event AlertPublished(uint256 indexed alertId, string indexed coin, uint8 horizonH, uint64 scoreE9, uint64 thetaE9, string evidenceCid);
    event OutcomeAttested(uint256 indexed alertId, Outcome outcome, int32 realizedDevBps);

    mapping(bytes32 => mapping(address => bool)) private _roles;
    mapping(bytes32 => bool) private _seen;
    mapping(bytes32 => bool) private _coinOk;
    mapping(bytes32 => uint256[]) private _byCoin;
    Alert[] private _alerts;
    bytes32 private _codeTree;
    bytes32 private _xy;

    constructor() {
        _roles[DEFAULT_ADMIN_ROLE][msg.sender] = true;
        string[5] memory coins = ["DAI", "USDC", "USDT", "USDe", "UST"];
        for (uint i = 0; i < 5; i++) _coinOk[keccak256(bytes(coins[i]))] = true;
    }

    modifier onlyRole(bytes32 role) {
        require(_roles[role][msg.sender], "AccessControl: missing role");
        _;
    }

    function hasRole(bytes32 role, address account) external view returns (bool) { return _roles[role][account]; }
    function grantRole(bytes32 role, address account) external onlyRole(DEFAULT_ADMIN_ROLE) { _roles[role][account] = true; }

    function publishAlert(
        string calldata coin, uint64 predTs, uint8 horizonH, Direction dir,
        uint64 scoreE9, uint64 thetaE9, int32 devSignedBps, string calldata evidenceCid
    ) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId) {
        require(scoreE9 <= SCORE_SCALE && thetaE9 <= SCORE_SCALE && scoreE9 >= thetaE9, "score/theta khong hop le");
        require(horizonH == 1 || horizonH == 6 || horizonH == 24, "horizon khong hop le");
        bytes32 c = keccak256(bytes(coin));
        require(_coinOk[c], "coin khong hop le");
        bytes32 k = keccak256(abi.encode(coin, predTs, horizonH, dir));
        require(!_seen[k], "canh bao da ton tai");
        _seen[k] = true;
        alertId = _alerts.length;
        // Gán từng trường qua storage thay vì Alert(...) 12 tham số -> tránh "Stack too deep"
        Alert storage a = _alerts.push();
        a.coin = coin; a.predTs = predTs; a.horizonH = horizonH; a.dir = dir;
        a.scoreE9 = scoreE9; a.thetaE9 = thetaE9; a.devSignedBps = devSignedBps;
        a.evidenceCid = evidenceCid; a.publisher = msg.sender; a.exists = true;
        _byCoin[c].push(alertId);
        emit AlertPublished(alertId, coin, horizonH, scoreE9, thetaE9, evidenceCid);
    }

    function attestOutcome(uint256 alertId, int32 realizedDevBps) external onlyRole(VERIFIER_ROLE) {
        require(alertId < _alerts.length, "alert khong ton tai");
        Alert storage a = _alerts[alertId];
        require(a.outcome == Outcome.Pending, "da xac minh");
        require(block.timestamp >= uint256(a.predTs) + uint256(a.horizonH) * 1 hours, "chua het horizon");
        int32 t = int32(uint32(DEPEG_THRESHOLD_BPS));
        a.outcome = (a.dir == Direction.Down)
            ? (realizedDevBps <= -t ? Outcome.ConfirmedDepeg : Outcome.NoDepeg)
            : (realizedDevBps >=  t ? Outcome.ConfirmedDepeg : Outcome.NoDepeg);
        a.realizedDevBps = realizedDevBps;
        emit OutcomeAttested(alertId, a.outcome, realizedDevBps);
    }

    function getAlert(uint256 alertId) external view returns (Alert memory) {
        require(alertId < _alerts.length, "alert khong ton tai");
        return _alerts[alertId];
    }

    function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory) {
        return _byCoin[keccak256(bytes(coin))];
    }

    function setProvenance(bytes32 codeTreeSha256, bytes32 xySha256) external onlyRole(DEFAULT_ADMIN_ROLE) {
        _codeTree = codeTreeSha256;
        _xy = xySha256;
    }

    function getProvenance() external view returns (bytes32, bytes32) { return (_codeTree, _xy); }
}
