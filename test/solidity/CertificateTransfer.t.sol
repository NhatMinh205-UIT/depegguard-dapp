// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IERC721Errors} from "@openzeppelin/contracts/interfaces/draft-IERC6093.sol";
import {CertificateFixture} from "./CertificateFixture.sol";

/// @notice NC6: sau lần cấp đầu, chứng nhận chuyển tự do theo ERC-721 (OpenZeppelin). Dữ liệu chứng nhận
///         (alertId, issuer, issuedAt, tokenURI) không đổi khi chuyển; chủ mới không mint lại được (NC3).
contract CertificateTransferTest is CertificateFixture {
    address internal buyer = makeAddr("buyer");
    uint256 internal tokenId;

    function setUp() public override {
        super.setUp();
        tokenId = _mintValid();
    }

    function test_NC6_safeTransferFrom_doi_chu() public {
        vm.expectEmit(true, true, true, true, address(cert));
        emit Transfer(publisher, buyer, tokenId);
        vm.prank(publisher);
        cert.safeTransferFrom(publisher, buyer, tokenId);
        assertEq(cert.ownerOf(tokenId), buyer);
        assertEq(cert.balanceOf(publisher), 0);
        assertEq(cert.balanceOf(buyer), 1);
    }

    function test_NC6_transferFrom_doi_chu() public {
        vm.prank(publisher);
        cert.transferFrom(publisher, buyer, tokenId);
        assertEq(cert.ownerOf(tokenId), buyer);
    }

    function test_NC6_du_lieu_chung_nhan_giu_nguyen_khi_chuyen() public {
        (uint256 alertBefore, address issuerBefore, uint64 atBefore) = cert.verifyCertificate(tokenId);
        vm.warp(NOW + 30 days);
        vm.prank(publisher);
        cert.safeTransferFrom(publisher, buyer, tokenId);

        (uint256 alertAfter, address issuerAfter, uint64 atAfter) = cert.verifyCertificate(tokenId);
        assertEq(alertAfter, alertBefore);
        assertEq(issuerAfter, issuerBefore);
        assertEq(atAfter, atBefore);
        assertEq(atAfter, uint64(NOW));
        assertEq(cert.alertOf(tokenId), confirmedId);
        assertEq(cert.certificateOf(confirmedId), tokenId);
        assertEq(cert.tokenURI(tokenId), URI);
    }

    function test_NC6_nguoi_khong_phai_chu_khong_chuyen_duoc() public {
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InsufficientApproval.selector, stranger, tokenId));
        vm.prank(stranger);
        cert.transferFrom(publisher, stranger, tokenId);
    }

    function test_NC6_minter_va_admin_khong_co_quyen_chuyen() public {
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InsufficientApproval.selector, minter, tokenId));
        vm.prank(minter);
        cert.transferFrom(publisher, minter, tokenId);
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InsufficientApproval.selector, admin, tokenId));
        vm.prank(admin);
        cert.transferFrom(publisher, admin, tokenId);
    }

    function test_NC6_nguoi_duoc_approve_chuyen_duoc() public {
        vm.prank(publisher);
        cert.approve(stranger, tokenId);
        vm.prank(stranger);
        cert.transferFrom(publisher, buyer, tokenId);
        assertEq(cert.ownerOf(tokenId), buyer);
        assertEq(cert.getApproved(tokenId), address(0)); // approve bị xoá sau khi chuyển
    }

    function test_NC6_chu_cu_mat_quyen_sau_khi_chuyen() public {
        vm.prank(publisher);
        cert.transferFrom(publisher, buyer, tokenId);
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InsufficientApproval.selector, publisher, tokenId));
        vm.prank(publisher);
        cert.transferFrom(buyer, publisher, tokenId);
    }

    function test_NC6_chuyen_tiep_nhieu_lan_va_ve_lai_publisher() public {
        vm.prank(publisher);
        cert.transferFrom(publisher, buyer, tokenId);
        vm.prank(buyer);
        cert.transferFrom(buyer, stranger, tokenId);
        vm.prank(stranger);
        cert.transferFrom(stranger, publisher, tokenId);
        assertEq(cert.ownerOf(tokenId), publisher);
        assertEq(cert.alertOf(tokenId), confirmedId);
    }

    function test_NC6_safeTransfer_sang_contract_khong_nhan_ERC721_bi_chan() public {
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InvalidReceiver.selector, address(reg)));
        vm.prank(publisher);
        cert.safeTransferFrom(publisher, address(reg), tokenId);
        assertEq(cert.ownerOf(tokenId), publisher);
    }

    function test_NC6_chuyen_sang_dia_chi_0_bi_chan() public {
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InvalidReceiver.selector, address(0)));
        vm.prank(publisher);
        cert.transferFrom(publisher, address(0), tokenId);
    }

    function test_NC3_sau_khi_chuyen_khong_mint_lai_duoc() public {
        vm.prank(publisher);
        cert.transferFrom(publisher, buyer, tokenId);
        // Cho chủ mới, cho publisher, hay sau khi token đã về lại publisher: đều bị NC3 chặn.
        _expectReason("da cap chung nhan");
        _mintAs(minter, buyer, confirmedId, URI);
        _expectReason("da cap chung nhan");
        _mintAs(minter, publisher, confirmedId, URI);
        vm.prank(buyer);
        cert.transferFrom(buyer, publisher, tokenId);
        _expectReason("da cap chung nhan");
        _mintAs(minter, publisher, confirmedId, URI);
    }

    function test_NC6_khong_co_ham_burn() public {
        // Chứng nhận không huỷ được: contract không có burn, nên liên kết alert <-> token là vĩnh viễn.
        (bool ok,) = address(cert).call(abi.encodeWithSignature("burn(uint256)", tokenId));
        assertFalse(ok);
        assertEq(cert.ownerOf(tokenId), publisher);
    }
}
