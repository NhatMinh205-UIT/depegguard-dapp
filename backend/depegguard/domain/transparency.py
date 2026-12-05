"""Minh bạch học thuật (§7 kế hoạch cũ; chuyển từ app/alert_store.TRANSPARENCY). Hai dòng cuối là BẮT BUỘC nêu."""
from __future__ import annotations

TRANSPARENCY = [
    {"name": "Tag đóng băng", "value": "freeze-ai-ml-2026-11-24", "source": "repo depegguard-ml"},
    {"name": "Luật nền", "value": "M0_dir, F1 = 0,321 (down 24h) / 0,173 (down 6h), 5coin", "source": "Phụ lục D1"},
    {"name": "FPR thực đo (LOEO, vùng sự kiện)", "value": "2,08% (M0_dir) – 4,85% (M2)", "source": "Phụ lục C1"},
    {"name": "Cảnh báo giả (walk-forward, 5coin)",
     "value": "M0 17–20, M0_dir 30–33, M2 11–27 giờ/tháng/coin; FPR thực 1,9–4,8%", "source": "hậu kiểm 14/11"},
    {"name": "Giới hạn mẫu", "value": "8 cụm sự kiện ở all, 4 ở 5coin", "source": "bảng điểm", "must": True},
    {"name": "Ca không bắt được", "value": "USDe: không báo ở FPR 1% tại mọi mốc từ −24h đến −1h",
     "source": "hậu kiểm 14/11 §2", "must": True},
]
