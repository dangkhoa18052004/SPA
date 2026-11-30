# Kế hoạch hoàn thiện SPA cho đồ án tốt nghiệp

Ngày chốt yêu cầu: **28/11/2026**, múi giờ Việt Nam. Agent thực hiện: **Sol 6.1**.

Tài liệu này là kế hoạch bàn giao. Việc tạo tài liệu chưa thực hiện các thay đổi chức năng bên dưới.

## 1. Những quyết định cuối cùng của người dùng

Các quyết định này thay thế đề xuất trái chiều trong kế hoạch và trao đổi trước:

1. Lịch đặt thành công qua **web, AI và quầy** mặc định **Đã xác nhận** sau khi kiểm tra khả dụng. Bỏ thao tác nhân viên xác nhận từng lịch. Đề xuất đưa lịch khách tự đặt về Chờ xác nhận đã bị hủy.
2. Trạng thái lịch và thanh toán độc lập. Lịch Đã xác nhận vẫn có thể Chưa thanh toán. Chọn trả trước chưa có nghĩa là đã trả tiền.
3. Công/lương dùng một trang **Bảng lương tháng**, ba bước **Chọn tháng và tính lương → Kiểm tra/điều chỉnh → Chốt**. Bỏ thao tác tạo/khóa kỳ công riêng và yêu cầu đổi người duyệt trong luồng mới.
4. Bảng lương hiển thị **Bản nháp** hoặc **Đã chốt**. Quản trị được mở lại để sửa với lý do và lịch sử thay đổi. Nhân viên xem phiếu đã chốt.
5. **Import Excel tạm hoãn hoàn toàn**. Không thêm thư viện, API, nút nhập hoặc file mẫu Excel trong đợt này. Tạo danh mục và bộ lọc dịch vụ vẫn thực hiện.
6. Chỉ giữ giao diện hiện hành, bỏ lối quay về màn hình cũ, đặc biệt lịch sử lương trước GPS. Đánh giá dữ liệu lịch sử và tài nguyên dùng chung theo caller thực tế.
7. Mục tiêu là **đồ án tốt nghiệp**, thao tác dễ hiểu và dữ liệu nhất quán. Nghiệm thu chính dùng dữ liệu cục bộ và nhà cung cấp giả lập. Giao dịch ngân hàng thật cần cho phép riêng.

## 2. Quy tắc làm việc

- Đọc `AGENTS.md`. Tìm file/symbol trước khi mở, tái sử dụng component và nghiệp vụ hiện có, ưu tiên thay đổi có phạm vi rõ.
- Kiểm tra `git status` và diff tại file sắp sửa. Workspace có nhiều thay đổi của các lượt khác, gồm AI/soi da, auth, đặt lịch và dọn UI. Bảo toàn thay đổi ngoài nhiệm vụ.
- Hoàn thành từng đợt, chạy test phù hợp và cập nhật checklist cuối file. Không sửa assertion chỉ để có kết quả xanh.
- Ưu tiên Playwright CLI, đọc skill trong dự án trước khi dùng. Kiểm tra console/pageerror/failed requests; chụp ảnh khi cần chứng minh lỗi bố cục.
- Dùng fixture và SQLite/PostgreSQL tạm có sẵn. Không dùng database đang sử dụng để thử tạo lịch, thu tiền hay chốt lương. Ngăn gửi email/ngân hàng/AI thật trong test.
- AGENTS.md yêu cầu duyệt trước khi thay đổi schema, cấu hình production hoặc deploy. Chốt kế hoạch chức năng chưa phải cho phép xóa bảng/dữ liệu. Chuẩn bị phương án cụ thể rồi hỏi phần cần duyệt; tiếp tục các việc độc lập.
- Khi thiếu thông tin chỉ hỏi phần ảnh hưởng quyết định. Không tự suy ra chi tiết từ ảnh không chứa lỗi đó.
- Báo cáo cuối gồm file sửa, hành vi mới, test và kết quả, phần chưa xác minh, phần đang chờ quyết định.

## 3. Thứ tự thực hiện

| Đợt | Mã | Công việc | Ưu tiên | Phụ thuộc | Nghiệm thu chính |
|---|---|---|---|---|---|
| 0 | BASE | Kiểm tra mã hiện tại và việc đã xong | Bắt buộc | Không | Có baseline và danh sách hồi quy |
| 1 | AUTH | Đăng xuất còn hiện tài khoản | P1 | BASE | UI và phiên đúng khi reload, Back, nhiều tab |
| 1 | CASH | Thu tiền mất phản hồi/mất mạng | P1 | BASE | Phân biệt chưa biết kết quả với thực sự chưa trả |
| 2 | BOOK | Lịch tự Đã xác nhận mọi kênh | P1 | BASE | Bỏ xác nhận thủ công, trạng thái và email thống nhất |
| 2 | RACE | Hai yêu cầu đặt lịch đồng thời | P1 | BOOK | Một nhân viên không nhận hai lịch giao nhau |
| 2 | RETURN | Giữ lựa chọn qua Quên mật khẩu | P2 | AUTH, BOOK | Khôi phục và kiểm tra lại giờ/giá |
| 3 | REPORT | Bộ lọc báo cáo không nhảy vị trí | P2 | BASE | Giữ vị trí/focus, dữ liệu thuộc bộ lọc mới nhất |
| 4 | PAY | Bảng lương tháng đơn giản | P1 cho demo | BASE, DATA | Một quản trị chạy trọn luồng, mở lại có audit |
| 5 | CATEGORY | Tạo/sửa/ẩn danh mục dịch vụ | P2 | BASE | Danh mục dùng ngay trong form và bộ lọc |
| 5 | FILTER | Hoàn thiện bộ lọc dịch vụ | P2 | CATEGORY | Lọc kết hợp, giữ lựa chọn, dùng tốt mobile |
| Xuyên suốt | DATA | Model/migration và UI cũ | P1 | BASE | Cấu trúc thống nhất theo phương án đã duyệt |
| Xuyên suốt | TEST | Cô lập test và tổng nghiệm thu | Bắt buộc | Các đợt | Build/test/journey đạt, giải thích ca bỏ qua |

## 4. BASE — Xác minh phần đã thực hiện

Các việc dưới đây đã được báo cáo hoàn thành. Kiểm tra ngắn gọn thay vì làm lại:

- Gỡ khối lương trước GPS khỏi Thu nhập, menu lương cũ và renderer admin cũ. URL cũ chuyển sang màn hình mới khi cổng tương ứng bật.
- Gợi ý ngày/giờ ở bước 2 chọn cả ngày lẫn giờ, bỏ lựa chọn khi giờ mới hết chỗ.
- Khách xem giờ trước đăng nhập, giữ dịch vụ/ngày/giờ qua đăng nhập và đăng ký OTP.
- Lễ tân mặc định xem Hôm nay, tra lịch cũ qua Toàn bộ thời gian; mobile có menu Thêm.
- Journey đặt lịch → tiếp nhận → hoàn thành → hóa đơn → tiền mặt đối chiếu cùng mã lịch/hóa đơn ở hai phía.
- Launcher local có HTTPS để demo GPS; tránh gửi HTTPS vào cổng HTTP.

Tham chiếu `tests/booking-reception-journey.playwright.js`, `tests/master-booking.playwright.js`, `tests/master_ui_preview.py`, `tests/test_admin_shell.py`, `tests/test_unified_income.py`, `tests/test_run_dev.py`, `tests/test_dev_https.py`.

## 5. AUTH — Đăng xuất còn hiện thông tin

**Chưa rõ:** người dùng còn thấy tên/avatar, nút Đăng xuất hay đọc được dữ liệu cũ. Ảnh cung cấp chỉ có phần Hiệu quả kinh doanh. Agent cần tái hiện, nếu còn mơ hồ hỏi chính xác biểu hiện.

- Kiểm tra khách và nhân viên riêng: logout, reload, Back, nhiều tab, mạng chậm/mất mạng.
- Kiểm tra localStorage, cookie phiên, React/DOM, cache, request khôi phục phiên đang chạy. Response đến muộn không được ghi lại danh tính vừa thoát.
- Đồng bộ logout giữa các tab cùng loại tài khoản. Làm rõ phạm vi khi cùng trình duyệt có tài khoản khách và nhân viên.
- Khi server không phản hồi, tránh cookie còn tồn tại tự phục hồi và hiển thị như vừa đăng nhập thành công.
- Phân biệt UI cũ với endpoint vẫn đọc được dữ liệu. Nếu cần thêm cơ chế thu hồi token, đánh giá phạm vi trước khi thêm hạ tầng.

**File:** `frontend/src/session.ts`, `frontend/src/main.tsx`, `app/static/js/customers/main.js`, `app/static/js/customers/auth-session.js`, `app/routes/auth_bp.py`.

**Đạt khi:** UI về trạng thái khách, trang riêng yêu cầu xác thực, response chậm/Back/tab khác không hiện lại thông tin cũ. Báo rõ giới hạn token nếu còn.

## 6. CASH — Thu tiền chưa xác minh

**Đã tái hiện:** server ghi nhận tiền mặt, khách thấy Đã thanh toán; khi mất cả phản hồi POST và GET đối chiếu, thu ngân thấy “Đã kiểm tra lại: hóa đơn vẫn chưa thanh toán”.

- Phân biệt ba trường hợp: đã thanh toán; đã kiểm tra và chưa thanh toán; chưa xác minh được.
- Trường hợp chưa rõ giữ mã hóa đơn và nút Kiểm tra lại, khóa thao tác ghi nhận mới trong khi kết quả chưa xác minh.
- Hỗ trợ mạng phục hồi và đóng/mở lại hóa đơn. Chỉ báo thành công khi kết quả server phù hợp.
- Giữ cơ chế backend chặn ghi nhận trùng, kiểm tra các thành phần thanh toán dùng chung có cùng vấn đề.

**File:** `frontend/src/admin/billing/InvoicePayment.tsx`, `app/admin/invoice_manage_bp.py`, helper khóa/ghi nhận thanh toán hiện có.

**Test:** POST thành công nhưng mất phản hồi; POST chưa đến server; GET lỗi; nhấn nhanh/retry; đóng/mở; hóa đơn đã trả; tiền thừa; khách và thu ngân cùng kết quả. Dùng giao dịch giả lập.

## 7. BOOK — Tự xác nhận lịch

### Quy tắc

- Tạo thành công qua web/AI/quầy → **Đã xác nhận → Đang phục vụ → Hoàn thành**. Check-in dùng thao tác/trạng thái tiếp nhận hiện có. Hủy theo điều kiện hiện hành.
- Kiểm tra giờ, nhân viên, giá, lượt gói/quà trước khi tạo.
- Trạng thái thanh toán riêng. Giữ đúng ý nghĩa pending của giao dịch, job và AI draft; chỉ bỏ Chờ xác nhận của lịch hẹn theo yêu cầu.

### Công việc

- Đồng bộ dịch vụ tạo lịch, caller, API, nhãn thành công, email, nhắc lịch, số đếm dashboard, bộ lọc và thao tác.
- Gỡ nút Xác nhận lịch và trạng thái Chờ xác nhận khỏi luồng mới.
- Chuẩn bị xử lý lịch cũ pending: chạy kiểm tra chỉ đọc, kiểm tra lại khả dụng trước khi chuyển; báo lịch xung đột. Xin duyệt trước khi cập nhật dữ liệu đang sử dụng.
- Cập nhật journey/test từng kỳ vọng pending. Kiểm tra caller của endpoint xác nhận cũ trước khi nghỉ hưu hoặc giữ tương thích.
- Kiểm tra email/nhắc lịch không trùng khi retry và nội dung phù hợp trạng thái mới.

**File:** `app/services/appointment_service.py`, `app/services/ai_service.py`, `app/services/notification_service.py`, `app/routes/appointment_bp.py`, `app/admin/appointment_manage_bp.py`, `frontend/src/customer/Booking.tsx`, `frontend/src/admin/booking/`, dashboard và trang lịch khách/nhân viên.

**Đạt khi:** ba kênh cùng quy tắc; lễ tân check-in ngay; lịch chưa trả tiền vẫn hiển thị đúng; mất phản hồi không tạo lịch trùng.

## 8. RACE — Hai khách gửi cùng lúc

- Test hiện tại về giờ vừa bị chiếm là tuần tự. Thêm test PostgreSQL với hai transaction độc lập thực sự chạy đồng thời.
- Kiểm tra chọn kỹ thuật viên, tự phân công, nhiều dịch vụ, đổi nhân viên/giờ nếu có cùng nguy cơ.
- Khóa tài nguyên phù hợp, kiểm tra lại khả dụng trong transaction được bảo vệ; đánh giá thứ tự khóa và đọc dữ liệu mới sau khi chờ khóa. Reuse helper hiện có.
- Test một nhân viên một chỗ, hai nhân viên đủ chỗ, hai giờ liền nhau, khoảng giao nhau, rollback không để usage/email/lịch dở dang.
- Nếu cần schema/ràng buộc mới, xin duyệt phương án cụ thể trước.

**Đạt khi:** một kỹ thuật viên không có hai lịch hoạt động giao nhau; yêu cầu bị từ chối có thông báo chọn giờ khác, không lỗi server chung chung.

## 9. RETURN — Quên mật khẩu trong lúc đặt lịch

- Giữ redirect hợp lệ cùng dịch vụ/ngày/giờ qua Quên mật khẩu → xác minh → đặt lại → đăng nhập.
- Kiểm tra cùng tab và mở liên kết email ở tab mới. Tránh đưa dữ liệu nhạy cảm vào URL.
- Reuse xác thực redirect nội bộ, chặn đích ngoài và vòng lặp.
- Khi trở về, kiểm tra dịch vụ hoạt động, giá, lượt gói và giờ; thông báo lựa chọn không còn hợp lệ.

**File:** `app/routes/customer_bp.py`, `app/routes/auth_bp.py`, `app/static/js/customers/auth.js`, `app/static/js/customers/auth-session.js`, template login/forgot/reset và `frontend/src/customer/Booking.tsx`.

## 10. REPORT — Lọc báo cáo giữ vị trí

**Giả thuyết từ mã:** `DashboardDetails.tsx` tạo lại `FinanceData` bằng key theo from/to/group; loading ẩn nội dung làm đổi chiều cao trang. Xác minh thêm điều hướng/scroll trên trình duyệt.

- Tái hiện ở vị trí đã cuộn xuống, mạng chậm, đổi Hôm nay/Tháng này/30 ngày/khoảng tùy chọn/ngày-tháng.
- Cập nhật tại chỗ, giữ khung ổn định khi tải. Nếu giữ dữ liệu cũ tạm thời, hiển thị trạng thái đang cập nhật để tránh hiểu nhầm kỳ.
- Giữ focus và vị trí bộ lọc. Tránh cuộn cưỡng bức gây giật lần thứ hai.
- Đổi lọc liên tục chỉ nhận kết quả mới nhất; lỗi phần nào báo phần đó.
- Kết quả tóm tắt AI phải tương ứng kỳ đang xem, xử lý rõ kết quả cũ khi đổi kỳ.

**File:** `frontend/src/admin/care/DashboardDetails.tsx`, `frontend/src/BusinessDashboard.tsx`, `frontend/src/components.tsx`, helper query/điều hướng.

**Đạt khi:** mobile/desktop không nhảy đầu trang, giữ focus, dữ liệu đúng kỳ cuối; ngày sai/rỗng/mất mạng có phản hồi; Back/Forward phù hợp nếu bộ lọc nằm trong URL.

## 11. PAY — Bảng lương tháng đơn giản

### Giao diện và thao tác

Một trang **Bảng lương tháng** với tháng/năm, **Tính lương**, bảng nhân viên, **Xem chi tiết/Điều chỉnh**, **Chốt bảng lương**. Bản đã chốt có **Mở lại để chỉnh sửa** và lý do.

| Bước | Thao tác | Kết quả |
|---|---|---|
| 1 | Chọn tháng, Tính lương | Mở bản nháp có sẵn hoặc tạo từ công/hoa hồng hợp lệ, báo dữ liệu thiếu |
| 2 | Kiểm tra, xử lý công, nhập điều chỉnh có lý do | Tính lại phần liên quan, giữ điều chỉnh thủ công hợp lệ, xem được nguồn khoản tiền |
| 3 | Chốt bảng lương | Kiểm tra điều kiện, cố định số liệu, nhân viên xem phiếu |
| Sửa sai | Mở lại, nhập lý do, sửa, chốt lại | Lưu lịch sử và phiên bản, cung cấp phiếu đã chốt mới nhất |

Cột chính: **Nhân viên · Giờ công được tính · Lương công · Hoa hồng · Thưởng/phụ cấp · Khấu trừ · Tổng lương**. Tăng ca đã có được giữ thành khoản riêng ở chi tiết và giải thích cách tính.

### Quyền và nghiệp vụ

- Một tài khoản quản trị thực hiện được trọn quy trình, kể cả kỳ có phiếu của chính người đó. Bỏ yêu cầu đổi người duyệt bảng lương cho luồng đồ án.
- Giữ phân quyền/phạm vi cơ sở. Nhân viên chỉ xem phiếu của mình; lễ tân không mặc nhiên sửa lương. Quản trị có quyền mở lại.
- Tạo/khóa kỳ công được điều phối nội bộ khi phù hợp. Người dùng không phải mở màn hình riêng chỉ để bấm bước kỹ thuật.
- Dùng giờ công đã xác nhận để tính lương. GPS là dữ liệu đối chiếu. Ca thiếu chấm ra, nghỉ/vắng, yêu cầu chỉnh công phải có đường xử lý rõ.
- Giải thích công thức lương công + hoa hồng + thưởng/phụ cấp − khấu trừ. Tổng trước thuế/bảo hiểm; chốt phiếu chưa chuyển tiền.

### Nhất quán và dữ liệu cũ

- Nhấn Tính lương lại mở/cập nhật bản nháp thay vì tạo trùng. Retry hoặc hai tab chốt không được nhân đôi claim hoa hồng.
- Tháng đang diễn ra xem được bản nháp/tạm tính. Chỉ chốt khi khoảng công đã kết thúc và vấn đề công đã xử lý; hiện lý do bị chặn.
- Mở lại cần xử lý phiên bản, công khóa, claim/delta, kỳ tiếp theo và bản xuất trước đó. Không chỉ cập nhật status đơn lẻ.
- Khi mở lại, nhân viên không thấy nháp như phiếu chính thức. Giữ dấu vết bản đã chốt và hiển thị đang điều chỉnh khi phù hợp.
- Tính lại không làm mất khoản sửa tay hoặc nhân đôi nguồn thu nhập. Kiểm tra hoa hồng bị hủy/đổi sau khi tính.
- Kỳ cũ DRAFT/APPROVED/LOCKED và kỳ không tròn tháng phải có cách đọc/chuyển tiếp, tránh tạo kỳ tháng chồng lấn.
- Phân biệt duyệt công với duyệt bảng lương. Đánh giá riêng hạn chế tự duyệt công để demo chạy được, tránh thay đổi rộng không cần thiết.
- Tận dụng model hiện có. Nếu mở lại/audit cần schema mới, chuẩn bị bảng/cột, tác động dữ liệu và xin phép trước khi sửa schema.

**File:** `frontend/src/Manager.tsx`, `frontend/src/Employee.tsx`, `frontend/src/types.ts`, `frontend/src/admin/navigation.ts`, `app/routes/operations_bp.py`, `app/services/payroll_service.py`, helper attendance/commission, `docs/GPS_ATTENDANCE_PAYROLL.md`.

**Đạt khi:** quản trị duy nhất chọn tháng → tính → xử lý thiếu công → điều chỉnh → chốt → nhân viên xem → mở lại → chốt lại. Tổng/claim đúng sau retry, hai tab, lỗi giữa chừng và thay đổi nguồn. Cung cấp hướng dẫn demo ngắn.

## 12. CATEGORY và FILTER — Danh mục, dịch vụ

### Danh mục

- Có sẵn `DanhMucDichVu`, API đọc và bộ chọn danh mục trong form. Reuse sau khi đọc model.
- Thêm quản lý thêm/sửa/ẩn và nút Thêm danh mục ngay trong form dịch vụ.
- Kiểm tra tên rỗng/trùng và slug theo quy tắc hệ thống. Lưu xong chọn ngay danh mục mới, giữ nội dung form dịch vụ.
- Danh mục ẩn còn dịch vụ cần hành vi rõ: giữ dịch vụ, trang khách không lộ metadata ẩn, quản trị tìm/chuyển phân loại được.
- Không xóa dây chuyền dịch vụ/lịch hẹn. Áp dụng quyền chỉnh danh mục/dịch vụ phù hợp.

### Bộ lọc

- Đã có trạng thái, danh mục/chưa phân loại, từ khóa. Kiểm tra bản build hiện tại và khắc phục lỗi hiển thị hoặc khó thao tác.
- Thêm khoảng giá, thời lượng, sắp xếp tên/giá/thời lượng. Chốt rõ giá lọc là giá niêm yết quản trị hay giá khuyến mãi, tránh lẫn giá riêng từng khách.
- Giữ query qua mở/sửa/quay lại, đổi lọc về trang đầu; số kết quả, trạng thái rỗng và Xóa lọc rõ ràng.
- Kiểm tra min/max, phân trang/lọc nhất quán. Chọn client/server theo quy mô và cấu trúc hiện có, không thêm phức tạp không cần thiết.

**File:** `frontend/src/admin/catalog/Services.tsx`, `app/admin/service_manage_bp.py`, `app/routes/service_bp.py`, model và test catalog.

**Đạt khi:** tạo danh mục rồi dịch vụ, đổi tên/ẩn danh mục có dịch vụ, phân quyền, lọc kết hợp/mobile/giữ lọc/rỗng và sửa dịch vụ khiến nó ra khỏi kết quả lọc đều đúng.

**Excel tạm hoãn**, không thuộc triển khai.

## 13. DATA — Migration và phần cũ

- Migration `20261024_0026_skin_service_map.py` vẫn tạo bảng/chỉ mục đã mất trong metadata. Test fresh database lỗi trên SQLite và PostgreSQL.
- Đánh giá caller/dữ liệu. Phương án có thể là model lưu trữ tương thích cho bảng giữ lại, hoặc migration nghỉ hưu được duyệt. Không bỏ qua sai lệch trong test.
- Giữ lịch sử migration đã phát hành. Không tự xóa bảng/dữ liệu hoặc sửa migration cũ để né lỗi.
- Rà URL/menu gọi UI đã bỏ. Jinja/helper vẫn phục vụ một số trang khách hiện hành; xóa dựa trên chức năng/caller/bản thay thế, không chỉ dựa trên công nghệ.
- Lương trước GPS tiếp tục vắng mặt trong menu, URL cũ và network của trang Thu nhập. Dữ liệu lương lịch sử được quản lý độc lập.

## 14. TEST — Kiểm thử và bàn giao

### Mốc tham chiếu lịch sử

- Toàn pytest **1.062 đạt, 2 lỗi, 37 bỏ qua** với thư mục tạm riêng Windows.
- Hai lỗi: cấu trúc `skin_service_map`; test Skinive thừa hưởng `SKINIVE_URL` từ môi trường nên giả định tắt không đúng.
- Nhóm PostgreSQL tạm **40 đạt, 2 lỗi**, hai lỗi fresh schema ở hai loại database.
- **78 Vitest đạt**, build thành công, cảnh báo chunk lớn được ghi nhận cho tối ưu sau.
- Đây là kết quả lượt rà soát trước, phải kiểm tra lại trên mã mới.

### Cách thực hiện

1. Cô lập provider/feature trong fixture, đặc biệt Skinive. Mock outbound, không sửa `.env` thật để làm test đạt.
2. Dùng thư mục mới dưới `.test-tmp` cho TEMP/TMP và `--basetemp`. Pytest quản lý nội dung basetemp nên không trỏ vào thư mục có dữ liệu quan trọng.
3. Mỗi đợt chạy test liên quan. Cuối tích hợp chạy build, Vitest, Node auth-session, toàn pytest và nhóm PostgreSQL cần môi trường riêng. Giải thích skip/failure.
4. Dùng `scripts/test_with_postgres.py` tạo cluster loopback tạm sau khi đọc tham số. Không dùng DATABASE_URL đang vận hành.
5. Cập nhật và chạy journey theo lịch tự xác nhận, lương đơn giản và các lỗi mới. Reuse `tests/master_ui_preview.py` và các harness hiện hành.
6. Kiểm tra console/pageerror/failed requests, ảnh bố cục khi cần. Phân biệt lỗi được cố ý giả lập với lỗi ngoài dự kiến.
7. Dừng process browser/server do agent tạo, giữ log trong thư mục gitignore, không đóng process của người dùng.

| Nhóm | Ma trận tối thiểu |
|---|---|
| Auth | Khách/nhân viên, logout lỗi/chậm, nhiều tab, Back/reload, response đến muộn |
| Booking | Web/AI/quầy, hết chỗ, đồng thời, mất phản hồi, login/OTP/quên mật khẩu |
| Thu tiền | POST thành công mất phản hồi, GET lỗi, retry, đã trả, tiền thừa, đóng/mở |
| Báo cáo | Mobile/desktop, cuộn rồi lọc, đổi nhanh, lỗi API, ngày sai/rỗng |
| Lương | Kỳ mới/cũ, thiếu công, điều chỉnh, chốt/mở lại/chốt, hai tab, phiếu nhân viên |
| Dịch vụ | Danh mục mới/trùng/ẩn, quyền, lọc kết hợp, phân trang, giữ lọc/rỗng |
| Dữ liệu | Dựng DB mới, nâng cấp DB thử có dữ liệu, schema khớp, URL UI cũ |

GPS thật nghiệm thu demo khi có điện thoại và cho phép vị trí. Nếu chưa có thiết bị, ghi rõ chưa xác minh. Giao dịch ngân hàng thật, email thật, production và deploy nằm ngoài nghiệm thu local của đợt này.

## 15. Checklist tiến độ

### Phương án DATA trình duyệt ngày 28/11/2026

Migration `20261024_0026` đã tạo `skin_service_map`, nhưng `app/skin_models.py` không còn metadata tương ứng. Không tìm thấy caller nghiệp vụ trong `app/`; script nhận diện phiên bản DB vẫn dùng bảng này. Người dùng đã duyệt rõ trong hội thoại ngày 28/11/2026: bổ sung model lưu trữ `SkinServiceMap`, khớp nguyên trạng migration: `id`, `type_code`, `madv`, `approved_by`, `approved_at`; giữ check constraint, unique constraint và index hiện hữu. Đã thực hiện, kiểm chứng dựng/nâng cấp DB tạm SQLite/PostgreSQL. Không sửa migration đã phát hành, không xóa/chuyển dữ liệu đang sử dụng.

Chỉ đánh dấu sau khi đạt chức năng và kiểm thử. Ghi ngày, file chính, lệnh/kết quả, log/ảnh và giới hạn còn lại dưới từng mục.

- [x] BASE — Baseline và bảo toàn thay đổi hiện có.
- [x] AUTH — Đăng xuất nhất quán.
- [x] CASH — Thu tiền và đối chiếu chưa rõ kết quả.
- [x] BOOK — Tự xác nhận lịch, có phương án cho lịch cũ.
- [x] RACE — Đồng thời và chống trùng giờ.
- [x] RETURN — Quay về đặt lịch sau Quên mật khẩu.
- [x] REPORT — Giữ vị trí bộ lọc.
- [x] DATA — Model/migration theo phương án được duyệt.
- [x] PAY — Bảng lương ba bước, mở lại và audit.
- [x] CATEGORY — Tạo/sửa/ẩn danh mục.
- [x] FILTER — Bộ lọc dịch vụ.
- [x] TEST — Test cô lập và nghiệm thu tổng thể; kết quả theo từng lượt ở mục 17, không gộp thành một lượt toàn bộ xanh.
- [x] HANDOFF — Hướng dẫn demo, file sửa, kết quả và giới hạn.

Checklist xác nhận phạm vi local đã triển khai/kiểm chứng trong mục 17. Không bao gồm chuyển dữ liệu pending thật, GPS thiết bị thật, hoặc mọi tổ hợp stress/mạng/trình duyệt trong ma trận mục 14.

## 16. Lời giao việc cho Sol 6.1

> Hãy thực hiện `plans/2026-11-28-ke-hoach-ban-giao-sol-6-1.md` theo thứ tự các đợt. Đọc AGENTS.md và diff trước khi sửa. Quyết định cuối là lịch tự Đã xác nhận qua web/AI/quầy, bảng lương tháng ba bước với cùng quản trị chốt và mở lại có lý do, import Excel tạm hoãn. Hoàn thành và kiểm thử từng đợt, cập nhật checklist. Đối chiếu quyền trước khi sửa schema, dữ liệu đang sử dụng hoặc production và hỏi phần cụ thể khi cần. Ưu tiên đồ án dễ thao tác, dữ liệu nhất quán. Báo cáo file sửa, kết quả thực tế và phần chưa xác minh.

## 17. Bàn giao thực hiện ngày 28/11/2026

### Thay đổi chính

- AUTH: `frontend/src/session.ts`, `frontend/src/api.ts`, `frontend/src/main.tsx`, `app/static/js/customers/auth-session.js`, `main.js`, `app/templates/customer/layout.html`, `app/routes/auth_bp.py`, `customer_bp.py`. Xóa giao diện tài khoản ngay khi logout, đồng bộ tab, chặn response cũ và khôi phục cookie sau logout offline. Tách phạm vi logout khách/nhân viên; khách đăng nhập lại rõ ràng để bỏ dấu logout cục bộ.
- CASH: `frontend/src/admin/billing/InvoicePayment.tsx`, `PackagePayment.tsx`, `payment-outcome.ts`. Phân biệt đã trả / đã đọc thấy chưa trả / chưa xác minh. Chưa xác minh thì khóa thu thêm, cho kiểm tra lại và thử đối chiếu khi mạng phục hồi. Đóng/mở lại phải đọc hóa đơn thành công trước khi cho thu.
- BOOK/RACE: `app/services/appointment_service.py`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/BusinessDashboard.tsx`. Lịch mới mọi kênh mặc định confirmed; bỏ nút xác nhận ở UI mới. Khóa transaction chung cho thay đổi lịch trước khi kiểm tra khả dụng; PostgreSQL dùng advisory transaction lock, SQLite dùng writer lock. Luồng thay đổi dịch vụ/nhân viên dùng cùng thứ tự khóa. Endpoint xác nhận cũ được giữ tương thích.
- Lịch pending lịch sử: `scripts/audit_pending_bookings.py` chỉ đọc, báo mã lịch, khả dụng và xung đột; bắt buộc truyền URL DB rõ ràng. Chưa chạy trên DB đang sử dụng, chưa chuyển lịch cũ. Cần duyệt danh sách cụ thể trước khi cập nhật dữ liệu thật.
- RETURN: `app/static/js/customers/auth.js`, `auth-session.js`, template login/forgot/reset. Giữ đường quay về đặt lịch qua reset cùng tab hoặc tab mới; lưu ngữ cảnh đường dẫn 30 phút, không lưu OTP/mật khẩu trong URL. Chặn redirect ngoài và vòng lặp auth. Màn đặt lịch kiểm tra lại khả dụng/giá theo cơ chế sẵn có.
- REPORT: `frontend/src/router.ts`, `frontend/src/admin/care/DashboardDetails.tsx`. Đổi query giữ vị trí cuộn; giữ các panel trong khi cập nhật, có nhãn số liệu cũ tạm thời. AI được reset theo khoảng ngày; response query cũ bị bỏ qua.
- PAY: `frontend/src/MonthlyPayroll.tsx`, `main.tsx`, `Manager.tsx`, `Employee.tsx`, `types.ts`, `admin/navigation.ts`, `app/routes/operations_bp.py`, `app/services/payroll_service.py`, `attendance_service.py`. Một trang theo tháng, tính nháp từ công đã duyệt, giữ phụ cấp/khấu trừ khi tính lại, chốt có kiểm tra công, mở lại có lý do/version/audit. Dùng model/audit hiện hữu, không thêm schema lương. Quản trị được xử lý công/lương của mình; quản lý khác vẫn chịu giới hạn tự duyệt công. Kỳ cũ không tròn tháng vẫn đọc được; chặn tạo kỳ tháng chồng lấn.
- CATEGORY/FILTER: `app/admin/service_manage_bp.py`, `frontend/src/admin/catalog/Services.tsx`, `CategoryEditor.tsx`, `model.ts`. Thêm/sửa/ẩn danh mục; tạo ngay trong form, giữ nội dung và chọn danh mục vừa tạo. Danh mục ẩn vẫn sửa được dịch vụ đang thuộc nó, không xóa dây chuyền. Bộ lọc theo giá niêm yết, thời lượng, sắp xếp, query giữ qua reload và clamp phân trang sau chỉnh sửa.
- DATA/TEST: `app/skin_models.py`, `tests/conftest.py`. Metadata khớp migration cũ. Fixture bỏ khóa email kế thừa, chặn HTTP provider ngoài loopback, tắt Skinive mặc định. Các test provider chủ động dùng mock.

### Kiểm chứng đã ghi nhận

- Baseline: 61 pytest đạt; 78 Vitest đạt trước khi sửa. Log: `.test-tmp/handoff-baseline/pytest.log`.
- Sau thay đổi: build đạt; Vitest 80 ca đạt; Node auth-session 6 ca đạt. Build còn cảnh báo chunk lớn như baseline.
- Nhóm công/lương/hóa đơn/danh mục: 56 pytest đạt (`final-features.log`). Nhóm bổ sung logout scope/lương tháng/danh mục: 8 đạt (`last.log`).
- Lượt toàn bộ pytest: **1.067 đạt, 1 lỗi, 38 bỏ qua** (`full-v3.log`). Lỗi mở lại lịch lịch sử đã được sửa: kiểm tra trùng giờ tách khỏi yêu cầu tồn tại ca làm cũ, lỗi xung đột giữ HTTP 409. Nhóm đặt lịch/hoa hồng/đổi nhân viên/lương tháng chạy lại **46 đạt** (`regression-clean.log`). Chưa chạy lại nguyên toàn bộ suite sau sửa cuối; không báo lượt toàn bộ là xanh.
- Lượt PostgreSQL cuối chạy `python scripts/test_with_postgres.py -- -k postgresql -q --basetemp .test-tmp/handoff-all-pg`: **46 đạt, 1.076 deselected**, không skip (`all-pg.log`). Các ca PostgreSQL đã bị bỏ qua trong lượt SQLite được thực thi ở đây. Fixture PostgreSQL được tái sử dụng cả ở các nhóm concurrency khác của dự án.
- Node cuối: `node --test tests/customer-auth-session.test.cjs tests/services-catalog-ui.test.cjs`: **14 đạt** (`node.log`). Vitest cuối: **80 đạt** (`vitest.log`). `git diff --check` không báo lỗi whitespace.
- PostgreSQL tạm: 26 ca đạt, gồm fresh migration SQLite/PostgreSQL và concurrency (`postgres.log`). Lượt mở rộng: 13 đạt, gồm đặt đồng thời cùng/khác kỹ thuật viên, tự phân công, giờ giao nhau/liền nhau và lương tháng (`postgres-expanded.log`). Cluster đã dừng và xóa data tạm; giữ log.
- Playwright CLI: `tests/booking-reception-journey.playwright.js` đạt journey confirmed → in_progress → completed → hóa đơn → tiền mặt 210.000đ, khách/lễ tân cùng kết quả; không có pageerror/failed request ngoài dự kiến (`journey.log`).
- `tests/handoff-regressions.playwright.js`: báo cáo giữ scroll desktop/mobile; mất POST+GET chuyển chưa xác minh, đối chiếu không gửi lại POST; logout offline/reload, nhiều tab nhân viên và Back. `errors=[]`, `consoleErrors=[]` (`regressions.log`). Request thất bại được cố ý giả lập trong ca thu tiền/logout.
- `tests/handoff-catalog-return.playwright.js`: thêm danh mục trong form giữ nội dung, lọc giữ qua reload/mobile không tràn; reset mật khẩu tab mới giữ đường quay về. `errors=[]` (`catalog-return.log`).
- `tests/handoff-payroll.playwright.js`: một admin tính tháng → điều chỉnh → chốt → mở lại → tính lại → chốt, nhân viên xem phiếu 850.000đ. `errors=[]`, `failed=[]` (`payroll-browser.log`).
- Kiểm thử bổ sung xác minh một admin duyệt công của chính mình rồi chốt lương; hoa hồng đã trả kỳ trước bị hủy sau khi tạo nháp kỳ sau được trừ đúng một lần; hai transaction cùng tạo tháng trả cùng kỳ, cùng chốt một version chỉ một bên thành công. Kết quả nằm trong `regression-clean.log` và `pg-clean.log` (16 đạt).
- Log kể trên nằm trong `.test-tmp/handoff-baseline/` (gitignore). Không đưa token/mật khẩu môi trường vào báo cáo.

### Demo local ngắn

1. Build: `cd frontend; npm run build`. Từ thư mục dự án chạy `python tests/master_ui_preview.py --all-ui --booking-journey --port 5098`. Đây là SQLite dùng một lần; email được ghi vào outbox fixture.
2. Mở `/admin/login`, dùng tài khoản fixture `admin_test` / `password`. Mở **Bảng lương tháng**, chọn **10/2026**, **Tính lương**. Kiểm tra 8 giờ × 100.000đ, thêm 50.000đ phụ cấp có lý do, chốt, mở lại có lý do, tính/chốt lại. Phiếu đạt 850.000đ.
3. Khách/nhân viên fixture tương ứng `customer_test` / `staff_test`, mật khẩu `password`. Dùng trình duyệt/profile riêng để đối chiếu phiếu và lịch hẹn.
4. Kịch bản tự động dùng `playwright-cli run-code --filename=tests/<tên-script>.playwright.js` trên tab đã mở fixture. Mỗi lượt cần fixture mới nếu muốn dữ liệu ban đầu sạch.

### Giới hạn công khai

- JWT đã phát vẫn hợp lệ đến hết hạn nếu có người giữ bản sao; chưa thêm cơ chế thu hồi token ở server. Logout xóa danh tính cục bộ và chặn tự phục hồi từ cookie, không tuyên bố token cũ đã bị thu hồi.
- Ca browser mất phản hồi đã kiểm chứng trực tiếp cho hóa đơn dịch vụ. Thành phần thanh toán gói cũng được sửa cùng lỗi và qua build/kiểm thử backend; chưa có ca browser riêng giả lập đồng thời mất POST+GET cho gói.
- Khóa lịch hiện serialize toàn bộ thay đổi lịch cho một spa; phù hợp quy mô đồ án, có thể tối ưu theo tài nguyên khi cần mở rộng.
- Mở lại kỳ lương khi đã có kỳ sau được chặn có thông báo; không tự sửa claim/delta đã lan sang kỳ sau. Lịch sử đã chốt giữ trong audit, không tạo thêm bảng phiên bản.
- Chưa thử GPS trên điện thoại thật, Safari/iOS và giao dịch/email/ngân hàng thật. Không thay đổi production, không deploy, không chạy audit/chuyển dữ liệu lịch cũ trên DB đang dùng. Import Excel vẫn hoãn.
