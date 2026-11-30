# FIX-03a / FIX-03b — giờ Việt Nam và dữ liệu lịch sử

## Quyết định cập nhật ngày 08/11/2026

**FIX-03a làm ngay:** code mới ghi, đọc, so sánh và hiển thị theo VN. JWT/TOTP giữ nguyên epoch; cột timezone-aware giữ nguyên thời điểm thực. Code và kiểm thử đã triển khai ở `e89cbab`, không thay DB đang chạy.

**FIX-03b cập nhật 08/11:** sau phương án A ban đầu, chủ dự án yêu cầu gộp dữ liệu `Spa1` vào `Spa1_demo_v2` và giữ dữ liệu mới. Đã backup hai DB, gộp thử, gộp 2.512 dòng trên đích ở 0029; nội dung 70 bảng khớp dự kiến. Không sửa nguồn hoặc cộng/trừ giờ. **Giờ cũ giữ nguyên, chưa chứng minh đúng VN; chờ đối soát/chấp nhận cách giữ lịch sử**, xem [checklist phát hành](release-and-rollback.md). Việc này không chặn INV/API/UI/CLEAN.

Contract dưới đây áp dụng cho dữ liệu mới do code mới tạo. Theo yêu cầu import cập nhật, timestamp cũ đã được chép nguyên sang DB mới, không được tự coi đã chuẩn hóa VN. Chỉ chuyển dịch vụ sau khi DB mới và kết quả đối soát/cách giữ lịch sử được chủ dự án duyệt; DB nguồn và `.env` chưa đổi.

## Contract code mới

- `vn_now()` trả datetime naive theo VN, độc lập timezone hệ điều hành. Python default/onupdate và writer nghiệp vụ dùng chung clock này.
- `vn_naive()` chuyển input có offset về wall time VN. `vn_iso()` trả ISO có `+07:00`; input aware giữ instant, input naive được hiểu theo contract VN mới.
- `unix_seconds()` / `vn_from_timestamp()` chuyển giữa representation VN và epoch chuẩn. JWT NumericDate và TOTP counter không cộng/trừ 7h.
- Cột aware công/lương/GPS vẫn lưu cùng instant. Serializer trình bày VN; ranh giới ngày VN được chuyển thành aware UTC khi truy vấn các cột này. SQLite trả naive của cột aware được helper công/lương gắn UTC trước khi format, không nhầm sang naive VN nghiệp vụ.
- Client dùng `Asia/Ho_Chi_Minh`, giữ offset đã có; không nối thêm `Z` hoặc `+07:00` vào ISO đã có offset.
- Default SQL `now()` trong schema cũ không đổi bằng DDL. ORM gửi giá trị VN tường minh cho ghi mới. Import theo yêu cầu cập nhật giữ nguyên timestamp lịch sử; chưa xác minh ngữ nghĩa UTC/VN của chúng.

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

## FIX-03b — quyết định đã chốt, thực thi đang chờ

Checkpoint chỉ đọc ngày 07/11: 52 bảng có timestamp, 91 cột đang có dữ liệu; 63 hóa đơn, 44 thanh toán, 14 purchase, 6 liệu trình, 7 item và 109 notification job. Ngày 08/11, chủ dự án xác nhận đây là dữ liệu demo và chọn tạo lại. Không cần phân loại nguồn UTC/VN để backfill; cũng không suy đoán nguồn giờ từ giờ trong ngày.

Thực hiện theo checklist trong release-and-rollback.md khi chủ dự án tự làm/duyệt từng bước. Backup cũ chỉ dùng để lưu/khôi phục, không restore/copy vào DB demo mới; dữ liệu mới nhập qua UI/API của app và đối soát với giao dịch mới theo ngày VN, không yêu cầu bằng tổng demo cũ. Chưa chạy backup/tạo DB/upgrade/nhập demo/chuyển kết nối trên DB thật. Migration 0028/0029 là schema gift/index, không chuyển timestamp.
