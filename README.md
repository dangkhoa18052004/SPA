<div align="center">

<img src="app/static/images/logo.jpg" alt="Logo Bin Spa" width="88" />

# Bin Spa

**Đặt lịch, chăm sóc khách hàng và quản lý spa theo từng cơ sở.**

[Website](https://binspa.id.vn) · [Giao diện](#giao-diện) · [Tính năng](#tính-năng) · [Chạy local](#chạy-local) · [Kiểm thử](#kiểm-thử)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-173F35?logo=flask&logoColor=white)
![React](https://img.shields.io/badge/React-18-087EA4?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
[![Quality checks](https://github.com/dangkhoa18052004/SPA/actions/workflows/quality.yml/badge.svg)](https://github.com/dangkhoa18052004/SPA/actions/workflows/quality.yml)

</div>

![Trang chủ Bin Spa](docs/images/readme/01-customer-home.png)

Ứng dụng web phục vụ đồ án tốt nghiệp, kết nối website khách hàng, cổng nhân viên và trang quản trị. Backend Flask xử lý nghiệp vụ và phân quyền; React/TypeScript cùng Jinja cung cấp giao diện; PostgreSQL lưu dữ liệu.

Bộ ảnh được chụp lại ngày **04/12/2026** từ giao diện hiện tại. Tài khoản khách hàng, nhân viên, lịch hẹn và số liệu trong ảnh là **dữ liệu demo trong SQLite riêng**, không lấy từ database vận hành. Logo và tài nguyên thương hiệu dùng tài sản có sẵn của dự án. [Chi tiết bộ ảnh](docs/images/readme/README.md).

## Giao diện

### Khách hàng

| Dịch vụ và giá | Chọn ngày hẹn |
| :---: | :---: |
| [![Tìm dịch vụ và xem giá](docs/images/readme/02-service-catalog.png)](docs/images/readme/02-service-catalog.png) | [![Chọn ngày giờ và xem tóm tắt lịch hẹn](docs/images/readme/03-customer-booking.png)](docs/images/readme/03-customer-booking.png) |
| Tìm kiếm, lọc nhóm dịch vụ và xem thời lượng. | Chọn cơ sở, dịch vụ, ngày giờ và nhân viên phù hợp. |

### Vận hành và phân quyền theo cơ sở

![Tổng quan công việc và kinh doanh](docs/images/readme/04-admin-dashboard.png)

| Lịch hẹn | Nhân viên và cơ sở |
| :---: | :---: |
| [![Lịch hẹn có thông tin cơ sở](docs/images/readme/05-admin-appointments.png)](docs/images/readme/05-admin-appointments.png) | [![Nhân viên được phân về từng cơ sở](docs/images/readme/06-branches-and-staff.png)](docs/images/readme/06-branches-and-staff.png) |
| Xem khách, dịch vụ, người phục vụ và trạng thái. | Mỗi nhân viên thuộc một cơ sở; quản lý nhận quyền theo nơi được phân. |

| Gói và liệu trình | Báo cáo kinh doanh |
| :---: | :---: |
| [![Thông tin gói và khu vực mua gói](docs/images/readme/07-package-detail.png)](docs/images/readme/07-package-detail.png) | [![Báo cáo theo ngày và cơ sở](docs/images/readme/08-business-reports.png)](docs/images/readme/08-business-reports.png) |
| Theo dõi giá, số buổi, hạn dùng và thanh toán VietQR. | Phân biệt thực thu dịch vụ, bán gói, khách hàng và công lương. |

<details>
<summary><strong>Giao diện điện thoại</strong></summary>

<p align="center">
  <img src="docs/images/readme/09-mobile-booking.png" alt="Chọn ngày hẹn trên điện thoại" width="280" />
  &nbsp;&nbsp;
  <img src="docs/images/readme/10-mobile-navigation.png" alt="Menu mở tại vị trí đang cuộn" width="280" />
</p>

Menu mở ngay dưới navbar và giữ vị trí cuộn. Ô ngày hẹn có một viền focus; các bảng chuyển sang thẻ trên màn hình nhỏ.

</details>

## Tính năng

| Không gian | Chức năng |
| --- | --- |
| **Khách hàng** | Đăng ký, xác minh OTP, đăng nhập, khôi phục mật khẩu, hồ sơ, đặt/đổi/hủy lịch theo điều kiện, liệu trình, đánh giá và nhắn tin. |
| **Lễ tân** | Tiếp nhận lịch, quản lý hồ sơ khách, phân công phục vụ, bán gói, thu tiền và xem chứng từ theo quyền. |
| **Nhân viên** | Lịch khách và ca làm được phân công, chấm công GPS, yêu cầu chỉnh công, theo dõi thu nhập và phiếu lương. |
| **Quản lý** | Điều phối và quản lý hoạt động tại cơ sở được phân, duyệt công, xử lý lương, chăm sóc khách hàng và báo cáo theo quyền. |
| **Admin** | Quản lý toàn hệ thống, cơ sở, nhân viên, danh mục, chính sách GPS và bộ lọc/báo cáo liên cơ sở. |

### Nhiều cơ sở

- Khách chọn cơ sở khi đặt lịch nếu có nhiều địa điểm. Địa chỉ liên kết tới bản đồ dùng tọa độ được cấu hình trong admin.
- Khách có thể đổi cơ sở cho lịch tương lai chưa bắt đầu, theo kiểm tra giờ trống và nhân viên của cơ sở mới.
- Mỗi nhân viên thuộc **một cơ sở**. Nhân viên có vai trò **Quản lý** tự nhận quyền quản lý cơ sở được phân; không cần duyệt quyền lần nữa.
- Lịch hẹn, ca làm và các nghiệp vụ có kiểm tra phạm vi cơ sở tại API. Admin có bộ lọc theo cơ sở; nhân viên sử dụng phạm vi được cấp.
- Lịch hẹn, hóa đơn và giao dịch bán gói lưu liên kết cơ sở. Dữ liệu lịch sử chưa được phân bổ hiển thị **Chưa gắn cơ sở**, không tự gán lại doanh thu cũ.

### Thanh toán, chăm sóc và ngôn ngữ

- Giá dịch vụ được chốt khi đặt lịch; điểm thưởng/voucher áp dụng theo điều kiện. Gói có số buổi, hạn dùng và dịch vụ tặng 0đ.
- Hỗ trợ thu tiền mặt và VietQR/SePay khi được cấu hình. Liệu trình mua mới kích hoạt sau khi thanh toán được xác nhận. MoMo Sandbox phục vụ thử nghiệm.
- Chat, email, gợi ý dịch vụ, trợ lý AI và phân tích da được bật theo cấu hình; không mặc định gọi các dịch vụ bên ngoài khi chạy fixture.
- Chọn **Tiếng Việt/English** trên navbar. Lựa chọn được giữ khi sang trang đăng nhập, đăng ký hoặc tải lại; form tài khoản không có bộ chọn ngôn ngữ lặp.

## Công nghệ và cấu trúc

| Thành phần | Công nghệ |
| --- | --- |
| Backend | Python 3.12, Flask, SQLAlchemy, Flask-Migrate/Alembic, Gunicorn |
| Frontend | React 18, TypeScript, Vite, Ant Design, Tailwind CSS, Jinja |
| Dữ liệu | PostgreSQL; SQLite cho fixture kiểm thử độc lập |
| Xác thực | Mật khẩu băm, JWT/cookie phiên, thu hồi phiên bằng phiên bản tài khoản, kiểm quyền tại API |
| Tích hợp tùy chọn | VietQR/SePay, Resend/SMTP, Gemini, AI phân tích da, ESP32/RFID |

```text
app/                 Route, API, nghiệp vụ, model và giao diện Jinja
frontend/src/        Giao diện React/TypeScript và CSS
migrations/          Lịch sử schema database
tests/               Kiểm thử và fixture demo độc lập
scripts/             Kiểm tra, migration, backup/restore và công cụ vận hành
docs/images/readme/  Bộ ảnh demo đã kiểm tra để công khai
iot/                 Firmware ESP32/RFID và mẫu cấu hình
```

## Chạy local

Cần Python 3.12, Node.js **22.12+**, npm, Git và PostgreSQL. Dùng một database riêng cho môi trường phát triển.

```bash
git clone https://github.com/dangkhoa18052004/SPA.git
cd SPA
python -m venv .venv
```

Kích hoạt môi trường: `.\.venv\Scripts\Activate.ps1` trên PowerShell, hoặc `source .venv/bin/activate` trên macOS/Linux.

```bash
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

Sao chép `.env.example` thành `.env` và điền cấu hình local. Bắt đầu với `APP_ENV=development`, database riêng, `SECRET_KEY` và `JWT_SECRET_KEY` ngẫu nhiên. Đặt `SEPAY_POLL_ENABLED=false` khi chưa cấu hình ngân hàng.

- Thông tin tạo admin nằm ở nhóm `ADMIN_INITIAL_*`; mật khẩu mới có 12–128 ký tự.
- Chấm công, công/lương và báo cáo có các cờ `ATTENDANCE_ENABLED`, `EMPLOYEE_PORTAL_ENABLED`, `PAYROLL_V2_ENABLED`, `CRM_ENABLED`, `BI_REPORTS_ENABLED`. Chỉ bật nghiệp vụ đã cấu hình.
- Ảnh local dùng `uploads/`. Môi trường có filesystem tạm có thể dùng `UPLOAD_STORAGE=database` theo cấu hình hỗ trợ.

Với database mới, sau khi xác nhận đúng tên database:

```bash
python scripts/upgrade_database.py --database-name binspa_demo --expected-revision empty
python create_admin.py
python run.py --web-only
```

Thay `binspa_demo` bằng tên database local. Runner dừng nếu tên hoặc revision không khớp. Database đã có dữ liệu cần backup và truyền revision hiện tại, không dùng `empty`. Revision mới nhất là **20261204_0037**; xem [migration](docs/DATABASE_MIGRATIONS.md).

Mở `http://127.0.0.1:5000`. Đăng nhập nhân viên/admin tại `/admin/login`; đặt lịch tại `/appointments/create`. GPS trên điện thoại qua LAN cần HTTPS: `python run.py --web-only --https`.

`python run.py` khởi chạy thêm các worker local; chỉ dùng khi đã cấu hình email, AI và đối soát ngân hàng cần thiết. [Hướng dẫn worker](docs/NOTIFICATION_WORKER.md).

## Kiểm thử

```bash
python -m pip install -r requirements-dev.txt
python scripts/check_repository_hygiene.py
python -m pytest tests -q
npm --prefix frontend test
npm --prefix frontend run build
node --test tests/*.test.cjs
```

Kiểm tra migration và đồng thời trên PostgreSQL riêng, không dùng database vận hành:

```bash
python scripts/test_with_postgres.py -- tests -q --disable-warnings
```

Browser dùng Chromium/Chrome và Playwright CLI. Có thể chạy `python scripts/check_ui.py --list` để xem các suite; `--suite ci`, `--suite admin` và `--suite customer` chạy các nhóm hiện có. Kiểm tra menu điện thoại nằm ở `tests/mobile-menu-scroll.playwright.js`.

### Chụp lại ảnh README

```bash
python tests/readme_ui_preview.py --port 5098 --all-ui
```

Trong terminal khác, sau khi cài Playwright CLI:

```bash
playwright-cli -s=readme-gallery open http://127.0.0.1:5098/
playwright-cli -s=readme-gallery run-code --filename=tests/readme-gallery.playwright.js
playwright-cli -s=readme-gallery close
```

Fixture dùng SQLite riêng, tài khoản demo và số tài khoản ngân hàng giả. Công cụ chụp không đặt lịch, mua gói, gửi email hoặc thanh toán thật.

## Git và dữ liệu riêng tư

- Chỉ đưa mẫu cấu hình `.env.example` và `secrets.example.h` vào Git. File `.env*`, khóa riêng, firmware `secrets.h`, dump SQL, upload, log, báo cáo có dữ liệu thật và trạng thái đăng nhập trình duyệt đều được bỏ qua.
- `artifacts/`, `output/`, `backups/`, `.test-tmp/`, `.playwright-cli/`, `.local/` và build frontend không phải mã nguồn để push. Gallery README là bộ ảnh demo được duyệt riêng.
- CI chạy `check_repository_hygiene.py` để phát hiện file riêng tư bị ép thêm vào Git và một số dạng khóa phổ biến. Đây không phải công cụ bảo đảm phát hiện mọi loại bí mật; có thể dùng thêm `gitleaks` với chế độ `--redact`.
- **Lịch sử cũ từng chứa `.env`.** `.gitignore` chỉ bảo vệ các commit mới, không xóa bí mật khỏi lịch sử. Cần thay các khóa cũ nếu còn hiệu lực; viết lại lịch sử Git là thao tác riêng cần phối hợp với các máy đã clone.

## Triển khai

Website hiện tại: **https://binspa.id.vn**. Build: `bash build.sh`; chạy web: `gunicorn --bind 0.0.0.0:$PORT wsgi:app`. `build.sh` không migration hoặc tạo admin tự động.

Lưu secret trong môi trường dịch vụ, không commit `.env` hoặc đưa giá trị thật vào README. Sao lưu và chạy migration riêng khi có thay đổi schema. `/health/live` kiểm tra tiến trình; `/health/ready` kiểm tra kết nối database, revision và tài nguyên frontend.

`render.yaml` là mẫu web + notification worker, dùng env group riêng; không tạo database mới. Bật worker, đối soát ngân hàng và AI theo cấu hình thực tế của môi trường triển khai.

## Tài liệu nghiệp vụ

- [Database và migration](docs/DATABASE_MIGRATIONS.md)
- [Chấm công GPS và bảng lương](docs/GPS_ATTENDANCE_PAYROLL.md)
- [Gói dịch vụ và liệu trình](docs/PHASE4_PACKAGES_AND_CARE.md)
- [Kênh bán gói](docs/PACKAGE_SALE_CHANNELS.md)
- [Ưu đãi dịch vụ](docs/service-discounts.md)
- [Thông báo và worker](docs/NOTIFICATION_WORKER.md)
- [Trợ lý đặt lịch](docs/AI_BOOKING_AGENT.md)

Các tài liệu có ngày/giai đoạn cũ được giữ làm lịch sử thiết kế; giao diện và quy tắc cập nhật được mô tả ở README này và mã nguồn hiện tại.
