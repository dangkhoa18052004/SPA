# Giảm giá dịch vụ theo thời gian và hạng thành viên

Đã chốt với chủ dự án: chốt giá tại lúc đặt lịch; voucher/điểm được dùng tiếp trên giá sau giảm. Chỉ đúng hạng được chọn được thấy/hưởng ưu đãi riêng (không tự áp dụng cho hạng cao hơn). Nhiều ưu đãi hợp lệ lấy mức giảm cao nhất, không cộng dồn các phần trăm giảm dịch vụ. Không đổi giá gói hoặc buổi liệu trình đã mua.

Triển khai trên worktree `SPA-service-discounts`, nhánh `feat/service-discounts`, tách khỏi app demo đang chạy. Chưa áp dụng schema hoặc thay dữ liệu DB demo.

- [x] Backend: rule giảm theo thời hạn, scope công khai/hạng chính xác; lấy hạng từ ledger server; không lộ rule riêng cho người không hợp lệ.
- [x] Giá công khai/được cá nhân hóa ở catalog, chi tiết, đề xuất; lọc/sắp xếp đúng giá được hưởng; private/no-store.
- [x] Đóng băng giá trên chi tiết lịch mới; hóa đơn trả trước/tại quầy dùng cùng snapshot; lịch cũ không backfill. Đổi dịch vụ chỉ chốt lại dịch vụ thêm mới.
- [x] UI quản lý rule, thời gian/số ngày và hạng; khách thấy giá cũ gạch ngang/giá mới nếu đủ điều kiện.
- [x] Kiểm thử quyền, thời hạn, nhiều hạng, che thông tin, snapshot, hai luồng hóa đơn, voucher/điểm, migration SQLite/PostgreSQL và browser.
- [ ] Trình migration 0031 và phương án backup để chủ dự án duyệt trước khi áp dụng vào DB demo. Không áp dụng hoặc đưa source mới vào app đang chạy khi schema chưa được duyệt.

Bằng chứng và cách áp dụng/rollback: [service-discounts.md](../docs/service-discounts.md). Source được chốt local trên nhánh riêng; chưa push/merge main/deploy. Thông báo IP SePay đã kiểm riêng, không cần thay source lọc IP: [biên bản SePay](../docs/sepay-webhook-ip-check-2026-11-08.md).
