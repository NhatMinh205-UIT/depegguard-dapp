// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IERC721Errors} from "@openzeppelin/contracts/interfaces/draft-IERC6093.sol";
import {DepegRegistry} from "../../contracts/DepegRegistry.sol";
import {DepegEventCertificate} from "../../contracts/DepegEventCertificate.sol";
import {RegistryFixture} from "./RegistryFixture.sol";

/// @notice Fixture dùng chung cho test Solidity của DepegEventCertificate v2 (CV2-2, bản kế hoạch §G.2, §H.2).
/// @dev Sau setUp():
///      - Registry v2 như RegistryFixture (admin / publisher / verifier tách riêng).
///      - Certificate do admin deploy, trỏ vào Registry; ví `minter` giữ MINTER_ROLE trên Certificate (chỉ ví này).
///      - Ba cảnh báo của `publisher`: confirmedId (ConfirmedDepeg), noDepegId (NoDepeg), pendingId (Pending).
///      - Chưa có token nào.
abstract contract CertificateFixture is RegistryFixture {
    DepegEventCertificate internal cert;

    address internal minter = makeAddr("minter");
    bytes32 internal MINTER_ROLE;

    string internal constant URI = "ipfs://bafy-cert-1";
    int32 internal constant REALIZED_DEPEG = -2400;   // Down, <= -100 bps: ConfirmedDepeg
    int32 internal constant REALIZED_NONE = -10;      // Down, > -100 bps: NoDepeg
    uint256 internal constant MISSING_ID = 999;       // alertId chưa tồn tại

    uint256 internal confirmedId;
    uint256 internal noDepegId;
    uint256 internal pendingId;

    // Khai báo lại để dùng với vm.expectEmit (cùng chữ ký với contract).
    event CertificateIssued(uint256 indexed tokenId, uint256 indexed alertId, address indexed to, address issuer);
    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);
    event MetadataUpdate(uint256 _tokenId);

    function setUp() public virtual override {
        super.setUp();
        vm.prank(admin);
        cert = new DepegEventCertificate(address(reg));
        MINTER_ROLE = cert.MINTER_ROLE();
        vm.prank(admin);
        cert.grantRole(MINTER_ROLE, minter);

        confirmedId = _newConfirmed(PRED_TS);
        noDepegId = _publishAt(PRED_TS + 3600, HORIZON, DOWN);
        _attestAs(verifier, noDepegId, REALIZED_NONE);
        pendingId = _publishAt(PRED_TS + 7200, HORIZON, DOWN);
    }

    // --- tiện ích ---------------------------------------------------------------------------------------

    /// Cảnh báo mới của `publisher`, đã attest ConfirmedDepeg. predTs phải khác các cảnh báo đã có (RB5).
    function _newConfirmed(uint64 predTs) internal returns (uint256 id) {
        id = _publishAt(predTs, HORIZON, DOWN);
        _attestAs(verifier, id, REALIZED_DEPEG);
    }

    function _newConfirmedBy(address pub, uint64 predTs) internal returns (uint256 id) {
        id = _publishAs(pub, COIN, predTs, HORIZON, DOWN, SCORE, THETA, DEV, CID);
        _attestAs(verifier, id, REALIZED_DEPEG);
    }

    function _mintAs(address who, address to, uint256 alertId, string memory uri) internal returns (uint256) {
        vm.prank(who);
        return cert.mintCertificate(to, alertId, uri);
    }

    function _mintValid() internal returns (uint256) {
        return _mintAs(minter, publisher, confirmedId, URI);
    }

    function _expectNonexistent(uint256 tokenId) internal {
        vm.expectRevert(abi.encodeWithSelector(IERC721Errors.ERC721NonexistentToken.selector, tokenId));
    }

    function _outcome(uint256 alertId) internal view returns (DepegRegistry.Outcome) {
        return reg.getAlert(alertId).outcome;
    }
}
