// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC721/extensions/ERC721URIStorage.sol";
import "@openzeppelin/contracts/access/extensions/AccessControlEnumerable.sol";
import {DepegRegistry} from "./DepegRegistry.sol";

/// @notice Phần Registry mà Certificate cần: chỉ đọc một cảnh báo.
interface IDepegRegistry {
    function getAlert(uint256 alertId) external view returns (DepegRegistry.Alert memory);
}

/// @title DepegEventCertificate v2 - NFT (ERC-721) chứng nhận một cảnh báo đã ConfirmedDepeg
/// @notice Mint và liên kết cảnh báo <-> token trong CÙNG một giao dịch (không còn linkCertificate).
///         Lần cấp đầu chỉ cho đúng người công bố cảnh báo; sau đó token chuyển tự do theo ERC-721.
/// @dev Ràng buộc (mã theo §G.2 bản kế hoạch):
///      NC1  chỉ MINTER_ROLE (trên Certificate, độc lập với Registry) được mint
///      NC2  cảnh báo tồn tại và outcome == ConfirmedDepeg
///      NC3  mỗi alertId tối đa một token, kể cả khi bị gọi lại từ onERC721Received
///      NC4  registry là immutable và có code
///      NC5  certificateOf/alertOf ghi ngay trong giao dịch mint
///      NC6  chuyển theo ERC-721 (OpenZeppelin)
///      NC7  tokenURI không rỗng
///      NC8  lần cấp đầu: to == alert.publisher
///      Thứ tự kiểm trong mintCertificate: NC1 -> NC7 -> NC3 -> tồn tại -> NC2 -> NC8.
///      Chống gọi lại: ghi toàn bộ trạng thái trước, _safeMint (có callback) ở cuối cùng.
contract DepegEventCertificate is ERC721URIStorage, AccessControlEnumerable {
    bytes32 public constant MINTER_ROLE = keccak256("MINTER_ROLE");

    struct Record {
        uint256 alertId;
        address issuer;   // ví MINTER đã ký giao dịch mint
        uint64  issuedAt; // block.timestamp lúc mint
    }

    IDepegRegistry public immutable registry;

    /// @notice alertId -> tokenId; 0 = chưa cấp (tokenId bắt đầu từ 1).
    mapping(uint256 => uint256) public certificateOf;
    mapping(uint256 => Record) private _records;
    uint256 private _last;

    event CertificateIssued(uint256 indexed tokenId, uint256 indexed alertId, address indexed to, address issuer);

    constructor(address registry_) ERC721("DepegGuard Event Certificate", "DGCERT") {
        require(registry_.code.length > 0, "registry khong hop le");
        registry = IDepegRegistry(registry_);
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
    }

    function mintCertificate(address to, uint256 alertId, string calldata uri)
        external onlyRole(MINTER_ROLE) returns (uint256 tokenId)
    {
        require(bytes(uri).length > 0, "uri rong");
        require(certificateOf[alertId] == 0, "da cap chung nhan");
        DepegRegistry.Alert memory a = registry.getAlert(alertId); // revert "alert khong ton tai" nếu không có
        require(a.outcome == DepegRegistry.Outcome.ConfirmedDepeg, "chua xac nhan depeg");
        require(to == a.publisher, "sai nguoi nhan");

        tokenId = ++_last;
        certificateOf[alertId] = tokenId;
        _records[tokenId] = Record({alertId: alertId, issuer: msg.sender, issuedAt: uint64(block.timestamp)});
        _setTokenURI(tokenId, uri);
        emit CertificateIssued(tokenId, alertId, to, msg.sender);

        _safeMint(to, tokenId); // cuối cùng: callback gọi lại mint cùng alertId sẽ gặp "da cap chung nhan"
    }

    /// @notice Xác thực một chứng nhận. Token không tồn tại thì revert ERC721NonexistentToken.
    function verifyCertificate(uint256 tokenId)
        external view returns (uint256 alertId, address issuer, uint64 issuedAt)
    {
        _requireOwned(tokenId);
        Record storage r = _records[tokenId];
        return (r.alertId, r.issuer, r.issuedAt);
    }

    /// @notice tokenId -> alertId. Token không tồn tại thì revert (alertId 0 không phải cảnh báo hợp lệ).
    function alertOf(uint256 tokenId) external view returns (uint256) {
        _requireOwned(tokenId);
        return _records[tokenId].alertId;
    }

    function supportsInterface(bytes4 interfaceId)
        public view override(ERC721URIStorage, AccessControlEnumerable) returns (bool)
    {
        return super.supportsInterface(interfaceId);
    }
}
