// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";
import {DepegEventCertificate} from "../../contracts/DepegEventCertificate.sol";
import {CertificateFixture} from "./CertificateFixture.sol";

/// @notice Handler cho invariant: chuỗi ngẫu nhiên publish / attest / mint / mint lại / chuyển.
/// @dev Giữ một mô hình "ghost" viết độc lập với contract. Mỗi lần contract làm khác mô hình (mint được khi lẽ
///      ra không, hoặc ngược lại, hoặc sai tokenId) thì tăng `mismatches`; invariant đòi mismatches == 0.
///      (failOnRevert mặc định false: assert trong handler sẽ bị nuốt, nên dùng bộ đếm.)
contract CertificateHandler is Test {
    DepegRegistry internal immutable reg;
    DepegEventCertificate internal immutable cert;
    address internal immutable verifier;
    address internal immutable minter;
    address[] internal publishers;
    address[] internal holders;

    uint256[] public alerts;
    mapping(uint256 => address) public pubOf;
    mapping(uint256 => bool) public attested;
    mapping(uint256 => bool) public confirmed;
    mapping(uint256 => uint256) public ghostCertOf;   // alertId -> tokenId
    mapping(uint256 => uint256) public ghostAlertOf;  // tokenId -> alertId
    mapping(uint256 => address) public ghostOwner;    // tokenId -> chủ hiện tại
    uint256 public minted;
    uint256 public mismatches;
    uint256 public rejected;
    uint256 public transfers;
    uint64 internal nextPredTs = 1_600_000_000;

    constructor(
        DepegRegistry reg_, DepegEventCertificate cert_, address verifier_, address minter_,
        address[] memory publishers_, address[] memory holders_
    ) {
        reg = reg_;
        cert = cert_;
        verifier = verifier_;
        minter = minter_;
        publishers = publishers_;
        holders = holders_;
    }

    function alertsLength() external view returns (uint256) {
        return alerts.length;
    }

    function publish(uint256 p, bool up) external {
        address pub = publishers[p % publishers.length];
        uint64 predTs = nextPredTs;
        nextPredTs += 3600;
        vm.prank(pub);
        uint256 id = reg.publishAlert(
            "UST", predTs, 24, up ? DepegRegistry.Direction.Up : DepegRegistry.Direction.Down,
            4_027_313, 15_256, -24, "bafy-test"
        );
        alerts.push(id);
        pubOf[id] = pub;
    }

    /// Attest cảnh báo chưa xác minh đầu tiên kể từ vị trí i (không bỏ lượt khi trúng cảnh báo đã xác minh).
    function attest(uint256 i, int256 rawRealized) external {
        uint256 n = alerts.length;
        for (uint256 k = 0; k < n; k++) {
            uint256 id = alerts[(i + k) % n];
            if (attested[id]) continue;
            int32 realized = int32(bound(rawRealized, -3000, 3000));
            vm.prank(verifier);
            reg.attestOutcome(id, realized);
            attested[id] = true;
            confirmed[id] = reg.getAlert(id).outcome == DepegRegistry.Outcome.ConfirmedDepeg;
            return;
        }
    }

    /// Mint ngẫu nhiên: người nhận đúng publisher 3/4 số lần, uri rỗng 1/8 số lần. Phủ cả ca hợp lệ và bị chặn.
    function mint(uint256 i, uint256 toSel, uint8 uriSel) external {
        if (alerts.length == 0) return;
        uint256 id = alerts[i % alerts.length];
        address to = toSel % 4 != 0 ? pubOf[id] : holders[toSel % holders.length];
        _tryMint(id, to, uriSel % 8 == 0);
    }

    /// Mint có định hướng: chọn cảnh báo Confirmed chưa cấp đầu tiên kể từ vị trí i, cấp cho đúng publisher.
    /// Không có ca nào như vậy thì bỏ qua. Bảo đảm chuỗi ngẫu nhiên thực sự mint được nhiều token.
    function mintValid(uint256 i) external {
        uint256 n = alerts.length;
        for (uint256 k = 0; k < n; k++) {
            uint256 id = alerts[(i + k) % n];
            if (confirmed[id] && ghostCertOf[id] == 0) {
                _tryMint(id, pubOf[id], false);
                return;
            }
        }
    }

    function _tryMint(uint256 id, address to, bool emptyUri) internal {
        bool expectOk = !emptyUri && ghostCertOf[id] == 0 && confirmed[id] && to == pubOf[id];
        vm.prank(minter);
        try cert.mintCertificate(to, id, emptyUri ? "" : "ipfs://inv") returns (uint256 tokenId) {
            if (!expectOk || tokenId != minted + 1) mismatches++;
            minted++;
            ghostCertOf[id] = tokenId;
            ghostAlertOf[tokenId] = id;
            ghostOwner[tokenId] = to;
        } catch {
            if (expectOk) mismatches++;
            rejected++;
        }
    }

    /// Cố mint lại một cảnh báo đã có chứng nhận, cho chủ hiện tại hoặc publisher: luôn phải bị chặn.
    function remint(uint256 t, bool toOwner) external {
        if (minted == 0) return;
        uint256 tokenId = t % minted + 1;
        uint256 id = ghostAlertOf[tokenId];
        address to = toOwner ? ghostOwner[tokenId] : pubOf[id];
        vm.prank(minter);
        try cert.mintCertificate(to, id, "ipfs://again") returns (uint256) {
            mismatches++;
        } catch {
            rejected++;
        }
    }

    function transfer(uint256 t, uint256 toSel) external {
        if (minted == 0) return;
        uint256 tokenId = t % minted + 1;
        address from = ghostOwner[tokenId];
        address to = holders[toSel % holders.length];
        vm.prank(from);
        cert.safeTransferFrom(from, to, tokenId);
        ghostOwner[tokenId] = to;
        transfers++;
    }
}

/// @notice Invariant của Certificate v2 sau mọi chuỗi thao tác:
///   (1) mô hình ghost và contract không lệch nhau (mint được đúng khi và chỉ khi đủ điều kiện, tokenId liên tiếp);
///   (2) certificateOf và alertOf là song ánh giữa cảnh báo đã cấp và token đã mint (NC3, NC5);
///   (3) token là 1..minted, không có token nào ngoài khoảng đó (token ID từ 1, không nhảy số);
///   (4) mọi token trỏ tới cảnh báo ConfirmedDepeg (NC2), issuer là minter, chủ khớp mô hình (NC6).
contract CertificateInvariantTest is CertificateFixture {
    CertificateHandler internal handler;

    function setUp() public override {
        super.setUp();
        address publisher2 = makeAddr("publisher2");
        vm.prank(admin);
        reg.grantRole(PUBLISHER_ROLE, publisher2);

        address[] memory pubs = new address[](2);
        pubs[0] = publisher;
        pubs[1] = publisher2;
        address[] memory holders = new address[](5);
        holders[0] = publisher;
        holders[1] = publisher2;
        holders[2] = stranger;
        holders[3] = makeAddr("h1");
        holders[4] = makeAddr("h2");

        handler = new CertificateHandler(reg, cert, verifier, minter, pubs, holders);
        targetContract(address(handler));
    }

    function invariant_mo_hinh_khong_lech() public view {
        assertEq(handler.mismatches(), 0, "contract lam khac mo hinh ghost");
    }

    function invariant_NC3_NC5_song_anh_alert_token() public view {
        uint256 n = handler.alertsLength();
        uint256 withCert;
        for (uint256 i = 0; i < n; i++) {
            uint256 id = handler.alerts(i);
            uint256 tokenId = cert.certificateOf(id);
            assertEq(tokenId, handler.ghostCertOf(id), "certificateOf khac mo hinh");
            if (tokenId != 0) {
                withCert++;
                assertEq(cert.alertOf(tokenId), id, "alertOf khong tro nguoc ve canh bao");
            }
        }
        assertEq(withCert, handler.minted(), "so canh bao da cap khac so token");
        // Ba cảnh báo của fixture không do handler tạo: handler không bao giờ mint cho chúng.
        assertEq(cert.certificateOf(confirmedId), 0);
    }

    function invariant_token_lien_tiep_tu_1() public view {
        uint256 m = handler.minted();
        for (uint256 t = 1; t <= m; t++) {
            assertEq(cert.certificateOf(cert.alertOf(t)), t, "token khong tro ve chinh no");
        }
        try cert.ownerOf(m + 1) returns (address) {
            revert("ton tai token ngoai khoang 1..minted");
        } catch {}
        try cert.ownerOf(0) returns (address) {
            revert("ton tai token 0");
        } catch {}
    }

    function invariant_NC2_NC6_moi_token_hop_le() public view {
        uint256 m = handler.minted();
        for (uint256 t = 1; t <= m; t++) {
            (uint256 alertId, address issuer,) = cert.verifyCertificate(t);
            assertEq(uint8(reg.getAlert(alertId).outcome), uint8(DepegRegistry.Outcome.ConfirmedDepeg));
            assertEq(issuer, minter);
            assertEq(cert.ownerOf(t), handler.ghostOwner(t), "chu token khac mo hinh");
            assertEq(cert.tokenURI(t), "ipfs://inv");
        }
    }
}
