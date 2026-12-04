# Bộ ảnh giao diện Bin Spa

Chụp lại ngày **04/12/2026** từ giao diện thực của dự án, sau các cập nhật nhiều cơ sở, logo, ngôn ngữ, menu điện thoại và ô ngày hẹn.

## Dữ liệu và cách chụp

- Fixture: `tests/readme_ui_preview.py`, tái sử dụng bộ demo nhiều cơ sở, chạy **SQLite trong bộ nhớ** tại loopback. Không truy vấn database vận hành.
- Khách hàng, nhân viên, email `example.com`, số điện thoại và các chỉ số kinh doanh đều được tạo cho demo. Cơ sở dùng tên A/B và địa chỉ minh họa.
- Logo và ảnh không gian dùng tài nguyên có sẵn của dự án. Gói trong ảnh dùng ảnh minh họa, không lấy ảnh cá nhân từ upload.
- Fixture không gửi email, gọi model AI, đối soát ngân hàng hoặc thanh toán. Tài khoản ngân hàng trong cấu hình demo là số giả.
- Script chụp chỉ xem trang, chọn dịch vụ/ngày/cơ sở và bộ lọc; không gửi yêu cầu đặt lịch hay mua gói.
- Playwright CLI chụp PNG trực tiếp ở desktop **1440 × 1000** và mobile **390 × 844**. Đã chờ dữ liệu/phông chữ/ảnh, kiểm tra console, request lỗi và tràn ngang trước khi công khai.

## Chụp lại

Build frontend trước, rồi chạy:

```bash
python tests/readme_ui_preview.py --port 5098 --all-ui
```

Trong terminal khác:

```bash
playwright-cli -s=readme-gallery open http://127.0.0.1:5098/
playwright-cli -s=readme-gallery run-code --filename=tests/readme-gallery.playwright.js
playwright-cli -s=readme-gallery close
```

Đóng fixture bằng Ctrl+C. Endpoint `__qa` chỉ tồn tại trong server kiểm thử này; không dùng công cụ chụp với tên miền online.

## Danh mục

| Ảnh | Nội dung |
| --- | --- |
| [01-customer-home.png](01-customer-home.png) | Trang chủ, logo thật và ba nhóm hướng dẫn. |
| [02-service-catalog.png](02-service-catalog.png) | Danh mục, tìm kiếm và giá dịch vụ. |
| [03-customer-booking.png](03-customer-booking.png) | Ngày giờ, khung giờ trống và nguồn thanh toán/lượt gói. |
| [04-admin-dashboard.png](04-admin-dashboard.png) | Tổng quan công việc và lịch phục vụ. |
| [05-admin-appointments.png](05-admin-appointments.png) | Lịch hẹn có cột và bộ lọc cơ sở. |
| [06-branches-and-staff.png](06-branches-and-staff.png) | Nhân viên, cơ sở và vai trò quản lý. |
| [07-package-detail.png](07-package-detail.png) | Gói, hạn sử dụng và khu vực mua bằng VietQR. |
| [08-business-reports.png](08-business-reports.png) | Báo cáo theo ngày và cơ sở, tách thực thu dịch vụ/bán gói. |
| [09-mobile-booking.png](09-mobile-booking.png) | Chọn ngày hẹn trên điện thoại. |
| [10-mobile-navigation.png](10-mobile-navigation.png) | Menu mở ở vị trí đang cuộn, ngay dưới navbar. |

Log kiểm tra chi tiết nằm trong `output/ui-review/` và được Git bỏ qua. Các ảnh/báo cáo QA có dữ liệu vận hành không thuộc gallery này.
