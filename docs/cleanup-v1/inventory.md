# Kiểm kê cleanup v1 — 07/11/2026

**Cập nhật 08/11: 50 route ngoài API, 268 API, 65 bảng model, 102 cột timestamp.** Source/DB demo head Alembic `20261108_0031`: gỡ MFA ở 0030, thêm ba cột JSON nullable cho giảm giá ở 0031 sau khi chủ dự án duyệt. Snapshot route/consumer/time đã tạo lại; không xuất dòng dữ liệu khách, credential hoặc token. [Biên bản áp dụng](../service-discounts-rollout-2026-11-08.md), QA hiện hành ở [progress.md](progress.md).

## Ma trận có thể tái tạo

| Nội dung | Tài liệu | Cách tạo / giới hạn |
|---|---|---|
| URL UI, handler, template/renderer | [ui-renderers.md](ui-renderers.md) | `python scripts/cleanup_inventory.py`; không suy file chết từ việc không có literal template |
| API, guard, runtime/test reference, quyết định giữ/retire | [api-consumers.md](api-consumers.md) | Cùng script; tham chiếu literal không đại diện toàn bộ traffic động/integration bên ngoài |
| Timestamp, default, aware/naive, contract code mới | [time-columns.md](time-columns.md) | Inventory metadata; theo yêu cầu cập nhật 08/11 đã gộp dữ liệu cũ nguyên giờ vào DB mới, không backfill; chờ đối soát lịch sử |
| Cột/FK/index/nullable/type của DB cấu hình | [schema-matrix.md](schema-matrix.md) | `python scripts/audit_schema.py --output <report.json>`; PostgreSQL READ ONLY / SQLite query_only |
| Renderer, helper và integration giữ lại | [architecture-and-retirement.md](architecture-and-retirement.md) | Quyết định thủ công dựa trên consumer, parity và kiểm thử |
| File/API/schema đã nghỉ hưu hoặc chuẩn bị thêm | [removal-manifest.md](removal-manifest.md) | Đối tượng cụ thể, lý do, thay thế và QA; không xóa chỉ để đạt số lượng |
| Browser suite / fixture / lệnh chạy | [browser-harnesses.md](browser-harnesses.md) | `python scripts/check_ui.py --catalog`; ghi rõ CI, managed và manual |

## Quyết định đã chốt

- Admin dùng React; lương Jinja khi GPS payroll tắt và trang lương cá nhân là ngoại lệ nghiệp vụ có chủ đích. Booking/tài khoản khách dùng React trên shell phù hợp; public/auth giữ Jinja với enhancement. Các UI rollout flag/query đã nghỉ hưu; màn bắt buộc React trả 503 khi build thiếu.
- KTV chỉ xem dịch vụ/gói của khách có lịch được gán, không contact/tặng/thu tiền. Lễ tân/quản lý/admin tặng; lễ tân không sửa catalog gói.
- Ba write alias chỉ định trả 410, không ghi. API lịch sử có cursor/status SQL và batch serializer; detail giữ history, list không kéo toàn bộ history.
- Các contract provider/webhook/worker/IoT/RFID, ledger/audit/consent/lương lịch sử được giữ. Không có frontend literal caller không phải bằng chứng API hoặc bảng đã dư.
- Đọc schema sau khi khớp model với migration lịch sử: không thiếu/thừa bảng nghiệp vụ, còn **4 delta**, đúng gift column/index của 0028 và hai baseline appointment index của 0029. Hai migration đã soạn/kiểm DB cô lập, chưa áp dụng vận hành. Không drop bảng/cột nào.
- FIX-03a đồng bộ code mới theo VN; JWT/TOTP giữ epoch, aware giữ instant. **FIX-03b cập nhật 08/11/2026:** chủ dự án yêu cầu giữ dữ liệu DB mới/gộp dữ liệu cũ, thay bước nhập lại qua app. Đã backup, gộp 2.512 dòng vào DB mới ở 0029, kiểm nội dung 70 bảng đạt; không sửa DB nguồn/`.env`, không backfill. Giờ cũ giữ nguyên, chưa nghiệm thu báo cáo ngày VN của lịch sử.

Các ma trận sinh lại từ source hiện tại thay cho bảng URL/API trùng lặp cũ trong file này. Bằng chứng lịch sử và danh sách commit giữ ở [progress-history-2026-11-07.md](progress-history-2026-11-07.md).
