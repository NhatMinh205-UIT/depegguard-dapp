// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vm} from "forge-std/Vm.sol";
import {IERC165} from "@openzeppelin/contracts/utils/introspection/IERC165.sol";
import {IERC721} from "@openzeppelin/contracts/token/ERC721/IERC721.sol";
import {IERC721Metadata} from "@openzeppelin/contracts/token/ERC721/extensions/IERC721Metadata.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {IAccessControlEnumerable} from "@openzeppelin/contracts/access/extensions/IAccessControlEnumerable.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";
import {DepegEventCertificate} from "../../contracts/DepegEventCertificate.sol";
import {CertificateFixture} from "./CertificateFixture.sol";

/// @notice Mint chứng nhận: NC1, NC2, NC4, NC5, NC7, NC8, thứ tự kiểm, token ID, event, xác thực (bản kế hoạch §G.2, §H.2).
///         NC3 (mint trùng, gọi lại qua callback) ở CertificateReentrancy.t.sol; NC6 (chuyển) ở CertificateTransfer.t.sol.
contract CertificateMintTest is CertificateFixture {
    // --- NC1: chỉ MINTER_ROLE trên Certificate ----------------------------------------------------------

    function test_NC1_nguoi_la_khong_mint_duoc() public {
        _expectUnauthorized(stranger, MINTER_ROLE);
        _mintAs(stranger, publisher, confirmedId, URI);
    }

    function test_NC1_admin_khong_giu_MINTER_cung_bi_chan() public {
        _expectUnauthorized(admin, MINTER_ROLE);
        _mintAs(admin, publisher, confirmedId, URI);
    }

    function test_NC1_role_tren_Registry_khong_thay_cho_MINTER() public {
        _expectUnauthorized(publisher, MINTER_ROLE);
        _mintAs(publisher, publisher, confirmedId, URI);
        _expectUnauthorized(verifier, MINTER_ROLE);
        _mintAs(verifier, publisher, confirmedId, URI);
    }

    function test_NC1_MINTER_tren_Certificate_khong_cho_quyen_tren_Registry() public {
        _expectUnauthorized(minter, PUBLISHER_ROLE);
        _publishAs(minter, COIN, PRED_TS + 10_800, HORIZON, DOWN, SCORE, THETA, DEV, CID);
        _expectUnauthorized(minter, VERIFIER_ROLE);
        _attestAs(minter, pendingId, REALIZED_DEPEG);
    }

    function test_NC1_thu_hoi_MINTER_thi_bi_chan() public {
        vm.prank(admin);
        cert.revokeRole(MINTER_ROLE, minter);
        _expectUnauthorized(minter, MINTER_ROLE);
        _mintValid();
    }

    function test_NC1_tu_bo_MINTER_thi_bi_chan() public {
        vm.prank(minter);
        cert.renounceRole(MINTER_ROLE, minter);
        _expectUnauthorized(minter, MINTER_ROLE);
        _mintValid();
    }

    function test_NC1_chi_admin_Certificate_cap_duoc_MINTER() public {
        // Chỉ DEFAULT_ADMIN_ROLE của Certificate cấp được MINTER; người lạ và chính minter đều không cấp được.
        _expectUnauthorized(stranger, ADMIN_ROLE);
        vm.prank(stranger);
        cert.grantRole(MINTER_ROLE, stranger);
        _expectUnauthorized(minter, ADMIN_ROLE);
        vm.prank(minter);
        cert.grantRole(MINTER_ROLE, stranger);
    }

    function test_NC1_Certificate_khong_ap_RB12_admin_tu_cap_MINTER_duoc() public {
        // RB12 (role độc quyền) chỉ áp trên Registry. Trên Certificate, admin giữ thêm MINTER là hợp lệ.
        vm.prank(admin);
        cert.grantRole(MINTER_ROLE, admin);
        uint256 tokenId = _mintAs(admin, publisher, confirmedId, URI);
        (, address issuer,) = cert.verifyCertificate(tokenId);
        assertEq(issuer, admin);
    }

    function test_NC1_Enumerable_liet_ke_dung_nguoi_giu_role() public {
        assertEq(cert.getRoleMemberCount(MINTER_ROLE), 1);
        assertEq(cert.getRoleMember(MINTER_ROLE, 0), minter);
        assertEq(cert.getRoleMemberCount(ADMIN_ROLE), 1);
        assertEq(cert.getRoleMember(ADMIN_ROLE, 0), admin);
        assertTrue(cert.hasRole(ADMIN_ROLE, admin));

        address minter2 = makeAddr("minter2");
        vm.prank(admin);
        cert.grantRole(MINTER_ROLE, minter2);
        assertEq(cert.getRoleMemberCount(MINTER_ROLE), 2);
        vm.prank(admin);
        cert.revokeRole(MINTER_ROLE, minter);
        assertEq(cert.getRoleMemberCount(MINTER_ROLE), 1);
        assertEq(cert.getRoleMember(MINTER_ROLE, 0), minter2);
    }

    // --- NC2: cảnh báo tồn tại và ConfirmedDepeg -----------------------------------------------------

    function test_NC2_canh_bao_Pending_bi_chan() public {
        _expectReason("chua xac nhan depeg");
        _mintAs(minter, publisher, pendingId, URI);
    }

    function test_NC2_canh_bao_NoDepeg_bi_chan() public {
        _expectReason("chua xac nhan depeg");
        _mintAs(minter, publisher, noDepegId, URI);
    }

    function test_NC2_alertId_0_khong_ton_tai() public {
        _expectReason("alert khong ton tai");
        _mintAs(minter, publisher, 0, URI);
    }

    function test_NC2_alertId_chua_co_bi_chan_bang_loi_cua_Registry() public {
        _expectReason("alert khong ton tai");
        _mintAs(minter, publisher, MISSING_ID, URI);
    }

    function test_NC2_Pending_sau_khi_attest_Confirmed_thi_mint_duoc() public {
        _expectReason("chua xac nhan depeg");
        _mintAs(minter, publisher, pendingId, URI);
        _attestAs(verifier, pendingId, REALIZED_DEPEG);
        uint256 tokenId = _mintAs(minter, publisher, pendingId, URI);
        assertEq(cert.alertOf(tokenId), pendingId);
    }

    function test_NC2_canh_bao_Up_Confirmed_cung_mint_duoc() public {
        uint256 id = _publishAt(PRED_TS + 10_800, HORIZON, UP);
        _attestAs(verifier, id, 150);
        assertEq(uint8(_outcome(id)), uint8(DepegRegistry.Outcome.ConfirmedDepeg));
        uint256 tokenId = _mintAs(minter, publisher, id, URI);
        assertEq(cert.alertOf(tokenId), id);
    }

    // --- NC4: registry immutable, có code -------------------------------------------------------------

    function test_NC4_registry_tro_dung_Registry() public view {
        assertEq(address(cert.registry()), address(reg));
    }

    function test_NC4_constructor_dia_chi_0_bi_chan() public {
        _expectReason("registry khong hop le");
        new DepegEventCertificate(address(0));
    }

    function test_NC4_constructor_dia_chi_khong_co_code_bi_chan() public {
        _expectReason("registry khong hop le");
        new DepegEventCertificate(stranger);
    }

    function test_NC4_nguoi_deploy_la_admin_duy_nhat_va_chua_co_MINTER() public {
        vm.prank(stranger);
        DepegEventCertificate c = new DepegEventCertificate(address(reg));
        assertTrue(c.hasRole(ADMIN_ROLE, stranger));
        assertEq(c.getRoleMemberCount(ADMIN_ROLE), 1);
        assertEq(c.getRoleMemberCount(MINTER_ROLE), 0);
    }

    function test_NC4_gioi_han_chi_kiem_co_code_khong_kiem_la_Registry() public {
        // Ghi nhận giới hạn của NC4: contract có code nhưng không phải Registry vẫn qua constructor,
        // còn mint thì revert vì getAlert không tồn tại. Bước kiểm sau deploy (CV2-4) phải kiểm registry() == Registry.
        DepegEventCertificate wrong = new DepegEventCertificate(address(cert));
        wrong.grantRole(MINTER_ROLE, minter);
        vm.expectRevert();
        _mintWith(wrong, minter, publisher, confirmedId, URI);
    }

    // --- NC5: liên kết ghi ngay trong giao dịch mint --------------------------------------------------

    function test_NC5_lien_ket_hai_chieu_va_xac_thuc_ngay_sau_mint() public {
        assertEq(cert.certificateOf(confirmedId), 0);
        uint256 tokenId = _mintValid();

        assertEq(tokenId, 1);
        assertEq(cert.certificateOf(confirmedId), tokenId);
        assertEq(cert.alertOf(tokenId), confirmedId);
        (uint256 alertId, address issuer, uint64 issuedAt) = cert.verifyCertificate(tokenId);
        assertEq(alertId, confirmedId);
        assertEq(issuer, minter);
        assertEq(issuedAt, uint64(NOW));
        assertEq(cert.ownerOf(tokenId), publisher);
        assertEq(cert.balanceOf(publisher), 1);
        assertEq(cert.tokenURI(tokenId), URI);
    }

    function test_NC5_xac_thuc_khop_canh_bao_tren_Registry() public {
        uint256 tokenId = _mintValid();
        (uint256 alertId,,) = cert.verifyCertificate(tokenId);
        DepegRegistry.Alert memory a = reg.getAlert(alertId);
        assertEq(uint8(a.outcome), uint8(DepegRegistry.Outcome.ConfirmedDepeg));
        assertEq(a.publisher, cert.ownerOf(tokenId));
    }

    function test_NC5_canh_bao_khac_khong_bi_anh_huong() public {
        _mintValid();
        assertEq(cert.certificateOf(noDepegId), 0);
        assertEq(cert.certificateOf(pendingId), 0);
        assertEq(cert.certificateOf(MISSING_ID), 0);
    }

    function test_NC5_issuedAt_la_thoi_diem_mint() public {
        vm.warp(NOW + 12_345);
        uint256 tokenId = _mintValid();
        (,, uint64 issuedAt) = cert.verifyCertificate(tokenId);
        assertEq(issuedAt, uint64(NOW + 12_345));
    }

    function test_NC5_issuer_la_minter_da_ky_va_giu_nguyen_khi_bi_thu_hoi() public {
        address minter2 = makeAddr("minter2");
        vm.prank(admin);
        cert.grantRole(MINTER_ROLE, minter2);
        uint256 second = _newConfirmed(PRED_TS + 10_800);

        uint256 t1 = _mintValid();
        uint256 t2 = _mintAs(minter2, publisher, second, URI);
        vm.prank(admin);
        cert.revokeRole(MINTER_ROLE, minter2);

        (, address i1,) = cert.verifyCertificate(t1);
        (, address i2,) = cert.verifyCertificate(t2);
        assertEq(i1, minter);
        assertEq(i2, minter2);
    }

    // --- NC7: tokenURI không rỗng -------------------------------------------------------------------

    function test_NC7_uri_rong_bi_chan() public {
        _expectReason("uri rong");
        _mintAs(minter, publisher, confirmedId, "");
    }

    function test_NC7_tokenURI_dung_gia_tri_da_mint() public {
        uint256 tokenId = _mintAs(minter, publisher, confirmedId, "ipfs://bafy-khac");
        assertEq(cert.tokenURI(tokenId), "ipfs://bafy-khac");
    }

    function test_NC7_khong_gioi_han_do_dai_uri() public {
        // D3: chỉ kiểm không rỗng. URI do backend dựng (ipfs://<CID>).
        string memory longUri = _repeat("a", 2000);
        uint256 tokenId = _mintAs(minter, publisher, confirmedId, longUri);
        assertEq(cert.tokenURI(tokenId), longUri);
    }

    function testFuzz_NC7_moi_uri_khong_rong_duoc_luu_nguyen_van(string calldata uri) public {
        vm.assume(bytes(uri).length > 0);
        uint256 tokenId = _mintAs(minter, publisher, confirmedId, uri);
        assertEq(cert.tokenURI(tokenId), uri);
    }

    // --- NC8: lần cấp đầu cho đúng người công bố -----------------------------------------------------

    function test_NC8_nguoi_nhan_khac_publisher_bi_chan() public {
        address[5] memory wrong = [stranger, admin, minter, verifier, address(0)];
        for (uint256 i = 0; i < wrong.length; i++) {
            _expectReason("sai nguoi nhan");
            _mintAs(minter, wrong[i], confirmedId, URI);
        }
        assertEq(cert.certificateOf(confirmedId), 0);
    }

    function test_NC8_publisher_bi_thu_hoi_role_van_nhan_duoc() public {
        vm.prank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        uint256 tokenId = _mintValid();
        assertEq(cert.ownerOf(tokenId), publisher);
    }

    function test_NC8_publisher_doi_sang_Verifier_van_nhan_duoc() public {
        vm.startPrank(admin);
        reg.revokeRole(PUBLISHER_ROLE, publisher);
        reg.grantRole(VERIFIER_ROLE, publisher);
        vm.stopPrank();
        uint256 tokenId = _mintValid();
        assertEq(cert.ownerOf(tokenId), publisher);
    }

    function test_NC8_moi_canh_bao_chi_cap_cho_publisher_cua_no() public {
        address publisher2 = makeAddr("publisher2");
        vm.prank(admin);
        reg.grantRole(PUBLISHER_ROLE, publisher2);
        uint256 other = _newConfirmedBy(publisher2, PRED_TS + 10_800);

        _expectReason("sai nguoi nhan");
        _mintAs(minter, publisher, other, URI);
        _expectReason("sai nguoi nhan");
        _mintAs(minter, publisher2, confirmedId, URI);

        assertEq(cert.ownerOf(_mintAs(minter, publisher2, other, URI)), publisher2);
        assertEq(cert.ownerOf(_mintValid()), publisher);
    }

    // --- Thứ tự kiểm: NC1 -> NC7 -> NC3 -> tồn tại -> NC2 -> NC8 (D2) -------------------------------------

    function test_thu_tu_NC1_truoc_moi_loi_khac() public {
        _expectUnauthorized(stranger, MINTER_ROLE);
        _mintAs(stranger, stranger, MISSING_ID, "");
    }

    function test_thu_tu_NC7_truoc_NC3() public {
        _mintValid();
        _expectReason("uri rong");
        _mintAs(minter, stranger, confirmedId, "");
    }

    function test_thu_tu_NC3_truoc_NC8() public {
        _mintValid();
        _expectReason("da cap chung nhan");
        _mintAs(minter, stranger, confirmedId, URI);
    }

    function test_thu_tu_ton_tai_truoc_NC8() public {
        _expectReason("alert khong ton tai");
        _mintAs(minter, stranger, MISSING_ID, URI);
    }

    function test_thu_tu_NC2_truoc_NC8() public {
        _expectReason("chua xac nhan depeg");
        _mintAs(minter, stranger, pendingId, URI);
        _expectReason("chua xac nhan depeg");
        _mintAs(minter, stranger, noDepegId, URI);
    }

    /// Mô hình đầy đủ: mint thành công KHI VÀ CHỈ KHI có MINTER, uri không rỗng, chưa cấp, cảnh báo tồn tại,
    /// ConfirmedDepeg và to == publisher. Khi không thành công thì lỗi phải đúng điều kiện đầu tiên bị vi phạm.
    function testFuzz_mint_thanh_cong_khi_va_chi_khi(
        uint8 alertSel, uint8 toSel, bool asMinter, bool emptyUri, bool alreadyMinted
    ) public {
        uint256[4] memory ids = [confirmedId, noDepegId, pendingId, MISSING_ID];
        uint256 alertId = ids[alertSel % 4];
        address[5] memory tos = [publisher, stranger, minter, admin, address(0)];
        address to = tos[toSel % 5];
        address caller = asMinter ? minter : stranger;
        string memory uri = emptyUri ? "" : URI;
        // Chỉ cảnh báo Confirmed mới có thể đã được cấp.
        bool minted = alreadyMinted && alertId == confirmedId;
        if (minted) _mintValid();

        if (!asMinter) _expectUnauthorized(caller, MINTER_ROLE);
        else if (emptyUri) _expectReason("uri rong");
        else if (minted) _expectReason("da cap chung nhan");
        else if (alertId == MISSING_ID) _expectReason("alert khong ton tai");
        else if (alertId != confirmedId) _expectReason("chua xac nhan depeg");
        else if (to != publisher) _expectReason("sai nguoi nhan");

        uint256 tokenId = _mintAs(caller, to, alertId, uri);

        bool ok = asMinter && !emptyUri && !minted && alertId == confirmedId && to == publisher;
        if (ok) {
            assertEq(tokenId, 1);
            assertEq(cert.certificateOf(alertId), 1);
            assertEq(cert.ownerOf(1), publisher);
        } else {
            assertEq(cert.certificateOf(alertId), minted ? 1 : 0);
        }
    }

    /// NC2 nối với RB11: mint được khi và chỉ khi kết quả attest (theo định nghĩa nhãn) là ConfirmedDepeg.
    function testFuzz_NC2_theo_ket_qua_attest(bool up, int256 rawRealized) public {
        int32 realized = int32(bound(rawRealized, -5000, 5000));
        DepegRegistry.Direction dir = up ? UP : DOWN;
        uint256 id = _publishAt(PRED_TS + 10_800, HORIZON, dir);
        _attestAs(verifier, id, realized);

        bool confirmed = _expectedOutcome(dir, realized) == DepegRegistry.Outcome.ConfirmedDepeg;
        if (!confirmed) _expectReason("chua xac nhan depeg");
        _mintAs(minter, publisher, id, URI);
        assertEq(cert.certificateOf(id) != 0, confirmed);
    }

    // --- Token ID ----------------------------------------------------------------------------------

    function test_tokenId_bat_dau_tu_1_va_tang_lien_tiep() public {
        uint256 a2 = _newConfirmed(PRED_TS + 10_800);
        uint256 a3 = _newConfirmed(PRED_TS + 14_400);
        assertEq(_mintAs(minter, publisher, a3, URI), 1);
        assertEq(_mintValid(), 2);
        assertEq(_mintAs(minter, publisher, a2, URI), 3);
        assertEq(cert.alertOf(1), a3);
        assertEq(cert.alertOf(2), confirmedId);
        assertEq(cert.alertOf(3), a2);
    }

    function test_tokenId_mint_loi_khong_lam_tang_so_dem() public {
        _expectReason("chua xac nhan depeg");
        _mintAs(minter, publisher, pendingId, URI);
        _expectReason("sai nguoi nhan");
        _mintAs(minter, stranger, confirmedId, URI);
        assertEq(_mintValid(), 1);
    }

    /// Mint n cảnh báo theo thứ tự ngẫu nhiên: token ID là 1..n theo thứ tự mint, liên kết hai chiều đúng.
    function testFuzz_tokenId_lien_tiep_theo_thu_tu_mint(uint8 rawN, uint256 seed) public {
        uint256 n = bound(rawN, 1, 8);
        uint256[] memory alertIds = new uint256[](n);
        alertIds[0] = confirmedId;
        for (uint256 i = 1; i < n; i++) alertIds[i] = _newConfirmed(PRED_TS + uint64(10_800 + i * 3600));
        for (uint256 i = n - 1; i > 0; i--) {
            uint256 j = uint256(keccak256(abi.encode(seed, i))) % (i + 1);
            (alertIds[i], alertIds[j]) = (alertIds[j], alertIds[i]);
        }
        for (uint256 i = 0; i < n; i++) {
            uint256 tokenId = _mintAs(minter, publisher, alertIds[i], URI);
            assertEq(tokenId, i + 1);
            assertEq(cert.certificateOf(alertIds[i]), tokenId);
            assertEq(cert.alertOf(tokenId), alertIds[i]);
        }
        assertEq(cert.balanceOf(publisher), n);
        _expectNonexistent(n + 1);
        cert.ownerOf(n + 1);
    }

    // --- Event ---------------------------------------------------------------------------------------

    function test_event_CertificateIssued_dung_tham_so() public {
        vm.expectEmit(true, true, true, true, address(cert));
        emit CertificateIssued(1, confirmedId, publisher, minter);
        _mintValid();
    }

    function test_event_thu_tu_MetadataUpdate_CertificateIssued_roi_Transfer() public {
        // Transfer (từ _safeMint) là log cuối: mọi trạng thái đã ghi trước khi gọi callback của người nhận.
        vm.recordLogs();
        _mintValid();
        Vm.Log[] memory logs = vm.getRecordedLogs();
        assertEq(logs.length, 3);
        assertEq(logs[0].topics[0], keccak256("MetadataUpdate(uint256)"));
        assertEq(logs[1].topics[0], keccak256("CertificateIssued(uint256,uint256,address,address)"));
        assertEq(logs[2].topics[0], keccak256("Transfer(address,address,uint256)"));
        assertEq(logs[1].topics[1], bytes32(uint256(1)));
        assertEq(logs[1].topics[2], bytes32(confirmedId));
        assertEq(logs[1].topics[3], bytes32(uint256(uint160(publisher))));
        assertEq(abi.decode(logs[1].data, (address)), minter);
        assertEq(logs[2].topics[1], bytes32(0));
        for (uint256 i = 0; i < logs.length; i++) assertEq(logs[i].emitter, address(cert));
    }

    // --- Token chưa tồn tại ----------------------------------------------------------------------------

    function test_token_chua_ton_tai_thi_view_revert() public {
        _expectNonexistent(1);
        cert.verifyCertificate(1);
        _expectNonexistent(1);
        cert.alertOf(1);
        _expectNonexistent(1);
        cert.tokenURI(1);
        _expectNonexistent(1);
        cert.ownerOf(1);
    }

    function test_token_0_khong_bao_gio_ton_tai() public {
        _mintValid();
        _expectNonexistent(0);
        cert.verifyCertificate(0);
        _expectNonexistent(0);
        cert.alertOf(0);
    }

    // --- Thông tin contract ------------------------------------------------------------------------------

    function test_ten_va_ky_hieu() public view {
        assertEq(cert.name(), "DepegGuard Event Certificate");
        assertEq(cert.symbol(), "DGCERT");
    }

    function test_supportsInterface() public view {
        assertTrue(cert.supportsInterface(type(IERC165).interfaceId));
        assertTrue(cert.supportsInterface(type(IERC721).interfaceId));
        assertTrue(cert.supportsInterface(type(IERC721Metadata).interfaceId));
        assertTrue(cert.supportsInterface(bytes4(0x49064906))); // ERC-4906 (MetadataUpdate)
        assertTrue(cert.supportsInterface(type(IAccessControl).interfaceId));
        assertTrue(cert.supportsInterface(type(IAccessControlEnumerable).interfaceId));
        assertFalse(cert.supportsInterface(bytes4(0xffffffff)));
        assertFalse(cert.supportsInterface(bytes4(0x12345678)));
    }

    // --- tiện ích riêng ---------------------------------------------------------------------------------

    function _mintWith(DepegEventCertificate c, address who, address to, uint256 alertId, string memory uri)
        internal returns (uint256)
    {
        vm.prank(who);
        return c.mintCertificate(to, alertId, uri);
    }
}
