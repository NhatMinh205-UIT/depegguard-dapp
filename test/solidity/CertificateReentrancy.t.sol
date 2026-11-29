// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IERC721Receiver} from "@openzeppelin/contracts/token/ERC721/IERC721Receiver.sol";
import {IERC721Errors} from "@openzeppelin/contracts/interfaces/draft-IERC6093.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";
import {DepegEventCertificate} from "../../contracts/DepegEventCertificate.sol";
import {CertificateFixture} from "./CertificateFixture.sol";

/// @notice Publisher là một contract, đồng thời giữ MINTER trên Certificate, và cố gọi lại mintCertificate từ
///         onERC721Received (callback của _safeMint). Dùng cho NC3.
contract ReentrantPublisher is IERC721Receiver {
    enum Mode {
        Accept,       // nhận bình thường, không gọi lại
        Swallow,      // gọi lại mint, bắt lỗi bằng try/catch rồi vẫn nhận token
        Bubble,       // gọi lại mint, để lỗi nổi lên (cả giao dịch revert)
        OtherAlert,   // gọi lại mint cho một cảnh báo KHÁC của chính mình (hợp lệ)
        WrongSelector,// trả sai selector
        RevertEmpty   // revert không có dữ liệu
    }

    DepegRegistry internal immutable reg;
    DepegEventCertificate internal immutable cert;

    Mode public mode;
    uint256 public target;           // alertId dùng khi gọi lại
    uint256 public calls;            // số lần onERC721Received được gọi
    bytes public innerError;         // lỗi của lời gọi lồng (Swallow)
    uint256 public innerTokenId;     // tokenId của lời gọi lồng thành công (OtherAlert)
    // Trạng thái Certificate nhìn thấy từ bên trong callback (đọc lại, read-only reentrancy).
    uint256 public seenTokenId;
    uint256 public seenCertificateOf;
    uint256 public seenAlertOf;
    address public seenOwner;

    constructor(DepegRegistry reg_, DepegEventCertificate cert_) {
        reg = reg_;
        cert = cert_;
    }

    function setMode(Mode m, uint256 target_) external {
        mode = m;
        target = target_;
    }

    function publish(uint64 predTs) external returns (uint256) {
        return reg.publishAlert("UST", predTs, 24, DepegRegistry.Direction.Down, 4_027_313, 15_256, -24, "bafy-test");
    }

    function onERC721Received(address, address, uint256 tokenId, bytes calldata) external returns (bytes4) {
        calls++;
        if (mode == Mode.WrongSelector) return bytes4(0xdeadbeef);
        if (mode == Mode.RevertEmpty) {
            assembly { revert(0, 0) }
        }
        if (calls == 1) {
            seenTokenId = tokenId;
            seenAlertOf = cert.alertOf(tokenId);
            seenCertificateOf = cert.certificateOf(seenAlertOf);
            seenOwner = cert.ownerOf(tokenId);
            if (mode == Mode.Swallow) {
                try cert.mintCertificate(address(this), target, "ipfs://reentry") returns (uint256 id) {
                    innerTokenId = id;
                } catch (bytes memory err) {
                    innerError = err;
                }
            } else if (mode == Mode.Bubble) {
                cert.mintCertificate(address(this), target, "ipfs://reentry");
            } else if (mode == Mode.OtherAlert) {
                innerTokenId = cert.mintCertificate(address(this), target, "ipfs://reentry");
            }
        }
        return IERC721Receiver.onERC721Received.selector;
    }
}

/// @notice Publisher là contract KHÔNG cài onERC721Received.
contract PlainPublisher {
    DepegRegistry internal immutable reg;

    constructor(DepegRegistry reg_) {
        reg = reg_;
    }

    function publish(uint64 predTs) external returns (uint256) {
        return reg.publishAlert("UST", predTs, 24, DepegRegistry.Direction.Down, 4_027_313, 15_256, -24, "bafy-test");
    }
}

/// @notice NC3: mỗi alertId tối đa một token, kể cả khi bị gọi lại qua onERC721Received trong _safeMint.
contract CertificateReentrancyTest is CertificateFixture {
    ReentrantPublisher internal rp;
    uint256 internal rpAlert;    // cảnh báo Confirmed của rp
    uint256 internal rpAlert2;   // cảnh báo Confirmed thứ hai của rp

    function setUp() public override {
        super.setUp();
        rp = new ReentrantPublisher(reg, cert);
        vm.startPrank(admin);
        reg.grantRole(PUBLISHER_ROLE, address(rp));
        cert.grantRole(MINTER_ROLE, address(rp));
        vm.stopPrank();
        rpAlert = rp.publish(PRED_TS + 10_800);
        _attestAs(verifier, rpAlert, REALIZED_DEPEG);
        rpAlert2 = rp.publish(PRED_TS + 14_400);
        _attestAs(verifier, rpAlert2, REALIZED_DEPEG);
    }

    // --- mint trùng trực tiếp --------------------------------------------------------------------------

    function test_NC3_mint_lan_hai_bi_chan() public {
        _mintValid();
        _expectReason("da cap chung nhan");
        _mintValid();
    }

    function test_NC3_minter_khac_cung_bi_chan() public {
        _mintValid();
        _expectReason("da cap chung nhan");
        _mintAs(address(rp), publisher, confirmedId, URI);
    }

    function test_NC3_uri_khac_cung_bi_chan() public {
        _mintValid();
        _expectReason("da cap chung nhan");
        _mintAs(minter, publisher, confirmedId, "ipfs://bafy-khac");
        assertEq(cert.tokenURI(1), URI);
    }

    // --- publisher là contract, nhận bình thường ----------------------------------------------------

    function test_NC3_publisher_la_contract_nhan_binh_thuong() public {
        rp.setMode(ReentrantPublisher.Mode.Accept, 0);
        uint256 tokenId = _mintAs(minter, address(rp), rpAlert, URI);
        assertEq(cert.ownerOf(tokenId), address(rp));
        assertEq(rp.calls(), 1);
    }

    // --- gọi lại cùng alertId ------------------------------------------------------------------------

    /// Lời gọi lồng bị NC3 chặn; người nhận nuốt lỗi nên giao dịch ngoài vẫn thành công với đúng một token.
    function test_NC3_goi_lai_cung_alert_bi_chan_khi_nuot_loi() public {
        rp.setMode(ReentrantPublisher.Mode.Swallow, rpAlert);
        uint256 tokenId = _mintAs(minter, address(rp), rpAlert, URI);

        assertEq(rp.calls(), 1);
        assertEq(rp.innerError(), abi.encodeWithSignature("Error(string)", "da cap chung nhan"));
        assertEq(rp.innerTokenId(), 0);
        assertEq(tokenId, 1);
        assertEq(cert.balanceOf(address(rp)), 1);
        assertEq(cert.certificateOf(rpAlert), 1);
        assertEq(cert.tokenURI(1), URI); // uri của lời gọi ngoài, không bị lời gọi lồng ghi đè
        _expectNonexistent(2);
        cert.ownerOf(2);
    }

    /// Người nhận để lỗi nổi lên: OZ chuyển nguyên lý do ra ngoài, cả giao dịch revert, không có token nào.
    function test_NC3_goi_lai_cung_alert_lam_ca_giao_dich_revert() public {
        rp.setMode(ReentrantPublisher.Mode.Bubble, rpAlert);
        _expectReason("da cap chung nhan");
        _mintAs(minter, address(rp), rpAlert, URI);

        assertEq(cert.certificateOf(rpAlert), 0);
        assertEq(cert.balanceOf(address(rp)), 0);
        _expectNonexistent(1);
        cert.ownerOf(1);
    }

    /// Trong callback, trạng thái đã ghi đủ: alertOf, certificateOf, ownerOf nhất quán (checks-effects-interactions).
    function test_NC5_trang_thai_nhat_quan_ben_trong_callback() public {
        rp.setMode(ReentrantPublisher.Mode.Swallow, rpAlert);
        _mintAs(minter, address(rp), rpAlert, URI);
        assertEq(rp.seenTokenId(), 1);
        assertEq(rp.seenAlertOf(), rpAlert);
        assertEq(rp.seenCertificateOf(), 1);
        assertEq(rp.seenOwner(), address(rp));
    }

    // --- gọi lại cho alertId khác -------------------------------------------------------------------

    /// NC3 tính theo từng alertId: gọi lại cho cảnh báo KHÁC hợp lệ của chính người nhận là mint hợp lệ.
    /// Token ngoài đã lấy ID 1 trước callback, nên token lồng là ID 2; liên kết của cả hai đều đúng.
    function test_NC3_goi_lai_cho_canh_bao_khac_duoc_va_lien_ket_dung() public {
        rp.setMode(ReentrantPublisher.Mode.OtherAlert, rpAlert2);
        uint256 outer = _mintAs(minter, address(rp), rpAlert, URI);

        assertEq(outer, 1);
        assertEq(rp.innerTokenId(), 2);
        assertEq(rp.calls(), 2);
        assertEq(cert.certificateOf(rpAlert), 1);
        assertEq(cert.certificateOf(rpAlert2), 2);
        assertEq(cert.alertOf(1), rpAlert);
        assertEq(cert.alertOf(2), rpAlert2);
        assertEq(cert.tokenURI(1), URI);
        assertEq(cert.tokenURI(2), "ipfs://reentry");
        (, address issuer1,) = cert.verifyCertificate(1);
        (, address issuer2,) = cert.verifyCertificate(2);
        assertEq(issuer1, minter);
        assertEq(issuer2, address(rp));
        assertEq(cert.balanceOf(address(rp)), 2);
    }

    /// Gọi lại cho cảnh báo không hợp lệ (của publisher khác) vẫn bị các kiểm tra khác chặn.
    function test_NC8_goi_lai_cho_canh_bao_cua_nguoi_khac_bi_chan() public {
        rp.setMode(ReentrantPublisher.Mode.Swallow, confirmedId);
        _mintAs(minter, address(rp), rpAlert, URI);
        assertEq(rp.innerError(), abi.encodeWithSignature("Error(string)", "sai nguoi nhan"));
        assertEq(cert.certificateOf(confirmedId), 0);
    }

    // --- người nhận từ chối --------------------------------------------------------------------------

    function test_nguoi_nhan_tra_sai_selector_thi_revert_va_khong_de_lai_trang_thai() public {
        rp.setMode(ReentrantPublisher.Mode.WrongSelector, 0);
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InvalidReceiver.selector, address(rp)));
        _mintAs(minter, address(rp), rpAlert, URI);
        _assertRolledBack();
    }

    function test_nguoi_nhan_revert_rong_thi_revert_va_khong_de_lai_trang_thai() public {
        rp.setMode(ReentrantPublisher.Mode.RevertEmpty, 0);
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InvalidReceiver.selector, address(rp)));
        _mintAs(minter, address(rp), rpAlert, URI);
        _assertRolledBack();
    }

    /// Publisher là contract không cài onERC721Received: không cấp được (rủi ro đã ghi trong kế hoạch CV2 §7).
    function test_publisher_la_contract_khong_nhan_ERC721_thi_khong_cap_duoc() public {
        PlainPublisher plain = new PlainPublisher(reg);
        vm.prank(admin);
        reg.grantRole(PUBLISHER_ROLE, address(plain));
        uint256 id = plain.publish(PRED_TS + 18_000);
        _attestAs(verifier, id, REALIZED_DEPEG);

        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721InvalidReceiver.selector, address(plain)));
        _mintAs(minter, address(plain), id, URI);
        assertEq(cert.certificateOf(id), 0);
    }

    function _assertRolledBack() internal {
        assertEq(cert.certificateOf(rpAlert), 0);
        assertEq(cert.balanceOf(address(rp)), 0);
        // Số đếm cũng được hoàn lại: lần mint hợp lệ tiếp theo vẫn là token 1.
        rp.setMode(ReentrantPublisher.Mode.Accept, 0);
        assertEq(_mintAs(minter, address(rp), rpAlert, URI), 1);
    }
}
