# Danh sách xóa — đợt dọn dẹp v1

Mỗi dòng: đối tượng, bằng chứng trước khi xóa, bên thay thế, kết quả sau xóa. Điều kiện xóa theo mục 7 của kế hoạch.

## UI-01 / CLEAN-01 — admin renderer (checkpoint mới)

Các màn admin đã chốt React dùng `frontend/src/admin/` và `operations/portal.html`. Route không còn gọi template cũ; `?ui=legacy` được bỏ qua, flag rollout không còn quyết định renderer. Thiếu entry/CSS/chunk trả 503 trước khi nạp giao diện hỏng. Giữ nguyên route sâu và quyền API. `PAYROLL_V2_ENABLED=false` vẫn mở Jinja tính/điều chỉnh lương; `/admin/my-salary` giữ Jinja hoặc chuyển cổng nhân viên theo feature nghiệp vụ.

| Nhóm xóa | File | Thay thế / bằng chứng |
|---|---|---|
| 23 template | `app/templates/admin/{login,dashboard,profile,profile_info,change_password,appointments,customers,invoices,package_sales,services,packages,package_form,package_detail,staff,roles,shifts,approve_shifts,my_schedule,register_shift,loyalty,reviews,chat,skin_service_map}.html` | Sáu nhóm admin browser và skin-map React; 23 route kiểm renderer, query cũ và build thiếu; không còn render/include runtime |
| 21 JS | `app/static/js/admin/{admin_login,appointments,approve_shifts,chat,customers,dashboard,invoice-payment,invoice-receipt,invoices,loyalty,my_schedule,package-sales,packages,profile,register_shifts,roles,services,shifts,skin-service-map,staff,voucher-gifts}.js` | React booking/billing/catalog/people/care; bỏ include receipt khỏi layout lương; auth/customer/shared helper còn caller được giữ |
| 6 CSS | `css/admin/{appointment-treatments,invoice-receipt,login,packages,profile}.css`, `css/chat.css` dưới `app/static/` | CSS React tương ứng; giữ CSS main/modals/dashboard vì layout lương vẫn import |
| 4 Node test của implementation cũ | `appointment-actions-ui`, `admin-package-booking-ui`, `invoice-payment-ui`, `invoice-receipt-ui` `.test.cjs` | Vitest booking/billing, browser booking/billing: quyền, exact item, expiry, tiền thừa, phiếu dịch vụ/gói, response mất, đã trả tiền; bổ sung QR response chậm/đóng, đặt điểm/tiếp tục và trả 0 đồng. Bỏ ba case cũ đầu `loyalty-ui.test.cjs`; các case helper khách còn dùng giữ nguyên |
| 8 harness cũ | `billing_browser_check.py`, `admin_package_booking_browser.py`, `loyalty_browser_check.py`, `loyalty_gift_desk_browser_check.py`, `loyalty_reward_form_browser_check.py`, `ui_improvements_browser_check.py`, `skin-service-map.playwright.js`, `ui-review-admin-login.playwright.js` | Sáu suite admin, skin-map, customer loyalty và cleanup qua `scripts/check_ui.py`. Phần transport CDP được giữ ở `tests/browser_cdp.py`, các import đã chuyển; không xóa helper đang dùng |

Tổng **62 file cũ đã xóa**, thêm một module helper dùng chung. Danh sách 54 file UI/Node tường minh ở `output/cleanup-v1-2026-11-07/admin-retired-files.json`; tám harness liệt kê riêng trên. Các Python test chỉ so khớp HTML/JS đã xóa được nghỉ hưu; giữ toàn bộ test API/nghiệp vụ trong cùng file. Số Node còn hoạt động là **39**, Vitest **73**; không so tổng số với baseline như thể không có retirement.

Không xóa upload, backup, dữ liệu lương, bảng hay migration lịch sử. Shared customer auth/payment/package/chat là implementation đang có caller, không phải file thừa.

## UI-02 / UI-03 / CLEAN — khách và harness chốt

Thêm **12 file nghỉ hưu**, đưa tổng các batch renderer/harness mới lên **74 file** (ngoài QUICK-01/archive/pyc đã ghi trước đó):

| Đối tượng | Bằng chứng / thay thế |
|---|---|
| `customer/appointment_create.html`, `js/customers/appointments.js`, `css/customers/appointments.css` dưới templates/static | Route `/appointments/create` dùng React Booking cố định, thiếu build 503; CI phase4/booking catalog và customer treatment deep link kiểm service/treatment/item, mixed package/gift, slots, lỗi và phân quyền |
| `tests/test_customer_staff_display.py` | Chỉ VM-evaluate controller booking đã nghỉ hưu; API slots/staff và React booking model/browser giữ kiểm tra nhân viên bận/rảnh, lịch làm và lựa chọn |
| `app/static/js/admin/qrcode.min.js` | Hết caller sau khi bỏ QR dựng trùng trong profile; bỏ include. QR của Security dùng component Ant Design riêng, không phụ thuộc file này |
| `tests/{ui-review-controls,voucher-issuance,voucher-template-editors,voucher-admin-actions,master-legacy-inbox}.playwright.js` | Probe của admin modal/inbox/flag cũ; thay bằng admin care/catalog/booking/billing, cleanup retry/pagination và test API voucher/fulfillment/PII. Không còn command CI gọi các probe này |
| `tests/voucher_issuance_preview.py` | Fixture chỉ phục vụ các probe cũ trên; canonical admin care và master fixture đã thay thế, không còn consumer |
| `tests/booking_gifts_reviews_browser.py` | Chờ `#appointmentForm` của renderer đã xóa. Thay bằng phase4/booking catalog và customer treatment/review journeys; giữ test API review/gift/booking |

Trong file giữ lại: bỏ form edit/password Jinja trùng, renderer appointment/invoice/QR/polling cũ của `customers/profile.js`, treatment/booking renderer hết caller và nhánh admin của `packages.js`. Auth/session, LoyaltyPayment, PackageCare, review/chat/preferences vẫn là owner runtime chính. Nút retry lazy chunk tài khoản tải lại cùng URL/phiên; public catalog chỉ còn một nút xóa bộ lọc. Các field capability API được giữ, chín Config UI rollout flag đã nghỉ hưu.

Các probe manual còn phù hợp được cập nhật selector (auth/viewport/gift); [catalog](browser-harnesses.md) phân biệt chúng với suite đã chạy. Không coi cập nhật selector là bằng chứng đã chạy lại mọi probe manual. Node/Vitest/API regression vẫn giữ assertions nghiệp vụ; regression non-JSON dùng API helper thực còn hoạt động, không còn bám renderer treatment cũ.

**Artifact/dependency tách riêng số file source trên:** bỏ track **70 file QA cũ** trong `output/binspa-qa/` bằng `git rm --cached`, đã kiểm mọi file vẫn còn local; `.gitignore` đã bỏ qua output. Không có caller runtime/CI, Git history giữ bản cũ; không xóa dữ liệu/ảnh/backup của người dùng. Không còn runtime/cache được Git theo dõi. Bỏ pin `pytz==2024.1` khỏi requirements sau khi không còn import trong app/test/script và đồ thị dependency runtime không có parent cần pytz; startup với import pytz bị chặn vẫn đăng ký đủ 321 route. Không uninstall môi trường dùng chung.

## Gói bổ sung schema — FIX-05 / DB-02 (07/11/2026)

Theo phương án A đã duyệt trong mục 6.1 kế hoạch: **không tạo/xóa bảng nghiệp vụ**, chỉ thêm cột nullable và unique index:

| Đối tượng | Thay đổi | Migration / bằng chứng |
|---|---|---|
| `thelieutrinhitem.gift_request_key` | Thêm `VARCHAR(64) NULL`, không backfill mã giả cho quà cũ | `20261107_0028_gift_request_key.py`; dữ liệu cũ giữ NULL |
| `uq_thelieutrinhitem_gift_request_key` | Unique index; nhiều NULL vẫn được phép | Cạnh tranh hai kết nối và upgrade/downgrade SQLite/PostgreSQL đã kiểm trong 69 test tập trung |

`down_revision=20261104_0027`. Downgrade bỏ index/cột, giữ nguyên dòng quà; sau downgrade bản code dùng cột này không còn tương thích. Không xóa hoặc sửa migration lịch sử. Code, model và index phải đi cùng revision 0028 trước khi phục vụ bản mới.

Đã đọc schema cấu hình hiện tại trong transaction PostgreSQL **READ ONLY**: revision `20261104_0027`, 70 bảng gồm `alembic_version`; không thiếu bảng model hoặc có bảng nghiệp vụ ngoài model. Chênh lệch tên cột duy nhất với code mới là `gift_request_key` chưa có. Không chạy migration hoặc thao tác ghi trên DB này. Bằng chứng metadata: `output/cleanup-v1-2026-11-07/configured-schema-readonly.json`.

Gói migration chỉ được thử trên DB riêng. Chưa áp dụng lên DB đang phục vụ, chưa deploy. Trước khi đưa code mới vào phục vụ phải backup/kiểm restore và áp dụng migration theo quy trình phát hành đã duyệt; không khởi động bản code mới với schema 0027.

## Bổ sung 08/11 — Bảo mật tài khoản

Theo yêu cầu chủ dự án: gỡ `app/security_models.py`, `app/routes/staff_security_bp.py`, `app/services/staff_security_service.py`, `frontend/src/{Security,StepUpGate}.tsx`, `security.css`, test/harness tính năng cũ. Gỡ menu/nút/thông báo/guards MFA và hai biến config; giữ đăng nhập/mật khẩu/roles. Migration `20261108_0030` đã xóa `staff_mfa`, `staff_recovery_code`, `staff_step_up`, `staff_security_audit` trên DB demo mới sau backup/restore thử. Giữ migration 0023 lịch sử và regression migration; không xóa bảng/cột nhân viên. [Bằng chứng](staff-security-retirement-2026-11-08.md).

## FIX-03a đã triển khai / FIX-03b đã chọn A

Code mới đã đồng bộ clock VN theo nhóm, giữ epoch JWT/TOTP và aware instant; xem [time-cutover.md](time-cutover.md) và progress.md cho kiểm thử ranh giới ngày, doanh thu, deadline và bảo mật.

**FIX-03b cập nhật 08/11/2026:** sau phương án A ban đầu, chủ dự án yêu cầu gộp dữ liệu cũ và giữ dữ liệu DB mới. Đã backup hai DB, gộp 2.512 dòng vào `Spa1_demo_v2` ở 0029 và đối chiếu cả 70 bảng đạt. Không drop bảng, không sửa DB nguồn/`.env`, không cộng/trừ giờ; dữ liệu giờ cũ giữ nguyên, còn chờ đối soát lịch sử/báo cáo VN. Chi tiết ở checklist phát hành.

## Quyết định đã chốt — quyền KTV ở liệu trình

Trước cập nhật, `treatment_staff_required` cho `staff` đọc/tặng trên mọi liệu trình, list/detail trả SĐT, mâu thuẫn giới hạn dữ liệu khách của FIX-04.

Chủ dự án đã chốt: **KTV xem dịch vụ/gói khách đã đăng ký; lễ tân/quản lý tặng**. Áp dụng với admin kế thừa quyền quản trị: GET list/detail giới hạn KTV theo khách có lịch được gán cho mình và ẩn phone; không dò contact bằng search. POST gifts và service đều chỉ admin/manager/letan, kể cả retry cùng key. Lễ tân có lối vào React/legacy và Bán gói nhưng vẫn bị chặn sửa danh mục gói. Gỡ nút/link tặng của KTV, giữ đường xem liệu trình. Không thay schema cho thay đổi quyền này.

## CLEAN/API — phần tiếp tục ngày 07/11/2026

| Đối tượng | Bằng chứng / bên thay thế | Xử lý |
|---|---|---|
| Khối `adminPackages`, editor, `loadAdmin`, post-care form trong `app/static/js/packages.js` | Không còn template mang `data-package-page="admin"`; admin dùng `js/admin/packages.js` hoặc React. Các trang sales chỉ dùng adapter thanh toán | Bỏ khối admin chết; giữ PackageCare API/thanh toán/liệu trình khách và booking adapter; tăng cache version 1.6 ở mọi template gọi |
| `POST /api/appointments/<id>/confirm`, `/complete` | Dashboard là caller nội bộ còn lại, đã chuyển `/api/admin/appointments/<id>/...`; không đổi IoT/provider | Bỏ hai business handler compat, thay bằng một tombstone 410 không ghi/redirect. Test guest/admin đều không thực hiện thao tác |
| `PUT /api/admin/packages/services/<id>/post-care` | Caller trong editor chết đã bỏ; Services hiện có API chính `PUT /api/admin/services/<id>` | Bỏ logic ghi trùng, tombstone 410; kiểm tra no side effect |
| `text/auth.txt`, `text/model.txt` | Snapshot code cũ; source hoạt động là `app/routes/auth_bp.py`, `app/models.py` và service/model hiện hành; không có importer/runner đọc các snapshot | Xóa ba file snapshot/draft cùng hàng kế tiếp; không đụng source đang chạy |
| `text/requirements.txt` | Bản nháp không phải dependency input; build/CI dùng `requirements.txt` ở gốc | Xóa; không cài dependency từ thư mục text |
| Mười kế hoạch cũ trong `plans/` | Danh sách và trạng thái lịch sử giữ trong `plans/archive/README.md`; kế hoạch v1 hiện hành vẫn ở chỗ cũ | Chuyển từng file sang archive, sửa liên kết tương đối tới doc/plan; không xóa nội dung nghiệp vụ |
| `refactorUI_Customer.md` | Yêu cầu giao diện khách còn giá trị | Chuyển `docs/customer-ui/refactor-plan.md`, cập nhật tham chiếu; không xóa yêu cầu |

Kiểm kê bổ sung: [kiến trúc và quyết định giữ/nghỉ hưu](architecture-and-retirement.md), [ma trận schema thực đọc](schema-matrix.md), [107 cột thời gian](time-columns.md), [cutover FIX-03](time-cutover.md). Danh sách asset/template legacy còn được route/fallback gọi **chưa được xóa**. Không drop bảng/cột hoặc chạy migration DB cấu hình.

Kiểm link tài liệu mới và file được chuyển: các đích doc/plan tồn tại; kế hoạch lịch sử 05/10 còn 11 tham chiếu tới artifact `tests/runtime_phase4_audit/` vốn đã vắng trước khi chuyển. Giữ tham chiếu lịch sử, không tạo lại bằng chứng QA giả.

## QUICK-01 (07/11/2026)

Bằng chứng chung: tìm tham chiếu bằng `rg` trên toàn repo (trừ `output/`, `venv/`, `node_modules/`), gồm `app/`, `frontend/src/`, `tests/`, `scripts/`, `.github/workflows/`, tài liệu; không có đường dẫn static ghép chuỗi động trong `app/`.

### File đã xóa khỏi Git

| File | Bằng chứng | Thay thế | Sau xóa |
|---|---|---|---|
| `codex`, `node` | 0 byte, không tham chiếu (CI gọi lệnh `node`, không dùng file) | — | Node test 59 đạt |
| `scripts/write_invoice_bp.py`, `scripts/write_notification_service.py` | Script ghi đè source bằng nội dung ngày 03/10; không caller | Source hiện tại trong `app/` | Không chạy script trước khi xóa |
| `text/init.txt` | Trùng byte với `text/model.txt` | `text/model.txt` | — |
| `text/CSDL.sql` | Khác, cũ hơn `CSDL.sql` ở gốc; tài liệu chỉ dẫn bản ở gốc | `CSDL.sql` (giữ) | — |
| `app/static/js/admin/jquery-3.6.0.min.js`, `app/static/js/admin/select2.min.js` | 0 tham chiếu trong template/JS/TS/Python/test | — | Quét 183 tham chiếu static: không có tham chiếu tới file đã xóa |
| `app/static/js/customers/toast.js`, `app/static/css/customers/service-detail.css` | 0 tham chiếu | `css/customers/toast.css` vẫn giữ | như trên |

### Thay đổi ignore

- Thêm `output/` vào `.gitignore`: bằng chứng QA cục bộ có thể chứa ảnh dữ liệu thật/token. File vẫn nằm trên máy, chỉ không bị commit nhầm. Bằng chứng nghiệm thu cần lưu lâu dài sẽ được tóm tắt trong `docs/`.

### Dọn cục bộ (file đã bị ignore, không ảnh hưởng Git)

- `__pycache__/` ở gốc, `notification-runtime.log`, `notification-runtime-error.log` ở gốc.
- `tests/*.tmp`, `tests/runtime_phase4_*`, `tests/runtime_ui_improvements/`, nội dung `tests/runtime_uploads/` (giữ `.gitkeep`).
- Không đụng: `.test-tmp/`, `backups/`, `uploads/`, `instance/`, `.env`, `iot/**/secrets.h`, `output/`.

### Giữ lại có chủ đích

Xem mục 4.2 của kế hoạch: `CSDL.sql`, `app/static/google0835245852bdc722.html`, template được include/render qua biến, CSS admin nạp qua `@import`, `render.yaml`, `build.sh`.
