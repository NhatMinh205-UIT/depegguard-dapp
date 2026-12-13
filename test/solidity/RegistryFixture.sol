// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";

/// @notice Registry thật + các ô ngưỡng CHỈ DÙNG TRONG TEST (RB13), không áp danh sách trắng (RB15).
/// @dev Mô hình đóng băng chỉ có 4 ô (UST/USDC × 6h/24h × Down). Để vẫn phủ được nhánh Up của attestOutcome
///      và horizon 1h, test thêm vài ô giả cho UST. Logic kiểm tra giữ nguyên của DepegRegistry.
///      Test RB13 trên contract thật (không có các ô này) nằm ở RegistryThreshold.t.sol.
contract DepegRegistryTestCells is DepegRegistry {
    uint64 internal constant TEST_ONLY_THETA = 10_000;

    constructor() {
        _frozenThetaE9[_cellKey(keccak256("UST"), 1, Direction.Down)] = TEST_ONLY_THETA;
        _frozenThetaE9[_cellKey(keccak256("UST"), 1, Direction.Up)] = TEST_ONLY_THETA;
        _frozenThetaE9[_cellKey(keccak256("UST"), 6, Direction.Up)] = TEST_ONLY_THETA;
        _frozenThetaE9[_cellKey(keccak256("UST"), 24, Direction.Up)] = TEST_ONLY_THETA;
    }

    /// Bỏ qua danh sách trắng RB15 để test các ràng buộc khác với cảnh báo tự dựng.
    /// RB15 được kiểm trên DepegRegistry thật ở RegistryWhitelist.t.sol.
    function _requireFrozenAlert(bytes32, uint64, uint8, Direction, uint64, uint64, int32) internal pure override {}
}

/// @notice Fixture dùng chung cho test Solidity của DepegRegistry v2 (G1-a, docs/KE_HOACH_CHOT_2026-11-14.md §G.1).
/// @dev Mỗi test (và mỗi lượt fuzz) bắt đầu lại từ trạng thái sau setUp().
///      Ba ví admin / publisher / verifier tách riêng (RB12). Thời gian chuỗi đặt sau năm 2022 để dữ liệu replay
///      (predTs của Terra/SVB) đã hết horizon, giống demo.
abstract contract RegistryFixture is Test {
    DepegRegistry internal reg;

    address internal admin = makeAddr("admin");
    address internal publisher = makeAddr("publisher");
    address internal verifier = makeAddr("verifier");
    address internal stranger = makeAddr("stranger");

    bytes32 internal constant ADMIN_ROLE = 0x00;
    bytes32 internal PUBLISHER_ROLE;
    bytes32 internal VERIFIER_ROLE;

    uint64 internal constant SCALE = 1e9;
    uint256 internal constant NOW = 1_700_000_000; // 14/11/2023, sau mọi predTs của dữ liệu replay

    // Cảnh báo hợp lệ mẫu = dòng localId 0 của sample_data/alerts.json (UST, 24h, Down).
    string internal constant COIN = "UST";
    uint64 internal constant PRED_TS = 1652022000;
    uint8 internal constant HORIZON = 24;
    uint64 internal constant SCORE = 4_027_313;
    uint64 internal constant THETA = 15_256;
    int32 internal constant DEV = -24;
    string internal constant CID = "bafy-test";

    DepegRegistry.Direction internal constant DOWN = DepegRegistry.Direction.Down;
    DepegRegistry.Direction internal constant UP = DepegRegistry.Direction.Up;

    function setUp() public virtual {
        vm.warp(NOW);
        vm.prank(admin);
        reg = new DepegRegistryTestCells();
        PUBLISHER_ROLE = reg.PUBLISHER_ROLE();
        VERIFIER_ROLE = reg.VERIFIER_ROLE();
        vm.startPrank(admin);
        reg.grantRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, verifier);
        vm.stopPrank();
    }

    // --- tiện ích ---------------------------------------------------------------------------------------

    function _publishAs(
        address who, string memory coin, uint64 predTs, uint8 horizonH, DepegRegistry.Direction dir,
        uint64 score, uint64 theta, int32 dev, string memory cid
    ) internal returns (uint256) {
        vm.prank(who);
        return reg.publishAlert(coin, predTs, horizonH, dir, score, theta, dev, cid);
    }

    function _publishValid() internal returns (uint256) {
        return _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
    }

    function _publishAt(uint64 predTs, uint8 horizonH, DepegRegistry.Direction dir) internal returns (uint256) {
        return _publishAs(publisher, COIN, predTs, horizonH, dir, SCORE, _thetaFor(COIN, horizonH, dir), DEV, CID);
    }

    /// Ngưỡng đúng cho một ô (RB13): 4 ô của mô hình đóng băng (viết lại độc lập với contract)
    /// cộng các ô chỉ có trong DepegRegistryTestCells. Ô không có thì trả 0.
    function _thetaFor(string memory coin, uint8 h, DepegRegistry.Direction dir) internal pure returns (uint64) {
        bytes32 c = keccak256(bytes(coin));
        if (dir == DepegRegistry.Direction.Down) {
            if (c == keccak256("UST") && h == 24) return 15_256;
            if (c == keccak256("UST") && h == 6) return 33_521;
            if (c == keccak256("USDC") && h == 24) return 29_810;
            if (c == keccak256("USDC") && h == 6) return 16_988;
        }
        if (c == keccak256("UST") && (h == 1 || h == 6 || h == 24)) return 10_000; // ô chỉ có trong test
        return 0;
    }

    function _attestAs(address who, uint256 alertId, int32 realized) internal {
        vm.prank(who);
        reg.attestOutcome(alertId, realized);
    }

    function _expectUnauthorized(address who, bytes32 role) internal {
        vm.expectRevert(abi.encodeWithSelector(IAccessControl.AccessControlUnauthorizedAccount.selector, who, role));
    }

    function _expectReason(string memory reason) internal {
        vm.expectRevert(bytes(reason));
    }

    function _horizonFrom(uint8 sel) internal pure returns (uint8) {
        uint8[3] memory hs = [uint8(1), 6, 24];
        return hs[sel % 3];
    }

    function _repeat(bytes1 ch, uint256 n) internal pure returns (string memory) {
        bytes memory b = new bytes(n);
        for (uint256 i = 0; i < n; i++) b[i] = ch;
        return string(b);
    }

    function _isValidCoin(string memory coin) internal pure returns (bool) {
        bytes32 h = keccak256(bytes(coin));
        return h == keccak256("DAI") || h == keccak256("USDC") || h == keccak256("USDT") || h == keccak256("USDe")
            || h == keccak256("UST");
    }

    /// Kết quả mong đợi theo định nghĩa nhãn R_n1_1pct (RB11), viết độc lập với contract.
    function _expectedOutcome(DepegRegistry.Direction dir, int32 realized) internal pure returns (DepegRegistry.Outcome) {
        bool confirmed = dir == DepegRegistry.Direction.Down ? realized <= -100 : realized >= 100;
        return confirmed ? DepegRegistry.Outcome.ConfirmedDepeg : DepegRegistry.Outcome.NoDepeg;
    }
}
