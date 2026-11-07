# Tiến độ đợt ổn định và dọn dẹp v1

Kế hoạch: [plans/2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md](../../plans/2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md). Nhánh làm việc: `cleanup-v1` (tách từ `main` tại `6a4f436`).

Trạng thái: Chưa bắt đầu → Đang làm → Chờ quyết định cụ thể / Đã triển khai → Đã kiểm thử → Đã nghiệm thu.

| ID | Trạng thái | Commit | Ghi chú |
|---|---|---|---|
| INV-01 | Đã kiểm thử | `a0461a1`, `8393750`, `5ec3314` | Baseline đã commit; 34 file `.pyc` bỏ theo dõi |
| QUICK-01 | Đã kiểm thử | xem `git log` | Danh sách xóa ở [removal-manifest.md](removal-manifest.md) |
| FIX-06 | Đã triển khai, chờ chủ dự án duyệt nội dung | `58fe786` | `/terms`, `/privacy`; chưa kiểm giao diện bằng Playwright |
| FIX-01..05, DB-01 | Chưa bắt đầu | — | Quyết định nghiệp vụ đã chốt trong kế hoạch |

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
