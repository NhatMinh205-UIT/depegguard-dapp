// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title DepegRegistry (KHUNG - chưa cài đặt)
/// @notice Sổ cảnh báo depeg on-chain. Đây chỉ là khung để team thảo luận.
/// @dev TODO (rubric mục 1): >=3 nghiệp vụ chính + >=2 ràng buộc logic.
///
/// Nghiệp vụ dự kiến (đề xuất, chưa chốt):
///   1. publishAlert   - công bố cảnh báo (coin, thời điểm, horizon, xác suất, CID bằng chứng)
///   2. attestOutcome  - xác minh kết quả sau khi hết horizon
///   3. getAlert / getAlertsByCoin - truy xuất
///
/// Ràng buộc dự kiến (đề xuất, chưa chốt):
///   - Phân quyền theo role (PUBLISHER, VERIFIER)
///   - Điều kiện hợp lệ: xác suất <= 100%, coin thuộc danh sách cho phép, không trùng
contract DepegRegistry {
    // TODO: kế thừa OpenZeppelin AccessControl
    // TODO: struct Alert, enum Outcome, mapping lưu trữ
    // TODO: events

    // function publishAlert(...) external { }
    // function attestOutcome(uint256 id, ...) external { }
    // function getAlert(uint256 id) external view returns (...) { }
    // function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory) { }
}
