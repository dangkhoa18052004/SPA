# Tiến độ ổn định và dọn dẹp v1

**Đối chiếu yêu cầu chấm công — 08/11/2026:** thẻ và khung xử lý yêu cầu bổ sung giờ đề nghị, giờ vào/ra thực tế đã ghi nhận, giờ ca được xếp và thời điểm gửi. Lấy bản công hiện tại theo đúng nhân viên/ca, kể cả yêu cầu gửi trước khi có bản công; không lấy giờ đề nghị làm giờ thực tế khi chưa chấm. Giờ hiển thị theo VN, ca qua đêm có ngày đi kèm; phân biệt chưa chấm vào/chưa chấm ra. Không đổi schema/dữ liệu. Backend 59, frontend 79, build và browser 390/1440 đạt; bằng chứng trong `output/attendance-request-times-20261108/` và `output/attendance-request-times-*.log`.

**Đã bổ sung ngày dừng giảm giá tùy chọn — 08/11/2026:** trong từng chương trình có công tắc **Có ngày kết thúc**; bật để chọn ngày/số ngày, tắt để không giới hạn thời gian. Source `4f425c2`; 21 backend pricing + 79 frontend, build và browser đạt. Web HTTPS 5000 / HTTP 5097 đã cập nhật, ready 200, giữ chứng chỉ; không bật worker, không sửa chương trình/dữ liệu cũ hoặc schema (vẫn 0031). [Quy tắc và bằng chứng](../service-discounts.md).

**Tính năng giảm giá đã áp dụng — 08/11/2026:** sau khi chủ dự án duyệt, source `9f67c92` đã fast-forward vào `cleanup-v1`; DB demo `Spa1_demo_v2` lên **0031**, thêm ba cột JSON nullable. Giữ giá lúc đặt lịch; voucher/điểm dùng trên số tiền sau giảm. Backup/restore thử và fingerprint 65 bảng/sequence đạt; dữ liệu cũ giữ nguyên. Build mới và web HTTPS 5000 / HTTP 5097 ready **200**, giữ chứng chỉ HTTPS. Worker không tự bật lại. [Biên bản áp dụng](../service-discounts-rollout-2026-11-08.md), [quy tắc](../service-discounts.md), [kế hoạch đã hoàn thành](../../plans/2026-11-08-giam-gia-dich-vu.md). Chưa push/merge main/deploy cloud; FIX-03b đối soát lịch sử vẫn mở.

Kế hoạch: [2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md](../../plans/2026-11-07-ke-hoach-on-dinh-va-don-dep-v1.md). Nhánh `cleanup-v1`. Cập nhật ngày **08/11/2026**. Các checkpoint cũ, bao gồm trạng thái đã bị thay thế, được giữ ở [progress-history-2026-11-07.md](progress-history-2026-11-07.md).

**Yêu cầu gỡ MFA đã hoàn thành 08/11:** backup/restore thử rồi áp dụng migration `20261108_0030` xóa đúng 4 bảng bảo mật trên `Spa1_demo_v2`, giữ đăng nhập/mật khẩu/roles. [Biên bản gỡ](staff-security-retirement-2026-11-08.md) là checkpoint lịch sử. Sau rollout giảm giá 0031, web đã khởi động lại đúng DB mới và ready 200; source hiện có **268 API, 50 route ngoài API, 65 model tables**, ma trận đã tạo lại. DB cũ giữ nguyên, không tự bật worker/provider.

**Quyết định mới nhất 08/11/2026:** chủ dự án yêu cầu import `Spa1` sang `Spa1_demo_v2`, chọn **giữ dữ liệu DB mới và gộp dữ liệu cũ**, thay cho bước bỏ dữ liệu cũ/nhập lại demo qua app của phương án A ban đầu. Đã backup cả hai DB, restore vào bản tạm, thử gộp rồi thêm **2.512 dòng** vào DB mới trong một transaction. Đối chiếu nội dung cả **70 bảng** đạt; revision đích `20261107_0029`, `/health/ready` 200. Giữ admin/mật khẩu mới; admin cũ ID 3 được gộp vào admin mới ID 1, chức vụ cũ ID 1 đổi thành 4 cùng toàn bộ FK. Không ghi vào `Spa1`, không sửa `.env`, không backfill/cộng/trừ giờ. **Giờ dữ liệu cũ được giữ nguyên, chưa chứng minh đúng ngày VN**; FIX-03b còn chờ đối soát/chốt cách giữ lịch sử. [Checklist và bằng chứng](release-and-rollback.md#fix-03b--checklist-phương-án-a-chốt-ngày-08112026).

**Đã hoàn thành phần code/dọn dẹp và QA local sau khi nghỉ hưu renderer admin/khách.** Full backend **1.125 đạt, 0 fail/skip**; frontend/Node/build và tất cả suite browser canonical đạt. Các thay đổi cũ đã được commit theo nhóm trước khi làm tiếp. Chỉ commit local; **chưa push, chưa merge main, chưa deploy**, không đổi cấu hình production và không sửa DB đang chạy. Các mục chờ được ghi riêng cuối file, không đánh dấu toàn kế hoạch/hosted release đã nghiệm thu.

## Trạng thái từng mục

| ID | Trạng thái hiện tại | Kết quả / giới hạn |
|---|---|---|
| INV-01 | Đã kiểm local | Baseline và working tree đã chia commit; cache/runtime không track |
| QUICK-01 | Đã kiểm local | Xóa asset chết đã xác minh, sửa avatar fallback; không đụng upload/backup |
| INV-02 | Đã kiểm kê và cập nhật bản cuối | 51 route ngoài API; [UI renderer](ui-renderers.md), [kiến trúc](architecture-and-retirement.md) |
| INV-03 | Đã cập nhật sau gỡ MFA và thêm quote giảm giá | 268 API; [consumer matrix](api-consumers.md). Thêm GET service-prices có kiểm quyền/khách của lịch; provider/worker/IoT giữ nguyên source |
| INV-04 / DB-03 | Đã gỡ 4 bảng MFA theo yêu cầu | 65 bảng nghiệp vụ còn lại khớp model; dữ liệu/sequence giữ nguyên. Snapshot 07/11 trong [schema](schema-matrix.md), biên bản 08/11 ghi rõ 0030 |
| FIX-01 | Đã kiểm local | Logger state/fixture AbortController/skin flag; các fail baseline đã xử lý |
| FIX-02 | Đã kiểm local | Khách vẫn tra cứu được khi schema RFID chưa có; không làm hỏng transaction |
| FIX-03a | Đã triển khai và kiểm local | Writer/reader/comparator/serializer mới dùng VN theo [time-cutover.md](time-cutover.md); JWT/TOTP giữ epoch, aware giữ instant |
| FIX-03b | **Đã gộp dữ liệu theo yêu cầu mới — chờ đối soát lịch sử** | Giữ dữ liệu mới, thêm 2.512 dòng; 70 bảng khớp bản gộp thử, DB mới ở 0029, health ready 200. Giữ nguyên giờ cũ; chưa nghiệm thu doanh thu/ngày VN. DB cũ và .env giữ nguyên |
| FIX-04 | Đã kiểm local | KTV xem dịch vụ/gói của khách có lịch với mình, không contact/tặng/thu tiền; lễ tân/quản lý/admin tặng |
| FIX-05 | Đã kiểm local; DDL vận hành chưa áp dụng | Gift key: mới 201, replay 200, conflict 409; retry giữ key/payload và chỉ một quà; concurrency PostgreSQL |
| FIX-06 | Đã được duyệt, đã kiểm local | Chủ dự án đã duyệt nội dung hiện tại. `/terms`, `/privacy`; nguồn `app/templates/customer/terms.html`, `privacy.html`. Giữ consent và quy tắc khách bị khóa |
| DB-01 | Đã kiểm local | Detector nhận schema đầy đủ/một phần; 0029 không có marker riêng vì chỉ sửa index baseline; unmanaged đủ 0028 được stamp bảo thủ rồi chạy repair |
| DB-02 | Đã soạn và kiểm trên DB cô lập | 0028: nullable gift key + unique index. 0029: sửa hai index lịch hẹn baseline thiếu, giữ index có sẵn/downgrade. Model khớp FK/CASCADE/unique/composite index lịch sử; chưa DDL DB vận hành |
| UI-01 | Đã kiểm local | Admin dùng React cố định; build thiếu 503, route lạ 404 có đường về. Ngoại lệ chính thức: tính/điều chỉnh lương Jinja khi GPS payroll tắt, lương cá nhân Jinja hoặc redirect employee income |
| UI-02 | Đã kiểm local trên source cuối | Public Jinja + enhancement; tài khoản/booking React. Bỏ flag/query chuyển UI, form/QR dựng trùng; kiểm 360–1440 px, loading/empty/error/retry/focus, trạng thái và quyền |
| UI-03 | Đã chuyển và kiểm local | Xóa renderer/QR/form/booking/treatment helper cũ hết caller. Auth/session, LoyaltyPayment, PackageCare, reviews/chat/preferences còn caller là helper runtime chính, giữ một chủ sở hữu dữ liệu |
| API-01 / API-02 | Đã kiểm local trong phạm vi kế hoạch | Cursor/status SQL/batch serializer cho liệu trình/purchase/bán quầy; quá 200 vẫn tải được; query budget dưới 15 với 200 dòng; validation 400, quyền và contract giờ VN |
| API-03 | Đã nghỉ hưu local | Hai write alias confirm/complete và post-care package trả 410, không ghi; frontend gọi API chính. Không xóa webhook/worker/IoT còn hợp đồng |
| CLEAN-01 | Đã dọn và kiểm local | Renderer/flag/query admin và khách cũ đã bỏ; 74 file nghỉ hưu trong các batch mới, ngoài QUICK-01 trước đó. [Manifest](removal-manifest.md) |
| CLEAN-02 | Đã gom đường chạy và catalog | 17 Python suite, 53 Playwright script, 5 preview; manual ghi riêng. Bỏ track 70 QA artifact cũ (giữ bản local), không còn runtime/cache được Git track. Bỏ direct dependency pytz hết caller/dependency parent; startup chặn pytz vẫn đăng ký đủ 321 route. Dev `run.py`, prod `wsgi:app` |
| QA-01 | Đạt local trên source cuối | Backend **1.125**, Vitest **73**, Node **39**, build; browser customer **9/9**, CI **8/8**, admin **6/6**, cleanup **2/2**, skin-map **1/1** đạt. Không cộng các nhóm trùng thành số ca duy nhất |
| QA-02 | Tài liệu đã cập nhật; hosted CI chưa chạy | Chưa push/merge theo yêu cầu. Không coi local xanh là hosted CI xanh. Phương án dữ liệu đã chốt A; thực thi checklist và chuyển DB/deploy chờ chủ dự án tự làm/duyệt |

## Kiểm chứng mới nhất

- FIX-03a trước retirement: full **1.118 đạt, 0 fail/skip**, 507,95 giây; Vitest 73, Node 59 ở checkpoint đó. Log `output/cleanup-v1-2026-11-07/fix03a-full-final.log`. Giữ nguyên assertions tiền, quyền, deadline, epoch và cạnh tranh.
- Schema/index/fresh upgrade/404: **30 đạt trên SQLite/PostgreSQL**, `schema-alignment-final.log`. Fresh migration không còn structural drift; chỉ bỏ qua khác biệt comment mô tả OTP của baseline PostgreSQL. Schema vận hành được đọc trong READ ONLY: **4 delta**, đúng 0028 + 0029; chưa áp dụng.
- Admin retirement: **8/8 CI browser local, 6/6 admin, skin-map, cleanup và customer loyalty** đạt. Billing thêm ca giữ reservation khi đóng/tiếp tục, QR phản hồi chậm không hồi sinh modal, hóa đơn 0 đồng không tạo QR. Các log `admin-retirement-*.log`.
- Source khách: **9/9 journey đạt trong một lượt dispatcher cuối**, gồm foundation/public/account/transactions/hardening/treatments/rewards/reviews/final-hardening. Ca HTTP 503 ở lazy chunk và tải lại giữ URL/phiên đã đạt; retry không đổi về renderer cũ.
- Vitest cuối **73 đạt**, Node cuối **39 đạt**, build đạt (`final-local-vitest.log`, `final-local-node.log`, `customer-primary-build.log`). Số Node giảm do nghỉ hưu test implementation cũ, có mapping browser/Vitest thay thế trong manifest; không bỏ assertions API/nghiệp vụ để làm xanh.
- Backend cuối: **1.125 đạt, 0 fail/skip**, 605,38 giây; `final-local-backend-verified.log`. Hai fixture đổi dịch vụ đã chuyển về 10:00 ngày mai để không vượt cuối ca khi test ban đêm; giữ kiểm tra thời lượng/entitlement/ghi chú. Regression JSON/HTML và static asset/login-context sau đổi renderer: **49 đạt** trên SQLite/PostgreSQL, `final-renderer-contract-delta.log`.
- Browser source cuối: `final-browser-customer.log`, `final-browser-ci.log`, `final-browser-admin.log`, `final-browser-cleanup.log`, `final-browser-skin-map.log`; mọi case và đóng browser đều PASS. Runner guards **6 đạt**, `final-runner-guards.log`. Probe manual ngoài các nhóm này không được tính là đã chạy lại; cập nhật selector của chúng được ghi rõ trong manifest/catalog.
- Kiểm tra chốt: **82 tham chiếu static template, 0 thiếu**, CSS import không thiếu; **0 link tài liệu local hỏng**, `git diff --check` worktree/index đạt; preview 5097 đã dừng. Dependency smoke với import pytz bị chặn đạt (`dependency-startup-smoke.log`); không gỡ package khỏi môi trường dùng chung, không tuyên bố đã dựng một virtualenv mới.

Không cộng các lượt chạy chồng nhau thành số test duy nhất. Log/ảnh/cụm thử ở `output/` và `.test-tmp/`, không đưa dữ liệu test vào DB vận hành.

## Commit local

Các nhóm tồn đọng đã commit trước khi làm FIX-03a: `b81ad02` FIX-01; `e8296ca` FIX-02; `6bcec46` FIX-05/DB-01; `66f7200` FIX-04; `3a96d1b` API-03; `5c4a623` nền tảng giờ VN; `3458047` API-01/02; `87a0fa5` asset resolver; `15fc4d6` harness; `6eb4f40` archive; `c1bd08c` inventory; `ab7a45b` nội dung đã duyệt/tài liệu.

Sau đó: `e89cbab` FIX-03a đồng bộ code giờ VN; `2cc4a30` tách FIX-03b và ma trận clock; `311452e` model/index repair; `6ad7f65` admin retirement/harness; `7248389` ma trận/bằng chứng QA; `9f5d144` customer renderer/controller/harness; `cb831d3` bỏ vendor QR hết caller; `14e004b` contract lỗi/asset/login context; `97067f5` untrack QA artifact, dependency/runner metadata và lịch CI. Commit tài liệu chốt nằm sau các commit này trong `git log`; không tự tham chiếu hash của chính file progress.

## Việc giữ ngoài thao tác local

1. **FIX-03b đã gộp dữ liệu vào DB mới theo yêu cầu cập nhật; chờ nghiệm thu lịch sử/báo cáo.** Nguồn giờ cũ vẫn chưa rõ; dữ liệu cũ giữ nguyên, không cộng/trừ giờ. Chưa chốt cách xử lý ngày báo cáo lịch sử, không coi import thành công là hoàn tất cutover thời gian.
2. Hosted CI trên commit cuối chờ được phép push. Hiện giữ nguyên yêu cầu **chưa push/merge**.
3. Backup/restore thử và gộp vào **DB mới** ở 0029 đã thực hiện theo yêu cầu; chuyển kết nối/rollout/pilot còn cần được chủ dự án duyệt theo checklist. Không upgrade hay ghi đè DB cũ đang chạy; xem [release-and-rollback.md](release-and-rollback.md).
