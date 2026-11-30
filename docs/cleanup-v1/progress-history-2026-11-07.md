# Historical execution checkpoints ? 07/11/2026

This file preserves earlier checkpoints, including superseded statuses. Read [progress.md](progress.md) for the current state.

# Tiến độ đợt ổn định và dọn dẹp v1

Kế hoạch: [plans/2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md](../../plans/2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md). Nhánh làm việc: `cleanup-v1` (tách từ `main` tại `6a4f436`).

Trạng thái: Chưa bắt đầu → Đang làm → Chờ quyết định cụ thể / Đã triển khai → Đã kiểm thử → Đã nghiệm thu.

## Checkpoint mới nhất — admin retirement và schema

- `311452e`: model khớp FK/CASCADE/unique và composite index lịch sử; migration 0029 sửa hai index baseline thiếu, không đổi dòng dữ liệu/giờ. **30 ca SQLite/PostgreSQL/schema/404 đạt**. Đọc DB cấu hình trong READ ONLY còn **4 delta**, đúng gói 0028 + 0029; DB vẫn 0027, chưa áp dụng DDL. Chưa phát hiện bảng/cột đủ căn cứ drop.
- `6ad7f65`: admin dùng React cố định, bỏ 6 flag rollout và query legacy; build thiếu trả 503, unknown route vẫn 404 có liên kết về tổng quan. Giữ Jinja tính lương khi GPS payroll tắt và trang lương cá nhân. Xóa **62 file** UI/Node/harness cũ; transport dùng chung ở `tests/browser_cdp.py`.
- Bằng chứng mới sau retirement: **8/8 CI browser local**, **6/6 admin**, **skin-map Playwright**, **hai script cleanup** và **customer loyalty browser** đạt. Billing thêm ca giữ điểm/tiếp tục sau đóng, đóng QR đang chờ không hồi sinh UI, trả 0 đồng không tạo QR. Logs `output/cleanup-v1-2026-11-07/admin-retirement-*.log`. Vitest **73**, Node còn **39** sau nghỉ hưu test implementation cũ, build đạt; 87 tham chiếu static template và CSS import không thiếu file. API/nghiệp vụ giữ nguyên assertions; 95 ca contract delta đạt.
- Full đầu retirement: 1.118 đạt / 6 assertion HTML cũ thất bại. Đã sửa/retire các assertion đó theo renderer hiện hành và giữ test API; bổ sung fallback liên kết ở HTML 404. Đang chạy full lại trên tree gồm model/migration mới (`admin-retirement-full-final.log`), chưa ghi kết quả xanh khi chưa xong.
- FIX-03a đã triển khai và kiểm chứng (full trước retirement **1.118 đạt, 0 fail/skip**, frontend/Node/browser đạt). FIX-03b vẫn **chờ xác định nguồn dữ liệu**; không migration cộng/trừ 7h, không sửa DB đang chạy. Nội dung FIX-06 đã duyệt, không còn chờ chủ spa duyệt.
- Tiếp tục UI khách và quyết định renderer/helper còn dùng, cập nhật ma trận/tài liệu, chốt QA trên source cuối. Hosted QA-02 chưa chạy do yêu cầu **chưa push/merge**. Không deploy.

Các checkpoint sau đây được giữ để truy vết, không ghi đè checkpoint mới nhất trên.

Checkpoint mới nhất 07/11: các thay đổi tồn đọng đã chia thành **12 commit local** trước khi làm tiếp: FIX-01 `b81ad02`, FIX-02 `e8296ca`, FIX-05/DB-01 `6bcec46`, FIX-04 `66f7200`, API-03 `3a96d1b`, nền tảng giờ VN `5c4a623`, API-01/02 `3458047`, UI asset `87a0fa5`, harness `15fc4d6`, archive `6eb4f40`, INV `c1bd08c`, nội dung đã duyệt/tài liệu `ab7a45b`. Sau đó FIX-03a code mới ở `e89cbab`. **Chưa push, chưa merge main.** Các chữ “Working tree” trong checkpoint cũ bên dưới là lịch sử, không còn nghĩa chưa commit.

FIX-03a: full PostgreSQL tạm/SQLite **1.118 đạt**, 0 fail/skip; Vitest **73**, Node **59**, build đạt. Log `output/cleanup-v1-2026-11-07/fix03a-full-final.log`, `fix03a-vitest.log`, `fix03a-node.log`, `fix03a-build.log`. Browser CI sáu nhóm đầu đạt; script bảo mật lỗi import đã sửa và chạy riêng đạt (`fix03a-browser-security.log`); admin đang kiểm tiếp. FIX-03b **chờ xác định nguồn dữ liệu**; không migration cộng/trừ 7h, không sửa DB đang chạy. INV/API/UI/CLEAN tiếp tục độc lập.

| ID | Trạng thái | Commit | Ghi chú |
|---|---|---|---|
| INV-01 | Đã kiểm thử | `a0461a1`, `8393750`, `5ec3314` | Baseline đã commit; 34 file `.pyc` bỏ theo dõi |
| QUICK-01 | Đã kiểm thử | xem `git log` | Danh sách xóa ở [removal-manifest.md](removal-manifest.md) |
| FIX-01 | Đã kiểm thử local | Working tree sau `8ff030f` | Full PostgreSQL/SQLite 1.106 đạt, 0 fail/skip; sau đó tối ưu truy vấn ảnh có 65 test tập trung đạt. Chín lỗi baseline không còn. Chưa có hosted CI trên commit mới |
| DB-01 | Đã kiểm thử local | Working tree | Marker qua 0024–0028, nhóm đủ dấu hiệu mỗi revision; kiểm schema hiện hành không có Alembic → detect/stamp/upgrade; schema RFID một phần không báo hoàn tất |
| FIX-02 | Đã kiểm thử local | Working tree | Thiếu bảng RFID → danh sách khách vẫn 200, card null và warning; không làm hỏng transaction |
| FIX-03a | Đã triển khai và kiểm thử backend/frontend; đang chốt browser toàn nhóm | `e89cbab` | Writer/reader/comparator/serializer dữ liệu mới dùng VN; JWT/TOTP giữ epoch, aware giữ instant. Full 1.118, Vitest 73, Node 59 và build đạt. Không sửa DB đang chạy |
| FIX-03b | **chờ xác định nguồn dữ liệu** | Tạm dừng theo yêu cầu chủ dự án | Không viết migration cộng/trừ 7h, không sửa DB đang chạy. A: tạo lại demo sau backup / B: mốc cutover giữ dữ liệu cũ — chưa chọn/thực hiện phương án nào |
| FIX-04 | Đã kiểm thử local theo quyết định mới | Working tree | KTV xem dịch vụ/gói của khách có lịch với mình, không contact/tặng/thu tiền; lễ tân/quản lý/admin tặng. Full 1.063 đạt và Playwright React/legacy đạt; chưa deploy |
| FIX-05 / DB-02 (cột gift key) | Đã kiểm thử local; chưa áp dụng DB vận hành | Working tree | 0028 thêm đúng một cột nullable + unique index; replay 200/new 201/conflict 409; React/legacy retry cùng key/payload, một quà |
| FIX-06 | Nội dung đã được chủ dự án duyệt ngày 07/11/2026 | `58fe786` + QA working tree | Chủ dự án trả lời “Tôi duyệt nội dung hiện tại”; `/terms`, `/privacy` đã kiểm 390/1440. Không còn chờ duyệt nội dung; giữ kiểm tra consent và khách bị khóa |
| INV-02/03/04 | Đã bổ sung ma trận nguồn/schema, chưa đóng toàn bộ | Working tree | [inventory.md](inventory.md): 51 route ngoài API, 269 API, 69 model; ma trận cột/FK/index và 107 timestamp. Còn parity/consumer động/nguồn lịch sử để bỏ fallback và chuyển giờ |
| CLEAN-02 (phần cụm test) | Đã kiểm thử local; phần harness theo dòng bên dưới | Working tree | Wrapper dừng cụm rồi xóa riêng data khi PASS, giữ log; cụm FAIL/`--keep-cluster` giữ lại; chặn đường dẫn lạ và cụm còn PID |
| API-01 / API-02 (liệu trình, purchase) | Đã kiểm local trong phạm vi đã sửa | Working tree | Cursor ổn định, status SQL; batch serializer, không kéo image blob khi có snapshot; query budget <15 với 200 dòng. Full 1.106 trước tối ưu ảnh; 65 test delta sau đó đạt |
| API-03 (ba write alias đã chỉ định) | Đã nghỉ hưu local | Working tree | Confirm/complete compat và post-care package trả 410, không ghi/redirect; dashboard chuyển sang API admin chính |
| UI-01/02 (asset và phân trang) | Đã sửa một phần | Working tree | Resolver kiểm CSS/import/dynamic chunk đầy đủ; nút tải thêm có nhãn ổn định. Chưa bỏ fallback/flag/bridge còn dùng |
| CLEAN-01/02 (code, tài liệu) | Đã dọn phần có bằng chứng | Working tree | Bỏ editor gói chết trong JS shared; xóa 3 snapshot `text/`; archive 10 kế hoạch, giữ yêu cầu UI khách ở docs. Có dispatcher/catalog harness; setup JS đặc thù chưa gộp hết |
| CLEAN-02 (runner/CI/dev docs) | Đã kiểm local: 6 guard test, 16 nhóm cleanup, 6/6 admin, 8/8 browser CI | Working tree | `scripts/check_ui.py`: 24 Python suite, nhóm admin/CI/cleanup, catalog 60 JS + 6 preview. Workflow dùng cùng tám check qua dispatcher, thêm artifact log; README chốt dev/prod entry. Chưa có hosted CI trên commit mới |
| INV-04 (schema chi tiết) / DB-03 | Đã kiểm chỉ đọc; chưa đổi DDL ngoài DB thử | Working tree | 69 bảng nghiệp vụ đủ/không thừa; ma trận FK/index/type/nullable ghi 8 delta. Không có bảng/cột đủ căn cứ drop |

## INV-01 — baseline (07/11/2026)

Commit baseline trên `cleanup-v1`:

| Commit | Nội dung |
|---|---|
| `a0461a1` | RFID check-in (ESP32/RC522, migration `20261104_0027`) và đổi KTV/chặn đổi sau khi chốt hoa hồng — công việc có sẵn của chủ dự án |
| `8393750` | Báo cáo audit 07/11, kế hoạch v1, cập nhật `plans/README.md` |
| `58fe786` | FIX-06: trang Điều khoản dịch vụ và Chính sách bảo mật |
| `5ec3314` | Bỏ theo dõi 34 file `.pyc` |

Không commit: `output/` (bằng chứng QA cục bộ, nay đã ignore), `iot/**/include/secrets.h` (ignore).

Cấu hình test: `PYTHON_DOTENV_DISABLED=1` (không nạp `.env` vận hành), PostgreSQL tạm qua `scripts/test_with_postgres.py`, SQLite trong bộ nhớ.

| Bộ test | Kết quả trên `5ec3314` |
|---|---|
| `python scripts/test_with_postgres.py -- -q --tb=short --disable-warnings -p no:cacheprovider` | **1.016 đạt / 9 thất bại**, 562,83 giây. 9 ca thất bại trùng audit: 5 `test_notification_runtime.py`, 2 `test_phase4_regression_fix.py` (non-JSON), 2 `test_skin_service_map.py` → FIX-01. Log: `output/cleanup-v1-2026-11-07/baseline-pytest.log` |
| `npm test -- --run` (frontend) | **72 đạt**, 13 file |
| `node --test tests/*.test.cjs` | **59 đạt**, 0 fail/skip |
| `npm run build` (frontend) | Đạt; cảnh báo chunk `vi_VN` 540,54 kB (đã biết) |

## QUICK-01 — kết quả (07/11/2026)

Danh sách xóa: [removal-manifest.md](removal-manifest.md). Thêm sửa ảnh đại diện dự phòng trong admin legacy.

| Kiểm tra | Kết quả |
|---|---|
| Quét tham chiếu static trong `app/templates`, `app/static/js`, `app/static/css`, `app/admin`, `app/routes` | 183 tham chiếu, **0 thiếu** (trước sửa avatar: 3 thiếu, không liên quan file đã xóa) |
| Full pytest PostgreSQL tạm | **1.016 đạt / 9 thất bại**, giống baseline từng ca. Không còn file log ghi ra thư mục gốc trong lượt này. Log: `output/cleanup-v1-2026-11-07/quick01-pytest.log` |
| `node --test tests/*.test.cjs` | **59 đạt** |

## Lỗi phát hiện thêm

| Phát hiện | Vị trí | Hướng xử lý |
|---|---|---|
| ~~Ảnh đại diện mặc định trỏ tới file không tồn tại `img/user-default.png` → 404~~ | `app/static/js/admin/chat.js:240`, `app/static/js/admin/customers.js:295`, `:464` | **Đã sửa ở QUICK-01**: đổi sang `images/default-avatar.svg` |
| `.test-tmp/` tích lũy cụm PostgreSQL tạm của mỗi lần chạy wrapper (rất lớn) | `scripts/test_with_postgres.py` | CLEAN-02: wrapper tự xóa thư mục cụm sau khi dừng, hoặc thêm lệnh dọn |

## Tiếp tục Đợt 1 sau `8ff030f` — 07/11/2026

Đầu lượt working tree sạch trên `cleanup-v1`. Các thay đổi dưới đây chưa commit; không stage cả repo, không đổi cấu hình production hoặc deploy, không sửa/xóa bảng dữ liệu vận hành.

### Đã sửa và kiểm

- **FIX-01:** `test_loyalty_voucher_observability.py` thay đổi level của logger Flask dùng chung và không khôi phục. Fixture mới khôi phục level sau mỗi test; đã chạy đúng thứ tự voucher → notification. Hai test non-JSON được bổ sung các API trình duyệt mà code đang dùng, giữ nguyên assertion thông báo/lần gọi. Hai test skin-map bật rõ `SKIN_RECOMMENDATIONS_ENABLED`, không mở flag mặc định của ứng dụng.
- **FIX-02:** kiểm tồn tại bảng RFID trước truy vấn thông tin thẻ ở danh sách khách. Chỉ thiếu bảng thì trả thông tin card null kèm warning; không nuốt lỗi DB khác.
- **FIX-04 (phần đã rõ):** KTV chỉ nhận khách có lịch gán cho mình với `makh/hoten/services`; danh sách lịch cá nhân không trả SĐT và không cho dò bằng SĐT; chi tiết lịch gán cho KTV chỉ trả mã/tên khách. `record-payment` chỉ letan/manager/admin. UI không hiện các dòng SĐT trống cho KTV. Lễ tân/quản lý/admin vẫn xem contact và thu tiền. Không đổi quyền complete đã được chủ dự án chốt.
- **FIX-05:** thêm migration `20261107_0028` đúng phương án đã duyệt, kiểm key 8–64 ký tự, nhận header/body, không chấp nhận hai mã khác nhau; unique index chống hai transaction tạo lặp; replay so liệu trình/actor/nội dung, giữ anchor hạn tương đối của lần đầu. Nội bộ và caller chưa có mã vẫn dùng hành vi tương thích có warning để không tự phá client cũ trước API-03.
- **UI tặng quà:** key sinh mỗi lần mở, giữ cả key và payload khi chưa rõ kết quả; thử lại có chủ đích, không tự POST lại; khóa field khi uncertain. Đóng dropdown khi đang gửi/chờ retry để không che form. Tăng version JS legacy ở ba template liên quan.
- **DB-01:** marker cho 0024–0028, gồm unique index của gift key; khi một revision có một phần dấu hiệu thì trả `unknown`, không gợi ý stamp revision trước rồi phát lại DDL lên bảng/cột đã có. Không sửa migration lịch sử.
- **CLEAN-02 (phần độc lập đã xác minh):** wrapper chỉ xóa `data/` của cụm PostgreSQL tạm do nó tạo sau khi PASS và dừng thành công, giữ log. Có `--keep-cluster`; FAIL luôn giữ data để điều tra. Kiểm tra workspace/thư mục/UUID, từ chối symlink/junction/đường dẫn ngoài vùng sở hữu và từ chối cụm còn `postmaster.pid`. Chưa dọn các cụm cũ của chủ dự án.

### Bằng chứng kiểm thử mới

| Kiểm tra | Kết quả |
|---|---|
| Ba file nhóm lỗi cũ: phase4 regression, skin-map, notification (SQLite) | **51 đạt / 1 skip PostgreSQL**; skip môi trường này được chạy lại trong gate PostgreSQL |
| PostgreSQL tạm + SQLite: gift idempotency, fresh migration, privacy, voucher log → notification, employee history | **69 đạt, không skip**. Gồm hai kết nối tạo cùng key, key khác liệu trình, rollback, replay qua ngày, migration giữ dòng quà cũ, unmanaged detect/stamp/upgrade. Log `.test-tmp/postgres-7213fc4f88b04311b408b0a209da4ec2/pytest.log` |
| Vitest | **72 đạt**, 13 file |
| Node UI | **59 đạt**, 0 fail/skip; `output/cleanup-v1-2026-11-07/node-fixes.log` |
| Build/typecheck | Đạt; còn cảnh báo shared chunk 540,54 kB; `frontend-build-fixes.log` |
| Playwright CLI / Edge trên fixture SQLite `5097 --all-ui` | **8 nhóm đạt**: policy 390/1440, privacy API và drawer KTV mobile, React/legacy mất phản hồi sau commit → retry cùng key/payload → đúng một quà. Không page error/request failure ngoài abort do điều hướng; `browser-fixes.log`, ảnh policy, drawer KTV và `gift-retry-react-390.png` đã xem |
| Full PostgreSQL lần tích hợp đầu | **1.051 đạt / 2 fail**. Chín lỗi baseline không còn. Hai fail mới ở fixture migration giả revision 0008 nhưng thiếu bảng `thelieutrinhitem` vốn đã có ở revision đó; bổ sung bảng/dòng sentinel và assertion giữ quà NULL key, không làm migration bỏ qua schema sai. Log `.test-tmp/postgres-fa6981c5136440dc86044995f28e857c/pytest.log` |
| Full PostgreSQL sau chỉnh fixture | **1.053 đạt, 0 fail/skip**, 517,32 giây. Log `output/cleanup-v1-2026-11-07/fixes-full-pytest.log`; cụm thử được wrapper dừng |
| Delta cuối DB-01/CLEAN-02 sau khi full suite đã bắt đầu | **21 đạt, không skip** trên SQLite/PostgreSQL; `final-db-runner.log`. Gồm thiếu unique index/schema một phần phải manual review, dựng/stamp/nâng cấp và 5 test bảo vệ đường dẫn/cụm còn chạy. Wrapper thật đã tự dọn data sau khi dừng và giữ log |

Các số trên chồng lấn, không cộng thành tổng test độc lập. Full 1.053 test được bắt đầu trước delta nhận diện schema một phần và helper dọn cụm; delta cuối được kiểm lại riêng bằng 21 test, không tuyên bố đã chạy full lần thứ ba. Build/Playwright đã kiểm lại sau sửa UI cuối. Playwright chỉ mô phỏng viewport/response; chưa kiểm ESP32, ngân hàng/provider, mobile thật hoặc hosted CI. Không gọi provider thật trong QA.

### Schema cấu hình hiện tại — đã đọc, chưa ghi

Transaction PostgreSQL được ép `SET TRANSACTION READ ONLY` và xác nhận `transaction_read_only=on`; chỉ đọc revision/tên bảng/cột. DB đang ở **0027**, có đủ bảng model, không có bảng nghiệp vụ ngoài model; cột mới `gift_request_key` chưa có. Bằng chứng `configured-schema-readonly.json`. Không có cơ sở drop thêm bảng. Bản code mới yêu cầu migration 0028 trước khi đưa vào phục vụ; chưa áp dụng migration lên DB này.

### Tiếp theo

1. Review diff theo nhóm FIX/DB, tạo commit sau khi chủ dự án duyệt và chạy hosted CI. Chưa tự commit/push.
2. Quyền KTV ở liệu trình/tặng đã được chủ dự án chốt và code cập nhật; xem mục cập nhật FIX-04 phía dưới. Nội dung policy vẫn cần chủ dự án duyệt.
3. Hoàn thiện FIX-03 theo danh sách cột/writer/reader/epoch và backfill có kiểm soát; không đổi đồng hồ một phía khi OTP/job đang tồn tại.
4. Hoàn thiện consumer/parity/index/data inventory rồi mới UI/API/CLEAN. Chưa xóa thêm giao diện/API/bảng chỉ dựa danh sách source tự động.

### File thêm/sửa trong lượt tiếp tục này

Working tree sạch ở đầu lượt; danh sách dưới chỉ thuộc lượt này, chưa commit. Build assets nằm trong thư mục đã ignore.

- `app/admin/appointment_manage_bp.py`
- `app/admin/invoice_manage_bp.py`
- `app/admin/staff_manage_bp.py`
- `app/models.py`
- `app/routes/operations_bp.py`
- `app/routes/package_bp.py`
- `app/services/package_service.py`
- `app/services/rfid_service.py`
- `app/static/js/admin/packages.js`
- `app/templates/admin/package_detail.html`
- `app/templates/admin/package_form.html`
- `app/templates/admin/packages.html`
- `docs/cleanup-v1/progress.md`
- `docs/cleanup-v1/removal-manifest.md`
- `frontend/src/Appointments.tsx`
- `frontend/src/admin/catalog/Packages.tsx`
- `plans/2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md`
- `plans/README.md`
- `scripts/detect_db_revision.py`
- `scripts/test_with_postgres.py`
- `tests/test_employee_appointments.py`
- `tests/test_fresh_migration.py`
- `tests/test_loyalty_migration.py`
- `tests/test_loyalty_voucher_observability.py`
- `tests/test_phase4_regression_fix.py`
- `tests/test_skin_service_map.py`
- `docs/cleanup-v1/inventory.md`
- `migrations/versions/20261107_0028_gift_request_key.py`
- `tests/cleanup-v1.playwright.js`
- `tests/test_cleanup_permissions.py`
- `tests/test_postgres_test_runner.py`
- `tests/test_treatment_gift_idempotency.py`

## FIX-04 — quyền KTV/lễ tân đã được chủ dự án chốt (07/11/2026)

Yêu cầu xác nhận: KTV xem được dịch vụ/gói khách đã đăng ký; tặng dịch vụ là việc của lễ tân/quản lý. Kế thừa phạm vi khách có lịch được gán cho KTV và quyền admin hiện có. Không còn chờ quyết định này.

| Vai trò | Xem liệu trình | Contact khách | Tặng dịch vụ | Sửa danh mục gói |
|---|---|---|---|---|
| KTV (`staff`) | Các gói/dịch vụ của khách có lịch được gán cho mình, kể cả lịch sử | Không SĐT/email; không dò bằng SĐT | Không; UI ẩn, API và service 403 | Không |
| Lễ tân (`letan`) | Khách trong phạm vi tác nghiệp hiện có | Giữ quyền xem hiện có | Có; cùng quy tắc active/expiry/key/audit | Không |
| Quản lý/admin | Giữ quyền hiện có | Giữ quyền hiện có | Có | Giữ quyền hiện có |

Thay đổi mới ở API list/detail/gift trong `app/routes/package_bp.py` và kiểm quyền tại `package_service.gift_service_once`; truy vấn KTV được scope ở SQL, không lọc sau khi đã trả dữ liệu. ID không thuộc phạm vi trả 404; đổi `makh`/search không vượt scope. GET của KTV trả `can_gift=false` và không cấp danh sách chọn dịch vụ tặng.

React và legacy: KTV vẫn có lối xem liệu trình trong menu/tài khoản; bỏ nhãn và nút tặng. Lễ tân có menu liệu trình và nút tặng ở Bán gói/lịch sử/chi tiết, không được tạo/sửa gói. Bộ test nghiệp vụ cũ được cập nhật actor theo quyền mới, giữ kiểm tra số buổi, expiry, audit, rollback và quyền cấu hình; không bỏ assertion để được xanh. Script seed quà dùng admin có quyền. Tăng version các JS legacy liên quan để tránh cache quyền cũ.

| Kiểm tra trong lượt chốt quyền | Kết quả |
|---|---|
| SQLite: privacy, gói/quà/review và admin booking | **73 đạt**; `roles-focused.log` |
| Vitest | **72 đạt** |
| Node UI | **59 đạt**, 0 fail/skip; `roles-node.log` |
| Build/typecheck | Đạt; cảnh báo shared chunk cũ còn; `roles-build.log` |
| Playwright CLI/Edge, React + legacy | **12 nhóm đạt** (có cả nhóm hồi quy trước): KTV xem gói của khách mình nhưng không khách khác/contact/tặng; lễ tân tặng qua UI; cùng-key retry không trùng. Ảnh staff-treatment React/legacy ở 390 đã xem; `roles-browser.log` |
| `phase4_browser_check.py` | Đạt dashboard bốn role và booking 360/390/768/1440; package+gift entitlement, mất phản hồi, VietQR giả và guest deep link; `roles-phase4-browser.log` |
| Full PostgreSQL/SQLite trên code quyền mới | **1.063 đạt, 0 fail/skip**, 519,89 giây; `roles-full-pytest.log`. Wrapper đã dừng và tự xóa data cụm thử, giữ log |

Các script `ui-review-gifts*`/`ui-review-controls` được cập nhật kỳ vọng quyền/retry cũ và kiểm cú pháp; không coi chúng đã chạy lại đầy đủ trong lượt này. Các thay đổi từ lượt trước được giữ nguyên. Không thay schema, chạy migration DB vận hành hoặc deploy trong thay đổi quyền này.

Các file của lượt chốt quyền:

- API/service: `app/routes/package_bp.py`, `app/services/package_service.py`.
- React: `frontend/src/admin/catalog/Packages.tsx`, `frontend/src/admin/billing/PackageSales.tsx`, `frontend/src/admin/navigation.ts`, `frontend/src/admin/navigation.test.ts`, `frontend/src/Employee.tsx`.
- Legacy/menu/cache: `app/static/js/admin/packages.js`, `app/static/js/admin/package-sales.js`, `app/static/js/admin/admin_layout.js`, `app/templates/admin/layout.html`, `packages.html`, `package_form.html`, `package_detail.html`, `package_sales.html`.
- Kiểm thử: `tests/test_cleanup_permissions.py`, `test_booking_gifts_reviews.py`, `test_admin_package_booking.py`, `cleanup-v1.playwright.js`, `ui-review-gifts.playwright.js`, `ui-review-gifts-extra.playwright.js`, `ui-review-controls.playwright.js`, `phase4_browser_check.py`, `booking_gifts_reviews_browser.py`.
- Tài liệu: progress, inventory, removal-manifest và kế hoạch v1 hiện hành.
## Phần tiếp tục theo yêu cầu ngày 07/11/2026

Đã thực hiện tiếp trên working tree, chưa commit/push/deploy. Không đánh dấu toàn bộ kế hoạch hoàn thành.

### Thay đổi đã kiểm chứng

- **FIX-03, phần báo cáo:** helper thời gian chung; UTC service payments được lọc/group đúng ngày VN, cùng package revenue. Sửa kiểm tra lịch hẹn quá khứ phụ thuộc giờ máy chủ. Lịch sử storage vẫn giữ nguyên.
- **API-01/02:** ba list admin treatment/purchase/counter-sales có cursor `before_id`, `has_more`, `next_before_id`; invalid cursor/status trả 400. Package POST không-object JSON trả 400 thay vì 500. Trạng thái liệu trình lọc trước phân trang bằng SQL; quy tắc gift/expiry/consumed/reserved khớp detail trên SQLite và PostgreSQL. List không trả toàn bộ history; detail giữ history. Batch customer/purchase/item/count/loyalty; có snapshot ảnh thì không kéo blob package/service; fallback ảnh được batch.
- **UI:** React/legacy treatment có tải thêm/thử lại, giữ trang đã tải khi lỗi và bỏ response cũ sau đổi filter. PackageSales tái sử dụng hook cursor, cũng chặn response cũ. Nút tải thêm có nhãn ổn định trong lúc spinner chuyển trạng thái. Resolver kiểm cả CSS/import/dynamic chunk trước khi nạp UI.
- **API-03/CLEAN:** ba write alias đã nêu trong kế hoạch trả 410, dashboard chuyển API admin; bỏ editor admin gói chết khỏi JS shared, giữ helper còn consumer. Xóa ba draft trong text; archive mười kế hoạch, chuyển yêu cầu UI khách sang docs; cập nhật liên kết và cache version.
- **INV/DB:** script tái tạo ma trận 269 API/51 UI/107 timestamp; schema audit chỉ đọc ghi đầy đủ 69 bảng/FK/index/type/nullable và 8 delta. Time population audit chỉ đếm, không xuất thời điểm/ID/thông tin khách. Không có bảng đủ căn cứ drop.

### Kết quả thực tế

| Kiểm tra | Kết quả / bằng chứng |
|---|---|
| Thời gian, analytics, booking/cancel/no-show tập trung | 46 đạt; `time-focused.log` |
| API/roles/package/core ban đầu | 85 đạt; `api-focused.log` |
| API/gifts/loyalty/billing/regression | 92 đạt; `api-second.log` |
| BI/hoa hồng/channel/asset/schema sau sửa hồi quy | 101 đạt; `continuation-delta.log` |
| Validation body/status/cursor | 34 đạt; `api-validation.log` |
| Full PostgreSQL/SQLite sau sửa 4 lỗi phát hiện | **1.106 đạt, 0 fail/skip**, 553,73 giây; `continuation-final-pytest.log`. Wrapper dừng và xóa data cụm PASS, giữ log |
| Delta tối ưu image query sau full | **65 đạt**, 32,13 giây; `image-batching-focused.log`. Chưa chạy lại full sau delta này; không gọi full trước đó là tree cuối cùng |
| Status SQL cùng semantics detail | **2 đạt**, SQLite + PostgreSQL thật, 11 trạng thái/expiry/source/reservation; `status-sql-postgres.log` |
| Schema/time population tool | **2 đạt**; `schema-audit-tests.log`; đọc DB cấu hình thực ở chế độ READ ONLY, không DDL/DML |
| Vitest / Node / build | **72 / 59 đạt**, build/typecheck đạt; `api-vitest.log`, `api-node.log`, `api-build.log`. Cảnh báo shared chunk >500 kB còn |
| Browser cleanup | 12 nhóm đạt trên fixture mới; `final-browser.log`: legal/role/privacy/gift/retry, React + legacy; không JS error/request failure ngoài giả lập có chủ đích |
| Browser phân trang | 4 nhóm đạt; `pagination-browser.log`: 200+5, lỗi tải trang/thử lại, đổi filter giữa request, 390px; không JS/network/HTTP lỗi ngoài 503 giả lập. Đã xem hai ảnh React/legacy |
| Browser giai đoạn 4 | Đạt bốn role + booking 360/390/768/1440, package/gift, mất response, VietQR giả, guest deep link; `final-phase4-browser.log`, ảnh `.test-tmp/phase4-browser-0eae996d/` |
| `git diff --check` | Đạt; `diff-check.log` |

Các số test tập trung chồng lặp với full, không cộng thành tổng ca duy nhất. Lần full trung gian `continuation-full-pytest.log` có 4 lỗi: 2 fixture BI dùng sai clock, 1 kỳ vọng cursor cũ và 1 lỗi thiếu import datetime/timedelta do dọn helper; đã xử lý trước full 1.106. Không bỏ kiểm tra tiền/quyền để được xanh. Cụm FAIL trung gian giữ data theo chính sách debug, không xóa cụm cũ của chủ dự án.

### File và giới hạn bàn giao

- Core: `app/time_utils.py`, `services/analytics_service.py`, `billing_service.py`, `appointment_service.py`, `commission_service.py`, `package_service.py`, `loyalty_service.py`, `routes/package_bp.py`, `routes/appointment_bp.py`, `ui_assets.py`.
- UI: `frontend/src/useCursorResource.ts`, `admin/catalog/Packages.tsx`, `admin/billing/PackageSales.tsx`; JS packages/dashboard và template/cache version tương ứng.
- Công cụ: `scripts/audit_schema.py`, `scripts/audit_time_data.py`, `scripts/cleanup_inventory.py`.
- Test: `test_vietnam_time.py`, `test_cleanup_api_contracts.py`, `test_treatment_status_sql.py`, `test_schema_audit.py`, `cleanup-pagination.playwright.js`; cập nhật fixture analytics/BI, contract cursor, asset giả lập. Các thay đổi từ lượt quyền/idempotency trước được giữ.
- [Danh sách toàn bộ file working tree](working-tree-files.md), [quyết định giữ/nghỉ hưu](architecture-and-retirement.md), [schema](schema-matrix.md), [nguồn giờ và cutover](time-cutover.md), [gói release/rollback đang chuẩn bị](release-and-rollback.md).

**Còn mở:** chuyển storage/reader/comparator/serializer thời gian toàn hệ thống và migration lịch sử FIX-03 (chủ dự án trả lời chưa rõ nguồn import/SQL); duyệt nội dung pháp lý FIX-06; parity và nghỉ hưu fallback/flag/bridge còn dùng UI-01..03/CLEAN-01; gộp harness còn lại CLEAN-02; quyết định/migration cho drift schema cũ và backup/restore; QA-01 trên tree chốt toàn kế hoạch, commit được duyệt và hosted CI/release QA-02. Không đổi trạng thái các mục này sang hoàn thành chỉ vì batch test hiện tại xanh.

Checkpoint sau tối ưu ảnh: đã khởi động lại preview từ code hiện tại và chạy lại cả 12 nhóm cleanup + 4 nhóm phân trang, đều đạt, không JS error/request/HTTP lỗi ngoài giả lập đã phân loại. Log: `query-final-browser.log`, `query-pagination-browser.log`. Browser QA đã đóng. Giữ preview **loopback, SQLite giả lập** tại `http://127.0.0.1:5097` (PID 25744 ở thời điểm ghi) để chủ spa xem `/terms`, `/privacy` theo câu hỏi duyệt FIX-06; không phải server vận hành, không dùng DB cấu hình. Nếu dừng, xác minh command line `tests/master_ui_preview.py --port 5097 --all-ui` trước khi dừng PID, không dừng tiến trình khác dựa trên PID cũ. Chưa có trả lời duyệt thì FIX-06 vẫn mở.

Không chạy lại full suite sau tối ưu ảnh; bằng chứng trên code app cuối là 65 test delta + 16 nhóm browser mới, cùng full 1.106 trước delta và 2 test SQL hai DB. Đây là checkpoint kiểm chứng, chưa phải nghiệm thu QA-01/QA-02 toàn bộ kế hoạch.

## FIX-06 — chủ dự án đã duyệt nội dung (07/11/2026)

Chủ dự án trả lời câu hỏi duyệt Điều khoản/Chính sách: **“Tôi duyệt nội dung hiện tại”**. Phê duyệt này thay thế trạng thái “chờ duyệt nội dung” ở các checkpoint trước; không hỏi lại. Không sửa nội dung hai trang sau phê duyệt.

| File được duyệt | SHA-256 tại thời điểm ghi nhận |
|---|---|
| `app/templates/customer/terms.html` | `849978852FCD0DFED98ACABBBF30676F4142F6BA4124C546D1521C4BD8FE21CD` |
| `app/templates/customer/privacy.html` | `AEA95640FA8B1A80FFFD75394D9F925DE95DE8A8EDE9F35D6FBDEFD4D9BF1D0C` |

Đã cập nhật tracker, quyết định FIX-06 trong kế hoạch hiện hành và ma trận renderer. Form đăng ký vẫn giữ checkbox `agree_terms` có `required` và link tới hai trang. Kiểm tra legal/CRM/privacy: **33 đạt, không skip**, SQLite + phần PostgreSQL của bộ test; `legal-approval-postgres.log`. Lần chạy SQLite riêng có 32 đạt/1 skip do chưa cấp URL PostgreSQL; lần wrapper sau đã chạy phần đó và đạt, không bỏ test. Quy tắc khách bị khóa không đặt mới/không nhận quà và quyền KTV vẫn theo các kiểm thử đã ghi ở FIX-04/05.

Preview cũ PID 25744 đã được kiểm command line đúng fixture của task rồi dừng sau khi bạn duyệt. Bộ runner mới tự quản lý preview/browser của nó và không dừng server được tái sử dụng. Không thay schema, dữ liệu lịch sử, cấu hình hosted hoặc deploy khi ghi nhận phê duyệt.

FIX-03 vẫn mở: chủ dự án chưa rõ nguồn dữ liệu lịch sử; phê duyệt nội dung pháp lý không phải phê duyệt quy đổi hàng loạt timestamp hoặc deploy. Các phần UI/API/legacy/CI còn lại tiếp tục theo tracker.

## CLEAN-02 / QA — entry point browser chung và cập nhật assertion cũ

Thêm `scripts/check_ui.py`:

- `--list`: xem suite mà không chạy browser; `--catalog`: tạo lại `browser-harnesses.md`.
- `--suite ci`: đúng tám script trong workflow cũ, giữ thứ tự và fail-fast; mỗi script có log riêng ở `.test-tmp/ui-check-<uuid>/`.
- `--suite admin`: sáu bộ shell/booking/billing/catalog/people/care để kiểm renderer quản trị.
- `--suite cleanup`: Playwright CLI + hai script cleanup, tự mở/dừng preview SQLite và browser do nó tạo. Từ chối port bị chiếm nếu chưa được yêu cầu tái sử dụng fixture có marker `isolated-sqlite`; không dừng preview không thuộc nó. Nhận diện `### Error` dù CLI trả exit 0.
- Mọi fixture chạy trong process riêng với dotenv vận hành tắt. Không thêm dependency hoặc tự cài công cụ. Các suite CLI cleanup dùng Edge hiện có; CI vẫn dùng tám harness Python như trước.

Workflow `quality.yml` thay tám dòng chạy riêng bằng dispatcher, giữ các đường ảnh cũ và upload thêm log. README chỉ rõ `run.py` là dev entry, `wsgi:app` là prod entry; `run_dev.py`, `dev_https.py`, `create_admin.py` vẫn có consumer nên giữ. Catalog có **24 Python suite độc lập, 60 script Playwright, 6 preview**; `tests/admin_browser.py` là thư viện chung. Không xóa scenario riêng hoặc coi tất cả script đã được chạy chỉ vì đã ghi vào catalog.

Đã phát hiện và sửa hai kỳ vọng browser cũ mà full pytest không chạy:

1. `admin_care_browser_check.py` chờ raw upstream AI error; API hiện trả thông báo 502 chung. Test nay chờ thông báo chung **và xác nhận không lộ raw error**, giữ số lần gọi 1 trước retry / 2 sau retry và assertion dữ liệu/kết quả.
2. `admin_catalog_browser_check.py` còn kỳ vọng KTV đọc mọi liệu trình và lễ tân bị chặn. Fixture nay có lịch được gán cho KTV; test vẫn kiểm đọc đúng liệu trình, thêm ẩn contact/nút tặng, lễ tân được xem/tặng nhưng không tạo gói và có menu. Giữ toàn bộ CRUD, gift ledger và responsive 360/390/768/1024/1440 trước đó. Quyền API chi tiết vẫn có bộ backend/cleanup riêng.

Kết quả đã xong:

- `tests/test_ui_check_runner.py`: **5 đạt**; có subprocess thật trả exit 0 nhưng in `### Error`, lỗi process, từ chối server không phải fixture và không sở hữu preview tái sử dụng. Log `ui-runner-tests-final.log`.
- `--suite cleanup`: **16 nhóm đạt**, browser/preview tự dừng; `ui-runner-cleanup.log`, `.test-tmp/ui-check-0829ace190cc431193e6d4402af16341/`.
- `--suite admin`: **6/6 suite đạt** sau khi cập nhật kỳ vọng theo quyết định đã chốt; `ui-runner-admin-final.log`, `.test-tmp/ui-check-6fe842ec97284553a06badb552594787/`. Lần chạy đầu dừng tại catalog theo quyền cũ; không bỏ assertion nghiệp vụ.
- Lần `--suite ci` đầu: 7/8 đạt, dừng ở raw AI message cũ. Đang chạy lại lệnh đầy đủ trên các assertion đã sửa; chưa coi hosted CI xanh.

Đợt này sửa công cụ/test/docs và ghi nhận duyệt FIX-06; không sửa nội dung pháp lý đã duyệt hoặc code nghiệp vụ app. Không cần chạy lại full backend chỉ vì dispatcher; full 1.106 và delta app 65 trước đó vẫn được ghi đúng phạm vi, không đổi thành kết quả full mới. Phần nguồn giờ lịch sử/FIX-03, migration vận hành, retirement có điều kiện và hosted release vẫn mở.

### Kết quả chốt sau phê duyệt FIX-06

- `--suite ci`: **8/8 browser suite đạt**, command exit 0; `ui-runner-ci-final.log`, `.test-tmp/ui-check-59afeb3c5748425fbf532cb71a8b4292/`. Đây là chạy local cùng nhóm CI, **chưa phải GitHub hosted CI**.
- `--suite admin`: **6/6 đạt**, exit 0; `ui-runner-admin-final.log`.
- `--suite cleanup` trên runner cuối: **16 nhóm đạt**, open/test/close đều PASS; `ui-runner-cleanup-final.log`, `.test-tmp/ui-check-c6811f631a4d4fd7ab7c490f50b12956/`. Preview tự dừng, không giữ server cũ sau khi nội dung đã được duyệt.
- Guard test runner cuối: **6 đạt**; thêm kiểm tra lỗi đóng browser không bị báo thành suite success; `ui-runner-tests-final.log`.
- Legal/CRM/quyền: **33 đạt, không skip**, có PostgreSQL thử nghiệm; `legal-approval-postgres.log`.
- `git diff --check`: đạt; hash hai trang được duyệt vẫn khớp bảng FIX-06 bên trên.

Các kết quả thay thế ghi chú “đang chạy lại” trước đó. Không cộng số suite/nhóm/ca giữa các tầng hoặc các lần chạy có overlap. Không chạy lại build/Node/Vitest/full backend trong lượt chỉ sửa QA/test/docs này; không gọi kết quả cũ là một full suite mới.

File của lượt này: `.github/workflows/quality.yml`, `README.md`, `scripts/check_ui.py`, `tests/test_ui_check_runner.py`, `tests/admin_care_browser_check.py`, `tests/admin_catalog_browser_check.py`, `docs/cleanup-v1/browser-harnesses.md`, `progress.md`, `architecture-and-retirement.md`, `release-and-rollback.md`, kế hoạch hiện hành và các ma trận/index được tạo lại. Mọi thay đổi app và migration từ lượt trước vẫn giữ nguyên. Chưa commit/push/deploy hoặc thay DB vận hành; FIX-03 và các gate còn mở không được đánh dấu hoàn thành bởi phê duyệt pháp lý.
