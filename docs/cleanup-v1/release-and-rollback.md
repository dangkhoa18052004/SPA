# Gói kiểm chứng / phát hành — chưa triển khai vận hành

Source và commit theo nhóm ở [progress.md](progress.md). [Kiến trúc](architecture-and-retirement.md), [ma trận](inventory.md), [manifest xóa/giữ](removal-manifest.md). Chủ dự án đã yêu cầu commit local và **chưa push, chưa merge main**; không thay cấu hình production hoặc deploy.

## Gói source hiện tại

- Admin và khách đã chốt renderer; không còn UI rollout flag/query để quay lại implementation cũ. Build thiếu của màn React trả 503. Public Jinja vẫn có enhancement/fallback đọc được.
- Clock code mới naive nghiệp vụ VN, ISO +07; JWT/TOTP giữ epoch, aware giữ instant. **FIX-03b đã chọn phương án A ngày 08/11/2026:** chủ dự án xác nhận DB hiện tại là demo; backup rồi tạo DB mới và nhập lại qua app. Không viết migration backfill giờ cũ.
- Source schema head `20261107_0029`. Tại checkpoint READ ONLY ngày 07/11, DB cấu hình ở `20261104_0027`; 69 bảng nghiệp vụ đủ, có 4 delta. Đây là bằng chứng lịch sử, chưa đọc lại hoặc DDL/UPDATE DB thật trong lần soạn checklist 08/11.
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

## FIX-03b — checklist phương án A (chốt ngày 08/11/2026)

**Trạng thái 08/11: chủ dự án xác nhận đã hoàn thành bước 1–2, báo đã chạy xong migration bước 3; chờ output revision 0029 và bước 4–5.** Agent chỉ kiểm tra file dump local bằng `pg_restore --list`, thành công và xác nhận archive thuộc `Spa1`; chưa thử restore hay kết nối kiểm tra DB mới. Chủ dự án tự làm hoặc duyệt riêng từng bước tiếp theo; agent chưa được tự tạo/upgrade DB, đổi kết nối hay nhập demo. Không có migration backfill/cộng/trừ 7h.

1. [x] **Backup DB hiện tại bằng `pg_dump`.** Chủ dự án xác nhận đã chạy xong. File `backups/Spa1-20261108-144818.dump`, 18.902.470 byte; kiểm tra archive local bằng `pg_restore --list` đạt, DB nguồn trong archive là `Spa1`. Giữ DB cũ và dump ngoài Git; chưa thử restore, việc restore chỉ vào DB cô lập khi được duyệt.
2. [x] **Tạo một DB PostgreSQL mới, rỗng, tên khác DB cũ.** Chủ dự án xác nhận đã chạy lệnh tạo `Spa1_demo_v2` tại `localhost:5432`, user kết nối `postgres`; agent chưa kết nối kiểm tra. Giữ DB cũ `Spa1`, không drop, truncate, reset hoặc ghi đè. Bước tiếp theo chỉ chọn DB mới cho phiên migration, chưa đổi `.env` hay kết nối của dịch vụ đang chạy.
3. [ ] **Upgrade DB mới tới `20261107_0029`.** Chủ dự án báo đã chạy xong lệnh migration trên `Spa1_demo_v2`; chưa gửi output `db current`, nên chưa đánh dấu đã kiểm chứng revision. Kiểm tra lại đích kết nối ngay trước lệnh; dùng migration chính thức `flask db upgrade 20261107_0029`, không `stamp` để bỏ qua migration và không dùng `create_all` thay thế. Xác nhận `flask db current` là `20261107_0029`; gói này bao gồm 0028 gift key và 0029 index repair. Giữ log; nếu lỗi thì dừng và kiểm DB mới, không thử sửa trên DB cũ.
4. [ ] **Nhập lại dữ liệu demo qua ứng dụng.** Khởi tạo tài khoản quản trị theo cơ chế bootstrap của app trên đúng DB mới nếu cần; chạy app trỏ riêng DB mới và dùng UI/API nghiệp vụ để tạo khách, danh mục, nhân viên/ca, lịch, hóa đơn và gói demo cần kiểm. Không restore dump cũ vào DB demo mới, không copy bảng, không import SQL/timestamp cũ, không chỉnh clock/giờ DB để tạo lịch sử. Dùng thanh toán thử/offline và provider test; ghi danh sách giao dịch, số tiền và ngày VN thực do app tạo.
5. [ ] **Kiểm tra báo cáo doanh thu theo ngày VN.** Tạo tối thiểu một hóa đơn dịch vụ đã thu, một purchase gói đã thu và một giao dịch chưa thu. `D` là ngày thanh toán theo giờ VN do app ghi, không lấy ngày đặt lịch/ngày tạo hóa đơn. Đối chiếu báo cáo với số thực thu trên phiếu sau giảm giá/điểm, không tính tiền thừa: doanh thu dịch vụ, doanh thu gói, tổng chung và số giao dịch; chưa thu không tính vào thực thu, xem/tải lại không nhân đôi doanh thu. Lọc riêng `D`, ngày liền trước và liền sau để xác nhận đúng ngày; nếu demo có nhiều ngày, đối chiếu từng ngày. Lưu kết quả/ảnh để chủ dự án duyệt. Các ranh giới nửa đêm/giao năm/năm nhuận đã có test tự động trong `tests/test_vietnam_time.py`; không sửa timestamp bằng SQL để dựng ca kiểm tay.

**Chỉ đóng FIX-03b sau khi năm bước đã thực hiện, có bằng chứng và được chủ dự án xác nhận.** Backup và tạo DB mới do chủ dự án xác nhận hoàn thành, archive đã kiểm đọc được; migration đã được báo chạy xong nhưng chưa có output xác nhận revision; nhập demo và kiểm báo cáo vẫn chưa thực hiện. Chuyển dịch vụ đang chạy sang DB mới, mở lại worker/provider và deploy là quyết định riêng sau nghiệm thu; không tự thực hiện khi checklist hoàn tất.

## Điều kiện trước khi tác động môi trường đích

Các bước sau **chưa thực hiện**. `AGENTS.md` yêu cầu duyệt schema/production config/deploy; yêu cầu hiện tại của chủ dự án cũng giữ nguyên DB đang chạy.

1. Thực hiện checklist phương án A ở trên theo từng bước được chủ dự án tự làm/duyệt. Không cần xác định lại nguồn UTC/VN của demo cũ để backfill; bản cũ được giữ trong DB cũ/backup, dữ liệu demo mới do app ghi theo contract VN.
2. Đọc schema/revision đích ở READ ONLY. Nếu khác baseline đã kiểm, đối chiếu riêng; không stamp đoán hoặc chạy autogenerate remove.
3. Kiểm backup/restore DB cũ trên một đích cô lập khi được duyệt; không dùng bản restore đó làm DB demo mới. Không yêu cầu doanh thu/buổi/điểm của demo mới bằng dữ liệu cũ đã bỏ; đối chiếu demo mới với danh sách giao dịch nhập qua app.
4. Sau khi gói schema/môi trường/thời điểm và DB demo mới được duyệt, chuyển code + toàn bộ build/manifest tương ứng cùng kết nối DB theo quy trình phát hành. Với phương án A, không upgrade DB cũ đang chạy; DB mới phải sẵn sàng ở 0029 trước khi chuyển dịch vụ.
5. Smoke đa vai trò, gift retry chỉ một dòng, doanh thu theo ngày VN, thanh toán và công/lương; chỉ mở worker/provider sau đối soát. QR hiển thị hoặc dialog đóng không chứng minh đã thanh toán. Pilot thật/device/provider và đối soát nhiều kỳ thuộc kế hoạch vận hành riêng.

## Rollback

- Với phương án A, giữ DB cũ và dump làm điểm khôi phục. Nếu DB demo mới không đạt kiểm tra, dừng luồng thử và giữ DB mới để điều tra; chưa chuyển dịch vụ sang nó. Nếu đã chuyển dịch vụ theo phê duyệt, mọi lần quay về cần chủ dự án duyệt cặp code/assets/kết nối DB tương thích; giữ dữ liệu phát sinh trên DB mới, không tự trộn vào DB cũ.
- Dừng writer/worker, giữ log/snapshot trước khi đảo schema. Khôi phục code, HTML/static cache version, manifest và mọi chunk cùng một bản đã kiểm; không trộn các phiên bản hoặc dùng flag UI đã nghỉ hưu làm rollback.
- Downgrade 0029 giữ hai baseline index, kể cả cái có từ trước repair; không drop index theo suy đoán nguồn tạo.
- Khi bỏ 0028, dừng code dùng gift key trước. Downgrade bỏ index/cột key, giữ dòng quà nhưng mất metadata replay theo key; tác động phải được review trong gói rollback.
- Nếu code mới đã ghi naive VN, quay về code UTC cũ cần manifest nguồn và đối soát dữ liệu tương ứng. Không rollback code riêng rồi tự cộng/trừ 7h hàng loạt. Hiện chưa có migration thời gian để chạy ngược.

QA-02 hosted/release và FIX-03b không được đánh dấu hoàn tất chỉ vì source local đã xanh.
