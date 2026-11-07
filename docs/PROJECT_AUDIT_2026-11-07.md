# Đánh giá hoàn thành và hướng phát triển SPA — 07/11/2026

## Kết luận

Project đã có phần lớn chức năng cần cho một bản v1 quản lý spa: đặt lịch, gói/liệu trình, thu tiền, điểm/voucher/quà, công/lương/hoa hồng, chat, CRM, báo cáo và soi da. Không cần mở thêm một đợt tính năng lớn để chứng minh độ hoàn thiện.

**Chưa nên tuyên bố hoàn tất mọi kế hoạch hoặc kết thúc bảo trì.** Việc cần làm tiếp là ổn định và nghiệm thu v1: xử lý các phát hiện dưới đây, đưa CI về xanh, chốt phiên bản và xác minh vận hành thực tế. Sau đó có thể dừng phát triển tính năng, chuyển sang bảo trì và chỉ mở lại backlog khi có nhu cầu sử dụng cụ thể.

Không dùng tỷ lệ phần trăm hoàn thành: các kế hoạch chồng lấn, có mục đã bị thay thế, và việc đã viết code khác với đã nghiệm thu trên môi trường phục vụ.

## Phạm vi và phiên bản

- Đối chiếu các tài liệu trong `plans/`, `docs/customer-ui/refactor-plan.md`, các báo cáo triển khai/QA/vận hành liên quan và mã nguồn hiện tại.
- HEAD local: `6a4f436dda7a72bb1299e7f73fece69f571399e6`; GitHub `main` khi kiểm tra: `c16cf0fc8195c8ac052d06bcc82c5c4d4403e171`. Local đi trước một commit, ngoài ra còn thay đổi chưa commit về RFID và đổi KTV/hoa hồng.
- Kiểm thử mới chỉ dùng PostgreSQL tạm do `scripts/test_with_postgres.py` tạo, SQLite trong bộ nhớ và fixture loopback `5091`. Tắt nạp `.env` trong các tiến trình kiểm thử mới. Không đọc giá trị bí mật, sửa DB vận hành, đổi cấu hình production, gửi email thật hoặc deploy.
- Báo cáo lịch sử được dùng làm bằng chứng tại thời điểm báo cáo, không mặc nhiên coi là trạng thái production hiện nay.

## Đối chiếu các kế hoạch

| Kế hoạch | Trạng thái đánh giá | Còn lại / bằng chứng |
|---|---|---|
| 04/10: đổi thưởng, Ưu đãi của tôi | Đã có triển khai | Các API/UI loyalty và test hiện có; các bổ sung voucher ngày 24/10 thay thế một số quy tắc cũ. |
| 05/10: cải tiến giai đoạn 1–4 | 13 mục đã ghi nhận xong; mục nghiệm thu cần đọc cùng tài liệu mới | Hoa hồng, hạng thành viên, KPI/doanh thu gói, baseline migration, slot booking và UI đã có. PostgreSQL đã có bằng chứng chạy; email local thật đã có ở `NOTIFICATION_DEBUG_RESULT.md`. Vấn đề múi giờ báo cáo vẫn tái hiện. |
| 16/10: thống nhất admin, bảng đối chiếu URL | Đợt 1–6 có triển khai; Đợt 7 chưa chốt toàn bộ | Có QA nhiều role/route trong báo cáo 23/10. Chưa có đủ bằng chứng rollout ổn định, thiết bị thật và dọn legacy theo điều kiện của Đợt 7. |
| `docs/customer-ui/refactor-plan.md`: A–F | Có triển khai và QA local | `docs/customer-ui/progress.md`; các giới hạn rollout/device/provider vẫn phải nghiệm thu riêng. Không làm lại toàn bộ UI chỉ vì bảng tiến độ cũ. |
| 19/10: master V1+V2, PR0–PR9 | Đã hoàn thành các nhóm triển khai và gate local theo báo cáo | `docs/refactor-2026-10-19/implementation-report.md`. PR0–PR9 là nhóm công việc, không phải 10 PR đã merge. Kết quả 830 test cũ không thay thế test bản hiện tại. |
| 21–22/10: UI và tặng dịch vụ | Phần lớn luồng P0/P1 đã kiểm thử trong báo cáo 23/10 | G16 tặng lặp, quyền API khách hàng, nội dung policy và một số quyết định nghiệp vụ còn mở; tái kiểm tra bên dưới. |
| 23/10: welcome/manual voucher và thiết kế schema | Đã triển khai; quy tắc 24/10 được ưu tiên | `docs/VOUCHER_ISSUANCE.md`, cập nhật đầu hai kế hoạch và 154 test lịch sử. Không còn lý do đánh dấu toàn bộ tính năng này là chưa làm. |
| 23/10: Skin Analysis SK-01–SK-13 | Đã triển khai website và kiểm thử giả lập | Đầu kế hoạch đã xác nhận xong; `docs/SKIN_ANALYSIS_AI.md` có cập nhật tier A/B/C ngày 04/11. Map dịch vụ, nội dung consent, vận hành GPU/provider và kiểm định ảnh thực tế là các phần riêng. |
| RFID ESP32/RC522, đổi KTV và hoa hồng | Có mã nguồn và test mới trong working tree | Chưa commit; cần chốt phạm vi v1, tương thích schema và kiểm thử thiết bị/luồng UI. Chưa coi là đã bàn giao. |

`plans/README.md` cũ ghi soi da “chưa triển khai”, UI “đang làm dở” mà không dẫn báo cáo mới. Đây là sai lệch tài liệu; không phải bằng chứng các chức năng chưa tồn tại. Các tài liệu phase cũ cũng có phần “còn lại” đã được phase sau xử lý.

## Phát hiện cần xử lý trước khi chốt v1

### 1. CI mới nhất đang thất bại

[Quality checks ngày 04/11](https://github.com/dangkhoa18052004/SPA/actions/runs/41796033202) trên `c16cf0f`: **9 failed, 939 passed**. Build, Vitest và Node đạt; bước pytest thất bại nên tám bước browser sau đó đều bị skip. Lần xanh trước đó là commit `61b8a54` ngày 19/10.

Các nhóm fail: năm ca `test_notification_runtime.py` liên quan log, hai ca kiểm lỗi non-JSON của `test_phase4_regression_fix.py`, hai ca `test_skin_service_map.py`. Đây là lỗi gate đã xác nhận; chưa suy diễn thành chín lỗi nghiệp vụ ngoài production. Cần phân loại test harness, logging, phụ thuộc thứ tự chạy và lỗi ứng dụng, giữ nguyên yêu cầu nghiệp vụ rồi chạy lại trên đúng bản bàn giao. Commit local mới và working tree hiện tại chưa có CI hosted tương ứng.

Kiểm tra mới tái hiện cùng chín ca fail trên local. Chạy riêng `test_notification_runtime.py` sau full suite thì **11/11 đạt**, là dấu hiệu lỗi log phụ thuộc trạng thái/thứ tự chạy toàn suite; chưa chốt nguyên nhân gốc. Hai test non-JSON tạo VM JavaScript thiếu `AbortController`/timer mà `packages.js` hiện dùng, nên có bằng chứng harness cần cập nhật. Hai ca skin-map nhận 404/JSON rỗng cần kiểm tiếp fixture/route/feature gate trước khi kết luận về ứng dụng.

Bằng chứng: `output/project-audit-2026-11-07/ci-summary.json` và GitHub Actions.

### 2. API khách hàng phụ thuộc bảng RFID dù IoT tắt

`app/admin/staff_manage_bp.py:198` gọi `held_cards_by_customer()` vô điều kiện; hàm tại `app/services/rfid_service.py:140` truy vấn bảng mới trực tiếp.

Probe SQLite riêng: đầy đủ bảng hiện hành trừ hai bảng RFID, `IOT_DEVICE_KEYS=''` → `GET /api/admin/customers/list` trả **500**. Khi tạo thêm bảng trong DB test, API trả **200**. Vì vậy bản code mới có thể làm hỏng danh sách khách nếu triển khai trước migration RFID, ngay cả khi chưa dùng đầu đọc.

Cần chọn cơ chế tương thích khi schema chưa sẵn sàng hoặc điều kiện phát hành rõ ràng. Không tự chạy migration trên DB thật để che lỗi. Chưa kiểm schema runtime hiện tại nên không khẳng định môi trường đang phục vụ đã gặp lỗi này.

### 3. Báo cáo ngày dùng hai quy ước thời gian

`ThanhToan.ngaythanhtoan` mặc định UTC (`app/models.py:269`, VietQR cũng dùng UTC); `GoiDichVuPurchase.paid_at` ghi giờ Việt Nam (`app/services/package_service.py:198`). Analytics lọc trực tiếp cả hai theo cùng mốc ngày tại `app/services/analytics_service.py:31`.

Probe dữ liệu giả: cùng thời điểm **00:30 ngày 07/11 giờ Việt Nam**, thu dịch vụ 300.000đ và bán gói 1.200.000đ. Theo hai quy ước đang dùng, báo cáo 07/11 chỉ trả **1.200.000đ**, phần dịch vụ rơi sang ngày 06/11. Đây là sai ngày tổng hợp, không phải bằng chứng tiền bị mất.

Cần thống nhất quy ước ghi/đọc, test sát nửa đêm/cuối tháng và lập cách xử lý dữ liệu lịch sử. Không cộng/trừ 7 giờ hàng loạt khi chưa xác định nguồn từng dòng.

### 4. Quyền API rộng hơn giao diện

`GET /api/admin/customers/list` cho `staff` truy cập toàn bộ khách. Probe bằng token KTV trong fixture nhận **200**, 18 khách, các trường gồm tên, SĐT, email và UID/trạng thái RFID. Giao diện chặn trang không thu hẹp quyền API.

Cần chốt KTV được xem khách nào/trường nào; sau đó tách API tra cứu phục vụ đặt lịch khỏi API quản lý, kiểm tra trực tiếp quyền phía server. Không tự cắt quyền khi chưa xác định các caller đang cần dữ liệu.

### 5. Tặng dịch vụ chưa có chống lặp phía server

`app/services/package_service.py:259` luôn tạo item quà mới sau khi khóa liệu trình. Probe gửi hai POST giống nhau, kể cả cùng trường `idempotency_key`, nhận **201 + 201**, tạo **hai item**. Khóa DB tuần tự hóa thao tác nhưng không nhận diện đây là cùng một hành động được gửi lại.

Đây là giới hạn G16 đã ghi nhận ở báo cáo 23/10; khác với tặng voucher, vốn có cơ chế idempotency riêng. Cần thiết kế khóa yêu cầu phía server và khả năng replay; vẫn cho phép hai lần tặng có chủ ý với hai khóa khác nhau. Nếu cần đổi schema phải xin duyệt trước.

### 6. Nội dung và quy trình nghiệm thu còn thiếu

- `/terms` và `/privacy` vẫn **404** trên fixture hiện tại, trong khi đăng ký có checkbox dẫn tới hai URL này. Cần nội dung/URL do chủ spa duyệt; không tự coi trang 404 có giao diện đẹp là đã hoàn thành.
- Quy tắc không tặng dịch vụ cho khách bị khóa đã được code chặn; tài liệu 23/10 vẫn yêu cầu xác nhận nghiệp vụ. Đây là quyết định còn mở, không phải chức năng chưa viết.
- `scripts/detect_db_revision.py` chỉ có marker tới `20261015_0023`, còn head local là `20261104_0027`. Probe schema đầy đủ nhưng chưa có `alembic_version` bị nhận thành `legacy/0023`. Rủi ro nằm ở DB legacy chưa quản lý revision; DB đã có Alembic dùng nhánh nhận diện khác. Cần bổ sung marker và test stamp/upgrade cho schema legacy mới.
- Một số danh sách liệu trình/purchase vẫn giới hạn 200 (`app/routes/package_bp.py`); cần kiểm nhu cầu xem dữ liệu cũ và hoàn thiện phân trang tương thích. Lịch sử bán gói tại quầy đã có con trỏ, không làm lại phần đó.
- Tài liệu đã ghi nhận email thật hoạt động local và từng thử restore backup. Vẫn cần xác minh worker, backup/restore, HTTPS/proxy, giám sát và provider trên môi trường bàn giao thực tế; không đánh dấu tất cả là “chưa từng làm”.
- Công/lương cần đối soát thực tế 1–2 kỳ và GPS tại cửa hàng. Safari/iPhone/Android thật, bàn phím ảo và thanh toán/đối soát ngân hàng không được chứng minh bằng viewport giả lập.
- Soi da chưa được kiểm định trên selfie có nhãn chuyên gia theo tài liệu model. Hoàn thành trang web không chứng minh độ chính xác AI; không coi mở rộng AI là điều kiện bắt buộc của v1 quản lý spa.
- Nếu đưa RFID vào bản phát hành, cần nghiệm thu ESP32/RC522 thật và cấu hình CA: firmware hiện dùng `setInsecure()` khi HTTPS thiếu `API_ROOT_CA`. Test backend không chứng minh đường truyền thiết bị đã xác thực chứng chỉ.

## Kiểm tra mới trong lần đánh giá này

| Kiểm tra | Kết quả |
|---|---|
| `npm test -- --run` tại `frontend` | **72 passed**, 13 file |
| `node --test tests/*.test.cjs` | **59 passed**, không fail/skip |
| `npm run build` tại `frontend` | **Đạt**, gồm TypeScript; còn cảnh báo shared chunk khoảng 540,54 kB |
| `python scripts/test_with_postgres.py -- -q --tb=short --disable-warnings` | **1.013 passed, 9 failed, 0 skipped**, 691,05 giây. Chín ca fail trùng nhóm CI 04/11; log `output/project-audit-2026-11-07/pytest-full.log`. Cụm PostgreSQL tạm đã được wrapper dừng |
| `python -m pytest tests/test_notification_runtime.py -q --tb=short --disable-warnings` | **11 passed** khi chạy riêng; không cộng vào tổng số test độc lập. Log `notification-isolated.log` |
| Playwright CLI, Edge: `/`, `/services`, `/packages` ở 390/1440 | Sáu lượt smoke không tràn ngang, không page error/request failure. Không thay thế toàn bộ E2E hoặc visual QA |
| Probe policy/quyền/tặng lặp | Tái hiện các phát hiện 4–6; log `browser.log`, ảnh `terms-390.png` đã xem |
| Probe schema và múi giờ trên SQLite trong bộ nhớ | Tái hiện các phát hiện 2–3 và marker legacy; `schema-audit.json` |

Trong smoke guest, `restore-session` trả 401 là hành vi dự kiến; 404 policy là vấn đề được ghi nhận. Không có lỗi mạng chức năng khác trong phạm vi smoke này. Không chạy lại tất cả các suite browser lịch sử và không kiểm thiết bị/provider thật trong lượt đánh giá.

## Làm tiếp theo thứ tự nào

1. **Chốt phạm vi v1 và ổn định kỹ thuật.** Quyết định RFID/đổi KTV có vào bản bàn giao không. Phân loại và sửa CI, tương thích schema RFID, múi giờ báo cáo, quyền API và chống gửi lặp quà. Chốt policy và quy tắc khách bị khóa. Giữ thay đổi thành các commit nhỏ để review; không gộp `.pyc`, output hoặc mọi thay đổi chưa commit vào một commit.
2. **Nghiệm thu một bản xác định.** Chạy build/unit/integration/PostgreSQL/browser trên cùng commit; kiểm tra SQLite/PostgreSQL migration và bản legacy tương thích. Đặt lịch → dùng gói/voucher → thanh toán → hoàn thành → hoa hồng/lương phải khớp. CI hosted phải xanh, các skip phải được giải thích cụ thể.
3. **Pilot có kiểm soát sau phê duyệt phát hành.** Backup/restore, worker, HTTPS, tài khoản/quyền/MFA, thiết bị thật và đối soát nhà cung cấp; ghi nhận lỗi vận hành và người phụ trách. Đối soát công/lương 1–2 kỳ theo kế hoạch đã có.
4. **Đóng v1, chuyển sang bảo trì.** Ghi phiên bản, hướng dẫn và cách rollback; chỉ sửa lỗi, cập nhật cần thiết và cải tiến được người dùng thực tế yêu cầu. Tối ưu bundle, dọn legacy sau rollout ổn định, A/B cá nhân hóa hoặc mở rộng AI là backlog sau v1.

Nếu đây là đồ án/demo, phạm vi chức năng hiện tại đã đủ phong phú: ưu tiên bản demo ổn định, CI, tài liệu và kịch bản trình bày. Nếu dùng cho spa thật, cần hoàn thành các điều kiện phát hành và pilot nêu trên trước khi coi là đã bàn giao.

## Thay đổi của lần đánh giá

Chỉ bổ sung báo cáo này, cập nhật chỉ mục `plans/README.md`, và tạo probe/log/ảnh trong `output/project-audit-2026-11-07/`. Không sửa mã nghiệp vụ để khắc phục các phát hiện; chúng vẫn là backlog. Build đã tạo lại asset local theo cấu hình hiện có. Các thay đổi mã nguồn có sẵn của người dùng được giữ nguyên.
