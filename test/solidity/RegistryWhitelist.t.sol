// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";

/// @notice RB15: danh sách trắng 14 dòng cảnh báo của mô hình đóng băng, kiểm trên DepegRegistry THẬT.
///         Dữ liệu dưới đây chép từ sample_data/alerts.json (viết độc lập với constructor của contract).
contract RegistryWhitelistTest is Test {
    DepegRegistry internal reg;
    address internal publisher = makeAddr("publisher");
    address internal verifier = makeAddr("verifier");
    DepegRegistry.Direction internal constant DOWN = DepegRegistry.Direction.Down;
    uint64 internal constant SCALE = 1e9;

    // Dòng localId 0: UST, 24h, Down.
    uint64 internal constant P0 = 1652022000;
    uint64 internal constant S0 = 4_027_313;
    uint64 internal constant T0 = 15_256;
    int32 internal constant D0 = -24;

    function setUp() public {
        vm.warp(1_700_000_000);
        reg = new DepegRegistry();
        reg.grantRole(reg.PUBLISHER_ROLE(), publisher);
        reg.grantRole(reg.VERIFIER_ROLE(), verifier);
    }

    function _pub(string memory coin, uint64 predTs, uint8 h, uint64 score, uint64 theta, int32 dev, string memory cid)
        internal returns (uint256)
    {
        vm.prank(publisher);
        return reg.publishAlert(coin, predTs, h, DOWN, score, theta, dev, cid);
    }

    function _expectNotInModel() internal {
        vm.expectRevert(bytes("canh bao khong thuoc mo hinh"));
    }

    /// Cả 14 dòng công bố được, xác minh bằng realizedDevBps có sẵn thì khớp expectedOutcome.
    function test_RB15_ca_14_dong_cong_bo_va_cham_dung() public {
        string[14] memory coin = [string("UST"), "UST", "UST", "UST", "UST", "USDC", "USDC", "UST", "UST", "UST", "UST", "UST", "USDC", "USDC"];
        uint64[14] memory predTs = [uint64(1652022000), 1652065200, 1652086800, 1652097600, 1652104800, 1678489200, 1678496400, 1652022000, 1652065200, 1652086800, 1652097600, 1652104800, 1678489200, 1678496400];
        uint8[14] memory horizonH = [uint8(24), 24, 24, 24, 24, 24, 24, 6, 6, 6, 6, 6, 6, 6];
        uint64[14] memory scoreE9 = [uint64(4027313), 206683, 275424, 327195, 519434, 7512500, 14905040, 70598, 34337, 122616, 503056, 373588, 3203788, 6724048];
        uint64[14] memory thetaE9 = [uint64(15256), 15256, 15256, 15256, 15256, 29810, 29810, 33521, 33521, 33521, 33521, 33521, 16988, 16988];
        int32[14] memory devSignedBps = [int32(-24), -49, -55, -55, -97, -67, -56, -24, -49, -55, -55, -97, -67, -56];
        int32[14] memory realizedDevBps = [int32(-104), -2501, -2531, -2531, -2531, -990, -990, -51, -55, -104, -203, -520, -850, -857];
        bool[14] memory confirmed = [true, true, true, true, true, true, true, false, false, true, true, true, true, true];
        for (uint256 i = 0; i < 14; i++) {
            uint256 id = _pub(coin[i], predTs[i], horizonH[i], scoreE9[i], thetaE9[i], devSignedBps[i], "bafy-test");
            assertEq(id, i + 1);
            vm.prank(verifier);
            reg.attestOutcome(id, realizedDevBps[i]);
            assertEq(reg.getAlert(id).outcome == DepegRegistry.Outcome.ConfirmedDepeg, confirmed[i]);
        }
        assertEq(reg.getAlertsByCoin("UST").length, 10);
        assertEq(reg.getAlertsByCoin("USDC").length, 4);
    }

    /// Kịch bản gian lận: biết UST đã sập rồi mới bịa một cảnh báo "dự báo" có điểm rất cao.
    /// Các trường đều qua luật cũ (coin, horizon, tròn giờ, đúng ngưỡng, điểm >= ngưỡng) nhưng không phải dòng của mô hình.
    function test_RB15_bia_canh_bao_sau_khi_biet_ket_qua_bi_chan() public {
        _expectNotInModel();
        _pub("UST", 1652108400, 24, 999_999_999, T0, -500, "bafy-bia");
    }

    function test_RB15_nang_diem_cua_dong_that_bi_chan() public {
        _expectNotInModel();
        _pub("UST", P0, 24, S0 + 1, T0, D0, "bafy-test");
        _expectNotInModel();
        _pub("UST", P0, 24, SCALE, T0, D0, "bafy-test");
    }

    function testFuzz_RB15_doi_diem_bi_chan(uint64 score) public {
        score = uint64(bound(score, T0, SCALE));
        vm.assume(score != S0);
        _expectNotInModel();
        _pub("UST", P0, 24, score, T0, D0, "bafy-test");
    }

    function testFuzz_RB15_doi_do_lech_bi_chan(int32 dev) public {
        vm.assume(dev != D0);
        _expectNotInModel();
        _pub("UST", P0, 24, S0, T0, dev, "bafy-test");
    }

    /// Dời predTs sang giờ khác không có trong mô hình (giữ nguyên các trường còn lại).
    function testFuzz_RB15_doi_gio_bi_chan(uint32 hoursShift) public {
        uint64 predTs = P0 + uint64(bound(hoursShift, 1, 100_000)) * 1 hours;
        _expectNotInModel();
        _pub("UST", predTs, 24, S0, T0, D0, "bafy-test");
    }

    /// Ghép trường của hai dòng thật: predTs của dòng 1, điểm và độ lệch của dòng 0.
    function test_RB15_ghep_truong_cua_hai_dong_that_bi_chan() public {
        _expectNotInModel();
        _pub("UST", 1652065200, 24, S0, T0, D0, "bafy-test");
    }

    /// Đúng ô 6h nhưng dùng điểm của dòng 24h: ngưỡng đúng, dòng sai.
    function test_RB15_dung_o_khac_cua_cung_thoi_diem_bi_chan() public {
        _expectNotInModel();
        _pub("UST", P0, 6, S0, 33_521, D0, "bafy-test");
    }

    /// CID không thuộc khoá: cùng một dòng, CID nào cũng được (CID sinh lúc mã hoá bằng chứng).
    function testFuzz_RB15_cid_tuy_y_van_cong_bo_duoc(uint8 len) public {
        len = uint8(bound(len, 1, 100));
        bytes memory b = new bytes(len);
        for (uint256 i = 0; i < len; i++) b[i] = "c";
        assertEq(_pub("UST", P0, 24, S0, T0, D0, string(b)), 1);
    }

    function test_RB15_dong_that_van_khong_cong_bo_hai_lan() public {
        _pub("UST", P0, 24, S0, T0, D0, "bafy-test");
        vm.expectRevert(bytes("canh bao da ton tai"));
        _pub("UST", P0, 24, S0, T0, D0, "bafy-khac");
    }

    /// Thứ tự kiểm: CID kiểm trước danh sách trắng, danh sách trắng kiểm trước chống trùng.
    function test_thu_tu_kiem_cid_truoc_danh_sach_trang() public {
        vm.expectRevert(bytes("evidenceCid khong hop le"));
        _pub("UST", 1652108400, 24, 999_999_999, T0, -500, "");
    }

    function test_thu_tu_kiem_diem_truoc_danh_sach_trang() public {
        vm.expectRevert(bytes("diem thap hon nguong"));
        _pub("UST", 1652108400, 24, T0 - 1, T0, -500, "bafy-test");
    }
}
