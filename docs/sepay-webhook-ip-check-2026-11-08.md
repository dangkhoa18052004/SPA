# Kiểm tra thông báo IP webhook SePay — 08/11/2026

Chủ dự án gửi thông báo bổ sung IP `45.57.137.67` và hỏi ảnh hưởng đến thanh toán online. Đã đối chiếu [danh sách IP chính thức](https://developer.sepay.vn/en/dia-chi-ip): có địa chỉ này. Tài liệu yêu cầu cập nhật allowlist nếu bên nhận có lọc IP; xem thêm [hướng dẫn webhook](https://docs.sepay.vn/tich-hop-webhooks.html).

Trong source project, endpoint `/api/payment/webhook/sepay` ở `app/routes/payment_bp.py` chuyển xử lý tới `app/services/vietqr_service.py`. Webhook xác thực header API Key, không kiểm `remote_addr` hoặc allowlist IP SePay. Không tìm thấy allowlist SePay trong app/scripts, `.env.example` hoặc `render.yaml`. Vì thế việc bổ sung IP này **không yêu cầu sửa code thanh toán của project**. Không đổi secret, không tắt xác thực API Key và không gửi lại giao dịch thật để thử.

Chưa kiểm firewall/WAF/reverse proxy hoặc rule ở nhà cung cấp hosting ngoài repository. Nếu các lớp đó chỉ cho IP SePay cũ, cần thêm IP mới theo danh sách chính thức và giữ các IP hiện có. Nếu webhook bị chặn, khách vẫn có thể chuyển tiền vào ngân hàng nhưng app không nhận được sự kiện để tự xác nhận; điều đó không có nghĩa tiền chuyển thất bại. Polling SePay trong code là luồng riêng, không được coi là bảo đảm thay thế webhook khi chưa kiểm token/cấu hình/vận hành.

Không có thay đổi code/config/hạ tầng do thông báo IP. Kết luận này chỉ nói về bổ sung IP; không phải biên bản nghiệm thu thanh toán end-to-end hoặc xác nhận tình trạng public server.
