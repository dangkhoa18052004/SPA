# Kiến trúc và điều kiện nghỉ hưu — checkpoint 07/11/2026

Tài liệu này mô tả code đang có, không phải xác nhận đã hoàn thành kế hoạch. Đối chiếu [tiến độ](progress.md), [route UI](ui-renderers.md), [API và tham chiếu](api-consumers.md), [schema](schema-matrix.md).

**Checkpoint admin mới:** React là renderer cố định của các màn login/profile/dashboard, booking, billing, catalog, people và care; sáu flag rollout và `BUSINESS_PORTAL_ENABLED` đã bỏ khỏi Config. API vẫn trả các trường capability `business_portal/admin_* = true` để giữ contract consumer. Query `ui=legacy` không chuyển admin renderer. Build thiếu trả 503; health readiness luôn kiểm build admin. Bảng bên dưới ghi checkpoint trước retirement; fallback admin được liệt kê trong bảng đã được xóa theo [manifest mới](removal-manifest.md), không còn là dependency hiện hành. Hai ngoại lệ hiện hành: `/admin/salary` dùng Jinja khi GPS payroll tắt và React history khi bật; `/admin/my-salary` dùng Jinja hoặc redirect employee income. Jinja khách và helper auth/payment/chat vẫn đang được dùng.

Clock code mới đã đồng bộ VN (`e89cbab`); auth/job không còn chờ đổi code. JWT/TOTP giữ epoch, aware giữ instant. Chỉ dữ liệu lịch sử FIX-03b đang **chờ xác định nguồn dữ liệu**, không có migration đổi giờ/ghi DB vận hành. Xem [time-cutover.md](time-cutover.md).

## Giao diện và asset còn dùng

| Nhóm URL | Nguồn React | Renderer/asset còn cần | Kiểm tra liên quan |
|---|---|---|---|
| `/admin/login`, `/admin/dashboard`, `/admin/profile` | `frontend/src/admin/Login.tsx`, `Dashboard.tsx`, `Profile.tsx`, entry `main.tsx` | Shell `operations/portal.html`; fallback `admin/login.html`, `dashboard.html`, `profile.html`; profile include `profile_info.html`, `change_password.html` | `test_admin_shell.py`; `phase4_browser_check.py` |
| `/admin/appointments`, `/admin/customers` | `frontend/src/admin/booking/` | `ADMIN_BOOKING_REACT_ENABLED`; legacy appointments/customers và JS/CSS tương ứng vẫn được route gọi khi flag tắt hoặc build thiếu | Booking, privacy, reassignment, payment regression; FIX-04 |
| `/admin/invoices`, `/admin/package-sales` | `frontend/src/admin/billing/` | `ADMIN_BILLING_REACT_ENABLED`; invoice/payment dialog và trang bán gói legacy | Billing/package sales tests; `billing_browser_check.py` |
| `/admin/services`, `/admin/packages` và deep link chi tiết/sửa gói | `frontend/src/admin/catalog/` | `ADMIN_CATALOG_REACT_ENABLED`; template `services`, `packages`, `package_form`, `package_detail`; `js/admin/packages.js` | `cleanup-v1.playwright.js`, `cleanup-pagination.playwright.js`; catalog browser |
| Nhân sự, ca, đăng ký/duyệt ca, lịch sử lương | `frontend/src/admin/people/` | `ADMIN_PEOPLE_REACT_ENABLED`; lương lịch sử/PDF phải giữ; React lịch sử lương chưa thay thế thao tác tính lương cũ khi GPS tắt | `admin_people_browser_check.py`, payroll/legacy-path tests |
| Chat, đánh giá, ưu đãi, skin map | `frontend/src/admin/care/`, `admin/loyalty/` | `ADMIN_CARE_REACT_ENABLED`; legacy tương ứng vẫn là fallback | `admin_care_browser_check.py`, skin-map/review/loyalty tests |
| `/employee/*`, `/admin/operations/*` | `Employee.tsx`, `Appointments.tsx`, `Manager.tsx`, operations components | Entry `main.tsx`, shell operations; cổng GPS theo feature nghiệp vụ | Operations/payroll/browser tests; quyền KTV trong cleanup browser |
| `/appointments/create` | `frontend/src/customer/Booking.tsx`, `booking-main.tsx` | Jinja booking fallback; `auth-session.js` và `loyalty-payment.js` vẫn là chủ sở hữu phiên/thanh toán | `phase4_browser_check.py`, customer/booking contract tests |
| Public `/services`, `/packages`, chi tiết | `customer-main.ts`, `frontend/src/customer/` | Jinja + Vite enhancement; catalog/auth/chat JS còn dùng | Public catalog/Node/browser suites |
| `/profile`, tài khoản khách | `customer-account-main.tsx`, `customer/account-panels.tsx` | Jinja/profile; PackageCare, auth, loyalty payment và chat còn consumer | Customer account/purchase recovery/reviews tests |
| `/terms`, `/privacy` | Jinja | `app/templates/customer/terms.html`, `privacy.html`, `_legal_style.html` | Cleanup browser 390/1440; chủ dự án đã duyệt nội dung hiện tại ngày 07/11/2026 |

Đọc **cấu hình local hiện tại**, không thay đổi: các flag admin React, booking React, employee portal và GPS payroll đang bật; public enhancement và account React đang tắt. Đây không phải kết luận về flag hosted. Không thể coi template/bridge của khách là file chết chỉ vì đã có file React.

Resolver hiện kiểm tra cả CSS, import và dynamic chunk trước khi nạp entry. Nếu build không đủ, các route có fallback tiếp tục dùng fallback; route chỉ có React giữ hành vi 503/không sẵn sàng hiện có. Bộ test mô phỏng build phải tạo cả CSS như một build thật.

## API: quyết định theo nhóm consumer

| Nhóm | Consumer/side effect | Quyết định |
|---|---|---|
| Auth/profile/customer | Form Jinja, CustomerAuth, React booking/account; session/JWT, OTP/reset, consent và thông tin riêng của khách | Giữ; chưa đổi clock bảo mật hoặc bỏ adapter khi còn caller |
| Lịch hẹn/trạng thái/dịch vụ/KTV | React + legacy admin, khách, thiết bị check-in qua service; transaction entitlement/invoice/commission/notification | Giữ API chính; hai write alias `/api/appointments/<id>/confirm`, `/complete` trả **410**, không redirect và không ghi |
| Liệu trình/quà tặng | Khách xem của mình; KTV xem khách có lịch được gán; lễ tân/quản lý/admin tặng | Giữ; list có cursor, status lọc ở SQL; list không trả toàn bộ history, lấy history qua detail. Gift cùng key replay 200, mới 201, khác payload 409 |
| Purchase/bán gói | Khách mua online; quầy tạo/thu tiền; đối soát và provider | Giữ; các list admin thêm `has_more`, `next_before_id`, `before_id`; invalid cursor 400 |
| Dặn dò dịch vụ | React/legacy Services dùng `PUT /api/admin/services/<id>` với form `post_care_instructions` | API dưới `/api/admin/packages/services/<id>/post-care` trả **410**. Khối admin cũ trong `js/packages.js` đã hết template gọi và được bỏ |
| MoMo/VietQR/SePay/webhook | Provider/đối soát bên ngoài; không có nút frontend không có nghĩa là hết consumer | Giữ; kiểm thử giả lập, không gọi provider thật trong QA |
| IoT/RFID | Firmware ESP32, đăng ký và tra cứu/check-in, idempotency thiết bị | Giữ; customer list có fallback khi thiếu bảng RFID; không đổi hợp đồng firmware trong đợt này |
| Worker/CLI | Notification worker và AI worker gọi service/queue trực tiếp; health/readiness phục vụ vận hành | Giữ; không suy luận “API dư” từ việc worker không gọi URL HTTP |
| Công/lương, audit, loyalty, consent, AI/skin, CRM/BI | Các feature có thể tắt nhưng vẫn có dữ liệu và đường vận hành | Giữ; không drop ledger/audit/dữ liệu lương lịch sử |

Danh mục generated phân biệt tham chiếu nguồn với caller đã kiểm. Đường dẫn ghép chuỗi và integration bên ngoài cần xem riêng; không lấy “không thấy literal” làm lệnh xóa.

## Đường chạy và test harness

- Dev chính: `python run.py` (web + notification + AI worker); `python run.py --https` cho GPS qua LAN. `run_dev.py` là supervisor được `run.py` gọi; `dev_https.py` là module TLS có kiểm thử, không phải launcher dư.
- Prod: `gunicorn wsgi:app --bind 0.0.0.0:$PORT`; worker là process riêng theo `render.yaml`. Không đổi cấu hình production hoặc deploy trong checkpoint này.
- `create_admin.py` vẫn được `build.sh` gọi. Không xóa khi consumer này còn tồn tại.
- Backend gate: `python scripts/test_with_postgres.py -- -q --tb=short --disable-warnings -p no:cacheprovider`; wrapper giữ log, tự dọn data khi PASS, giữ data khi FAIL/`--keep-cluster`.
- Frontend gate: `npm --prefix frontend test -- --run`, `npm --prefix frontend run build`; Node gate: `node --test tests/*.test.cjs`.
- Browser trong hosted CI: `python scripts/check_ui.py --suite ci` gọi đúng tám check trước đây trong workflow, giữ thứ tự/fail-fast và lưu log riêng. Không xóa file chỉ vì workflow nay đi qua dispatcher.
- Browser cleanup: `python scripts/check_ui.py --suite cleanup` quản lý fixture SQLite và hai script Playwright CLI. Mặc định từ chối port 5097 đã bị chiếm; chỉ `--reuse-preview` với marker fixture đúng mới được tái sử dụng. Runner chỉ dừng preview do chính nó tạo. Không dùng server vận hành để QA ghi.
- [Danh mục harness](browser-harnesses.md), tạo bằng `python scripts/check_ui.py --catalog`: 24 Python suite độc lập, 60 script Playwright và 6 preview. `--list` xem lệnh, `--suite <tên>` chạy từng Python suite. Các `master-*`, `ui-review-*`, `customer-ui-*` giữ nguyên assertions riêng; những setup chưa thống nhất vẫn ghi chạy tay, chưa xóa hàng loạt hoặc tuyên bố toàn bộ đã chạy lại.

## Quyết định dữ liệu

DB hiện không thiếu/thừa bảng model. Chỉ gói schema gift key 0028 đã được chuẩn bị và thử migration; chưa áp dụng lên DB cấu hình. Đối chiếu chi tiết còn 8 delta, gồm 2 delta gift và 6 delta ràng buộc/index cũ; xem schema matrix. Không chạy autogenerate drop unique/CASCADE/index một cách tự động.

Giữ tất cả bảng trong v1 hiện tại. Việc chưa có đối tượng đủ điều kiện drop không phải lý do tạo một danh sách xóa giả. Chuyển clock dữ liệu lịch sử là công việc riêng của FIX-03, không được coi hoàn tất bằng sửa mỗi format hiển thị.
