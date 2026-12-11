"""Minh bạch học thuật (§7 kế hoạch cũ; chuyển từ app/alert_store.TRANSPARENCY). Hai dòng cuối là BẮT BUỘC nêu."""
from __future__ import annotations

# Viết bằng lời thường cho người xem demo; thuật ngữ gốc của báo cáo ML để trong ngoặc.
TRANSPARENCY = [
    {"name": "Phiên bản AI", "value": "freeze-ai-ml-2026-11-24 (đóng băng 24/11/2026)", "source": "repo depegguard-ml"},
    {"name": "Luật đơn giản để so sánh (M0_dir)", "value": "điểm F1 = 0,321 (giảm, 24 giờ) / 0,173 (giảm, 6 giờ)",
     "source": "báo cáo ML, phụ lục D1"},
    {"name": "Tỉ lệ báo động giả thực đo (FPR)", "value": "2,08% – 4,85%, đặt mục tiêu 1%", "source": "báo cáo ML, phụ lục C1"},
    {"name": "Báo động giả khi chạy theo thời gian",
     "value": "mô hình dùng (M2): 11–27 giờ báo động giả mỗi tháng mỗi coin; FPR thực 1,9–4,8%", "source": "hậu kiểm 14/11"},
    {"name": "Giới hạn mẫu", "value": "Ít sự kiện để học: 8 đợt depeg trong toàn bộ dữ liệu, chỉ 4 đợt thuộc 5 coin của dự án",
     "source": "bảng điểm ML", "must": True},
    {"name": "Ca không bắt được", "value": "USDe: AI không báo ở mốc nào từ 24 giờ đến 1 giờ trước sự kiện (ngưỡng báo động giả 1%)",
     "source": "hậu kiểm 14/11", "must": True},
]
