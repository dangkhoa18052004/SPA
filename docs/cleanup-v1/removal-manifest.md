# Danh sách xóa — đợt dọn dẹp v1

Mỗi dòng: đối tượng, bằng chứng trước khi xóa, bên thay thế, kết quả sau xóa. Điều kiện xóa theo mục 7 của kế hoạch.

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
