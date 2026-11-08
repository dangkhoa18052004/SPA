# Giảm giá dịch vụ theo thời gian và hạng

## Quy tắc đã chốt

- Admin/quản lý cấu hình ở **Danh mục → Dịch vụ → Sửa → Giảm giá dịch vụ**. Mỗi chương trình có phần trăm giảm từ 0,01% đến 99,99% và giờ bắt đầu theo VN. Bật **Có ngày kết thúc** để chọn ngày dừng hoặc nhập số ngày (ví dụ 10 ngày); tắt để giảm giá không giới hạn, cho đến khi bỏ chương trình hoặc đặt lại ngày kết thúc. Chưa thêm luồng miễn phí 100% chỉ bằng ưu đãi dịch vụ; luồng 0đ do voucher/điểm hiện có giữ nguyên.
- Chọn **Tất cả khách hàng** hoặc **Chỉ hạng được chọn**. Hạng xét từ ledger của khách trên server. Chỉ chọn Vàng thì Bạc, Kim cương và khách chưa đăng nhập không được hưởng hoặc thấy thông tin ưu đãi riêng. Không tự hiểu hạng cao hơn là hợp lệ.
- Một dịch vụ có thể có nhiều chương trình; nếu nhiều chương trình hợp lệ, lấy phần trăm cao nhất, không cộng dồn. Ví dụ ưu đãi chung 10% và Vàng 20%: Vàng được 20%, người khác chỉ 10%. Nếu chỉ có ưu đãi Vàng, người khác vẫn trả giá gốc.
- Giá được chốt lúc tạo lịch. Hết ưu đãi, khách đổi hạng hoặc quản lý sửa giá sau đó không đổi giá đã chốt. Đổi dịch vụ giữ giá phần đã đặt, chỉ phần thêm mới được báo/chốt theo thời điểm đổi.
- Voucher/điểm dùng tiếp trên giá dịch vụ đã giảm: 200.000 → giảm 10% còn 180.000 → voucher 10% còn 162.000 → dùng 10 điểm, mỗi điểm 1.000, còn 152.000đ. Các giới hạn voucher/điểm hiện hành vẫn áp dụng.
- Gói/liệu trình đã mua và chính sách hoa hồng hiện có giữ nguyên. Dịch vụ dùng buổi gói/quà không bị thu thêm do chương trình giảm giá dịch vụ.

## Tính giá và quyền

`app/services/service_pricing.py` tập trung validate thời gian/phần trăm/hạng, lấy hạng từ server và tạo quote. Giá công khai/cá nhân hóa xuất qua catalog, chi tiết và đề xuất; lọc/sắp xếp theo đúng giá khách được hưởng. Response không xuất cấu hình rule; người không hợp lệ chỉ nhận giá bình thường. Các response cá nhân hóa dùng `private, no-store`, `Vary: Authorization, Cookie`.

API quản lý dịch vụ giữ giá gốc và trả `discount_rules` chỉ cho admin/quản lý. API quote tại quầy `/api/admin/service-prices?makh=...` phục vụ admin/quản lý/lễ tân; KTV chỉ dùng được khi kèm `malh` được phân cho mình và đúng khách của lịch đó. Không lấy hạng/giá từ query hoặc payload của khách làm căn cứ thu tiền.

Chi tiết lịch mới lưu quote gồm giá gốc, giá phải trả, phần trăm, hạng được áp dụng và thời điểm chốt. Hóa đơn trả trước và sau hoàn thành dùng cùng snapshot, không đọc lại giá khuyến mãi đang chạy để tính tiền. Đơn giá/số tiền hóa đơn vẫn là số thực phải trả trước voucher/điểm. Nếu giá đổi trước khi khách xác nhận, client gửi `expected_prices`, server trả 409 và không tạo lịch; giao diện tải lại giá để khách xem lại, không tự gửi lại giao dịch.

Lịch cũ có snapshot NULL giữ hành vi giá cũ; không suy đoán hoặc backfill giá/giờ lịch sử. Việc này không đóng mục FIX-03b đối soát ngày doanh thu cũ.

## Migration đã được duyệt và áp dụng

`20261108_0031_service_discounts.py` nối sau 0030, thêm đúng ba cột JSON nullable:

| Bảng | Cột | Mục đích |
|---|---|---|
| `dichvu` | `discount_rules` | Các chương trình của dịch vụ |
| `chitietlichhen` | `price_snapshot` | Giá đã chốt khi đặt/đổi dịch vụ |
| `chitiethoadon` | `price_snapshot` | Giữ thông tin giá gốc/ưu đãi trên dòng hóa đơn |

Không tạo/xóa bảng, không backfill, không sửa giá/giờ/đơn giá cũ. Các cột mới của dữ liệu hiện có là NULL. Downgrade chỉ xóa metadata chương trình/snapshot, không khôi phục dữ liệu đã mất; sau khi có lịch mới chốt ưu đãi, không chạy downgrade trước khi đối soát/export snapshot của lịch chưa lập hóa đơn.

Phương án đã thực hiện sau khi được chủ dự án duyệt:

1. Giữ app demo hiện tại, backup `Spa1_demo_v2` bằng pg_dump; kiểm archive, restore vào DB tạm.
2. Upgrade bản tạm tới 0031, đối chiếu dữ liệu cũ/sequence và thử đọc các luồng chính.
3. Khi đã đạt, dừng riêng web cũ, áp dụng 0031 trên `Spa1_demo_v2`, đưa commit tính năng vào nhánh `cleanup-v1` và build đủ frontend.
4. Khởi động web trỏ DB mới, kiểm revision/health và smoke đa vai trò. Không push/merge main/deploy hoặc tự bật worker/provider.

**Đã áp dụng ngày 08/11/2026:** source `9f67c92` đã đưa vào nhánh `cleanup-v1` tại project gốc; `Spa1_demo_v2` ở **0031**. Đã backup/restore thử, đối chiếu 65 bảng/sequence, build frontend và khởi động lại riêng web HTTPS 5000 / HTTP 5097, giữ chứng chỉ cũ. Chưa push/merge main/deploy cloud. [Biên bản áp dụng và backup](service-discounts-rollout-2026-11-08.md).

## Bằng chứng kiểm thử

**Bổ sung ngày kết thúc tùy chọn 08/11:** source `4f425c2` hỗ trợ `ends_at: null` (hoặc bỏ trường khi gọi API) cho chương trình không giới hạn; giá trị rỗng/sai hoặc ngày kết thúc trước bắt đầu vẫn bị từ chối. Không cần migration, không đổi chương trình/dữ liệu cũ. Form lưu/mở lại đúng hai chế độ, không gửi ngày cũ đang ẩn khi tắt giới hạn. **21 kiểm thử pricing backend, 79 Vitest, build và browser 390/1440 px đạt**, gồm đúng hạng/ẩn ưu đãi, snapshot và cả hai luồng hóa đơn; browser 0 lỗi console/request thất bại. Đã khởi động lại riêng web HTTPS 5000 / HTTP 5097, health 200, chứng chỉ giữ nguyên, không mở worker. Read-only smoke trên DB demo xác nhận quote không giới hạn vẫn hợp lệ sau 3.650 ngày; schema vẫn **0031**, không lưu rule thử vào DB thật. Log backend/frontend/build ở project gốc (`optional-discount-end-{backend,frontend,build}.log`); worktree `SPA-service-discounts` giữ `optional-discount-end-browser.log`, build preview và ảnh tại `output/optional-discount-end-20261108/`. Preview/browser QA đã dừng sau kiểm. Các lượt dưới đây là kiểm thử lần triển khai tính năng ban đầu.

- Full backend lượt đầu: **1.102 đạt, 2 lỗi fixture migration cũ thiếu hai bảng baseline**. Đã bổ sung đúng bảng `chitietlichhen`, `chitiethoadon` vào fixture stamped ở 0008; giữ migration fail khi DB thật thiếu bảng thay vì che lỗi bằng `IF EXISTS`. Sau đó **22 kiểm thử liên quan đạt trên SQLite/PostgreSQL**, bao gồm hai ca từng lỗi, pricing/snapshot/stack voucher-điểm và migration 0031. Thêm kiểm tra giới hạn ID/quyền đọc giá: đạt. Không tuyên bố đã chạy lại nguyên full suite sau các sửa này.
- **124 kiểm thử tích hợp đạt** ở lượt trước: fresh/legacy migration, schema, catalog, tạo/đổi lịch, trả trước, loyalty/voucher và các ca giảm giá mới; SQLite/PostgreSQL cô lập.
- **77 Vitest đạt**, TypeScript/Vite build đạt. Hai harness browser cũ `admin_catalog_browser`, `admin_booking_browser` đạt sau thay đổi.
- `tests/service-discounts.playwright.js` qua Playwright CLI/Edge đạt: quản lý tạo/sửa/bỏ chương trình qua UI; tự tính đúng 10 ngày; chọn đúng hạng Vàng; chọn mức cao nhất; Bạc/guest không thấy ưu đãi riêng; lịch giữ 160.000đ sau khi tắt chương trình. Kiểm 390/1440 px, **0 console error / 0 failed request**. Ảnh tại `output/service-discounts-20261108/`, đã xem bản mobile khách và form quản lý; favicon của fixture được stub riêng.
- Log local: `full-backend-discounts.log`, `backend-discounts.log`, `followup-backend-discounts.log`, `permissions-final.log`, `frontend-tests.log`, `build-discounts.log`, `browser-discounts-final.log`. Các thư mục `.test-tmp/ui-check-cc60b00b99734924a2f2bc4e043407be/`, `.test-tmp/ui-check-12ffe3f2059b47c290f51e6e7634de15/` giữ log hai harness. PostgreSQL lượt follow-up: `.test-tmp/postgres-5b5fc954c09d45f2a89d0bd26a97147a/`; cluster đã dừng/dọn data sau PASS.

Các fixture đều cô lập; không dùng DB demo để tạo giao dịch thử. Schema 0031 đã áp dụng sau khi được duyệt; smoke sau áp dụng dùng GET và kết nối read-only. Chưa thử thanh toán ngân hàng thật. Các file chính thay đổi: service pricing/model/migration; API quản lý/catalog/đặt lịch/hóa đơn; service tạo lịch/trả trước/serialize; form dịch vụ và các giao diện khách/tại quầy; test pricing/migration/browser. Danh sách đầy đủ ở commit source `9f67c92`.
