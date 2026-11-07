# FIX-03a / FIX-03b — code giờ Việt Nam và dữ liệu lịch sử

## Quyết định mới của chủ dự án ngày 07/11/2026

- **FIX-03a làm ngay:** code mới ghi/đọc/so sánh/hiển thị theo giờ VN, từng nhóm writer/reader/comparator/serializer cùng thay đổi. JWT/TOTP giữ nguyên epoch; cột timezone-aware giữ nguyên instant. Kiểm thử trên DB cô lập, không đổi DB đang chạy.
- **FIX-03b tạm dừng: chờ xác định nguồn dữ liệu.** Không viết migration cộng/trừ 7h cho dữ liệu cũ, không sửa dữ liệu/schema DB đang chạy. Phương án dự kiến A (tạo lại demo sau backup) hoặc B (mốc cutover, lịch sử giữ nguyên) chưa được chọn; không tự thực hiện A/B.
- Nguồn lịch sử chưa rõ không chặn INV/API/UI/CLEAN hoặc triển khai code FIX-03a. Các mô tả migration/backfill bên dưới là hồ sơ cũ, không phải công việc đang được phép thực hiện; phải được đánh giá lại khi mở FIX-03b.

Contract code FIX-03a áp dụng cho dữ liệu mới do phiên bản mới tạo. Không tự diễn giải lại dòng lịch sử không rõ nguồn hoặc chạy code mới trên DB legacy để thử. Trước phát hành vào DB có dữ liệu cũ, cần phương án A/B được chốt và kiểm chứng tương thích; việc chuẩn bị source/test độc lập tiếp tục bình thường.

Yêu cầu đã chốt: nghiệp vụ, ngày báo cáo và hiển thị dùng giờ Việt Nam. Không cần hỏi lại yêu cầu này. Tuy nhiên, nguồn giờ của dữ liệu lịch sử phải xác định theo cột/nguồn ghi; không suy đoán từ giờ trong ngày.

**Cập nhật từ chủ dự án ngày 07/11: chưa rõ dữ liệu cũ chỉ do app tạo hay từng import/chỉnh SQL.** Giữ nguyên lịch sử cho tới khi có manifest nguồn/cách xử lý được review; đây không phải phê duyệt giả định toàn bộ dữ liệu là UTC.

Đã bổ sung `scripts/audit_time_data.py` để chỉ đọc số dòng và số giá trị timestamp khác NULL, không xuất thời điểm cụ thể/ID/thông tin khách. DB cấu hình có 52 bảng chứa cột thời gian, 91 cột timestamp đang có dữ liệu; gồm 63 hóa đơn, 44 thanh toán, 14 purchase, 6 liệu trình, 7 item (6 package, 1 gift) và 109 notification job. Vì có dữ liệu lịch sử thật, không thể bỏ qua bước phân loại bằng giả định bảng rỗng. Báo cáo counts cục bộ: `output/cleanup-v1-2026-11-07/time-data-population.json`; chưa UPDATE/ALTER dữ liệu.

## Đã sửa và có thể kiểm chứng độc lập

`app/time_utils.py` tập trung `vn_now`, `vn_naive`, `vn_iso`, `unix_seconds`, `vn_from_timestamp` và các helper UTC tường minh. Python default/onupdate và writer naive dùng VN; input aware chuẩn hóa về VN trước validation/storage; ISO trả `+07:00`. JWT/TOTP giữ epoch; công/lương/GPS aware giữ instant và chuyển đúng boundary ngày VN. Default SQL `now()` cũ không đổi bằng DDL; ORM truyền giá trị VN, nguồn SQL/import phải xác định riêng khi mở FIX-03b.

Code mới của hóa đơn/thanh toán, gói/liệu trình/hoa hồng, auth/OTP/reset/MFA, notification/AI/runtime, loyalty/CRM/skin/RFID/chat đã chuyển đồng bộ clock, deadline, comparator và serializer. Service payment và package cùng dùng ngày VN; bỏ phép bù boundary/group 7h của contract cũ. Notification không trừ lại 7h từ giờ hẹn. Frontend dùng `Asia/Ho_Chi_Minh`, giữ offset có sẵn, không nối `Z` sai hoặc nhân đôi offset. Không thay dòng dữ liệu lịch sử.

Kiểm thử bao gồm 00:00, 00:30, 06:59, 07:00, 23:59, đúng đầu ngày kế tiếp; giao tháng/năm và 29/02. Giữ assertions doanh thu, quyền, deadline và cạnh tranh. Epoch 59 vẫn là VN 07:00:59 ngày 01/01/1970, TOTP counter 1; booking ISO UTC giữ instant khi lưu VN; attendance trả +07 và cùng timestamp gốc. Full PostgreSQL tạm/SQLite: **1.118 đạt**, không fail/skip, 507,95 giây; Vitest **73**, Node **59**, build đạt. Logs `output/cleanup-v1-2026-11-07/fix03a-*`.

## Danh sách cột và các nhóm phải chuyển cùng nhau

[Ma trận từng cột](time-columns.md) được tạo lại bằng `python scripts/cleanup_inventory.py`. Ma trận ghi rõ default, aware/naive và hai nguồn đã biết là mixed; không phải lệnh UPDATE.

| Nhóm | Writer và reader phải đi cùng | Quy tắc dữ liệu lịch sử |
|---|---|---|
| Hóa đơn/thanh toán UTC | Model `HoaDon.ngaylap`, `ThanhToan.ngaythanhtoan`; cash/MoMo/VietQR/loyalty; billing/analytics/BI | Chỉ +7h cho nguồn xác nhận là UTC. Sau cutover bỏ phép chuyển boundary UTC vừa bổ sung, nếu storage đã hoàn toàn VN; giữ ca kiểm thử hiện tại làm gate |
| Gói/liệu trình/hoa hồng | Package/commission model defaults, local_now, item/usage serializer, expiry và report | Giữ purchase/paid/activation/expiry/earned/voided đã lưu VN. Purchase created_at có explicit VN nhưng default UTC; item created_at phân biệt gift VN và package UTC. Không cộng cả bảng |
| Auth/OTP/reset/MFA/step-up | Tạo, xác thực, hết hạn, setup, audit và serializer cùng phiên bản | Đổi cả deadline lẫn đồng hồ so sánh; kiểm deadline đang sống trên bản sao. JWT exp NumericDate và TOTP counter giữ nguyên epoch, chỉ chuyển representation khi cần |
| Notification/AI queue/runtime | Enqueue, schedule, claim, retry, lease, heartbeat, cleanup và readiness | Chuyển cả scheduled/started/processing/completed/expiry và tất cả phép so sánh. Không dịch giờ hẹn VN thêm lần nữa khi tính reminder |
| Loyalty/reward/CRM/skin/RFID/chat | Model + writer + expiry/bộ lọc + serializer | Bỏ suffix `Z` ở những serializer đổi sang wall time VN; ISO phải có `+07:00` hoặc hợp đồng VN rõ ràng. Không trộn UTC mới với VN cũ trong cùng cột |
| Attendance/payroll aware | Giá trị có timezone, ngày làm việc, snapshot công/lương | Giữ đúng thời điểm tuyệt đối và epoch; trình bày `+07:00`, ngày công theo VN. `timestamptz` PostgreSQL biểu diễn cùng một instant, không UPDATE cộng 7h |

## Hồ sơ FIX-03b tạm dừng — không thực hiện các bước dưới đây

1. Chốt manifest nguồn lịch sử cho từng cột: UTC/VN/mixed/aware; nguồn import hoặc ghi thủ công không rõ phải được phân loại rõ. Với mixed, ghi điều kiện chọn dòng/nguồn cụ thể, không dùng heuristic theo giờ.
2. Chuẩn bị migration chuyển dữ liệu có điều kiện và code đổi đồng thời writer/reader/comparator/serializer; thử upgrade/downgrade SQLite và PostgreSQL. Không áp dụng migration mới chỉ từ việc model default là utcnow.
3. Trên bản sao: đối chiếu row count, tổng tiền/điểm/buổi/hoa hồng; tổng theo ngày VN; deadline OTP/token/job/gift; không chạy provider thật. Chạy backup và restore drill, đối chiếu dữ liệu sau restore.
4. Lập gói phát hành chứa migration, code, asset/manifest cùng revision; mô tả rollback cả dữ liệu và code. Sau đó mới xin duyệt tác động DB vận hành theo AGENTS.md: “Do not modify database schemas without approval.”
5. Bảo trì/dừng writer trong cutover được duyệt; đối soát sau chuyển, rồi mới mở worker và web. Chưa thực hiện bước này trên DB cấu hình/hosted.

**FIX-03a đã có code và kiểm thử riêng; FIX-03b: chờ xác định nguồn dữ liệu.** Bảng quy tắc lịch sử và thứ tự backfill trên đây chỉ là hồ sơ cũ để xem lại khi chủ dự án chọn A/B, không phải lệnh thực hiện. Không có migration thời gian hoặc thay đổi DB vận hành trong checkpoint này.
