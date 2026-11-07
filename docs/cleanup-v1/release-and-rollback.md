# Gói kiểm chứng và phát hành — đang chuẩn bị, chưa được phát hành

Nguồn trạng thái: [progress.md](progress.md). Các mục chưa hoàn tất của kế hoạch vẫn phải làm tiếp; tài liệu này không thay thế QA-02 hoặc phê duyệt deploy.

## Nội dung cụ thể để review

- [API/consumer](api-consumers.md), [UI/renderer](ui-renderers.md), [quyết định kiến trúc](architecture-and-retirement.md).
- [Schema thực đọc](schema-matrix.md): 69 bảng, revision DB cấu hình 0027; code yêu cầu 0028. Các delta cũ về review FK/unique và appointment indexes chưa tự động sửa.
- [Danh sách xóa/giữ](removal-manifest.md), [107 cột thời gian](time-columns.md), [phần FIX-03 còn mở](time-cutover.md).
- Migration mới duy nhất đã chuẩn bị: `migrations/versions/20261107_0028_gift_request_key.py`. Một cột nullable + unique index; không backfill key cho quà cũ, không tạo/xóa bảng nghiệp vụ.

Các thay đổi đã commit local theo từng nhóm trên `cleanup-v1`, gồm FIX-03a `e89cbab`, schema/index `311452e`, admin renderer/harness `6ad7f65`; xem progress.md cho các commit trước đó. Chủ dự án đã yêu cầu commit, đồng thời **chưa push, chưa merge main**. Không thay cấu hình hosted hoặc deploy. Hosted CI trên commit cuối còn chờ, không suy từ local thành hosted xanh.

Checkpoint mới: source head **0029**. Model giữ FK/CASCADE/unique và composite index đã có trong migration lịch sử. Đọc schema ở transaction READ ONLY sau khi khớp model: còn đúng **4 delta** (gift column/index của 0028 và hai index lịch hẹn baseline của 0029). Migration `20261107_0029_restore_appointment_indexes.py` chỉ sửa index thiếu, kiểm tên/cột trước DDL, không xóa index khi downgrade vì chúng thuộc baseline cũ. Chưa áp dụng lên DB vận hành; gói 0029 cần review cùng release/backup. Không có migration giờ cũ.

## Gate local trên tree cuối

1. Tắt dotenv vận hành trong test (`PYTHON_DOTENV_DISABLED=1`, `PYTHONDONTWRITEBYTECODE=1`). Chạy `python scripts/test_with_postgres.py -- -q --tb=short --disable-warnings -p no:cacheprovider`; yêu cầu không fail/skip nghiệp vụ quan trọng. Wrapper dùng PostgreSQL tạm và giữ log.
2. `npm --prefix frontend test -- --run`; `npm --prefix frontend run build`; `node --test tests/*.test.cjs`. Build phải sinh manifest và toàn bộ CSS/chunk. Không sửa trực tiếp `app/static/portal/`.
3. Browser fixture mới, code/assets cùng tree: `python scripts/check_ui.py --suite cleanup` quản lý preview + hai script Playwright CLI; `--suite ci` chạy tám check trong workflow, hoặc `--suite phase4_browser` chạy riêng dashboard/booking. Kiểm role/privacy/gift/retry và phân trang/race/error, console/request lỗi, ảnh 390/1440, booking 360/390/768/1440, package/gift, QR giả và guest link. Danh mục đầy đủ tại browser-harnesses.md; log mới ở `.test-tmp/ui-check-*`.
4. `git diff --check`; kiểm file được archive vẫn tới đúng tài liệu. Không cộng số test ở các lần chạy chồng nhau thành số ca duy nhất.
5. Review diff và các commit local đã được chủ dự án yêu cầu. CI `.github/workflows/quality.yml` phải xanh trên commit phát hành sau khi được phép push; không dùng CI cũ hoặc chỉ full suite local làm chứng cứ hosted.

## DB và triển khai — chưa thực hiện

Theo `AGENTS.md`: “Do not modify database schemas without approval”, “Do not change production configuration without approval”, “Do not deploy without approval”. Hướng thêm cột gift key đã được chủ dự án chốt; gói migration/release, môi trường đích, backup và thời điểm áp dụng phải được review trước khi tác động DB vận hành. Không cần hỏi lại hướng idempotency.

Trước khi triển khai code này:

1. Đọc revision/schema môi trường đích ở chế độ chỉ đọc; xác nhận baseline tương thích. Nếu không phải 0027 như DB đã kiểm, đối chiếu lại, không stamp đoán. Dùng `scripts/audit_schema.py` và `scripts/detect_db_revision.py`.
2. Tạo backup được định danh; restore vào DB cô lập và chạy kiểm đếm/constraint/migration trên bản restore. Không dùng backup chưa thử khôi phục làm gate hoàn thành.
3. Sau khi được duyệt, dừng web/worker ghi, áp dụng đúng migration gift key 0028 rồi triển khai code + build assets cùng phiên bản. Không mở code mới khi DB còn 0027: ORM đã có `gift_request_key`.
4. Smoke role, liệu trình, một gift và retry cùng key, đối soát chỉ một dòng; kiểm thanh toán gần nửa đêm theo hợp đồng storage hiện có. Chỉ dùng dữ liệu/luồng vận hành đã được duyệt cho môi trường đích.
5. Chỉ mở worker/provider sau smoke và đối soát. Không coi QR hiển thị hoặc dialog đóng là bằng chứng đã thanh toán.

FIX-03 chuyển storage toàn hệ thống sẽ cần gói riêng sau khi phân loại nguồn lịch sử; **không chạy UPDATE cộng 7 giờ đại trà**, không dịch JWT/TOTP epoch. Pilot thật/device/provider/đối soát nhiều kỳ theo kế hoạch vận hành riêng.

## Rollback

- Khi lỗi xuất hiện, dừng writer/worker, giữ log và snapshot để đối soát trước khi đảo schema.
- Quay về code/assets đã kiểm tương thích. Khi bỏ 0028 phải dừng code mới trước; downgrade về 0027 chỉ bỏ unique index và `gift_request_key`, không xóa các quà đã tạo. Mất key đồng nghĩa mất khả năng replay theo key của những quà đó; ghi nhận tác động này khi duyệt rollback.
- Không rollback từng file manifest/chunk riêng lẻ. Khôi phục code, HTML/JS version và toàn bộ asset build cùng nhau.
- Migration thời gian chưa tồn tại/chưa áp dụng; không có thao tác “trừ 7 giờ” nào được phép suy ra từ checklist rollback gift key.

Chưa đóng QA-02 cho tới khi các phần kế hoạch còn mở đã hoàn tất, gói dữ liệu được duyệt và CI trên commit cuối được kiểm chứng.
