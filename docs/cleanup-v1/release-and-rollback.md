# Gói kiểm chứng / phát hành — chưa triển khai vận hành

Source và commit theo nhóm ở [progress.md](progress.md). [Kiến trúc](architecture-and-retirement.md), [ma trận](inventory.md), [manifest xóa/giữ](removal-manifest.md). Chủ dự án đã yêu cầu commit local và **chưa push, chưa merge main**; không thay cấu hình production hoặc deploy.

## Gói source hiện tại

- Admin và khách đã chốt renderer; không còn UI rollout flag/query để quay lại implementation cũ. Build thiếu của màn React trả 503. Public Jinja vẫn có enhancement/fallback đọc được.
- Clock code mới naive nghiệp vụ VN, ISO +07; JWT/TOTP giữ epoch, aware giữ instant. **FIX-03b cập nhật 08/11/2026:** sau phương án A ban đầu, chủ dự án yêu cầu gộp dữ liệu `Spa1` vào DB mới, giữ dữ liệu mới. Đã gộp; giờ cũ giữ nguyên, không backfill, còn chờ đối soát lịch sử.
- Source và DB demo head hiện tại `20261108_0031`: gỡ MFA ở 0030, sau đó đã duyệt/backup/restore thử và thêm ba cột JSON nullable cho giảm giá. 65 bảng nghiệp vụ/sequence giữ nguyên; web HTTPS 5000 / HTTP 5097 ready 200. [Biên bản áp dụng và backup](../service-discounts-rollout-2026-11-08.md), [gỡ MFA](staff-security-retirement-2026-11-08.md). Checkpoint 07/11 ở 0027 với 69 bảng/4 delta là bằng chứng lịch sử.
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

Checkpoint gộp bên dưới hoàn thành ở 0029. Sau đó yêu cầu riêng gỡ MFA đã nâng DB mới lên **0030**; dữ liệu nghiệp vụ không đổi, xem biên bản ở trên. Mục đối soát thời gian lịch sử vẫn mở.

**Quyết định thay thế ngày 08/11:** chủ dự án yêu cầu import từ `Spa1`, sau đó chọn **giữ dữ liệu DB mới, gộp dữ liệu cũ**. Quyết định này thay bước chỉ nhập lại qua app/không đưa dữ liệu cũ vào DB mới của phương án A ban đầu. Đã backup, gộp thử trên bản restore cô lập, gộp vào `Spa1_demo_v2` và kiểm nội dung; chưa đổi `.env`, kết nối dịch vụ, worker/provider hay deploy. Không sửa `Spa1` hoặc backfill giờ cũ. Ngày VN của dữ liệu cũ chưa được xác minh, nên FIX-03b chưa hoàn tất.

1. [x] **Backup cả nguồn và đích trước khi gộp.** Giữ bản cũ `backups/Spa1-20261108-144818.dump`. Hai dump mới trong `backups/merge-Spa1-20261108-150123/`: `Spa1.dump` (18.902.481 byte), `Spa1_demo_v2.dump` (246.985 byte). Cả hai đọc được bằng `pg_restore --list` và đã restore thành công vào DB tạm; các DB tạm đã xóa sau đối chiếu. Không commit dữ liệu/credential vào Git.
2. [x] **Tạo DB mới riêng.** Chủ dự án tạo `Spa1_demo_v2` tại `localhost:5432`; agent đã kết nối kiểm tra. Giữ nguyên DB nguồn `Spa1` và cấu hình `.env`.
3. [x] **Xác nhận DB mới ở `20261107_0029`.** Chủ dự án chạy migration; agent đã đọc revision đích và kiểm cột `thelieutrinhitem.gift_request_key`. Import không sửa schema và giữ marker 0029; không `stamp`/`create_all`.
4. [x] **Gộp dữ liệu cũ, giữ dữ liệu mới theo lựa chọn cập nhật.** Đã thử trên DB clone rồi thêm 2.512 dòng trong một transaction trên đích, khóa bảng và kiểm đích không đổi từ lúc backup. Giữ admin mới ID 1/mật khẩu/profile; cùng username với admin nguồn ID 3 nên gộp identity và đổi toàn bộ FK tương ứng. Chức vụ nguồn ID 1 chuyển thành 4 để giữ chức vụ Admin mới ID 1; danh mục/cấu hình giống hệt được dùng lại, không nhân đôi. Giữ mọi giá trị giờ, sửa sequence theo cả nguồn/đích và ID lớn nhất. Nội dung 70 bảng khớp bản gộp dự kiến (fingerprint từng dòng, gồm tiền/giờ/FK); đích có 26 khách, 14 nhân viên, 104 lịch, 63 hóa đơn, 44 thanh toán và 16 phiếu gói. Kiểm `/health/ready` qua app test client: 200. Bản sau gộp `Spa1_demo_v2-after-merge.dump` (18.903.936 byte); `rehearsal.json`, `applied.json`, `verification.json`, script và log nằm cùng thư mục backup local. Chưa thử lại giao dịch thanh toán hoặc nghiệm thu UI.
5. [ ] **Kiểm tra báo cáo doanh thu theo ngày VN.** Tạo tối thiểu một hóa đơn dịch vụ đã thu, một purchase gói đã thu và một giao dịch chưa thu. `D` là ngày thanh toán theo giờ VN do app ghi, không lấy ngày đặt lịch/ngày tạo hóa đơn. Đối chiếu báo cáo với số thực thu trên phiếu sau giảm giá/điểm, không tính tiền thừa: doanh thu dịch vụ, doanh thu gói, tổng chung và số giao dịch; chưa thu không tính vào thực thu, xem/tải lại không nhân đôi doanh thu. Lọc riêng `D`, ngày liền trước và liền sau để xác nhận đúng ngày; nếu demo có nhiều ngày, đối chiếu từng ngày. Lưu kết quả/ảnh để chủ dự án duyệt. Các ranh giới nửa đêm/giao năm/năm nhuận đã có test tự động trong `tests/test_vietnam_time.py`; không sửa timestamp bằng SQL để dựng ca kiểm tay.

**Chỉ đóng FIX-03b sau đối soát/chấp nhận cách giữ lịch sử và nghiệm thu báo cáo.** Gộp không chứng minh giờ dữ liệu cũ đúng VN; nguồn giờ cũ chưa rõ. Không tự cộng/trừ 7h. Đối chiếu giao dịch mới do app tạo riêng với lịch sử; quyết định mốc cutover/cách diễn giải lịch sử cần chủ dự án chốt. Chuyển dịch vụ đang chạy sang DB mới, mở worker/provider và deploy vẫn là quyết định riêng.

## Điều kiện trước khi tác động môi trường đích

Gộp dữ liệu và chuyển bản demo local sang source/schema 0031 đã được chủ dự án duyệt và đã thực hiện; DB nguồn giữ nguyên. Production config, deploy cloud, worker/provider và pilot vận hành vẫn cần được duyệt riêng; không coi việc chạy demo local là nghiệm thu production.

1. Hoàn thành đối soát ở trên; dữ liệu cũ đã được gộp nguyên giờ vào DB mới theo yêu cầu cập nhật. Chưa được coi lịch sử đã theo contract VN; không backfill đoán.
2. Đọc schema/revision đích ở READ ONLY. Nếu khác baseline đã kiểm, đối chiếu riêng; không stamp đoán hoặc chạy autogenerate remove.
3. Hai backup trước gộp đã thử restore trên đích cô lập và đối chiếu merge đạt. Nếu cần rollback dữ liệu, dùng backup đích trước gộp, sau khi được duyệt và đã giữ các giao dịch phát sinh sau backup; không restore vào DB nguồn. Bản backup sau gộp chưa được thử restore riêng.
4. Bản demo local đã chuyển đúng source/build/schema **0031**, web HTTPS 5000 và HTTP 5097 đã khởi động lại trỏ `Spa1_demo_v2`. `.env`/chứng chỉ giữ nguyên; không tự mở lại worker/provider. Các lần phát hành tiếp cần đồng bộ code/build/schema theo môi trường được duyệt; không upgrade hoặc ghi đè `Spa1`.
5. Smoke đa vai trò, gift retry chỉ một dòng, doanh thu theo ngày VN, thanh toán và công/lương; chỉ mở worker/provider sau đối soát. QR hiển thị hoặc dialog đóng không chứng minh đã thanh toán. Pilot thật/device/provider và đối soát nhiều kỳ thuộc kế hoạch vận hành riêng.

## Rollback

- Với phương án A, giữ DB cũ và dump làm điểm khôi phục. Nếu DB demo mới không đạt kiểm tra, dừng luồng thử và giữ DB mới để điều tra; chưa chuyển dịch vụ sang nó. Nếu đã chuyển dịch vụ theo phê duyệt, mọi lần quay về cần chủ dự án duyệt cặp code/assets/kết nối DB tương thích; giữ dữ liệu phát sinh trên DB mới, không tự trộn vào DB cũ.
- Dừng writer/worker, giữ log/snapshot trước khi đảo schema. Khôi phục code, HTML/static cache version, manifest và mọi chunk cùng một bản đã kiểm; không trộn các phiên bản hoặc dùng flag UI đã nghỉ hưu làm rollback.
- Downgrade 0029 giữ hai baseline index, kể cả cái có từ trước repair; không drop index theo suy đoán nguồn tạo.
- Khi bỏ 0028, dừng code dùng gift key trước. Downgrade bỏ index/cột key, giữ dòng quà nhưng mất metadata replay theo key; tác động phải được review trong gói rollback.
- Nếu code mới đã ghi naive VN, quay về code UTC cũ cần manifest nguồn và đối soát dữ liệu tương ứng. Không rollback code riêng rồi tự cộng/trừ 7h hàng loạt. Hiện chưa có migration thời gian để chạy ngược.

QA-02 hosted/release và FIX-03b không được đánh dấu hoàn tất chỉ vì source local đã xanh.
