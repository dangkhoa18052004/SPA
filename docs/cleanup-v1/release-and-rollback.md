# Gói kiểm chứng / phát hành — chưa triển khai vận hành

Source và commit theo nhóm ở [progress.md](progress.md). [Kiến trúc](architecture-and-retirement.md), [ma trận](inventory.md), [manifest xóa/giữ](removal-manifest.md). Chủ dự án đã yêu cầu commit local và **chưa push, chưa merge main**; không thay cấu hình production hoặc deploy.

## Gói source hiện tại

- Admin và khách đã chốt renderer; không còn UI rollout flag/query để quay lại implementation cũ. Build thiếu của màn React trả 503. Public Jinja vẫn có enhancement/fallback đọc được.
- Clock code mới naive nghiệp vụ VN, ISO +07; JWT/TOTP giữ epoch, aware giữ instant. **FIX-03b: chờ xác định nguồn dữ liệu**; không có migration cộng/trừ 7h.
- Source schema head `20261107_0029`. DB cấu hình đã đọc trong READ ONLY vẫn `20261104_0027`; 69 bảng nghiệp vụ đủ, còn đúng 4 delta. Không DDL/UPDATE trên DB vận hành.
- `0028_gift_request_key`: thêm một cột nullable và unique index theo hướng idempotency đã được chủ dự án duyệt; không backfill key giả hoặc đổi dòng quà cũ.
- `0029_restore_appointment_indexes`: sửa hai index đã thuộc baseline nhưng thiếu ở một số DB import/stamp: `ix_lichhen_manv`, `ix_lichhen_ngaygio`. Kiểm tên/cột/unique trước DDL, chỉ tạo cái thiếu, giữ composite index và toàn bộ baseline index khi downgrade. Đây là gói repair để review trước áp dụng vận hành.
- Model giữ FK/CASCADE/unique và composite index từ migration lịch sử. Không sửa migration cũ hoặc tự động drop constraint/index từ autogenerate.

## Gate local có thể chạy lại

1. Build: `npm --prefix frontend ci --no-fund`, `npm --prefix frontend run build`. Build trước pytest/browser vì các màn chính yêu cầu entry/CSS/import/dynamic chunk đầy đủ; không sửa trực tiếp Vite output.
2. Backend: tắt dotenv vận hành bằng `PYTHON_DOTENV_DISABLED=1`, rồi `python scripts/test_with_postgres.py -- -q --tb=short --disable-warnings -p no:cacheprovider`. Wrapper dùng PostgreSQL tạm, giữ log/data FAIL và dọn riêng data PASS sau khi dừng.
3. `npm --prefix frontend test -- --run`; `node --test tests/*.test.cjs`. Test clock riêng bao gồm nửa đêm, giao năm, năm nhuận, offset/instant và epoch TOTP. Fixture nghiệp vụ dùng giờ VN; CI đặt `TZ=Asia/Ho_Chi_Minh` cho lịch ngày tương đối.
4. `python scripts/check_ui.py --suite ci`, `--suite admin`, `--suite customer`, `--suite cleanup`, `--suite skin-map`. Customer có chín journey, server/browser mới từng case; `--case <registered-script>` chạy riêng. Chỉ dùng fixture có marker SQLite, không provider thật/DB vận hành. Runner bắt cả CLI `### Error` khi exit code là 0 và dừng process do chính nó tạo.
5. `git diff --check`; tạo lại inventory/catalog và kiểm URL static/include/link tài liệu. Dùng log/ảnh của source cuối, không cộng số test qua nhiều lượt chạy chồng nhau.

Hosted CI `.github/workflows/quality.yml` dùng cùng build/backend/frontend/Node và tám suite browser qua dispatcher. **Chưa có hosted CI trên commit cuối vì chưa push theo yêu cầu**; không suy từ local sang hosted xanh. Các probe manual còn giữ được ghi riêng trong catalog, không tính là đã rerun nếu không có log mới.

## Điều kiện trước khi tác động môi trường đích

Các bước sau **chưa thực hiện**. `AGENTS.md` yêu cầu duyệt schema/production config/deploy; yêu cầu hiện tại của chủ dự án cũng giữ nguyên DB đang chạy.

1. Chốt A/B và tương thích lịch sử trong [time-cutover.md](time-cutover.md) trước khi cho code VN mới phục vụ DB cũ. FIX-03b tạm dừng không chặn chuẩn bị source/QA, nhưng không phải phê duyệt diễn giải lại mọi dòng cũ là VN.
2. Đọc schema/revision đích ở READ ONLY. Nếu khác baseline đã kiểm, đối chiếu riêng; không stamp đoán hoặc chạy autogenerate remove.
3. Tạo backup được định danh, restore vào DB cô lập, đối chiếu row count/tiền/điểm/buổi/hoa hồng/deadline và thử migration trên bản restore. Chưa có backup/restore dữ liệu vận hành trong đợt này.
4. Sau khi gói schema/môi trường/thời điểm được duyệt, dừng web/worker ghi và áp dụng đúng 0028 rồi 0029; đưa code + toàn bộ build/manifest tương ứng vào cùng phiên bản. Không mở ORM có gift key khi DB còn 0027.
5. Smoke đa vai trò, gift retry chỉ một dòng, doanh thu theo ngày VN, thanh toán và công/lương; chỉ mở worker/provider sau đối soát. QR hiển thị hoặc dialog đóng không chứng minh đã thanh toán. Pilot thật/device/provider và đối soát nhiều kỳ thuộc kế hoạch vận hành riêng.

## Rollback

- Dừng writer/worker, giữ log/snapshot trước khi đảo schema. Khôi phục code, HTML/static cache version, manifest và mọi chunk cùng một bản đã kiểm; không trộn các phiên bản hoặc dùng flag UI đã nghỉ hưu làm rollback.
- Downgrade 0029 giữ hai baseline index, kể cả cái có từ trước repair; không drop index theo suy đoán nguồn tạo.
- Khi bỏ 0028, dừng code dùng gift key trước. Downgrade bỏ index/cột key, giữ dòng quà nhưng mất metadata replay theo key; tác động phải được review trong gói rollback.
- Nếu code mới đã ghi naive VN, quay về code UTC cũ cần manifest nguồn và đối soát dữ liệu tương ứng. Không rollback code riêng rồi tự cộng/trừ 7h hàng loạt. Hiện chưa có migration thời gian để chạy ngược.

QA-02 hosted/release và FIX-03b không được đánh dấu hoàn tất chỉ vì source local đã xanh.
