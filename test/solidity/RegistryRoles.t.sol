// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test, Vm} from "forge-std/Test.sol";
import {RegistryFixture} from "./RegistryFixture.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";

/// @notice RB12 (một địa chỉ tối đa một role trong {ADMIN, PUBLISHER, VERIFIER}) và AccessControlEnumerable.
contract RegistryRolesTest is RegistryFixture {
    function _exclusive(uint8 sel) internal view returns (bytes32) {
        bytes32[3] memory roles = [ADMIN_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE];
        return roles[sel % 3];
    }

    function _fresh(address a) internal view returns (bool) {
        return a != address(0) && a != admin && a != publisher && a != verifier;
    }

    // --- RB12 ---------------------------------------------------------------------------------------------

    function testFuzz_RB12_cap_role_xung_dot_bi_chan(address account, uint8 heldSel, uint8 reqSel) public {
        vm.assume(_fresh(account));
        bytes32 held = _exclusive(heldSel);
        bytes32 requested = _exclusive(reqSel);
        vm.assume(held != requested);
        vm.prank(admin);
        reg.grantRole(held, account);

        vm.expectRevert(abi.encodeWithSelector(DepegRegistry.ConflictingRole.selector, account, held, requested));
        vm.prank(admin);
        reg.grantRole(requested, account);
        assertFalse(reg.hasRole(requested, account));
    }

    function test_RB12_vi_admin_khong_nhan_role_nghiep_vu() public {
        vm.expectRevert(abi.encodeWithSelector(DepegRegistry.ConflictingRole.selector, admin, ADMIN_ROLE, PUBLISHER_ROLE));
        vm.prank(admin);
        reg.grantRole(PUBLISHER_ROLE, admin);
        vm.expectRevert(abi.encodeWithSelector(DepegRegistry.ConflictingRole.selector, admin, ADMIN_ROLE, VERIFIER_ROLE));
        vm.prank(admin);
        reg.grantRole(VERIFIER_ROLE, admin);
    }

    function test_RB12_publisher_va_verifier_khong_doi_cheo_khi_con_role() public {
        vm.expectRevert(abi.encodeWithSelector(DepegRegistry.ConflictingRole.selector, publisher, PUBLISHER_ROLE, VERIFIER_ROLE));
        vm.prank(admin);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.expectRevert(abi.encodeWithSelector(DepegRegistry.ConflictingRole.selector, verifier, VERIFIER_ROLE, ADMIN_ROLE));
        vm.prank(admin);
        reg.grantRole(ADMIN_ROLE, verifier);
    }

    function testFuzz_RB12_cap_lai_cung_role_khong_loi_khong_event(uint8 sel) public {
        bytes32 role = _exclusive(sel);
        address holder = role == ADMIN_ROLE ? admin : (role == PUBLISHER_ROLE ? publisher : verifier);
        uint256 before = reg.getRoleMemberCount(role);
        vm.recordLogs();
        vm.prank(admin);
        reg.grantRole(role, holder);
        Vm.Log[] memory logs = vm.getRecordedLogs();
        assertEq(logs.length, 0, "cap lai khong phat RoleGranted");
        assertEq(reg.getRoleMemberCount(role), before);
        assertTrue(reg.hasRole(role, holder));
    }

    function test_RB12_thu_hoi_roi_cap_role_khac() public {
        vm.startPrank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.stopPrank();
        assertFalse(reg.hasRole(PUBLISHER_ROLE, publisher));
        assertTrue(reg.hasRole(VERIFIER_ROLE, publisher));
        assertEq(reg.getRoleMemberCount(PUBLISHER_ROLE), 0);
        assertEq(reg.getRoleMemberCount(VERIFIER_ROLE), 2);
    }

    function test_RB12_tu_bo_role_roi_nhan_role_khac() public {
        vm.prank(verifier);
        reg.renounceRole(VERIFIER_ROLE, verifier);
        vm.prank(admin);
        reg.grantRole(PUBLISHER_ROLE, verifier);
        assertEq(reg.getRoleMemberCount(VERIFIER_ROLE), 0);
        assertEq(reg.getRoleMemberCount(PUBLISHER_ROLE), 2);
    }

    function testFuzz_RB12_khong_ap_cho_role_ngoai_nhom(bytes32 other) public {
        vm.assume(other != ADMIN_ROLE && other != PUBLISHER_ROLE && other != VERIFIER_ROLE);
        vm.prank(admin);
        reg.grantRole(other, publisher);
        assertTrue(reg.hasRole(other, publisher));
        assertTrue(reg.hasRole(PUBLISHER_ROLE, publisher));
    }

    function testFuzz_chi_admin_cap_duoc_role(address caller, address account) public {
        vm.assume(!reg.hasRole(ADMIN_ROLE, caller));
        _expectUnauthorized(caller, ADMIN_ROLE);
        vm.prank(caller);
        reg.grantRole(PUBLISHER_ROLE, account);
    }

    // --- AccessControlEnumerable ------------------------------------------------------------------------------

    function test_enumerable_sau_setup() public view {
        assertEq(reg.getRoleMemberCount(ADMIN_ROLE), 1);
        assertEq(reg.getRoleMember(ADMIN_ROLE, 0), admin);
        assertEq(reg.getRoleMemberCount(PUBLISHER_ROLE), 1);
        assertEq(reg.getRoleMember(PUBLISHER_ROLE, 0), publisher);
        assertEq(reg.getRoleMemberCount(VERIFIER_ROLE), 1);
        assertEq(reg.getRoleMember(VERIFIER_ROLE, 0), verifier);
    }

    function test_supportsInterface_enumerable() public view {
        bytes4 iface = bytes4(keccak256("getRoleMember(bytes32,uint256)")) ^ bytes4(keccak256("getRoleMemberCount(bytes32)"));
        assertTrue(reg.supportsInterface(iface));
    }
}

/// @notice Bộ sinh thao tác ngẫu nhiên trên role cho invariant test.
contract RoleHandler is Test {
    DepegRegistry internal immutable reg;
    address internal immutable admin;
    address[] internal pool;
    bytes32[3] internal roles;
    uint256 public conflictsRejected;

    constructor(DepegRegistry reg_, address admin_, address[] memory pool_) {
        reg = reg_;
        admin = admin_;
        pool = pool_;
        roles = [bytes32(0), reg_.PUBLISHER_ROLE(), reg_.VERIFIER_ROLE()];
    }

    function grant(uint256 a, uint256 r) external {
        address account = pool[a % pool.length];
        vm.prank(admin);
        try reg.grantRole(roles[r % 3], account) {} catch { conflictsRejected++; }
    }

    function revoke(uint256 a, uint256 r) external {
        address account = pool[a % pool.length];
        bytes32 role = roles[r % 3];
        if (account == admin && role == bytes32(0)) return; // giữ một admin để tiếp tục thao tác
        vm.prank(admin);
        reg.revokeRole(role, account);
    }

    function renounce(uint256 a, uint256 r) external {
        address account = pool[a % pool.length];
        bytes32 role = roles[r % 3];
        if (account == admin && role == bytes32(0)) return;
        vm.prank(account);
        reg.renounceRole(role, account);
    }
}

/// @notice Invariant: sau mọi chuỗi cấp / thu hồi / tự bỏ role:
///   (1) không địa chỉ nào giữ quá một role trong {ADMIN, PUBLISHER, VERIFIER} (RB12);
///   (2) danh sách của AccessControlEnumerable khớp đúng hasRole;
///   (3) admin vẫn giữ DEFAULT_ADMIN_ROLE.
contract RegistryRolesInvariantTest is RegistryFixture {
    RoleHandler internal handler;
    address[] internal pool;

    function setUp() public override {
        super.setUp();
        pool.push(admin);
        pool.push(publisher);
        pool.push(verifier);
        pool.push(stranger);
        pool.push(makeAddr("p4"));
        pool.push(makeAddr("p5"));
        handler = new RoleHandler(reg, admin, pool);
        targetContract(address(handler));
    }

    function invariant_RB12_toi_da_mot_role_doc_quyen() public view {
        bytes32[3] memory roles = [ADMIN_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE];
        for (uint256 i = 0; i < pool.length; i++) {
            uint256 held;
            for (uint256 j = 0; j < 3; j++) if (reg.hasRole(roles[j], pool[i])) held++;
            assertLe(held, 1, "mot dia chi giu hai role doc quyen");
        }
    }

    function invariant_enumerable_khop_hasRole() public view {
        bytes32[3] memory roles = [ADMIN_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE];
        for (uint256 j = 0; j < 3; j++) {
            uint256 expected;
            for (uint256 i = 0; i < pool.length; i++) if (reg.hasRole(roles[j], pool[i])) expected++;
            uint256 n = reg.getRoleMemberCount(roles[j]);
            assertEq(n, expected, "so thanh vien Enumerable khac hasRole");
            for (uint256 k = 0; k < n; k++) assertTrue(reg.hasRole(roles[j], reg.getRoleMember(roles[j], k)));
        }
    }

    function invariant_admin_con_giu_quyen() public view {
        assertTrue(reg.hasRole(ADMIN_ROLE, admin));
    }
}
