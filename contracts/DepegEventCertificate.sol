// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC721/extensions/ERC721URIStorage.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/// @title DepegEventCertificate — NFT (ERC-721) chứng nhận một cảnh báo đã ConfirmedDepeg
/// @notice KHUNG GIAO DIỆN (T2 - Bao). Chữ ký đã ĐÓNG BĂNG theo KE_HOACH §3.2. T2 điền logic:
///         chỉ mint khi alert tồn tại và outcome == ConfirmedDepeg (đọc từ DepegRegistry); mỗi alertId tối đa 1 NFT.
contract DepegEventCertificate is ERC721URIStorage, AccessControl {
    bytes32 public constant MINTER_ROLE = keccak256("MINTER_ROLE");

    constructor() ERC721("DepegGuard Event Certificate", "DGCERT") {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
    }

    function mintCertificate(address to, uint256 alertId, string calldata uri)
        external onlyRole(MINTER_ROLE) returns (uint256 tokenId)
    {
        to; alertId; uri;
        revert("TODO");
    }

    function linkCertificate(uint256 alertId, uint256 tokenId) external onlyRole(MINTER_ROLE) {
        alertId; tokenId;
        revert("TODO");
    }

    function verifyCertificate(uint256 tokenId)
        external view returns (uint256 alertId, address issuer, uint64 issuedAt)
    {
        tokenId;
        revert("TODO");
    }

    function supportsInterface(bytes4 interfaceId)
        public view override(ERC721URIStorage, AccessControl) returns (bool)
    {
        return super.supportsInterface(interfaceId);
    }
}
