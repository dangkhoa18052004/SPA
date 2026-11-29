# Kế hoạch tăng tốc website Bin Spa

Ngày 29/11/2026. Ưu tiên giảm dữ liệu tải thừa và thời gian chờ API, sau đó tối ưu chuyển trang và tài nguyên máy chủ. Mã nguồn được lưu trên nhánh `cleanup-v1`; cập nhật website thật cần phê duyệt triển khai riêng.

## Hiện trạng đã xác định

- Website đang chạy `main` cũ. Những cải tiến trong nhánh làm việc chưa có trên website thật.
- Trang chủ gọi danh mục hai lần dù chỉ hiển thị sáu dịch vụ. Mỗi phản hồi cũ chứa ảnh base64, khoảng 12,86 MB JSON chưa nén với 36 dịch vụ; các lần đo trước ghi nhận API này mất khoảng 5–9 giây.
- Log máy chủ có lỗi kết nối PostgreSQL bị đóng bất ngờ. Cần đo truy vấn và xử lý kết nối thay vì chỉ tăng thời gian chờ trên trình duyệt.
- Build hiện có một JavaScript chunk khoảng 549 kB trước nén. Cần đo lượng JavaScript thực sự tải ở từng trang rồi tách các phần ít dùng.
- Một số lỗi mở trang lần đầu liên quan tới file JavaScript hoặc CSS của bản build cũ. Mã phục hồi đã được bổ sung ở local, cần kiểm chứng sau triển khai.

## Mục tiêu nghiệm thu

Đây là ngưỡng đề xuất, chưa phải tốc độ đã đạt trên website thật. Đo cùng dữ liệu, thiết bị và điều kiện mạng trước và sau mỗi đợt; tách lần máy chủ vừa khởi động khỏi lần máy chủ đã sẵn sàng.

| Chỉ số | Mục tiêu ban đầu |
| --- | --- |
| Danh mục sáu dịch vụ trang chủ | Một API danh mục, JSON dưới 50 kB, không nhúng ảnh base64 |
| API danh sách chính khi máy chủ đã sẵn sàng | p95 dưới 800 ms với dữ liệu đại diện |
| Nội dung chính trên điện thoại | LCP không quá 2,5 giây trong điều kiện mạng đo thống nhất |
| Chuyển trang trong cùng cổng React | Phản hồi giao diện trong 100 ms; dữ liệu dưới 1 giây khi cache còn hợp lệ |
| Lỗi file build cũ | Phục hồi tối đa một lần, không lặp tải lại hoặc làm mất biểu mẫu đang nhập |

Ghi ít nhất 30 mẫu cho mỗi API chính ở môi trường thử nghiệm, cùng kích thước phản hồi, số truy vấn SQL, lỗi HTTP và bộ nhớ. Thử tải đồng thời trên dữ liệu thử nghiệm; quan sát website thật bằng lượng truy cập kiểm tra nhỏ sau phát hành.

## Đợt đầu giảm dữ liệu và khắc phục lỗi mở trang

Mã nguồn đã có chế độ `images=url`, API ảnh riêng có ETag và cache ảnh, phân trang danh mục và tải bộ chọn dịch vụ khi mở. Trang chủ dùng một yêu cầu lấy sáu dịch vụ. API mặc định cũ vẫn được giữ để các phía sử dụng chưa nâng cấp tiếp tục hoạt động.

1. Chạy build, kiểm thử backend, frontend và các hành trình khách hàng, đặt lịch, tin nhắn, thanh toán trên database thử nghiệm.
2. Kiểm tra `/api/services?page=1&per_page=6&images=url`: không truy vấn cột ảnh nhị phân, ảnh hiển thị đúng và thay ảnh không giữ nội dung cũ quá thời gian cache dự kiến.
3. Kiểm tra một lần tải danh mục trang chủ, bộ chọn chưa mở không tải toàn bộ dịch vụ, danh mục điện thoại không tràn khung.
4. Đo với dữ liệu tương đương website thật. Phản hồi khoảng 2 kB trong fixture local chứng minh hướng giảm dữ liệu, không thay thế phép đo production.
5. Chạy `tests/page-load-recovery.playwright.js` và `tests/public-catalog-performance.playwright.js` để kiểm tra phục hồi lỗi tải trang và danh mục.

Mã nguồn chính: `app/routes/service_bp.py`, `app/services/recommendation_service.py`, `app/static/js/customers/main.js`, `app/static/js/customers/services.js`, `frontend/src/customer/Booking.tsx`, `frontend/src/chunk-recovery.ts`.

## Đợt tiếp theo tối ưu database và API

- Đo API lịch hẹn, hóa đơn, tin nhắn và dashboard; ưu tiên API chậm nhất theo p95. Giới hạn số dòng, chọn đúng cột và loại truy vấn lặp theo từng bản ghi.
- Thử `pool_pre_ping`, thời gian tái sử dụng kết nối và giới hạn pool phù hợp với database. Kiểm chứng tình huống kết nối bị đóng trước khi sửa cấu hình production.
- Tách truy vấn tổng hợp tốn thời gian khỏi danh sách cần hiện ngay. Không để trang lịch hẹn phải chờ báo cáo hoặc AI trả lời.
- Chỉ đề xuất index sau khi xem kế hoạch thực thi truy vấn. Thay schema cần phê duyệt riêng theo `AGENTS.md`.
- Chỉ tự thử lại yêu cầu đọc khi phù hợp. Tạo lịch, thu tiền và hoàn tiền phải có cơ chế chống gửi trùng và đối soát kết quả.

## Đợt tiếp theo tăng tốc chuyển trang và hiển thị

- Tái sử dụng router React hiện có trong cùng cổng; giữ hoạt động Back, mở tab mới và tải trực tiếp URL. Chuyển giữa các cổng dùng entry khác nhau vẫn tải đúng ứng dụng.
- Tách biểu đồ, báo cáo, xuất file và màn hình ít dùng khỏi gói JavaScript mở đầu; đo lại sau mỗi thay đổi.
- Gộp GET trùng nhau đang chạy và dùng cache ngắn khi phù hợp. Cache theo người dùng, vai trò và bộ lọc; xóa khi đăng xuất, đổi tài khoản hoặc cập nhật bản ghi.
- Giữ nội dung cũ khi tải trang kế tiếp nếu phù hợp, hiện skeleton cho vùng đang chờ và hủy yêu cầu lỗi thời để bộ lọc cũ không ghi đè dữ liệu mới.
- Chỉ prefetch trang liên quan khi người dùng chuẩn bị mở và mạng phù hợp. Không tải trước toàn bộ lịch hẹn, khách hàng hoặc dashboard.
- Tạo thumbnail WebP hoặc AVIF, lazy-load ảnh ngoài vùng nhìn thấy và đặt kích thước ảnh để tránh xô lệch bố cục. Cache công khai chỉ dành cho ảnh dịch vụ công khai; hồ sơ, ảnh da và tài chính giữ kiểm quyền riêng.

## Hạ tầng sau khi đo lại

Xác nhận vị trí database so với backend, thời gian khởi động sau khi dịch vụ nghỉ và giới hạn CPU thực tế. Chỉ đề xuất đổi gói Render, số worker Gunicorn, CDN, lưu trữ ảnh hoặc dịch vụ cache sau khi có số đo. Mỗi thay đổi có chi phí hoặc thay cấu hình production cần được duyệt riêng; chưa thêm Redis hay dịch vụ mới cho đợt đầu.

## Kiểm tra trước khi push

Build frontend, 101 ca Vitest, 83 ca JavaScript và cả bảy nhóm browser trong `python scripts/check_ui.py --suite ci` đều qua. Lần chạy backend toàn bộ có 1.128 ca qua, 43 ca bỏ qua và hai lỗi fixture migration; đã cập nhật fixture và chạy lại nhóm liên quan với kết quả 16 ca qua, bốn ca bỏ qua. Các ca PostgreSQL cần môi trường thử nghiệm hoặc CI được cấu hình tương ứng trước phát hành.

Bản staging không chứa file môi trường thật, khóa riêng, ảnh trong `uploads/` hoặc giá trị bí mật từ `.env` hiện tại. Lịch sử cũ vẫn chứa cấu hình và ảnh từng commit; phải thay các khóa cũ còn hiệu lực trước khi coi việc loại khỏi các commit mới là đủ bảo vệ bí mật.

## Phát hành và quay lại phiên bản trước

1. Push và kiểm tra trên nhánh riêng. Chưa merge vào `main` khi chưa được duyệt vì dịch vụ đang tự deploy từ `main`.
2. Trước triển khai, lưu commit đang chạy, cấu hình ở nơi riêng, bản sao database và ảnh tải lên. Kiểm tra migration của toàn bộ nhánh, gồm `20261128_0032_review_visibility.py`; tối ưu giao diện không chứng minh migration an toàn.
3. Tách lần phát hành tối ưu khỏi thay đổi nghiệp vụ chưa sẵn sàng. Chỉ triển khai các commit đã kiểm thử và được chọn cụ thể.
4. Sau phát hành, kiểm tra xem dịch vụ, đăng nhập, đặt và hủy lịch, mở lịch từ hội thoại đúng khách và dịch vụ, xem hóa đơn và luồng thanh toán ở chế độ kiểm tra. Theo dõi lỗi 5xx, API chậm và ảnh lỗi.
5. Nếu tốc độ xấu hơn hoặc hành trình chính lỗi, đưa mã về commit tốt rồi triển khai lại. Khi rollback trực tiếp không dùng được, có thể chuẩn bị và kiểm thử mã cũ ở localhost rồi push và deploy lại. Duy trì quy tắc bảo vệ bí mật và file riêng trong bản quay lại.

Rollback mã nguồn không tự khôi phục database, ảnh hoặc tiền đã giao dịch. Nếu có migration, kiểm tra tương thích với mã cũ và có kế hoạch dữ liệu riêng trước phát hành; không phục hồi database máy móc làm mất giao dịch mới.
