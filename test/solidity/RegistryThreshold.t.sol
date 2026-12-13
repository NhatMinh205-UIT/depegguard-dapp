// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";

/// @notice RB13 (ngưỡng cố định theo mô hình đóng băng) và RB14 (predTs tròn giờ) trên DepegRegistry THẬT,
///         không có ô ngưỡng nào thêm cho test.
contract RegistryThresholdTest is Test {
    DepegRegistry internal reg;
    address internal publisher = makeAddr("publisher");

    uint64 internal constant SCALE = 1e9;
    uint64 internal constant PRED_TS = 1652022000; // tròn giờ (08/05/2022 15:00 UTC)
    uint64 internal constant SCORE = 4_027_313;
    DepegRegistry.Direction internal constant DOWN = DepegRegistry.Direction.Down;
    DepegRegistry.Direction internal constant UP = DepegRegistry.Direction.Up;

    function setUp() public {
        vm.warp(1_700_000_000);
        reg = new DepegRegistry();
        reg.grantRole(reg.PUBLISHER_ROLE(), publisher);
    }

    function _pub(string memory coin, uint64 predTs, uint8 h, DepegRegistry.Direction dir, uint64 score, uint64 theta)
        internal returns (uint256)
    {
        return _pubDev(coin, predTs, h, dir, score, theta, -24);
    }

    function _pubDev(
        string memory coin, uint64 predTs, uint8 h, DepegRegistry.Direction dir, uint64 score, uint64 theta, int32 dev
    ) internal returns (uint256) {
        vm.prank(publisher);
        return reg.publishAlert(coin, predTs, h, dir, score, theta, dev, "bafy-test");
    }

    // --- RB13 ---------------------------------------------------------------------------------------------

    /// Đúng 4 ô của mô hình đóng băng (khớp cột thetaE9 trong sample_data/alerts.json).
    function test_RB13_bon_o_cua_mo_hinh_cong_bo_duoc() public {
        // Mỗi ô một dòng thật (RB15 chỉ nhận dòng của mô hình): localId 0, 7, 5, 12.
        assertEq(reg.getAlert(_pubDev("UST", PRED_TS, 24, DOWN, SCORE, 15_256, -24)).thetaE9, 15_256);
        assertEq(reg.getAlert(_pubDev("UST", PRED_TS, 6, DOWN, 70_598, 33_521, -24)).thetaE9, 33_521);
        assertEq(reg.getAlert(_pubDev("USDC", 1678489200, 24, DOWN, 7_512_500, 29_810, -67)).thetaE9, 29_810);
        assertEq(reg.getAlert(_pubDev("USDC", 1678489200, 6, DOWN, 3_203_788, 16_988, -67)).thetaE9, 16_988);
    }

    /// Lỗ hổng cũ: khai ngưỡng 0 thì điểm nào cũng "vượt ngưỡng". Giờ bị chặn.
    function test_RB13_khai_nguong_0_khong_lach_duoc() public {
        vm.expectRevert(bytes("nguong khong khop mo hinh"));
        _pub("UST", PRED_TS, 24, DOWN, 0, 0);
    }

    function test_RB13_nguong_lech_1_don_vi_bi_chan() public {
        vm.expectRevert(bytes("nguong khong khop mo hinh"));
        _pub("UST", PRED_TS, 24, DOWN, SCORE, 15_255);
        vm.expectRevert(bytes("nguong khong khop mo hinh"));
        _pub("UST", PRED_TS, 24, DOWN, SCORE, 15_257);
    }

    /// Ngưỡng của ô này không dùng cho ô khác.
    function test_RB13_dung_nguong_cua_o_khac_bi_chan() public {
        vm.expectRevert(bytes("nguong khong khop mo hinh"));
        _pub("UST", PRED_TS, 6, DOWN, SCORE, 15_256);   // ngưỡng của UST 24h
        vm.expectRevert(bytes("nguong khong khop mo hinh"));
        _pub("USDC", PRED_TS, 24, DOWN, SCORE, 15_256); // ngưỡng của UST 24h
    }

    /// Ô mà mô hình đóng băng không có ngưỡng thì không công bố được, khai ngưỡng gì cũng vậy.
    function testFuzz_RB13_o_ngoai_mo_hinh_bi_chan(uint8 coinSel, uint8 hSel, bool up, uint64 theta) public {
        string[5] memory coins = ["DAI", "USDC", "USDT", "USDe", "UST"];
        uint8[3] memory hs = [uint8(1), 6, 24];
        string memory coin = coins[coinSel % 5];
        uint8 h = hs[hSel % 3];
        bytes32 c = keccak256(bytes(coin));
        bool inModel = !up && h != 1 && (c == keccak256("UST") || c == keccak256("USDC"));
        vm.assume(!inModel);
        theta = uint64(bound(theta, 0, SCALE));
        vm.expectRevert(bytes("nguong khong khop mo hinh"));
        _pub(coin, PRED_TS, h, up ? UP : DOWN, SCALE, theta);
    }

    // --- RB14 ---------------------------------------------------------------------------------------------

    function testFuzz_RB14_predTs_khong_tron_gio_bi_chan(uint64 predTs) public {
        vm.assume(predTs % 1 hours != 0);
        vm.expectRevert(bytes("predTs phai tron gio"));
        _pub("UST", predTs, 24, DOWN, SCORE, 15_256);
    }

    /// Lỗ hổng cũ: đổi predTs 1 giây là công bố lại được cùng một dự báo. Giờ bị chặn.
    function test_RB14_doi_1_giay_khong_cong_bo_lai_duoc() public {
        _pub("UST", PRED_TS, 24, DOWN, SCORE, 15_256);
        vm.expectRevert(bytes("predTs phai tron gio"));
        _pub("UST", PRED_TS + 1, 24, DOWN, SCORE, 15_256);
        vm.expectRevert(bytes("predTs phai tron gio"));
        _pub("UST", PRED_TS + 3599, 24, DOWN, SCORE, 15_256);
        vm.expectRevert(bytes("canh bao da ton tai"));
        _pub("UST", PRED_TS, 24, DOWN, SCORE, 15_256);
        // Giờ khác là dự báo khác: dòng localId 1 (12 giờ sau) vẫn công bố được.
        assertEq(_pubDev("UST", 1652065200, 24, DOWN, 206_683, 15_256, -49), 2, "gio khac la du bao khac");
    }

    /// Cả 14 dòng của sample_data/alerts.json đều tròn giờ và đúng ngưỡng, nên demo vẫn chạy.
    function test_RB13_RB14_mot_dong_moi_o_trong_alerts_json() public {
        _pubDev("UST", 1652022000, 24, DOWN, 4_027_313, 15_256, -24);  // localId 0
        _pubDev("USDC", 1678489200, 24, DOWN, 7_512_500, 29_810, -67); // localId 5
        _pubDev("UST", 1652022000, 6, DOWN, 70_598, 33_521, -24);      // localId 7
        _pubDev("USDC", 1678489200, 6, DOWN, 3_203_788, 16_988, -67);  // localId 12
        assertEq(reg.getAlertsByCoin("UST").length, 2);
        assertEq(reg.getAlertsByCoin("USDC").length, 2);
    }
}
