# Kế hoạch ổn định và dọn dẹp SPA v1

**Bổ sung đã áp dụng 08/11 — giảm giá dịch vụ:** chủ dự án duyệt migration 0031 và đưa tính năng vào bản demo; source/DB mới hiện ở 0031, web HTTPS 5000 / HTTP 5097 ready 200, giữ dữ liệu cũ/sequence và chứng chỉ. [Kế hoạch tính năng](2026-11-08-giam-gia-dich-vu.md), [biên bản áp dụng](../docs/service-discounts-rollout-2026-11-08.md). Các mốc 0029/0030 bên dưới là checkpoint lịch sử; FIX-03b đối soát giờ/doanh thu lịch sử và hosted CI vẫn mở.

**Checkpoint gỡ MFA 08/11/2026:** theo yêu cầu demo DATN, đã gỡ Bảo mật tài khoản (UI/API/CLI/MFA), backup/restore thử và áp dụng `20261108_0030` xóa bốn bảng bảo mật. Giữ đăng nhập, mật khẩu, phân quyền và nội dung/sequence 65 bảng còn lại. [Biên bản lịch sử](../docs/cleanup-v1/staff-security-retirement-2026-11-08.md) ghi trạng thái lúc gỡ; web cũ đã được khởi động lại đúng DB mới khi áp dụng 0031.

Ngày lập: **07/11/2026**, cập nhật quyết định dữ liệu ngày **08/11/2026**. Trạng thái hiện hành: **đã triển khai và kiểm thử phần code/dọn dẹp local**; theo yêu cầu mới đã gộp dữ liệu Spa1 vào DB mới ở 0029 và giữ dữ liệu mới, chờ đối soát giờ lịch sử/báo cáo; hosted CI chờ được phép push. Không sửa DB nguồn, chưa đổi .env hoặc deploy. Xem progress.md cho kết quả và các ngoại lệ cụ thể.

Tiến độ thực thi mới nhất được ghi tại [docs/cleanup-v1/progress.md](../docs/cleanup-v1/progress.md). INV-01/QUICK-01 đã thực hiện; các sửa P0 và migration mới đang được triển khai/kiểm thử theo checkpoint trong progress. Bảng dưới giữ đặc tả công việc, không thay thế trạng thái thực tế.

Nguồn đầu vào: [báo cáo đánh giá 07/11](../docs/PROJECT_AUDIT_2026-11-07.md), các kế hoạch cũ trong thư mục này và mã nguồn hiện tại. Kế hoạch này là thứ tự thực hiện đợt ổn định/dọn dẹp; giữ các kế hoạch cũ để truy vết yêu cầu nghiệp vụ, không coi phần ghi trạng thái cũ là kết quả nghiệm thu hiện hành.

## 1. Mục tiêu và phạm vi

**Điều chỉnh 07/11, cập nhật quyết định 08/11/2026:** tách FIX-03a (code mới dùng giờ VN; epoch JWT/TOTP và instant aware giữ nguyên) và FIX-03b. Sau phương án A tạo lại demo ban đầu, chủ dự án yêu cầu **giữ dữ liệu DB mới, gộp dữ liệu cũ**. Đã backup cả hai DB, thử trên bản restore cô lập rồi gộp 2.512 dòng vào `Spa1_demo_v2` ở 0029; 70 bảng khớp bản dự kiến và health ready 200. Không sửa `Spa1`/`.env`, không backfill/cộng/trừ 7h. Giữ giờ cũ, chưa chứng minh đúng VN; còn chờ đối soát lịch sử/chốt cách diễn giải báo cáo theo checklist release-and-rollback.md. FIX-03b không chặn INV/API/UI/CLEAN. Các thay đổi commit local theo nhóm; chưa push/merge main.

Chốt một bản v1 có giao diện thống nhất, API rõ ràng, database khớp model/migration, không còn nhánh triển khai hoặc file thừa đã được xác minh. Sửa các lỗi đang biết trước khi dọn diện rộng; giữ đủ nghiệp vụ và dữ liệu lịch sử sau khi bỏ giao diện cũ.

Phạm vi gồm giao diện khách/quản trị/nhân viên/quản lý, xác thực/phân quyền, lịch hẹn, thanh toán, gói/liệu trình, điểm/voucher/quà, công/lương/hoa hồng, chat, CRM/báo cáo, soi da và RFID đang có. Chỉ thêm API, component hoặc cấu trúc dữ liệu khi cần hoàn thiện các luồng này hoặc sửa lỗi đã chứng minh; tính năng kinh doanh mới nằm ngoài đợt này.

Đích kiến trúc: tiếp tục Flask + SQLAlchemy/Alembic và frontend React/TypeScript hiện có. Thống nhất trải nghiệm và cách triển khai từng màn; không bắt buộc chuyển mọi trang Jinja đang hoạt động tốt sang React. Giao diện mới có thể dùng template và JavaScript dùng chung nếu đó là cách triển khai chính đã chọn.

### Quyết định nghiệp vụ đã chốt (07/11/2026)

**Cập nhật quyền KTV sau trao đổi triển khai:** KTV được xem dịch vụ/gói đã đăng ký của khách có lịch được gán cho mình (kể cả lịch sử), không thấy SĐT/email và không được tặng dịch vụ. **Lễ tân, quản lý, admin** được xem và tặng dịch vụ; chỉ quản lý/admin được sửa danh mục gói. Quyết định này thay thế quyền tặng cũ của role `staff` trong các phần mô tả hiện trạng/lịch sử bên dưới. Không đổi quyền hoàn thành lịch, tạo hóa đơn, thu tiền hoặc check-in đã chốt.

| Mục | Quyết định | Hiện trạng code khi chốt | Việc còn phải làm |
|---|---|---|---|
| FIX-02 | **Giữ RFID trong v1** (bảng `customer_rfid_card`, `rfid_enrollment`, migration `20261104_0027`) | Danh sách khách gọi `held_cards_by_customer()` vô điều kiện | Commit phần RFID; danh sách khách không 500 khi chưa có bảng (ẩn thông tin thẻ + log cảnh báo); áp dụng migration 0027 trên DB đích sau duyệt; nghiệm thu ESP32/RC522 thật và `API_ROOT_CA` |
| FIX-03a | **Code mới dùng giờ Việt Nam (GMT+7)** cho ghi, đọc, so sánh, hiển thị và báo cáo | Dữ kiện trước triển khai: writer/default UTC và VN trộn theo nhóm | Đã đồng bộ từng nhóm theo time-cutover.md; epoch JWT/TOTP và instant aware giữ nguyên, không sửa DB đang chạy |
| FIX-03b | **Đã gộp DB mới — chờ đối soát lịch sử** | Chủ dự án đổi sang giữ dữ liệu mới/gộp dữ liệu cũ ngày 08/11/2026 | Backup cả hai DB → gộp thử → thêm 2.512 dòng vào đích 0029; 70 bảng khớp dự kiến. Giữ giờ cũ, không backfill; còn chờ nghiệm thu báo cáo/cách giữ lịch sử |
| FIX-04 | **KTV chỉ xem khách có lịch hẹn với mình, chỉ thấy họ tên và dịch vụ.** KTV bấm hoàn thành lịch → lễ tân mới tạo hóa đơn và thu tiền. Lễ tân có quyền check-in khách | Tạo hóa đơn đã yêu cầu lịch “Đã hoàn thành” và chỉ cho letan/manager/admin; check-in đã cho letan; `/api/admin/customers/list` vẫn cho KTV xem mọi khách + SĐT/email/RFID; `record-payment` vẫn cho role `staff` | Thu hẹp API khách cho KTV; bỏ `staff` khỏi `record-payment` (thu tiền chỉ letan/manager/admin); test trực tiếp từng role. **Đã chốt:** lễ tân/quản lý/admin vẫn được bấm “hoàn thành” thay KTV (giữ quyền hiện có của `POST /api/admin/appointments/<id>/complete`, phòng khi KTV quên bấm); KTV chỉ hoàn thành lịch của chính mình |
| FIX-05 | **Chọn phương án A: mã yêu cầu (idempotency key).** Mỗi lần mở hộp thoại “Tặng”, giao diện sinh một mã; gửi lại cùng mã thì server trả quà đã tạo, không tạo thêm. Chủ dự án đồng ý thêm 1 cột | `gift_service()` (`app/services/package_service.py`) luôn tạo `TheLieuTrinhItem` mới; probe gửi 2 POST giống nhau → 201 + 201, hai quà | Thiết kế chi tiết ở mục 6.1; migration bổ sung đưa vào gói schema DB-02 cùng FIX-03 |
| FIX-06 | Đồ án tốt nghiệp: dùng nội dung mẫu hợp lý do nhóm soạn | Đã tạo `/terms`, `/privacy` (`app/templates/customer/terms.html`, `privacy.html`, test `tests/test_legal_pages.py`) | Chủ dự án đã duyệt nội dung hiện tại ngày 07/11/2026 (“Tôi duyệt nội dung hiện tại”); Playwright 390/1440 đạt. Quyền KTV đã kiểm theo FIX-04 |

## 2. Baseline và quy tắc thực hiện

- Local HEAD khi audit: `6a4f436`; GitHub `main` khi audit: `c16cf0f`. Có một commit local và nhiều thay đổi chưa commit, gồm RFID/đổi KTV/hoa hồng. Ghi lại baseline mới trước đợt triển khai; giữ mọi công việc có sẵn.
- Baseline test ngày 07/11: full backend **1.013 đạt / 9 thất bại / 0 skip**; Vitest **72 đạt**; Node **59 đạt**; build/typecheck đạt. File notification chạy riêng **11 đạt**. Đây là kết quả audit trước kế hoạch, không phải kết quả sau khi sửa.
- Trước khi bắt đầu, chủ dự án commit baseline (RFID/đổi KTV/hoa hồng tách commit riêng) hoặc tạo nhánh làm việc, để các nhóm việc sau không dồn vào một working tree lẫn lộn.
- Mỗi nhóm việc có diff nhỏ, bằng chứng kiểm thử, danh sách file thêm/sửa/xóa và cập nhật trạng thái; **mỗi nhóm là một commit riêng do chủ dự án duyệt**. Không stage toàn bộ working tree, reset/clean repo hoặc tự push/deploy.
- Chỉ dùng DB thử riêng và provider giả cho thao tác ghi kiểm thử. Không dùng `.env` vận hành làm cấu hình test; không in bí mật hoặc dữ liệu cá nhân vào log/ảnh/manifest.
- Yêu cầu hiện tại là **lập kế hoạch**. Các thay đổi tạo/xóa/sửa schema khi triển khai phải có danh sách bảng/cột, migration, tác động dữ liệu và phương án phục hồi cụ thể để duyệt theo `AGENTS.md`. Không áp dụng lên DB thật chỉ vì có tên trong kế hoạch.
- Xóa file/code đã chứng minh không dùng thuộc phạm vi dọn dẹp khi triển khai; bảng chứa dữ liệu, backup, uploads và file người dùng cần xử lý riêng. Không mặc định “ít dùng”, “tên cũ” hoặc “bảng rỗng” có nghĩa là dư.
- Không giảm yêu cầu test để được xanh. Test legacy chỉ được thay/gỡ sau khi luồng đã được ngừng hỗ trợ có chủ đích và đã có test tương đương cho đường thay thế.

## 3. Bảng triển khai tổng thể

P0: chặn chốt bản v1. P1: phải hoàn thành trước khi tuyên bố đã dọn sạch phạm vi hỗ trợ. P2: tối ưu sau khi luồng chính ổn định. Trạng thái từng ID xem `docs/cleanup-v1/progress.md`; không dùng mô tả backlog để kết luận việc đã xong hay chưa bắt đầu.

| Đợt / ID | Ưu tiên | Công việc | Phụ thuộc | Sản phẩm / điều kiện xong |
|---|---|---|---|---|
| 0 / INV-01 | P0 | Chốt baseline và phân loại thay đổi đang có; ghi nhận RFID/đổi KTV sẽ được giữ trong bản mục tiêu; bỏ theo dõi 34 file `.pyc` trước để diff sạch | — | Baseline đã commit/nhánh; commit/tree và cấu hình test được xác định; `git status` không còn `.pyc`; không mất công việc người dùng |
| 0.5 / QUICK-01 | P1 | Dọn nhanh các mục đã đủ bằng chứng (xem mục 4.1) | INV-01 | Đã xóa/ignore đúng danh sách 4.1; build + smoke không 404 asset; test không đổi kết quả so với baseline |
| 0 / INV-02 | P0 | Kiểm kê route UI, entry frontend, template, JS/CSS, feature flag và liên kết cũ | INV-01 | Ma trận URL → vai trò → renderer chính → API → asset → test; liệt kê phần chưa đạt tương đương |
| 0 / INV-03 | P0 | Kiểm kê API và tất cả consumer, kể cả worker, CLI, webhook, ESP32, request động | INV-01 | Danh mục giữ/gộp/thay thế/ngừng hỗ trợ/xóa; không kết luận API dư chỉ bằng tìm frontend |
| 0 / INV-04 | P0 | Đối chiếu model, Alembic head và schema của DB thử; thiết kế lần đọc schema môi trường đích | INV-01 | Ma trận bảng/cột/FK/index, revision, nguồn dữ liệu và bên sử dụng; danh sách schema lệch chưa suy đoán |
| 1 / FIX-01 | P0 | Phân loại và sửa chín test thất bại; cách ly logging/fixture và cập nhật VM test non-JSON đúng API trình duyệt. Điều tra trước việc test ghi `notification-runtime.log`/`notification-runtime-error.log` ra thư mục gốc | INV-01 | Full suite đạt; chạy file notification riêng và trong suite đều đạt; test không ghi log ra thư mục gốc repo; hai ca skin-map có JSON/status đúng; không bỏ assertion |
| 1 / DB-01 | P0 | Hoàn thiện phát hiện revision và kiểm tra model/schema/migration (`scripts/detect_db_revision.py` mới có marker tới 0023) | INV-01; làm cùng FIX-02 | Marker qua các revision 0024–0027 và revision mới nếu có; DB rỗng/legacy/managed upgrade đúng; schema mới không bị nhận nhầm 0023 |
| 1 / FIX-02 | P0 | Sửa API khách hàng phụ thuộc bảng RFID khi IoT tắt/chưa migrate (`staff_manage_bp.py:198` → `rfid_service.held_cards_by_customer`) | INV-01; caller của endpoint này (không chờ INV-03 toàn bộ) | API khách hoạt động trên schema trước RFID hoặc lỗi prerequisite có kiểm soát theo hợp đồng đã chọn; không trả 500 do truy vấn vô điều kiện |
| 1 / FIX-03a | P0 | Đồng bộ code mới writer/reader/comparator/serializer theo giờ VN ở từng nhóm trong time-cutover.md | INV-01; không phụ thuộc FIX-03b | Dịch vụ + gói đúng ngày VN, deadline nhất quán; JWT/TOTP giữ epoch và cột aware giữ instant; không sửa DB đang chạy |
| 1 / FIX-03b | Chờ đối soát | **Theo yêu cầu cập nhật đã gộp dữ liệu cũ và giữ dữ liệu DB mới** | Checklist release-and-rollback.md; nguồn giữ nguyên, đích ở 0029 | Gộp/nội dung đạt; giờ cũ giữ nguyên, còn chờ đối soát và chấp nhận cách giữ lịch sử; không backfill |
| 1 / FIX-04 | P0 | Chốt phạm vi dữ liệu khách của KTV; thu hẹp API theo quyền và nhu cầu đặt lịch | Caller của `/api/admin/customers/list` (không chờ INV-03 toàn bộ) | Ma trận role/trường/phạm vi bản ghi; KTV không đọc ngoài phạm vi được duyệt; admin/lễ tân vẫn đặt lịch được |
| 1 / FIX-05 | P0 | Bổ sung chống thực hiện lặp khi tặng dịch vụ ở server bằng mã yêu cầu (phương án A, mục 6.1) | Caller của endpoint gifts; migration cột `gift_request_key` (DB-02) | Một hành động gửi lại/đa tab/mất phản hồi chỉ tạo một quà; hai hành động có chủ đích vẫn tạo hai; cạnh tranh PostgreSQL đạt |
| 1 / FIX-06 | P1 | Bổ sung Điều khoản/Chính sách từ nội dung được chủ spa duyệt và chốt quy tắc khách bị khóa | INV-02 | `/terms`, `/privacy` có nội dung đúng; đăng ký giữ consent; quy tắc tặng được ghi thống nhất trong API/UI/test |
| 2 / UI-01 | P1 | Chốt renderer chính và phần thiếu của mỗi nhóm admin; hoàn thiện màn mới trước khi bỏ fallback | INV-02, FIX-01 | Lịch hẹn/khách/hóa đơn/gói/dịch vụ/nhân sự/chăm sóc/profile/login đủ hành động, quyền, lỗi và deep link |
| 2 / UI-02 | P1 | Làm sạch giao diện khách/nhân viên/quản lý: token, bố cục, nút, biểu mẫu, modal/drawer, loading/empty/error | INV-02, FIX-02..06 | Không tràn/che CTA; có nhãn, focus, retry và giữ dữ liệu nhập; không nhân đôi bộ lọc, điều hướng hoặc payment dialog |
| 2 / UI-03 | P1 | Thay logic legacy còn được màn chính dùng, gồm bridge thanh toán/auth/profile/chat nếu cần | UI-01, UI-02, INV-03 | Có implementation thay thế và kiểm thử tương đương; chưa xóa helper/asset khi còn caller |
| 3 / API-01 | P1 | Chuẩn hóa API trong phạm vi giữ lại: phân quyền, validation, trạng thái lỗi, phân trang, hợp đồng thời gian | FIX-01..05, INV-03 | Hợp đồng rõ; lịch sử liệu trình/purchase vượt 200 vẫn xem được; không tải toàn bộ vô hạn |
| 3 / API-02 | P1 | Gộp handler hoặc dùng chung service cho các endpoint trùng nghiệp vụ đã xác minh | API-01 | Một nơi xử lý nghiệp vụ/transaction; alias cần thiết vẫn giữ contract; không đổi tất cả JSON cùng lúc |
| 3 / API-03 | P1 | Ngừng hỗ trợ rồi xóa route/blueprint/API cũ sau khi consumer đã chuyển | UI-03, API-02 | Danh sách endpoint cụ thể và chứng cứ không còn caller; webhook/worker/IoT được kiểm riêng; route bỏ có hành vi rõ |
| 4 / DB-02 | P1 | Soạn và kiểm thử migration bổ sung/sửa schema thật sự cần cho v1 | DB-01 và thiết kế dữ liệu của FIX-03/FIX-05 | Bảng/cột/index/FK cần thiết có lý do; dữ liệu cũ giữ nguyên; migration thử SQLite/PostgreSQL đạt; gói schema được duyệt trước áp dụng |
| 4 / DB-03 | P1 | Lập danh sách bảng/cột dư, archive/chuyển dữ liệu và ngừng đọc/ghi trước khi drop | INV-04, API-03, DB-02 | Mỗi đối tượng có nguồn dữ liệu thay thế, đối chiếu số liệu, backup/restore, consumer bằng 0 và duyệt cụ thể; không có danh sách chắc chắn thì chưa drop |
| 5 / CLEAN-01 | P1 | Xóa template/JS/CSS legacy đã đạt điều kiện; dọn fallback/query `ui=legacy` và flag chuyển UI đã nghỉ hưu | UI-01..03, API-03, DB-03 nếu liên quan | Không còn renderer/import/include/URL asset gọi file đã xóa; flag-off/missing-assets có hành vi đích được kiểm |
| 5 / CLEAN-02 | P1 | Dọn file phát sinh, code chết, dependency và script cũ có bằng chứng; gom test harness trùng (`master-*`, `ui-review-*`, `customer-ui-*`, `*_browser_check.py`, `*_preview.py`); chốt một đường chạy dev và một đường prod trong `run.py`/`run_dev.py`/`dev_https.py`/`wsgi.py`; chuyển kế hoạch cũ vào `plans/archive/` | INV-02..04, CLEAN-01 | Git không track cache/runtime; build tái tạo được; không xóa backup/uploads; CI không gọi script đã bỏ; mỗi harness giữ lại có trong CI hoặc tài liệu chạy tay |
| 6 / QA-01 | P0 | Hồi quy trên đúng tree cuối: backend/PostgreSQL, frontend, Node, browser đa vai trò và migration | FIX, UI, API, DB, CLEAN | Không fail chưa xử lý; không skip nghiệp vụ quan trọng; lỗi console/network được phân loại; có ảnh và đối soát nghiệp vụ |
| 6 / QA-02 | P0 | Chốt tài liệu kiến trúc/URL/API/schema, vận hành, release/rollback; kiểm chứng CI hosted trên commit cuối | QA-01 | CI xanh; danh sách thêm/sửa/xóa và quyết định dữ liệu đầy đủ; code/asset/manifest cùng phiên bản |
Kết thúc đợt dọn dẹp tại QA-02 (bản v1 đã ổn định và dọn sạch). **Pilot vận hành thật** (thiết bị/provider/worker/GPS, đối soát công/lương 1–2 kỳ, backup-restore trên môi trường đích) tách thành kế hoạch vận hành riêng sau phê duyệt triển khai, để thời gian đối soát nhiều tháng không chặn việc chốt bản dọn dẹp.

Các ID dạng `FIX-02..06` chỉ khoảng công việc trong bảng, không có nghĩa tất cả phải gom vào một commit. Những việc không đụng nhau có thể thực hiện độc lập trong cùng đợt; thay đổi schema, tích hợp và xóa vẫn theo quan hệ phụ thuộc.

Các FIX P0 chỉ cần kiểm kê **đúng endpoint/caller liên quan**, không chờ INV-02/03/04 toàn bộ hoàn tất; INV đầy đủ là điều kiện cho UI/API/DB/CLEAN, không phải cho sửa lỗi đã khoanh vùng. DB-01 nằm ở Đợt 1 và làm cùng FIX-02; phần migration bổ sung của DB-02 được thực hiện cùng FIX-03/05 khi cần, trước khi nghiệm thu các fix đó. Phần archive/drop DB-03 luôn làm sau khi consumer đã được chuyển. DB-02 phụ thuộc thiết kế giải pháp của fix, không đợi code fix đã hoàn tất rồi mới chuẩn bị schema.

## 4. Danh sách dọn giao diện và file: điểm bắt đầu đã biết

### 4.1. Đã đủ bằng chứng — xử lý ở QUICK-01

Kiểm tra ngày 07/11 bằng tìm tham chiếu trong `app/templates`, `app/admin`, `app/routes`, `app/static/js`, `frontend/src`, script/CI/tài liệu. Trước khi xóa vẫn chạy lại lệnh tìm trên tree hiện tại và ghi kết quả vào `removal-manifest`.

| Mục | Bằng chứng | Hành động |
|---|---|---|
| 34 file `.pyc` được Git track (`__pycache__/`, `app/__pycache__/`, `app/admin/__pycache__/`, `app/routes/__pycache__/`, `app/services/__pycache__/`) | Tất cả đều là `.pyc`, `.gitignore` đã có `__pycache__/` | `git rm --cached` (làm ở INV-01); giữ file local cho runtime |
| `__pycache__/` ở thư mục gốc, `notification-runtime.log`, `notification-runtime-error.log` ở gốc | Đã bị ignore, là sản phẩm runtime/test | Xóa local; FIX-01 chặn test ghi log ra gốc |
| `output/` (≥ 12 thư mục ảnh/log/probe, chưa track) | Không có trong `.gitignore`, có thể chứa ảnh dữ liệu thật/token | Thêm `output/` vào `.gitignore`; bằng chứng nghiệm thu cần giữ thì chuyển tóm tắt vào `docs/` |
| `codex`, `node` ở gốc | 0 byte, được track, không caller | Xóa |
| `scripts/write_invoice_bp.py`, `scripts/write_notification_service.py` | Script ghi đè `app/admin/invoice_manage_bp.py` và `app/services/notification_service.py` bằng nội dung ngày 03/10; không caller. Chạy nhầm sẽ làm mất code hiện tại | Xóa, **không chạy** |
| `text/init.txt` | Trùng byte với `text/model.txt` | Xóa; `text/model.txt` xử lý ở CLEAN-02 cùng phần còn lại của `text/` |
| `text/CSDL.sql` | Khác và cũ hơn `CSDL.sql` ở gốc; tài liệu chỉ dẫn tới bản ở gốc | Xóa |
| `app/static/js/admin/jquery-3.6.0.min.js`, `app/static/js/admin/select2.min.js`, `app/static/js/customers/toast.js`, `app/static/css/customers/service-detail.css` | 0 tham chiếu trong template/JS/TS/Python | Xóa, sau đó build + smoke admin/customer không 404 asset |
| `tests/*.tmp` (~130 thư mục hồ sơ trình duyệt/cụm PostgreSQL tạm), `tests/runtime_*` | Đã ignore, là rác runtime | Xóa local; thêm bước dọn vào harness nếu cần |
| Ảnh đại diện dự phòng `/static/img/user-default.png` trong `app/static/js/admin/customers.js:295`, `:464` và `app/static/js/admin/chat.js:240` | File không tồn tại → 404 khi ảnh khách lỗi (phát hiện khi quét 183 tham chiếu static ngày 07/11) | Đổi sang `/static/images/default-avatar.svg` (đang có, customer layout đã dùng). Nếu sau này bỏ màn admin legacy ở CLEAN-01 thì sửa này đi cùng file |

### 4.2. Phải giữ — không coi là file thừa

| Mục | Lý do |
|---|---|
| `CSDL.sql` ở gốc | `docs/DATABASE_MIGRATIONS.md` dùng làm đường khôi phục DB legacy trước baseline Alembic. Chỉ bỏ khi có tài liệu/đường cài legacy thay thế |
| `app/static/google0835245852bdc722.html` | File xác minh Google Search Console, không có caller nội bộ là bình thường |
| `admin/change_password.html`, `admin/profile_info.html`, `admin/salary_export_day.html`, `admin/salary_export_month.html` | Được include trong `profile.html` hoặc render qua biến trong `salary_manage_bp.py`; tìm `render_template` trực tiếp sẽ không thấy |
| `app/static/css/admin/*.css` (base, layout, tables…) | Được nạp qua `@import` trong `main.css`, không phải mồ côi |
| `render.yaml`, `build.sh` | Cấu hình triển khai production; mọi sửa đổi phải xin duyệt |

### 4.3. Ứng viên cần xác minh

Các mục “ứng viên” dưới đây **chưa phải lệnh xóa**. INV-02 phải xuất danh sách từng file và bên gọi trước CLEAN-01.

| Nhóm / đường dẫn | Hướng xử lý | Điều kiện để xóa hoặc giữ |
|---|---|---|
| `app/templates/admin/` và JS/CSS legacy tương ứng | Thay thế rồi xóa theo từng nhóm màn đã chuyển | `app/admin/admin_bp.py` và các blueprint vẫn render fallback; phải gỡ caller, kiểm quyền, hành động, in/xuất và deep link trước |
| `app/ui_assets.py`, các cờ `ADMIN_{BOOKING,BILLING,CARE,CATALOG,PEOPLE}_REACT_ENABLED`, `BUSINESS_PORTAL_ENABLED`, `EMPLOYEE_PORTAL_ENABLED`, `CUSTOMER_PUBLIC_UI_ENABLED`, `CUSTOMER_BOOKING_REACT_ENABLED`, `CUSTOMER_ACCOUNT_REACT_ENABLED`, `?ui=legacy` (`app/routes/customer_bp.py:42`, `:84`) | Đơn giản hóa sau khi rollout nhóm màn hoàn tất | Giữ resolver/manifest validation cần cho build; sau bỏ legacy, asset thiếu phải trả trang lỗi/503 có kiểm soát, không render file đã xóa |
| `app/templates/customer/layout.html`, `index.html`, `services.html`, auth, packages, skin | Giữ phần đang là renderer chính; dọn nhánh/asset cũ bên trong nếu có | Public mới vẫn dùng progressive enhancement trên Jinja; không xóa cả thư mục customer vì có React |
| `customer/appointment_create.html` và logic booking legacy | Ứng viên bỏ sau khi booking React đạt tương đương và được chọn làm đường chính | Giữ URL `/appointments/create`, query dịch vụ/liệu trình, xác thực và hành vi khi asset lỗi |
| `app/static/js/packages.js`, `loyalty-payment.js`, auth/profile/chat helpers | Chuyển caller hoặc giữ implementation dùng chung | Một số helper còn phục vụ giao diện hiện tại; cần đối chiếu cả React bridge và template trước khi gắn nhãn legacy |
| `frontend/src/admin/people/LegacySalary.tsx` | Giữ khả năng xem lịch sử lương; có thể đổi tên hoặc hợp nhất trình bày | File vẫn được lazy-import trong `main.tsx`; “Legacy” là lịch sử nghiệp vụ, không chứng minh code chết |
| `salary_export_day.html`, `salary_export_month.html`, CSS/JS in hóa đơn | Giữ hoặc thay bằng mẫu in tương đương | `salary_manage_bp.py` còn render PDF; kiểm PDF/in thực tế, không chỉ kiểm trang web |
| `operations/portal.html`, các entry trong `frontend/vite.config.ts` | Giữ shell và entry đang dùng; gộp chỉ khi đo được lợi ích | Hiện có bốn entry portal/booking/public/account. Build đủ manifest và dynamic imports trước khi sửa cấu trúc |
| QR và thư viện JS vendored còn lại (jQuery/Select2 đã xử lý ở 4.1) | Xóa khi mọi caller đã hết | Kiểm layout, script động, modal/in/xuất; không gỡ QR chỉ vì đã bỏ trang admin legacy |
| `text/model.txt`, `text/auth.txt`, `text/requirements.txt` (khác `requirements.txt` ở gốc), `docs/customer-ui/refactor-plan.md` ở gốc | Chuyển tài liệu còn giá trị vào `docs/`, xóa bản nháp cũ | Không xóa tài liệu yêu cầu còn giá trị; `requirements.txt` ở gốc là nguồn duy nhất cho cài đặt |
| `run.py`, `run_dev.py`, `dev_https.py`, `wsgi.py`, `create_admin.py` | Chốt một đường dev, một đường prod, một CLI tạo admin | Đối chiếu `render.yaml`/`build.sh`/README trước khi bỏ file nào |
| Kế hoạch cũ trong `plans/` | Chuyển vào `plans/archive/`, giữ nguyên nội dung | `plans/README.md` chỉ trỏ tới kế hoạch hiện hành và báo cáo audit |
| `.test-tmp`, output/ảnh/log cũ, preview/test runner trùng | Giữ bằng chứng cần thiết; đặt quy tắc lưu trữ và gom harness | Không xóa mọi output làm mất bằng chứng nghiệm thu; không commit token/ảnh chứa dữ liệu thật |
| `backups/`, `uploads/`, `instance/`, `.env`, secrets firmware | Loại khỏi phạm vi xóa tự động | Đây có thể là dữ liệu vận hành/khóa; kiểm kê chỉ metadata cần thiết. Backup/ảnh khách không phải file rác |

## 5. Kế hoạch API

INV-03 xuất phần API của `docs/cleanup-v1/inventory.md` với: method/path, blueprint/handler, vai trò, side effect, request/response, caller thực tế, job/provider/thiết bị liên quan, route thay thế, test và quyết định. Kiểm cả lời gọi bằng chuỗi động, `url_for`, template, cron/CLI/worker, callback provider và firmware; tìm kiếm tĩnh không chứng minh hết consumer bên ngoài.

| Khu vực đã có vấn đề | Việc cần làm | Nghiệm thu |
|---|---|---|
| `/api/admin/customers/list` | Tách nhu cầu quản lý đầy đủ và tra cứu đặt lịch; trả đúng trường/phạm vi theo role; tránh phụ thuộc schema RFID ngoài chủ đích | Test trực tiếp admin/manager/letan/staff/customer/guest, không dựa menu ẩn |
| Tặng dịch vụ `/api/admin/packages/treatments/<id>/gifts` | Hợp đồng idempotency theo phương án A (mục 6.1): header `Idempotency-Key`, replay 200, cùng khóa khác payload 409, transaction | Double-click, hai tab, hai process, timeout sau commit, retry, rollback và hai lần tặng có chủ đích |
| Danh sách liệu trình và purchase còn giới hạn 200 | Phân trang server có thứ tự ổn định và bộ lọc; nối trang UI, thông báo còn dữ liệu | Có dữ liệu trên 200, đổi bộ lọc/reset không trộn trang; không N+1 và không đọc vô hạn |
| `POST /api/appointments/<id>/confirm`, `/complete` (endpoint “compat” tại `app/routes/appointment_bp.py:368`) | Trùng `POST /api/admin/appointments/<id>/confirm`, `/complete`; caller còn lại chỉ là `app/static/js/admin/dashboard.js` (legacy). Chuyển caller sang endpoint admin hoặc bỏ cùng dashboard legacy, rồi ngừng compat | Xác nhận handler hai bên cùng nghiệp vụ/quyền; không còn caller; endpoint nghỉ hưu trả 404/410 có test |
| `PUT /api/admin/packages/services/<id>/post-care` (đã tự ghi DEPRECATED tại `app/routes/package_bp.py:441`) | Chuyển `app/static/js/admin/services.js`, `app/static/js/packages.js`, `app/templates/admin/services.html` sang `/api/admin/services/<madv>` rồi xóa | Hướng dẫn chăm sóc sau dịch vụ vẫn lưu/đọc đúng; không còn log DEPRECATED khi chạy smoke |
| API có nhiều đường dẫn khác cho cùng nghiệp vụ | Dùng chung service trước; chuyển caller rồi mới ngừng alias cũ | Giữ transaction, audit, quyền và số lần tạo dữ liệu; không tạo hai backend song song |
| Route public/auth/payment/webhook/health/worker/IoT | Giữ theo consumer và hợp đồng thực tế | Không xóa chỉ vì không có link trên UI; callback/provider/ESP32 phải có kiểm thử riêng |

Đổi response theo từng endpoint, cập nhật caller và test cùng đợt; không đổi đồng loạt mọi endpoint sang một JSON mới. Khi ngừng API ghi, không chuyển hướng POST sang thao tác khác hoặc tự retry. Nếu cần giai đoạn chuyển tiếp, alias phải trỏ cùng nghiệp vụ; endpoint nghỉ hưu có phản hồi 404/410 được ghi rõ. URL giao diện cũ có thể redirect GET an toàn, giữ query/hash cần thiết và kiểm Back/Reload.

## 6. Kế hoạch database: thêm, sửa, archive, xóa

**Hiện chưa có bằng chứng đủ để chỉ định một bảng nghiệp vụ cụ thể phải drop.** Không đặt chỉ tiêu giảm số bảng. INV-04 tạo phần schema của `docs/cleanup-v1/inventory.md`, DB-02/03 ghi gói thay đổi vào mục migration của `docs/cleanup-v1/removal-manifest.md` với danh sách tên thật và migration cụ thể trước khi thực thi.

| Đối tượng | Trạng thái/hướng xử lý dự kiến | Việc phải chứng minh |
|---|---|---|
| `customer_rfid_card`, `rfid_enrollment` | Có model và migration `20261104_0027`; cần khớp schema nếu giữ RFID | Kiểm revision môi trường đích chỉ đọc; upgrade DB thử, quyền/quét đồng thời/khóa thẻ; không tạo lại bảng đã có |
| `skin_service_map`, `skin_analysis`, mở rộng voucher | Đối chiếu migration 0024–0026 với schema; giữ nếu tính năng đang dùng | Không dựa báo cáo tháng trước để kết luận DB hiện tại thiếu bảng; kiểm owner/consent/map và dữ liệu tồn |
| Lưu khóa chống lặp tặng dịch vụ | **Đã chọn:** thêm cột `gift_request_key` vào `thelieutrinhitem` (chi tiết mục 6.1) | Ràng buộc unique và transaction đúng; dữ liệu cũ giữ nguyên (cột rỗng). Không dùng nhầm ledger/webhook-event cho nghiệp vụ khác |
| Timestamp thanh toán/bán gói | Chốt một quy ước lưu trữ và chuyển đổi tại boundary | Phân loại nguồn/thời kỳ dữ liệu; test trước/sau, đối soát tổng và ngày; không cập nhật +7/-7 giờ hàng loạt thiếu căn cứ |
| `Luong`, `BangLuongChiTiet` và payroll hiện tại | Giữ dữ liệu, xác minh vai trò lịch sử; xem xét hợp nhất truy cập thay vì drop | Lương cũ, PDF, snapshot/hoa hồng đã chốt còn đọc/đối soát được. Không trộn hai cách tính cho cùng kỳ |
| Ledger điểm, lượt reserved/consumed, giao dịch, webhook, audit bảo mật, consent, công/lương | Giữ theo nghiệp vụ và chính sách lưu trữ | Bảng ít dòng/rỗng vẫn có thể cần cho tính năng hoặc kiểm toán; archive chỉ khi có quy tắc rõ |
| Bảng/cột thật sự không còn consumer sau thay thế | Ứng viên archive rồi drop bằng migration mới | Không còn đọc/ghi/FK/job/report phụ thuộc; đã chuyển dữ liệu cần giữ, đối soát và thử phục hồi; duyệt danh sách cụ thể |
| Migration cũ và `alembic_version` | Giữ chuỗi lịch sử đang phục vụ cài mới/nâng cấp | Không xóa/squash migration để làm thư mục gọn; nếu đổi baseline phải thành công việc riêng, có đường nâng cấp từ revision được hỗ trợ |

### 6.1. FIX-05 — chống tặng dịch vụ lặp bằng mã yêu cầu (phương án A, đã duyệt hướng 07/11/2026)

**Schema (migration bổ sung mới, revision sau `20261104_0027`):**

| Bảng | Thay đổi | Ghi chú |
|---|---|---|
| `thelieutrinhitem` | Thêm cột `gift_request_key VARCHAR(64) NULL` | Chỉ dùng cho dòng `source_type='gift'` tạo sau khi triển khai; dòng cũ và dòng gói giữ `NULL` |
| `thelieutrinhitem` | Thêm unique index `uq_thelieutrinhitem_gift_request_key` trên `gift_request_key` | `NULL` không bị tính trùng trên cả SQLite và PostgreSQL; thêm cột rỗng không khóa bảng lâu, không đổi dữ liệu cũ |

Downgrade: xóa index rồi xóa cột (chỉ mất mã yêu cầu, không mất quà). Model `TheLieuTrinhItem` (`app/models.py`) cập nhật cùng migration; `scripts/detect_db_revision.py` thêm marker cho revision mới (DB-01).

**Hợp đồng API** `POST /api/admin/packages/treatments/<id>/gifts`:

- Giao diện sinh mã (UUID) **mỗi lần mở hộp thoại “Tặng”**, giữ nguyên mã khi bấm lại hoặc thử lại sau lỗi mạng; đóng hộp thoại hoặc tặng thành công thì bỏ mã. Gửi mã trong header `Idempotency-Key` (chấp nhận thêm trường `idempotency_key` trong body cho caller cũ).
- Mã hợp lệ: 8–64 ký tự `[A-Za-z0-9_-]`; sai định dạng → 400.
- Mã mới → tạo quà, trả **201**.
- Mã đã có, cùng liệu trình và cùng nội dung (dịch vụ, số buổi, hạn dùng, ghi chú) → trả **200** với quà đã tạo và `replayed: true`, không tạo thêm, không ghi thêm audit/thông báo.
- Mã đã có nhưng khác liệu trình hoặc khác nội dung → **409**, không tạo quà.
- Không gửi mã → giữ hành vi cũ trong giai đoạn chuyển tiếp (tạo quà) và ghi log cảnh báo; sau khi mọi màn tặng (admin React, legacy nếu còn) đã gửi mã thì chuyển thành bắt buộc (400).
- Hai lần tặng có chủ đích = hai lần mở hộp thoại = hai mã khác nhau → hai quà.

**Xử lý đồng thời:** giữ `lock_treatment()` hiện có; tìm theo mã trong cùng transaction sau khi khóa. Nếu hai request cùng mã vẫn đua tới lúc insert, bắt lỗi unique, rollback, đọc lại dòng đã có và trả replay như trên.

**Kiểm thử bắt buộc:** gửi 2 lần cùng mã → 1 quà; 2 mã khác nhau → 2 quà; cùng mã khác payload → 409; cùng mã khác liệu trình → 409; mã sai định dạng → 400; timeout sau commit rồi thử lại → trả quà cũ; hai request song song trên PostgreSQL → 1 quà; quyền và quy tắc khách bị khóa không đổi; migration upgrade/downgrade trên SQLite và PostgreSQL với dữ liệu quà cũ; UI double-click và hai tab bằng Playwright.

Quy trình mỗi gói schema:

1. Đọc schema/revision và thống kê cần thiết; không xuất PII. Đối chiếu với metadata/migration và bên đọc/ghi. Nếu DB không khớp revision, điều tra trước khi stamp.
2. Đề xuất chính xác: bảng/cột/index/FK được thêm/sửa/drop, mục đích, dữ liệu bị ảnh hưởng, kích thước/thời gian khóa, phiên bản code tương thích và lệnh áp dụng.
3. Ưu tiên **thêm cấu trúc → chuyển code/dữ liệu → ngừng dùng cấu trúc cũ → archive/drop sau**. Với bảng/cột chứa dữ liệu, không drop ngay trong cùng bước bật code mới khi chưa đối soát.
4. Thử DB rỗng, DB từng revision được hỗ trợ và bản sao legacy; SQLite/PostgreSQL, constraint, concurrent requests và lỗi giữa chừng. Bản sao dữ liệu thực nếu cần phải được kiểm soát và không đưa vào Git.
5. Có backup đã thử restore và đối chiếu số dòng/tổng tiền/điểm/lượt/công-lương phù hợp. Xác định cách giữ giao dịch phát sinh sau backup; downgrade không phục hồi được dữ liệu đã drop.
6. Trình gói thay đổi để duyệt trước khi áp dụng DB thật. Sau áp dụng, kiểm schema và smoke đọc/ghi có kiểm soát, lưu revision và biên bản. Code rollback và data restore là hai thao tác khác nhau.

## 7. Điều kiện xóa một file, API hoặc bảng

| Loại | Điều kiện bắt buộc |
|---|---|
| File/code/asset | Không còn import/include/render/URL động/manifest/caller đang hỗ trợ; luồng thay thế đạt; build và smoke không 404 asset; không chứa dữ liệu cần giữ |
| API | Consumer đã chuyển hoặc đã kết thúc hỗ trợ; server quyền/transaction vẫn đúng; provider/worker/thiết bị đã kiểm; có contract và test ngừng endpoint |
| Bảng/cột | Không còn đọc/ghi hay phụ thuộc trực tiếp/gián tiếp; dữ liệu cần giữ đã được chuyển/archive; có migration/backup/restore/đối soát và duyệt schema cụ thể |
| Dependency | Không còn dùng trong source, build, CLI, PDF/in, firmware hoặc CI; cập nhật lockfile và kiểm clean install/build/test |
| Feature flag | Đã đạt parity và chốt đường chính; biết cách xử lý flag cũ từ env; cập nhật resolver/config/docs/tests. Giữ flag kiểm soát tính năng còn giá trị như AI/IoT/provider |

Chưa đủ bằng chứng thì giữ và ghi “cần xác minh”, tiếp tục các việc độc lập. Báo cáo không được gọi là dọn sạch toàn bộ nếu còn mục chưa phân loại. Chỉ tìm không thấy chuỗi bằng `rg`, hoặc quan sát không có traffic trong thời gian ngắn, chưa đủ để xóa endpoint/bảng.

## 8. Kiểm thử và tiêu chí hoàn tất

Thử cục bộ có mục tiêu sau mỗi thay đổi; chạy full gate sau tích hợp cuối. Chỉ lặp lại khi có thay đổi/failure/cần điều tra mới, không chạy cả bộ sau mỗi chỉnh tài liệu.

| Nhóm | Tiêu chí nghiệm thu |
|---|---|
| Backend/CI | Full pytest SQLite/PostgreSQL không fail chưa xử lý; test quan trọng không skip; không rò trạng thái giữa fixture; hosted CI đạt trên commit bàn giao |
| Frontend | Build TypeScript/Vite, Vitest và Node đạt; quyết định có căn cứ về cảnh báo bundle lớn; không nâng dependency ngoài nhu cầu sửa/dọn |
| Browser | Playwright CLI; admin/manager/letan/staff/customer/guest; 360/390/768/1024/1440; kiểm console/failed requests, screenshot lỗi, focus/keyboard và mất mạng/phiên hết hạn |
| Luồng nghiệp vụ | Đặt lịch → liệu trình/quà → thanh toán/điểm/voucher → hoàn thành → review/hoa hồng; ca → công → duyệt → chốt lương; chat/unread; auth/MFA/logout; skin-map/consent; RFID nếu giữ |
| Dữ liệu | Không đổi tổng tiền/điểm/lượt/công-lương ngoài thay đổi đã duyệt; webhook/retry không nhân đôi; báo cáo đúng ngày; lịch sử/in/PDF vẫn dùng được |
| Dọn dẹp | Danh sách từng file/route/table giữ/thay/xóa/cần xác minh đã xử lý; không còn link/import/asset mồ côi trong phạm vi hỗ trợ; clean checkout dựng được |
| Vận hành | Code/manifest đồng bộ, worker/health/backup-restore/HTTPS và provider được kiểm đúng môi trường; GPS/thiết bị thật/công-lương có nghiệm thu riêng |

Không coi “build đạt”, “trang mở được” hoặc “đã xóa nhiều file” là hoàn tất. Với phần không còn nằm trong v1, ghi rõ quyết định ngừng hỗ trợ và đường xử lý dữ liệu; không tự đánh dấu pass thay cho nghiệm thu.

## 9. Hồ sơ bàn giao và cách theo dõi

Các file sau sẽ được tạo khi thực hiện, chưa tồn tại chỉ vì được nêu trong kế hoạch:

| Hồ sơ | Nội dung |
|---|---|
| `docs/cleanup-v1/progress.md` | ID, trạng thái, commit/tree kiểm thử, file đổi, test/bằng chứng, việc còn lại; cập nhật sau từng nhóm. Khi đóng đợt, thêm mục kết luận: phạm vi cuối, test thực chạy, giới hạn còn lại, phiên bản, hướng dẫn vận hành/rollback |
| `docs/cleanup-v1/inventory.md` | Ba phần: UI (URL, role, renderer/entry/template/asset, parity), API (method/path, quyền, consumer, hợp đồng, replacement/deprecation, test), schema (table/column, model, revision, FK/index, bên đọc/ghi, dữ liệu cần giữ) và quyết định cho từng dòng |
| `docs/cleanup-v1/removal-manifest.md` | Từng file/symbol/endpoint/table định xóa, bằng chứng, bên thay thế, điều kiện đã đạt và kết quả sau xóa. Gói migration (bổ sung/sửa tách khỏi archive/drop) và trạng thái duyệt ghi trong mục riêng của file này |

Trạng thái dùng chung: **Chưa bắt đầu → Đang làm → Chờ quyết định cụ thể / Đã triển khai → Đã kiểm thử → Đã nghiệm thu**. “Chờ” phải ghi chính xác nội dung còn thiếu và phần độc lập vẫn tiếp tục được; không để một quyết định chặn cả đợt.

Thứ tự bắt đầu: **INV-01 → QUICK-01 → FIX-01..06 + DB-01 (song song với kiểm kê INV-02/03/04) → hoàn thiện UI/API và migration bổ sung → nghỉ hưu consumer → dọn legacy/API/schema đã hết dùng → QA cuối → đóng đợt dọn dẹp**; pilot vận hành theo kế hoạch riêng. Ngoài danh sách đã chứng minh ở mục 4.1, không bắt đầu bằng xóa hàng loạt template hoặc drop các bảng có tên “cũ”.

Ước lượng chỉ chốt sau INV: quy mô xóa phụ thuộc parity giao diện, consumer bên ngoài và dữ liệu lịch sử. Riêng đối soát công/lương phụ thuộc 1–2 kỳ thực tế, không thể quy đổi thành vài ngày viết code.
