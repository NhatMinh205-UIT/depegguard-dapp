// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/access/AccessControl.sol";

/// @title DepegRegistry — sổ cảnh báo depeg hai pha (publishAlert -> attestOutcome)
/// @notice KHUNG GIAO DIỆN (T1 - Minh). Chữ ký hàm/struct/event bên dưới đã ĐÓNG BĂNG theo
///         docs/KE_HOACH_CHOT_2026-11-14.md §3.1. Thân hàm còn `revert("TODO")` — T1 điền logic
///         và 6 ràng buộc sau, KHÔNG đổi chữ ký. Muốn đổi chữ ký phải báo cả nhóm, vì T3/T4 đang dùng ABI.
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

    constructor() {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
    }

    // TODO(T1): 6 ràng buộc ở KE_HOACH §3.1 (role, score<=scale&&score>=theta, horizon, coin, chống trùng).
    function publishAlert(
        string calldata coin, uint64 predTs, uint8 horizonH, Direction dir,
        uint64 scoreE9, uint64 thetaE9, int32 devSignedBps, string calldata evidenceCid
    ) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId) {
        coin; predTs; horizonH; dir; scoreE9; thetaE9; devSignedBps; evidenceCid;
        revert("TODO");
    }

    // TODO(T1): block.timestamp >= predTs + horizonH*1 hours; chấm ConfirmedDepeg/NoDepeg theo ngưỡng 100 bps.
    function attestOutcome(uint256 alertId, int32 realizedDevBps) external onlyRole(VERIFIER_ROLE) {
        alertId; realizedDevBps;
        revert("TODO");
    }

    function getAlert(uint256 alertId) external view returns (Alert memory) {
        alertId;
        revert("TODO");
    }

    function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory) {
        coin;
        revert("TODO");
    }

    function setProvenance(bytes32 codeTreeSha256, bytes32 xySha256) external onlyRole(DEFAULT_ADMIN_ROLE) {
        codeTreeSha256; xySha256;
        revert("TODO");
    }

    function getProvenance() external view returns (bytes32, bytes32) {
        revert("TODO");
    }
}
