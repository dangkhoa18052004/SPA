# FIX-03 — giờ Việt Nam và kế hoạch chuyển dữ liệu

Yêu cầu đã chốt: nghiệp vụ, ngày báo cáo và hiển thị dùng giờ Việt Nam. Không cần hỏi lại yêu cầu này. Tuy nhiên, nguồn giờ của dữ liệu lịch sử phải xác định theo cột/nguồn ghi; không suy đoán từ giờ trong ngày.

**Cập nhật từ chủ dự án ngày 07/11: chưa rõ dữ liệu cũ chỉ do app tạo hay từng import/chỉnh SQL.** Giữ nguyên lịch sử cho tới khi có manifest nguồn/cách xử lý được review; đây không phải phê duyệt giả định toàn bộ dữ liệu là UTC.

Đã bổ sung `scripts/audit_time_data.py` để chỉ đọc số dòng và số giá trị timestamp khác NULL, không xuất thời điểm cụ thể/ID/thông tin khách. DB cấu hình có 52 bảng chứa cột thời gian, 91 cột timestamp đang có dữ liệu; gồm 63 hóa đơn, 44 thanh toán, 14 purchase, 6 liệu trình, 7 item (6 package, 1 gift) và 109 notification job. Vì có dữ liệu lịch sử thật, không thể bỏ qua bước phân loại bằng giả định bảng rỗng. Báo cáo counts cục bộ: `output/cleanup-v1-2026-11-07/time-data-population.json`; chưa UPDATE/ALTER dữ liệu.

## Đã sửa và có thể kiểm chứng độc lập

`app/time_utils.py` tập trung `vn_now`, `utc_now`, `to_vietnam`, `vn_to_utc_naive`. Package, commission và appointment dùng chung đồng hồ VN; kiểm tra lịch quá khứ không còn phụ thuộc timezone máy chủ. Billing sử dụng cùng phép quy đổi có khai báo nguồn.

`ThanhToan.ngaythanhtoan` đang là UTC naive, trong khi package `paid_at` là VN naive. Analytics chuyển ranh giới ngày VN sang UTC để lọc service payment, rồi chuyển kết quả về VN trước khi group ngày/tháng. Package vẫn lọc theo VN. Không thay timestamp lưu trữ của các dòng cũ/mới trong bước sửa báo cáo này.

Kiểm thử bao gồm 00:00, 00:30, 06:59, 07:00, 23:59, đúng đầu ngày kế tiếp; giao tháng/năm và 29/02. Tổng dịch vụ, gói, tổng chung và số giao dịch được đối chiếu, không bỏ assertion doanh thu. Fixture BI cũ gán nhầm giờ VN trực tiếp vào cột UTC được chuyển sang giá trị UTC tương ứng, giữ nguyên assertion tiền/ngày nghiệp vụ.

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

## Thứ tự cutover cần thực hiện tiếp

1. Chốt manifest nguồn lịch sử cho từng cột: UTC/VN/mixed/aware; nguồn import hoặc ghi thủ công không rõ phải được phân loại rõ. Với mixed, ghi điều kiện chọn dòng/nguồn cụ thể, không dùng heuristic theo giờ.
2. Chuẩn bị migration chuyển dữ liệu có điều kiện và code đổi đồng thời writer/reader/comparator/serializer; thử upgrade/downgrade SQLite và PostgreSQL. Không áp dụng migration mới chỉ từ việc model default là utcnow.
3. Trên bản sao: đối chiếu row count, tổng tiền/điểm/buổi/hoa hồng; tổng theo ngày VN; deadline OTP/token/job/gift; không chạy provider thật. Chạy backup và restore drill, đối chiếu dữ liệu sau restore.
4. Lập gói phát hành chứa migration, code, asset/manifest cùng revision; mô tả rollback cả dữ liệu và code. Sau đó mới xin duyệt tác động DB vận hành theo AGENTS.md: “Do not modify database schemas without approval.”
5. Bảo trì/dừng writer trong cutover được duyệt; đối soát sau chuyển, rồi mới mở worker và web. Chưa thực hiện bước này trên DB cấu hình/hosted.

**FIX-03 chưa hoàn tất toàn hệ thống.** Sửa đúng báo cáo không thay thế việc chuyển storage, xác minh dữ liệu lịch sử và kiểm tra bảo mật/job. Không có migration thời gian được áp dụng trong checkpoint này.
