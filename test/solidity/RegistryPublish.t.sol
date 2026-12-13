// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {RegistryFixture} from "./RegistryFixture.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";

/// @notice publishAlert: RB1, RB2, RB3, RB4, RB5, RB10 và thứ tự kiểm
///         (coin -> horizon -> thang score/theta -> score >= theta -> CID -> trùng).
contract RegistryPublishTest is RegistryFixture {
    event AlertPublished(uint256 indexed alertId, string indexed coin, uint8 horizonH, uint64 scoreE9, uint64 thetaE9, string evidenceCid);

    // --- dữ liệu lưu và event ----------------------------------------------------------------------------

    function test_publish_luu_dung_tung_truong() public {
        uint256 id = _publishValid();
        assertEq(id, 1, "alertId dau tien la 1");
        DepegRegistry.Alert memory a = reg.getAlert(id);
        assertEq(a.coin, COIN);
        assertEq(a.predTs, PRED_TS);
        assertEq(a.horizonH, HORIZON);
        assertEq(uint8(a.dir), uint8(DOWN));
        assertEq(a.scoreE9, SCORE);
        assertEq(a.thetaE9, THETA);
        assertEq(a.devSignedBps, DEV);
        assertEq(a.evidenceCid, CID);
        assertEq(uint8(a.outcome), uint8(DepegRegistry.Outcome.Pending));
        assertEq(a.realizedDevBps, 0);
        assertEq(a.publisher, publisher);
        assertTrue(a.exists);
        uint256[] memory ids = reg.getAlertsByCoin(COIN);
        assertEq(ids.length, 1);
        assertEq(ids[0], 1);
    }

    function test_publish_phat_event_AlertPublished() public {
        vm.expectEmit(true, true, false, true, address(reg));
        emit AlertPublished(1, COIN, HORIZON, SCORE, THETA, CID);
        _publishValid();
    }

    function test_alertId_bat_dau_tu_1_va_tang_dan() public {
        for (uint64 i = 0; i < 5; i++) {
            assertEq(_publishAt(PRED_TS + i * 1 hours, HORIZON, DOWN), uint256(i) + 1);
        }
        assertEq(reg.getAlertsByCoin(COIN).length, 5);
        assertEq(reg.getAlertsByCoin("USDC").length, 0);
    }

    function test_alert_khong_ton_tai_khi_doc() public {
        _expectReason("alert khong ton tai");
        reg.getAlert(0);
        _expectReason("alert khong ton tai");
        reg.getAlert(1);
    }

    // --- RB1: chỉ PUBLISHER --------------------------------------------------------------------------------

    function testFuzz_RB1_chi_publisher_duoc_publish(address caller) public {
        vm.assume(!reg.hasRole(PUBLISHER_ROLE, caller));
        _expectUnauthorized(caller, PUBLISHER_ROLE);
        _publishAs(caller, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
    }

    function test_RB1_admin_va_verifier_khong_publish_duoc() public {
        _expectUnauthorized(admin, PUBLISHER_ROLE);
        _publishAs(admin, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
        _expectUnauthorized(verifier, PUBLISHER_ROLE);
        _publishAs(verifier, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
    }

    // --- RB2: thang điểm và ngưỡng -----------------------------------------------------------------------

    /// Ngưỡng đã cố định theo ô (RB13), nên fuzz điểm với đúng ngưỡng THETA của ô UST 24h Down.
    function testFuzz_RB2_diem(uint64 score) public {
        if (score > SCALE) {
            _expectReason("diem hoac nguong vuot thang");
        } else if (score < THETA) {
            _expectReason("diem thap hon nguong");
        }
        uint256 id = _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, score, THETA, DEV, CID);
        if (score <= SCALE && score >= THETA) {
            DepegRegistry.Alert memory a = reg.getAlert(id);
            assertEq(a.scoreE9, score);
            assertEq(a.thetaE9, THETA);
        }
    }

    /// Ngưỡng khai khác ngưỡng của ô: vượt thang thì lỗi thang, còn lại là lỗi không khớp mô hình (RB13).
    function testFuzz_RB2_RB13_nguong(uint64 theta) public {
        if (theta > SCALE) {
            _expectReason("diem hoac nguong vuot thang");
        } else if (theta != THETA) {
            _expectReason("nguong khong khop mo hinh");
        }
        uint256 id = _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, SCORE, theta, DEV, CID);
        if (theta == THETA) assertEq(reg.getAlert(id).thetaE9, THETA);
    }

    function test_RB2_bien() public {
        _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, SCALE, THETA, DEV, CID);                // điểm đúng bằng thang
        _publishAs(publisher, COIN, PRED_TS + 1 hours, HORIZON, DOWN, THETA, THETA, DEV, CID);      // score == theta
        _expectReason("diem hoac nguong vuot thang");
        _publishAs(publisher, COIN, PRED_TS + 3 hours, HORIZON, DOWN, SCALE + 1, THETA, DEV, CID);
        _expectReason("diem hoac nguong vuot thang");
        _publishAs(publisher, COIN, PRED_TS + 3 hours, HORIZON, DOWN, SCALE, SCALE + 1, DEV, CID);
        _expectReason("diem thap hon nguong");
        _publishAs(publisher, COIN, PRED_TS + 3 hours, HORIZON, DOWN, THETA - 1, THETA, DEV, CID);
    }

    // --- RB3: horizon --------------------------------------------------------------------------------------

    function testFuzz_RB3_horizon(uint8 h) public {
        bool ok = h == 1 || h == 6 || h == 24;
        if (!ok) _expectReason("horizon phai la 1, 6 hoac 24");
        uint256 id = _publishAt(PRED_TS, h, DOWN);
        if (ok) assertEq(reg.getAlert(id).horizonH, h);
    }

    // --- RB4: coin -----------------------------------------------------------------------------------------

    function test_RB4_nam_coin_hop_le() public {
        // Cả 5 coin đều qua bước kiểm coin. Chỉ UST và USDC có ngưỡng của mô hình (RB13),
        // 3 coin còn lại dừng ở bước kiểm ngưỡng chứ không phải "coin khong hop le".
        string[5] memory coins = ["DAI", "USDC", "USDT", "USDe", "UST"];
        for (uint256 i = 0; i < coins.length; i++) {
            uint64 theta = _thetaFor(coins[i], HORIZON, DOWN);
            if (theta == 0) {
                _expectReason("nguong khong khop mo hinh");
                _publishAs(publisher, coins[i], PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
                assertEq(reg.getAlertsByCoin(coins[i]).length, 0);
            } else {
                uint256 id = _publishAs(publisher, coins[i], PRED_TS, HORIZON, DOWN, SCORE, theta, DEV, CID);
                assertEq(reg.getAlert(id).coin, coins[i]);
                assertEq(reg.getAlertsByCoin(coins[i]).length, 1);
            }
        }
    }

    function test_RB4_coin_sai_chinh_ta_va_hoa_thuong() public {
        string[8] memory bad = ["ABC", "usdc", "dai", "USDE", "UST ", " UST", "", "BTC"];
        for (uint256 i = 0; i < bad.length; i++) {
            _expectReason("coin khong hop le");
            _publishAs(publisher, bad[i], PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
        }
    }

    function testFuzz_RB4_coin_ngau_nhien_bi_tu_choi(string memory coin) public {
        vm.assume(!_isValidCoin(coin));
        _expectReason("coin khong hop le");
        _publishAs(publisher, coin, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, CID);
    }

    // --- RB10: evidenceCid -----------------------------------------------------------------------------------

    function test_RB10_hang_so_MAX_CID_LENGTH() public view {
        assertEq(reg.MAX_CID_LENGTH(), 100);
    }

    function testFuzz_RB10_do_dai_cid(uint8 len) public {
        string memory cid = _repeat("b", len);
        bool ok = len >= 1 && len <= 100;
        if (!ok) _expectReason("evidenceCid khong hop le");
        uint256 id = _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, cid);
        if (ok) assertEq(reg.getAlert(id).evidenceCid, cid);
    }

    function test_RB10_cid_loi_khong_chiem_khoa_chong_trung() public {
        _expectReason("evidenceCid khong hop le");
        _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, "");
        assertEq(_publishValid(), 1, "sau khi sua CID van publish duoc dung khoa do");
    }

    // --- RB5: chống trùng (coin, predTs, horizonH, dir) --------------------------------------------------------

    function testFuzz_RB5_trung_khoa_bi_chan(uint64 predTs, uint8 hSel, bool up) public {
        uint8 h = _horizonFrom(hSel);
        DepegRegistry.Direction dir = up ? UP : DOWN;
        predTs = (predTs / 1 hours) * 1 hours; // RB14
        uint256 id = _publishAt(predTs, h, dir);
        _expectReason("canh bao da ton tai");
        _publishAt(predTs, h, dir);
        assertEq(reg.getAlertsByCoin(COIN).length, 1);
        assertEq(reg.getAlert(id).predTs, predTs);
    }

    function test_RB5_doi_mot_thanh_phan_khoa_thi_khong_trung() public {
        _publishValid();
        _publishAt(PRED_TS + 1 hours, HORIZON, DOWN);                                         // đổi predTs (giờ khác)
        _publishAt(PRED_TS, 6, DOWN);                                                         // đổi horizon
        _publishAt(PRED_TS, HORIZON, UP);                                                     // đổi hướng
        _publishAs(publisher, "USDC", PRED_TS, HORIZON, DOWN, SCORE, 29_810, DEV, CID);       // đổi coin
        assertEq(reg.getAlertsByCoin(COIN).length, 4);
    }

    function test_RB5_truong_ngoai_khoa_khong_lam_khac_khoa() public {
        _publishValid();
        _expectReason("canh bao da ton tai");
        _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, 9_999_999, THETA, 0, "bafy-khac");
    }

    // --- thứ tự kiểm --------------------------------------------------------------------------------------------

    function test_thu_tu_kiem_coin_truoc_horizon() public {
        _expectReason("coin khong hop le");
        _publishAs(publisher, "BTC", PRED_TS, 12, DOWN, SCORE, THETA, DEV, CID);
    }

    function test_thu_tu_kiem_horizon_truoc_diem() public {
        _expectReason("horizon phai la 1, 6 hoac 24");
        _publishAs(publisher, COIN, PRED_TS, 12, DOWN, SCALE + 1, 0, DEV, CID);
    }

    function test_thu_tu_kiem_diem_truoc_cid() public {
        _expectReason("diem thap hon nguong");
        _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, 1, THETA, DEV, "");
    }

    function test_thu_tu_kiem_horizon_truoc_predTs() public {
        _expectReason("horizon phai la 1, 6 hoac 24");
        _publishAs(publisher, COIN, PRED_TS + 1, 12, DOWN, SCORE, THETA, DEV, CID);
    }

    function test_thu_tu_kiem_predTs_truoc_thang_diem() public {
        _expectReason("predTs phai tron gio");
        _publishAs(publisher, COIN, PRED_TS + 1, HORIZON, DOWN, SCALE + 1, SCALE + 1, DEV, CID);
    }

    function test_thu_tu_kiem_thang_truoc_nguong_mo_hinh() public {
        _expectReason("diem hoac nguong vuot thang");
        _publishAs(publisher, "DAI", PRED_TS, HORIZON, DOWN, SCALE + 1, 1, DEV, CID);
    }

    function test_thu_tu_kiem_nguong_mo_hinh_truoc_diem() public {
        _expectReason("nguong khong khop mo hinh");
        _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, 1, 2, DEV, "");
    }

    function test_thu_tu_kiem_cid_truoc_trung() public {
        _publishValid();
        _expectReason("evidenceCid khong hop le");
        _publishAs(publisher, COIN, PRED_TS, HORIZON, DOWN, SCORE, THETA, DEV, "");
    }

    function test_thu_tu_kiem_role_truoc_moi_rang_buoc() public {
        _expectUnauthorized(stranger, PUBLISHER_ROLE);
        _publishAs(stranger, "BTC", PRED_TS, 12, DOWN, SCALE + 1, 0, DEV, "");
    }
}
