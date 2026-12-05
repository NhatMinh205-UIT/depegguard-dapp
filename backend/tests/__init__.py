# Package (không để trống tên module): conftest ở đây được nạp là `tests.conftest`, không đè `conftest` của tests/ ở gốc
# (test cũ ở gốc có `from conftest import ...`; thiếu tệp này thì chạy `pytest` từ gốc sẽ hỏng ~194 test).
