// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title DepegEventCertificate (KHUNG - chưa cài đặt)
/// @notice NFT (ERC-721) chứng nhận một sự kiện depeg đã được xác nhận.
/// @dev TODO (rubric mục 4): >=1 contract token/NFT + >=2 nghiệp vụ token.
///
/// Nghiệp vụ dự kiến (đề xuất, chưa chốt):
///   - mintCertificate   - cấp NFT
///   - transfer          - chuyển (có sẵn trong ERC-721)
///   - verifyCertificate - xác thực chủ sở hữu / nguồn gốc
contract DepegEventCertificate {
    // TODO: kế thừa OpenZeppelin ERC721URIStorage + AccessControl
}
