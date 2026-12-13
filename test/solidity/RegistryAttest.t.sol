// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {RegistryFixture} from "./RegistryFixture.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";

/// @notice attestOutcome: RB1, RB6, RB7, RB8, RB9, RB11 và thứ tự kiểm
///         (role -> tồn tại -> chưa xác minh -> không tự xác minh -> hết horizon).
contract RegistryAttestTest is RegistryFixture {
    event OutcomeAttested(uint256 indexed alertId, DepegRegistry.Outcome outcome, int32 realizedDevBps);

    // --- RB1: chỉ VERIFIER --------------------------------------------------------------------------------

    function testFuzz_RB1_chi_verifier_duoc_xac_minh(address caller) public {
        vm.assume(!reg.hasRole(VERIFIER_ROLE, caller));
        uint256 id = _publishValid();
        _expectUnauthorized(caller, VERIFIER_ROLE);
        _attestAs(caller, id, -150);
    }

    // --- RB8: cảnh báo phải tồn tại ------------------------------------------------------------------------

    function testFuzz_RB8_canh_bao_khong_ton_tai(uint256 id) public {
        _publishValid(); // chỉ có alertId 1
        vm.assume(id != 1);
        _expectReason("alert khong ton tai");
        _attestAs(verifier, id, -150);
    }

    // --- RB7: chỉ xác minh một lần --------------------------------------------------------------------------

    function testFuzz_RB7_khong_xac_minh_hai_lan(int32 first, int32 second) public {
        uint256 id = _publishValid();
        _attestAs(verifier, id, first);
        _expectReason("da xac minh roi");
        _attestAs(verifier, id, second);
        DepegRegistry.Alert memory a = reg.getAlert(id);
        assertEq(a.realizedDevBps, first, "ket qua lan dau khong bi ghi de");
        assertEq(uint8(a.outcome), uint8(_expectedOutcome(DOWN, first)));
    }

    function test_RB7_verifier_khac_cung_khong_ghi_de() public {
        address verifier2 = makeAddr("verifier2");
        vm.prank(admin);
        reg.grantRole(VERIFIER_ROLE, verifier2);
        uint256 id = _publishValid();
        _attestAs(verifier, id, -150);
        _expectReason("da xac minh roi");
        _attestAs(verifier2, id, -50);
    }

    // --- RB9: không tự xác minh -----------------------------------------------------------------------------

    function test_RB9_publisher_doi_sang_verifier_khong_tu_xac_minh_canh_bao_cu() public {
        uint256 id = _publishValid();
        vm.startPrank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.stopPrank();
        assertTrue(reg.hasRole(VERIFIER_ROLE, publisher));

        _expectReason("khong tu xac minh");
        _attestAs(publisher, id, -150);
        assertEq(uint8(reg.getAlert(id).outcome), uint8(DepegRegistry.Outcome.Pending));

        _attestAs(verifier, id, -150); // verifier khác vẫn xác minh được
        assertEq(uint8(reg.getAlert(id).outcome), uint8(DepegRegistry.Outcome.ConfirmedDepeg));
    }

    function test_RB9_cam_ca_canh_bao_cong_bo_sau_khi_doi_vai() public {
        // Publisher công bố nhiều cảnh báo; sau khi đổi vai, không cảnh báo nào của chính ví đó tự xác minh được.
        uint256 a1 = _publishAt(PRED_TS, 24, DOWN);
        uint256 a2 = _publishAt(PRED_TS, 6, DOWN);
        vm.startPrank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.stopPrank();
        _expectReason("khong tu xac minh");
        _attestAs(publisher, a1, -150);
        _expectReason("khong tu xac minh");
        _attestAs(publisher, a2, -150);
    }

    // --- RB6: hết horizon mới được xác minh ------------------------------------------------------------------

    function testFuzz_RB6_bien_thoi_gian(uint32 ahead, uint8 hSel, int32 realized) public {
        uint8 h = _horizonFrom(hSel);
        uint64 predTs = ((uint64(block.timestamp) + uint64(ahead)) / 1 hours) * 1 hours; // RB14
        uint256 id = _publishAt(predTs, h, DOWN);
        uint256 opensAt = uint256(predTs) + uint256(h) * 1 hours;

        vm.warp(opensAt - 1);
        _expectReason("chua het horizon");
        _attestAs(verifier, id, realized);

        vm.warp(opensAt); // đúng mốc predTs + horizonH giờ: được phép
        _attestAs(verifier, id, realized);
        assertEq(uint8(reg.getAlert(id).outcome), uint8(_expectedOutcome(DOWN, realized)));
    }

    function test_RB6_replay_lich_su_luon_thoa() public {
        // Ghi chú replay (§A.4): predTs 2022 nên ở thời điểm demo điều kiện thời gian luôn thoả ngay.
        uint256 id = _publishValid();
        _attestAs(verifier, id, -104);
        assertEq(uint8(reg.getAlert(id).outcome), uint8(DepegRegistry.Outcome.ConfirmedDepeg));
    }

    // --- RB11: chấm kết quả theo ngưỡng ±100 bps ---------------------------------------------------------------

    function testFuzz_RB11_cham_ket_qua(int32 realized, bool up) public {
        DepegRegistry.Direction dir = up ? UP : DOWN;
        uint256 id = _publishAt(PRED_TS, HORIZON, dir);
        DepegRegistry.Outcome expected = _expectedOutcome(dir, realized);
        vm.expectEmit(true, false, false, true, address(reg));
        emit OutcomeAttested(id, expected, realized);
        _attestAs(verifier, id, realized);
        DepegRegistry.Alert memory a = reg.getAlert(id);
        assertEq(uint8(a.outcome), uint8(expected));
        assertEq(a.realizedDevBps, realized);
    }

    /// Fuzz sát ngưỡng của đúng hướng đang thử: realized = ±100 + lệch trong [-3, 3].
    /// Giá trị ngẫu nhiên toàn dải int32 gần như không rơi đúng ±100, nên lỗi lệch biên (vd `<` thay `<=`)
    /// chỉ bị bắt chắc chắn khi fuzz dồn vào sát mốc.
    function testFuzz_RB11_quanh_nguong(int256 raw, bool up) public {
        int32 threshold = up ? int32(100) : int32(-100);
        int32 realized = threshold + int32(bound(raw, -3, 3));
        DepegRegistry.Direction dir = up ? UP : DOWN;
        uint256 id = _publishAt(PRED_TS, HORIZON, dir);
        _attestAs(verifier, id, realized);
        assertEq(uint8(reg.getAlert(id).outcome), uint8(_expectedOutcome(dir, realized)));
    }

    function test_RB11_bien_ro_rang() public {
        int32[7] memory downCases = [int32(-100), -99, -101, 0, 100, type(int32).min, type(int32).max];
        bool[7] memory downConfirmed = [true, false, true, false, false, true, false];
        for (uint256 i = 0; i < downCases.length; i++) {
            uint256 id = _publishAt(PRED_TS + uint64(i) * 1 hours, HORIZON, DOWN);
            _attestAs(verifier, id, downCases[i]);
            assertEq(reg.getAlert(id).outcome == DepegRegistry.Outcome.ConfirmedDepeg, downConfirmed[i]);
        }
        int32[7] memory upCases = [int32(100), 99, 101, 0, -100, type(int32).max, type(int32).min];
        bool[7] memory upConfirmed = [true, false, true, false, false, true, false];
        for (uint256 i = 0; i < upCases.length; i++) {
            uint256 id = _publishAt(PRED_TS + uint64(i) * 1 hours, HORIZON, UP);
            _attestAs(verifier, id, upCases[i]);
            assertEq(reg.getAlert(id).outcome == DepegRegistry.Outcome.ConfirmedDepeg, upConfirmed[i]);
        }
    }

    // --- thứ tự kiểm ----------------------------------------------------------------------------------------------

    function test_thu_tu_kiem_role_truoc_ton_tai() public {
        _expectUnauthorized(stranger, VERIFIER_ROLE);
        _attestAs(stranger, 999, -150);
    }

    function test_thu_tu_kiem_da_xac_minh_truoc_tu_xac_minh() public {
        uint256 id = _publishValid();
        _attestAs(verifier, id, -150);
        vm.startPrank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.stopPrank();
        _expectReason("da xac minh roi");
        _attestAs(publisher, id, -150);
    }

    function test_thu_tu_kiem_tu_xac_minh_truoc_het_horizon() public {
        uint256 id = _publishAt(uint64(block.timestamp) + 1_000_000, HORIZON, DOWN);
        vm.startPrank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.stopPrank();
        _expectReason("khong tu xac minh");
        _attestAs(publisher, id, -150);
        _expectReason("chua het horizon");
        _attestAs(verifier, id, -150);
    }
}
