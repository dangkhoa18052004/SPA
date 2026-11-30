# Áp dụng giảm giá dịch vụ vào bản demo — 08/11/2026

Chủ dự án đã duyệt áp dụng migration 0031 vào `Spa1_demo_v2` và đưa tính năng vào bản demo. Commit source `9f67c92` được fast-forward vào nhánh `cleanup-v1`; không merge main, push hoặc triển khai cloud. Bản chuẩn bị trong worktree `SPA-service-discounts` vẫn được giữ để tham chiếu QA.

## Backup, thử trước và áp dụng

- DB đích xác nhận ở `20261108_0030`, `.env` trỏ đúng `Spa1_demo_v2` tại localhost:5432.
- Backup preflight `backups/service-discounts-0031-20261108/Spa1_demo_v2-preflight.dump` (18.897.248 byte), đọc archive và restore thành công vào DB tạm. Upgrade bản tạm lên 0031; nội dung mọi dòng của 65 bảng nghiệp vụ và sequence giữ nguyên. DB tạm đã xóa sau kiểm.
- Dừng đúng hai cây tiến trình web/supervisor của project, tổng bảy Python process, sau khi xác nhận không có notification/AI job đang processing. Không dừng terminal của chủ dự án, PostgreSQL hoặc ứng dụng khác. Các worker đi kèm supervisor được dừng và không tự mở lại.
- Tạo backup chốt ngay sau khi dừng writer: `backups/service-discounts-0031-20261108/Spa1_demo_v2-before-0031.dump` (18.897.247 byte); đọc archive thành công. Bản preflight đã thử restore; không tuyên bố restore riêng lần nữa với bản chốt này.
- Áp dụng đúng `20261108_0031` bằng Flask/Alembic từ source đã duyệt. Chỉ thêm `dichvu.discount_rules`, `chitietlichhen.price_snapshot`, `chitiethoadon.price_snapshot` kiểu JSON nullable; dữ liệu cũ có giá trị NULL. Không backfill, không đổi giá/giờ cũ hoặc sequence, không sửa `Spa1`.
- So sánh fingerprint từng dòng (ảnh bytea so bằng nội dung), số dòng và sequence của tất cả 65 bảng trước/sau và sau khi web khởi động: khớp. `.env` cũng giữ nguyên theo hash trước/sau.

## Web đang chạy

Frontend TypeScript/Vite đã build tại project gốc. Web-only khởi động lại bằng helper local trong `output/service-discounts-rollout-20261108/serve_web.py`, debug/reloader tắt, không khởi động worker/provider:

- HTTPS cổng **5000**, bind 0.0.0.0, giữ nguyên chứng chỉ `instance/dev-localhost.crt` và key. Fingerprint chứng chỉ HTTPS trước/sau khớp.
- HTTP cổng **5097**, bind 127.0.0.1, giữ địa chỉ chạy thử.
- Health ready, trang login và JS entry mới trên cả hai cổng: **200**. Hash JS được phục vụ khớp file build tại project gốc.

Muốn cấu hình: mở `/admin/services` → **Sửa** dịch vụ → **Giảm giá dịch vụ** → **Thêm chương trình giảm giá**. Tải lại trang bằng Ctrl+F5 để thay bundle cũ. Chưa tạo chương trình hoặc đổi giá dịch vụ thật trong quá trình triển khai; chủ dự án tự cấu hình chương trình mong muốn. Quy tắc và phạm vi: [service-discounts.md](service-discounts.md).

## Kiểm chứng sau áp dụng

- App test client kết nối DB thật với PostgreSQL `default_transaction_read_only=on`; GET danh sách dịch vụ admin, cấu hình hạng (`policy.tiers`), quote theo khách và catalog phân trang đều **200**. Danh sách admin có `discount_rules`. Không đăng nhập bằng mật khẩu, không reset tài khoản hoặc tạo giao dịch demo trên DB đích.
- Audit schema read-only: 65 bảng nghiệp vụ, không thiếu/thừa bảng, không lệch cột/type/FK/index; chỉ hai comment OTP khách hàng cũ khác model (đã có trước rollout).
- Bằng chứng local: `backups/service-discounts-0031-20261108/{preflight,applied,trial-fingerprints,live-fingerprints,post-startup-verification}.json`, archive/log cùng thư mục. `output/service-discounts-rollout-20261108/` giữ build log, smoke JSON, schema audit, metadata web/certificate và helper áp dụng. Không commit backup, secret hoặc runtime artifacts.
- Kiểm thử tính năng trước áp dụng: 77 Vitest/build, 124 kiểm thử tích hợp, full backend 1.102 đạt và hai lỗi fixture đã sửa/chạy lại trong nhóm 22 đạt; browser catalog/booking và hành trình riêng Vàng/Bạc/guest đã đạt. Chi tiết lịch sử từng lượt ở [biên bản tính năng](service-discounts.md).

Chưa kiểm chuyển khoản ngân hàng thật hoặc hosted CI. Worker notification/AI không được tự bật lại theo phạm vi đã duyệt. Không đánh dấu mục FIX-03b đối soát giờ/doanh thu lịch sử là hoàn tất vì việc áp dụng tính năng mới này.
