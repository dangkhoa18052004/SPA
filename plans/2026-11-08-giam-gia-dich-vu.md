# Giảm giá dịch vụ theo thời gian và hạng thành viên

Đã chốt với chủ dự án: chốt giá tại lúc đặt lịch; voucher/điểm được dùng tiếp trên giá sau giảm. Chỉ đúng hạng được chọn được thấy/hưởng ưu đãi riêng (không tự áp dụng cho hạng cao hơn). Nhiều ưu đãi hợp lệ lấy mức giảm cao nhất, không cộng dồn các phần trăm giảm dịch vụ. Không đổi giá gói hoặc buổi liệu trình đã mua.

Đã triển khai/kiểm thử riêng trong worktree `SPA-service-discounts`, sau đó chủ dự án duyệt và đã đưa source `9f67c92` vào nhánh `cleanup-v1` cùng migration 0031 trên DB demo. Dữ liệu cũ và sequence giữ nguyên; ba cột mới NULL trên dữ liệu cũ.

- [x] Backend: rule giảm theo thời hạn, scope công khai/hạng chính xác; lấy hạng từ ledger server; không lộ rule riêng cho người không hợp lệ.
- [x] Giá công khai/được cá nhân hóa ở catalog, chi tiết, đề xuất; lọc/sắp xếp đúng giá được hưởng; private/no-store.
- [x] Đóng băng giá trên chi tiết lịch mới; hóa đơn trả trước/tại quầy dùng cùng snapshot; lịch cũ không backfill. Đổi dịch vụ chỉ chốt lại dịch vụ thêm mới.
- [x] UI quản lý rule, thời gian/số ngày và hạng; khách thấy giá cũ gạch ngang/giá mới nếu đủ điều kiện.
- [x] Bổ sung công tắc **Có ngày kết thúc**: ngày dừng cụ thể hoặc không giới hạn. Chương trình cũ giữ nguyên; backend/form/API/snapshot hỗ trợ end NULL, không cần migration. Đã kiểm backend/frontend/browser và cập nhật hai web.
- [x] Kiểm thử quyền, thời hạn, nhiều hạng, che thông tin, snapshot, hai luồng hóa đơn, voucher/điểm, migration SQLite/PostgreSQL và browser.
- [x] Chủ dự án duyệt; đã backup/restore thử, áp dụng 0031 vào `Spa1_demo_v2`, đưa source vào bản demo, build và khởi động lại web; health hai cổng 200. Không bật lại worker/provider, không push/merge main/deploy cloud.

Bằng chứng/cách rollback: [service-discounts.md](../docs/service-discounts.md), [biên bản áp dụng](../docs/service-discounts-rollout-2026-11-08.md). Chỉ thay bản demo local, chưa push/merge main/deploy cloud. Thông báo IP SePay đã kiểm riêng, không cần thay source lọc IP: [biên bản SePay](../docs/sepay-webhook-ip-check-2026-11-08.md).
