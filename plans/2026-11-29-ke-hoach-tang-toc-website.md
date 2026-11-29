# Kế hoạch tăng tốc website Bin Spa

Ngày 29/11/2026. Ưu tiên giảm dữ liệu tải thừa và thời gian chờ API, sau đó tối ưu chuyển trang và tài nguyên máy chủ. Người dùng đã duyệt triển khai, cấu hình production, lưu ảnh trong Neon và xử lý lịch/thông báo tồn đọng. Bản phát hành đã lên `main` và website thật; kết quả nghiệm thu được cập nhật ở cuối tài liệu.

## Hiện trạng trước triển khai

- Website trước phát hành chạy `main` cũ; các cải tiến trong nhánh làm việc chưa có trên website thật.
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

## Kết quả triển khai ngày 29/11/2026

Website `https://binspa.id.vn` chạy bản ứng dụng `25d7e78` trên Render Free Ohio, dịch vụ `binspa-web-ohio` (`srv-dc5uh0s9v7es73c2ml60`). Neon hiện ở AWS Ohio; đưa backend về cùng vùng đã giảm thời gian chờ database. Tên miền gốc và `www` đã chuyển sang dịch vụ mới; `www` chuyển hướng về tên miền gốc. Dịch vụ Singapore `srv-d4eeq2p5pdvs73fr0hq0` được giữ lại, tắt tự deploy và tạm dừng sau khi kiểm tra website mới hoạt động. Không đăng ký gói trả phí.

Các thay đổi đã phát hành:

- Trang chủ chỉ gọi một API lấy sáu dịch vụ, dùng URL ảnh và thumbnail WebP 480 px. Cache thumbnail có giới hạn bộ nhớ; ảnh gốc vẫn có endpoint riêng.
- Kiểm tra kết nối PostgreSQL trước khi tái sử dụng, tái tạo kết nối cũ và đặt thời gian chờ kết nối hữu hạn. Gộp các GET giống nhau đang chạy; các thao tác ghi vẫn gửi riêng. Menu trong cổng nhân viên chuyển trang bằng router React.
- Gemini xử lý hàng đợi theo yêu cầu trên web, dùng model đã kiểm tra phản hồi được; không chờ máy chạy model da. Model C3 và Skinive trên máy cá nhân đi qua gateway có khóa riêng và Cloudflare Tunnel HTTPS `ai.binspa.id.vn`.
- Ảnh tải lên lưu trong bảng `stored_upload` của Neon. Đã chuyển năm ảnh đại diện còn tồn tại từ web cũ; ảnh da yêu cầu đúng quyền và không đọc được qua đường dẫn avatar công khai.
- Gunicorn dùng một worker với bốn luồng; health check `/health/live`. Đã bật cấu hình các tính năng hiện có được phát hành, gồm phân tích da, đề xuất dịch vụ, IoT/chấm công và các cổng React.
- Firmware ESP32 đã chuyển sang HTTPS, kiểm tra CA và đồng bộ giờ NTP. Firmware biên dịch thành công; chưa nạp và thử quẹt thẻ vì máy không phát hiện ESP32 qua USB.

### Số đo thực tế

| Phép đo | Kết quả |
| --- | --- |
| JSON danh mục trang chủ trước tối ưu | Khoảng 12,86 MB chưa nén, 36 dịch vụ và ảnh base64 |
| JSON danh mục sau tối ưu trên web thật | 5.642 byte chưa nén, sáu dịch vụ, không nhúng ảnh |
| API mới, Singapore, ba lần máy chủ sẵn sàng | 2,270 / 1,820 / 1,820 giây; trung vị 1,820 giây |
| Cùng API và dữ liệu, Ohio | 1,628 giây lần đầu; 0,315 / 0,323 giây các lần tiếp theo; trung vị 0,323 giây |
| Trang chủ thật trong trình duyệt kiểm tra | Một API danh mục; 284 ms, khoảng 1,9 kB truyền qua mạng; sáu ảnh thumbnail tải thành công |
| Gemini qua API hàng đợi thật | Thành công trong 4,195 giây; API danh mục trong khi AI chạy vẫn trả trong 0,595 giây |
| Phân tích ảnh tổng hợp qua web → tunnel → C3 → Neon | HTTP 200; tổng kiểm tra lưu, đọc và xóa 7,847 giây; ảnh lưu 1.650 byte |

Đây là các phép kiểm tra nhỏ trên máy thử, không phải p95 dưới tải hoặc cam kết tốc độ cho mọi mạng. Chưa nghiệm thu mục tiêu LCP, 30 mẫu mỗi API và tải đồng thời. Gói Free vẫn có thời gian chờ khi web vừa thức dậy sau lúc không có truy cập; chưa nâng gói để xử lý giới hạn này.

### Kiểm thử và dữ liệu

GitHub CI của bản phát hành đã thành công: [run 46244430859](https://github.com/dangkhoa18052004/SPA/actions/runs/46244430859). Backend 1.193 ca qua, frontend 106 ca qua, JavaScript 83 ca qua; các nhóm browser trong suite CI hoàn tất. Bộ backend local trên PostgreSQL thử nghiệm trước thay đổi tương thích migration có 1.191 ca qua; nhóm migration được kiểm tra lại riêng trên cả SQLite và PostgreSQL.

Đã phục hồi bản sao database thật vào database thử, chạy migration tới `20261129_0033`, so sánh số bản ghi nghiệp vụ và tổng tiền thanh toán/lương. Khi chạy migration production, giữ bốn bảng bảo mật nhân viên cũ bằng `PRESERVE_LEGACY_SECURITY_TABLES=true` để không phá phiên bản cũ trong lúc chuyển tiếp. Không có dữ liệu trong bốn bảng này trước chuyển đổi. Năm ảnh đại diện đã sao lưu và nhập vào Neon.

Kiểm tra production bằng dữ liệu tổng hợp riêng: Gemini thành công, C3 trả kết quả, ảnh da đã lưu trong Neon, chủ sở hữu đọc được ảnh (200), khách chưa đăng nhập bị từ chối (401), đường dẫn công khai bị chặn (404). Kết quả và tài khoản thử đã được xóa. IoT ping với khóa đang dùng trả 200, khóa sai trả 401; chưa kiểm tra thiết bị vật lý. Trình duyệt điện thoại 390 px mở danh sách dịch vụ không tràn ngang, không có lỗi JavaScript hoặc request thất bại trong hành trình kiểm tra; phiên khách chưa đăng nhập trả 401 ở API khôi phục phiên đúng dự kiến.

Worker thông báo đã chạy theo phê duyệt: tự hủy hai lịch quá hạn, hủy bốn tác vụ thông báo không còn phù hợp; vòng xử lý đầu ghi nhận gửi thất bại bằng 0. Không gửi lại hàng loạt thông báo cũ. Chưa kiểm chứng thư mới tới hộp thư khách thật; khóa Resend và tên miền gửi đã được kiểm tra hợp lệ.

### Vận hành và quay lại

Chạy trên máy chứa model:

```powershell
python scripts/start_local_services.py --notifications
```

Lệnh kiểm tra để không khởi động trùng tiến trình. `.env.deploy.local` có `RENDER_SERVICE_ID` của dịch vụ Ohio; gateway, tunnel token, PID và log được lưu ở các file riêng Git đã bỏ qua. Máy này cần bật và có mạng để C3, Skinive và worker thông báo hoạt động. Gemini trên web chạy độc lập. Chưa thiết lập tự khởi động cùng Windows.

Bản sao trước phát hành nằm tại `backups/deploy-20261129-150522/`: database dump PostgreSQL 18, ảnh đại diện và cấu hình Render được mã hóa bằng Windows DPAPI. Không đưa các file này lên Git. Tag Git `pre-release-2026-11-29` giữ commit trước phát hành `2d706e5`; `main` và `cleanup-v1` chứa bản mới.

Nếu lỗi vùng máy chủ, có thể khởi động lại Singapore, kiểm tra health rồi chuyển lại custom domain và CNAME `www`; không cần phục hồi database. Nếu lỗi mã ứng dụng, chọn bản mã tương thích schema hiện tại và triển khai lại. Bản cũ trước phát hành chưa đọc ảnh từ bảng mới, nên phải giữ phần đọc ảnh bền vững khi chuẩn bị rollback. Không tự hạ schema hoặc khôi phục dump cũ đè giao dịch phát sinh sau phát hành.

### Phần đo và tối ưu tiếp theo

1. Đo p95 các API lịch hẹn, hóa đơn, hội thoại và dashboard bằng dữ liệu thử đại diện; chỉ bổ sung index sau khi có kế hoạch truy vấn.
2. Đo LCP trên điện thoại và lượng JavaScript tải đầu; chunk chung khoảng 549 kB vẫn là mục tiêu tách tiếp nếu kết quả đo xác nhận cần thiết.
3. Sau khi cắm ESP32, nạp firmware và thử kết nối/quẹt thẻ trên dữ liệu thử. Kiểm tra một thông báo mới từ lúc tạo đến hộp thư đích khi có ca nghiệp vụ được phép.
4. Theo dõi dung lượng ảnh Neon, lỗi 5xx và thời gian thức dậy của Render Free. Mọi thay đổi gói trả phí hoặc schema tiếp theo cần được duyệt theo phạm vi mới.
