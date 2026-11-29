// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {RegistryFixture} from "./RegistryFixture.sol";

/// @notice PROV1 (chỉ ADMIN) và PROV2 (một lần, hai băm khác 0, phát ProvenanceSet).
contract RegistryProvenanceTest is RegistryFixture {
    event ProvenanceSet(bytes32 codeTreeSha256, bytes32 xySha256, address indexed setBy);

    // Hai băm đóng băng của repo ML (khối `source` của sample_data/alerts.json).
    bytes32 internal constant CODE_TREE = 0xfaa404cf234a0ab10f09bf5cd4697cbebc60becee621a164348d44f000d5f7d1;
    bytes32 internal constant XY = 0x6fb1e45fe4d17f7be55d6d9ce78cc90fe30a91b5f8dc6c63e68839b8c6f2a396;

    function test_provenance_ban_dau_bang_0() public view {
        (bytes32 c, bytes32 x) = reg.getProvenance();
        assertEq(c, bytes32(0));
        assertEq(x, bytes32(0));
    }

    function test_PROV2_dat_mot_lan_phat_event() public {
        vm.expectEmit(true, false, false, true, address(reg));
        emit ProvenanceSet(CODE_TREE, XY, admin);
        vm.prank(admin);
        reg.setProvenance(CODE_TREE, XY);
        (bytes32 c, bytes32 x) = reg.getProvenance();
        assertEq(c, CODE_TREE);
        assertEq(x, XY);
    }

    function testFuzz_PROV2_khong_ghi_de(bytes32 c2, bytes32 x2) public {
        vm.prank(admin);
        reg.setProvenance(CODE_TREE, XY);
        _expectReason(c2 == bytes32(0) || x2 == bytes32(0) ? "provenance rong" : "provenance da dat");
        vm.prank(admin);
        reg.setProvenance(c2, x2);
        (bytes32 c, bytes32 x) = reg.getProvenance();
        assertEq(c, CODE_TREE);
        assertEq(x, XY);
    }

    function testFuzz_PROV2_bam_0_bi_chan(bytes32 v, uint8 which) public {
        // Dựng có chủ đích: một trong hai (hoặc cả hai) băm bằng 0, băm còn lại tuỳ ý.
        uint8 w = which % 3;
        bytes32 c = w == 0 || w == 2 ? bytes32(0) : v;
        bytes32 x = w == 1 || w == 2 ? bytes32(0) : v;
        _expectReason("provenance rong");
        vm.prank(admin);
        reg.setProvenance(c, x);
        vm.prank(admin);
        reg.setProvenance(CODE_TREE, XY); // vẫn đặt được giá trị hợp lệ sau đó
    }

    function testFuzz_PROV1_chi_admin(address caller) public {
        vm.assume(!reg.hasRole(ADMIN_ROLE, caller));
        _expectUnauthorized(caller, ADMIN_ROLE);
        vm.prank(caller);
        reg.setProvenance(CODE_TREE, XY);
    }
}
