# FIX-03a / FIX-03b — giờ Việt Nam và dữ liệu lịch sử

## Quyết định ngày 07/11/2026

**FIX-03a làm ngay:** code mới ghi, đọc, so sánh và hiển thị theo VN. JWT/TOTP giữ nguyên epoch; cột timezone-aware giữ nguyên thời điểm thực. Code và kiểm thử đã triển khai ở `e89cbab`, không thay DB đang chạy.

**FIX-03b: chờ xác định nguồn dữ liệu.** Tạm dừng theo yêu cầu chủ dự án. Không viết migration cộng/trừ 7h cho dữ liệu cũ. A (tạo lại demo sau backup) hoặc B (mốc cutover, giữ nguyên lịch sử) chưa được chọn/thực hiện. Việc này không chặn INV/API/UI/CLEAN.

Contract dưới đây áp dụng cho dữ liệu mới do code mới tạo. Trước phát hành vào DB vận hành phải chốt cách xử lý lịch sử và kiểm tương thích theo A/B; chưa dùng bản mới trên DB legacy để thử.

## Contract code mới

- `vn_now()` trả datetime naive theo VN, độc lập timezone hệ điều hành. Python default/onupdate và writer nghiệp vụ dùng chung clock này.
- `vn_naive()` chuyển input có offset về wall time VN. `vn_iso()` trả ISO có `+07:00`; input aware giữ instant, input naive được hiểu theo contract VN mới.
- `unix_seconds()` / `vn_from_timestamp()` chuyển giữa representation VN và epoch chuẩn. JWT NumericDate và TOTP counter không cộng/trừ 7h.
- Cột aware công/lương/GPS vẫn lưu cùng instant. Serializer trình bày VN; ranh giới ngày VN được chuyển thành aware UTC khi truy vấn các cột này. SQLite trả naive của cột aware được helper công/lương gắn UTC trước khi format, không nhầm sang naive VN nghiệp vụ.
- Client dùng `Asia/Ho_Chi_Minh`, giữ offset đã có; không nối thêm `Z` hoặc `+07:00` vào ISO đã có offset.
- Default SQL `now()` trong schema cũ không đổi bằng DDL. ORM gửi giá trị VN tường minh; nguồn SQL/import ngoài ứng dụng phải khai báo timezone khi mở lại FIX-03b.

## Nhóm đã chuyển đồng bộ

| Nhóm | Writer / reader / comparator / serializer |
|---|---|
| Hóa đơn, thanh toán, BI | Model và cash/MoMo/VietQR/loyalty dùng VN; service và package cùng ngày báo cáo. Bỏ boundary/group bù 7h của contract UTC trước đây |
| Gói, liệu trình, hoa hồng | Default, activation/expiry/usage/gift, báo cáo và ISO cùng VN; giữ kiểm tra hạn và số buổi |
| Auth, OTP/reset, MFA/step-up | Deadline và phép so sánh cùng VN; JWT/TOTP epoch giữ nguyên; grant hết hạn không vượt JWT |
| Notification, AI queue/runtime | Enqueue, schedule, claim/retry/lease/heartbeat/cleanup cùng VN; không trừ thêm 7h từ giờ hẹn |
| Loyalty, CRM, skin, RFID, chat | Default, writer, bộ lọc, expiry và serializer cùng VN; bỏ suffix Z sai và phép bù giờ kép |
| Appointment, công/lương aware | Input offset chuẩn hóa trước validation/storage; aware giữ instant, hiển thị và ngày nghiệp vụ theo VN |
| React và JS đang dùng | Formatter VN, parse ISO có offset; fallback naive của dữ liệu mới theo VN; cache token JS đồng bộ |

[Ma trận 107 cột](time-columns.md) sinh từ model metadata bằng `python scripts/cleanup_inventory.py`, không đọc/sửa dòng dữ liệu. Default hiện tại không chứng minh nguồn lịch sử.

## Bằng chứng kiểm thử FIX-03a

- Full PostgreSQL tạm + SQLite trước retirement UI: **1.118 đạt**, không fail/skip, 507,95 giây (`output/cleanup-v1-2026-11-07/fix03a-full-final.log`). Vitest **73**, Node **59** ở checkpoint đó, build và các nhóm browser đạt. Số test sau retirement được ghi riêng trong progress.md.
- Bao gồm 00:00, 00:30, 06:59, 07:00, 23:59, đầu ngày kế tiếp, giao năm và 29/02; đối chiếu doanh thu dịch vụ/gói và số giao dịch.
- Epoch 59 vẫn là VN 07:00:59 ngày 01/01/1970 và TOTP counter 1. Booking nhận ISO UTC, lưu wall time VN và trả cùng instant. Attendance trả `+07:00` và giữ timestamp UTC gốc.
- Fixture từng dùng UTC được sửa theo contract mới; giữ assertions tiền, quyền, deadline, idempotency và cạnh tranh. Hai fixture đổi dịch vụ dùng ngày mai lúc 10:00 để không vô tình vượt cuối ca khi chạy test ban đêm.

## FIX-03b đang tạm dừng

Checkpoint chỉ đọc trước đây: 52 bảng có timestamp, 91 cột đang có dữ liệu; 63 hóa đơn, 44 thanh toán, 14 purchase, 6 liệu trình, 7 item và 109 notification job. Chủ dự án chưa rõ nguồn ứng dụng/import/SQL. Không dùng giờ trong ngày để suy đoán UTC/VN.

Khi mở lại: chốt A/B và manifest nguồn; backup/restore trên bản sao, đối chiếu row count, tiền/điểm/buổi/hoa hồng và deadline; sau đó mới soạn gói chuyển đổi cần thiết để duyệt. Không có migration thời gian hoặc thay đổi DB vận hành trong FIX-03a. Migration 0028/0029 là schema gift/index, không chuyển timestamp.
