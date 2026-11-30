# Kiến trúc và quyết định giữ / nghỉ hưu

Source hiện hành của đợt cleanup v1; trạng thái kiểm chứng ở [progress.md](progress.md), đối tượng đã xóa ở [removal-manifest.md](removal-manifest.md).

**08/11 — gỡ tính năng theo yêu cầu demo:** Bảo mật tài khoản/MFA, hộp thoại step-up và API/CLI tương ứng đã gỡ hoàn toàn. Migration 0030 đã xóa bốn bảng bảo mật trên DB demo mới sau backup; đăng nhập/mật khẩu/phân quyền giữ nguyên. Xem [biên bản và kiểm chứng](staff-security-retirement-2026-11-08.md).

## Renderer chính và vị trí source

| Nhóm | Source hiện hành | Quyết định |
|---|---|---|
| Admin login/dashboard/profile | `frontend/src/admin/{Login,Profile}.tsx`, `frontend/src/BusinessDashboard.tsx`, entry `main.tsx` | React trên `app/templates/operations/portal.html`; thiếu build/CSS/chunk trả 503; unknown route 404 có liên kết về tổng quan |
| Lịch hẹn, khách hàng | `frontend/src/admin/booking/` | React; giữ URL/query/deep link và quyền API |
| Hóa đơn, bán gói, phiếu thu | `frontend/src/admin/billing/` | React; một luồng thanh toán, đóng QR đang chờ không hồi sinh modal, reservation giữ khi đóng/tiếp tục |
| Dịch vụ, gói, liệu trình | `frontend/src/admin/catalog/` | React; detail/create/edit và phân trang; KTV chỉ đọc liệu trình được phép |
| Nhân sự, ca, lịch, lương | `frontend/src/admin/people/` | React; `/admin/salary` dùng Jinja tính/điều chỉnh khi GPS payroll tắt, React history khi bật. `/admin/my-salary` Jinja hoặc redirect `/employee/income` theo feature nghiệp vụ; không xóa dữ liệu/PDF cũ |
| Chat, đánh giá, loyalty, skin map | `frontend/src/admin/care/`, `admin/loyalty/` | React; role gate và quy trình duyệt rõ ràng |
| Nhân viên/quản lý công-lương | `frontend/src/{Employee,Manager,Appointments}.tsx` và operations components | Cổng React theo feature nghiệp vụ; aware giữ instant, ngày công và hiển thị VN |
| Public, catalog, auth | `app/templates/customer/`, `frontend/src/customer-main.ts`, `customer/{catalog,public,tokens}.*` | Jinja là renderer chính; Vite enhancement không có flag/query chuyển UI. Khi enhancement chưa build, public vẫn có fallback đọc được; không phải một renderer rollout khác |
| Booking khách | `frontend/src/customer/Booking.tsx`, `booking-main.tsx`, `customer/booking_react.html` | React cố định, build thiếu 503; login link giữ ngữ cảnh service/treatment/item |
| Tài khoản khách | `frontend/src/customer-account-main.tsx`, `customer/account-panels.tsx`, `customer/treatments.ts`, `customer/profile.html` | React panels trên shell Jinja, build thiếu 503; một chủ sở hữu data/event; lỗi lazy chunk có tải lại cùng trang/phiên |
| Điều khoản/chính sách | `app/templates/customer/terms.html`, `privacy.html`, `_legal_style.html` | `/terms`, `/privacy`; chủ dự án đã duyệt nội dung hiện tại, không thay nội dung khi dọn renderer |

Sáu flag admin (BUSINESS + năm ADMIN) và ba flag UI khách đã bỏ khỏi Config. `?ui=legacy` không đổi renderer. Các field capability `business_portal/admin_*` trong API vẫn trả true để giữ contract consumer. Feature nghiệp vụ như GPS payroll, CRM, consent, skin/MFA không phải rollout flag và vẫn được giữ.

## Helper và API còn dùng

- CustomerAuth/session, LoyaltyPayment, PackageCare, reviews/chat/preferences là helper runtime chính. Giữ chúng khi còn caller; bỏ các nhánh form/QR/booking/treatment/admin dựng trùng đã hết caller, không tạo owner data thứ hai.
- Confirm/complete compat và post-care package cũ trả **410**, không redirect/ghi; frontend gọi API canonical. Provider MoMo/VietQR/SePay, worker và firmware ESP32/RFID giữ contract riêng.
- List liệu trình/purchase/bán quầy dùng cursor và status SQL, batch serializer; detail giữ history. Gift key replay 200/new 201/conflict 409, concurrent request chỉ tạo một quà.
- [Ma trận API](api-consumers.md) phân biệt literal source reference với consumer động/bên ngoài. Không xóa API vì không tìm thấy nút frontend.

## Clock và schema

Contract code mới theo [time-cutover.md](time-cutover.md): naive nghiệp vụ VN, ISO +07; JWT/TOTP epoch và aware instant giữ nguyên. **FIX-03b cập nhật 08/11/2026:** chủ dự án đổi từ nhập lại demo sang giữ dữ liệu mới/gộp dữ liệu `Spa1` vào DB mới ở 0029; đã backup, gộp và đối chiếu nội dung đạt. Giữ giờ cũ, chưa chứng minh đúng ngày VN; còn chờ đối soát lịch sử. DB nguồn và `.env` giữ nguyên; không backfill.

69 bảng nghiệp vụ được giữ. Model khớp ràng buộc/index lịch sử; gói 0028 gift key và 0029 repair baseline indexes đã thử trên DB cô lập. DB cấu hình vẫn 0027, còn đúng 4 delta đã ghi trong schema matrix, chưa DDL vận hành.

## Đường chạy và QA

- Dev: `python run.py`; `python run.py --https` cho GPS qua LAN. `run_dev.py` là supervisor và `dev_https.py` là TLS helper còn caller, không phải launcher dư. Build frontend trước khi mở màn React.
- Prod: `gunicorn wsgi:app --bind 0.0.0.0:$PORT`; worker riêng theo cấu hình đang có. `create_admin.py` vẫn được build script gọi. Không thay cấu hình production hoặc deploy trong đợt này.
- Backend: `python scripts/test_with_postgres.py -- -q --tb=short --disable-warnings -p no:cacheprovider`; DB tạm, giữ log và data FAIL, tự dọn riêng data PASS sau khi dừng.
- Frontend: `npm --prefix frontend test -- --run`, `npm --prefix frontend run build`; Node: `node --test tests/*.test.cjs`. Không sửa Vite output trực tiếp.
- Browser: `python scripts/check_ui.py --suite ci|admin|cleanup|skin-map|customer`. Customer có chín journey với server/browser mới cho mỗi case; `--case <script>` chạy riêng. Các fixture Playwright dùng port 5097, marker SQLite, chỉ dừng process do runner tạo; không ghi DB vận hành.
- [Catalog](browser-harnesses.md) ghi suite managed và lệnh/setup manual. Transport CDP dùng chung ở `tests/browser_cdp.py`; admin harness ở `tests/admin_browser.py`. Không tuyên bố mọi probe manual đã được chạy lại khi chỉ chạy các suite canonical.
- CI chuẩn bị build trước pytest, giữ lịch test VN (`TZ=Asia/Ho_Chi_Minh`); test clock riêng kiểm offset/epoch độc lập. Hosted CI trên commit cuối chưa chạy vì chưa push theo yêu cầu.
- Clock dùng datetime/zoneinfo chuẩn; direct dependency pytz cũ đã hết caller và không còn parent trong đồ thị dependency runtime. Đã bỏ pin, kiểm startup khi chặn import; không thay package của môi trường dùng chung. QA artifact cũ ở output bỏ track nhưng giữ bản local.
