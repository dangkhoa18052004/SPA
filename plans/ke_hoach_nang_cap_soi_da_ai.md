# Kế Hoạch Chi Tiết: Nâng Cấp Toàn Diện Tính Năng Soi Da AI & Hồ Sơ Khách Hàng (Phiên bản v2)

Tài liệu này xác định chi tiết mục tiêu, giải pháp kỹ thuật, cấu trúc giao diện và các bước triển khai nhằm nâng cấp tính năng **Soi da bằng AI** của Bin Spa thành một giải pháp chuyên nghiệp, kết nối liền mạch từ trải nghiệm của khách hàng đến nghiệp vụ tư vấn của nhân viên.

---

## 1. Mục Tiêu Tổng Thể

```mermaid
flowchart LR
    A["Khách hàng chụp/tải ảnh đa góc"] --> B["Kiểm tra ánh sáng & Định vị khuôn mặt"]
    B --> C["Phân tích điểm da (Viêm vs Bít tắc) theo vùng"]
    C --> D["Gemini tự đọc danh mục dịch vụ Spa từ DB & tự động gợi ý"]
    D --> E["Đồng bộ sang trang /services"]
    C & D --> F["Lưu vào Hồ sơ Khách hàng"]
    F --> G["Nhân viên xem ảnh & tư vấn tại Cổng quản trị"]
```

1. **Chuẩn hóa nhận diện thương hiệu:** Đưa giao diện Soi da về đúng phong cách cao cấp của Bin Spa (nền kem sáng, tone xanh ngọc lục bảo và vàng gold, font chữ `Playfair Display`).
2. **Khắc phục triệt để hạn chế của AI:** Không để AI phô điểm yếu khi cố phân loại 5 loại bệnh học vi thể; chuyển sang bản đồ điểm cần chăm sóc da (Skin Focus Map) và phân loại theo vùng da.
3. **Trải nghiệm chụp ảnh thông minh:** Chụp trực tiếp qua camera với khung oval căn chỉnh mặt, cảnh báo thiếu sáng thời gian thực, hỗ trợ chụp và tải nhiều ảnh.
4. **Gemini tự động đọc Dataset dịch vụ (Bỏ map thủ công):** Bỏ bảng `skin_service_map` thủ công. Gemini sẽ đọc trực tiếp toàn bộ danh sách dịch vụ đang hoạt động trong database và tự động phân tích ngữ nghĩa công dụng để đề xuất dịch vụ tối ưu.
5. **Đồng bộ sang trang Dịch vụ:** Hiển thị banner liệu trình gợi ý riêng cho khách khi vào trang `/services`.
6. **Số hóa hồ sơ khách hàng cho nhân viên:** Nhân viên lễ tân/chuyên viên mở hồ sơ khách hàng có thể xem ngay ảnh soi da thực tế và các liệu trình được đề xuất để đón tiếp và tư vấn chuẩn xác.

---

## 2. Chi Tiết Các Hạng Mục Triển Khai

### Hạng Mục 1: Tái Thiết Kế Giao Diện Soi Da Khách Hàng (`/skin-analysis`)

* **Banner đầu trang:**
  * Thay thế khối tiêu đề cũ bằng banner hero `.services-header` chuẩn của Bin Spa (gradient xanh ngọc lục bảo `--primary-green` đến `--primary-green-light`).
  * Tiêu đề font chữ **Playfair Display**, phụ đề mô tả rõ ràng, trang nhã.
* **Bố cục khung trang:**
  * Sử dụng `.container` chuẩn (max-width 1200px) thay vì layout hẹp cũ.
  * Các khối tính năng được bao bọc trong thẻ Card màu trắng kem bo góc mềm mại (`--radius-md`), viền mờ ánh kim (`--glass-border`), đổ bóng chiều sâu (`--shadow-md`).
* **Hệ thống nút bấm & Trạng thái:**
  * Đồng bộ các nút bấm chính theo class `.btn .btn-primary` (gradient vàng gold hoặc xanh ngọc), nút phụ `.btn .btn-outline`.
  * Tối ưu hiển thị responsive hoàn hảo trên mọi kích thước màn hình (di động, tablet, desktop).

---

### Hạng Mục 2: Camera Trực Tiếp, Cảnh Báo Thiếu Sáng & Chụp Đa Góc

```mermaid
flowchart TD
    StartCamera["Bật Camera"] --> StreamVideo["Hiển thị luồng Video trực tiếp"]
    StreamVideo --> FaceGuide["Hiển thị khung Oval căn chỉnh khuôn mặt"]
    StreamVideo --> MeasureLight["Canvas ẩn phân tích độ sáng (Luminance Y)"]
    MeasureLight --> CheckLight{"Độ sáng Y < 60?"}
    CheckLight -- "Có (Thiếu sáng)" --> WarnLight["Khung đổi viền Cam + Banner: Ánh sáng yếu, cần thêm đèn"]
    CheckLight -- "Không (Đạt chuẩn)" --> ReadyLight["Khung viền Xanh Ngọc/Gold + Sẵn sàng chụp"]
    ReadyLight --> CaptureAction["Bấm chụp góc hiện tại (Chính diện / Trái / Phải)"]
    CaptureAction --> AddGallery["Lưu vào Khay ảnh xem trước (Gallery)"]
```

* **Khung định vị khuôn mặt (Face Alignment Guide):**
  * Lớp phủ SVG/Canvas bán trong suốt hình oval ở giữa khung hình, hướng dẫn khách đưa khuôn mặt vào đúng vị trí trung tâm.
* **Thuật toán phát hiện ánh sáng yếu (Real-time Luminance Detection):**
  * Sử dụng một canvas ẩn kích thước $64 \times 64$ để lấy mẫu 4 khung hình/giây từ camera.
  * Tính độ sáng trung bình theo công thức:
    $$Y = 0.299 \times R + 0.587 \times G + 0.114 \times B$$
  * **Cảnh báo tức thời:** Nếu $Y < 60$ (trên thang 255), viền khung chuyển màu cam đất, xuất hiện thông báo *"⚠️ Ánh sáng môi trường hơi tối! Vui lòng bật thêm đèn hoặc đứng đối diện nguồn sáng để kết quả soi da chuẩn xác nhất"*.
  * Khi ánh sáng đạt chuẩn ($Y \ge 60$), viền chuyển sang màu xanh ngọc / vàng gold, nút chụp chuyển sang trạng thái sẵn sàng.
* **Chụp đa góc mặt:**
  * Bộ nút chuyển đổi 3 góc chụp chuẩn spa:
    1. 👤 **Chính diện** (Góc chụp chính)
    2. 👤 **Góc nghiêng trái** (Kiểm tra má trái và thái dương)
    3. 👤 **Góc nghiêng phải** (Kiểm tra má phải và quai hàm)
* **Khay ảnh đã chụp & Tải nhiều ảnh:**
  * Hỗ trợ tải cùng lúc nhiều file ảnh từ máy hoặc điện thoại (`input type="file" multiple"`).
  * Khay thumbnail hiển thị danh sách các ảnh đã chụp/tải lên, cho phép xem trước, bấm xóa hoặc chụp lại từng góc nhanh chóng.

---

### Hạng Mục 3: Cải Tiến Hiển Thị Khối Mụn (Khắc Phục Điểm Yếu AI)

* **Chuyển sang Bản Đồ Vùng Da Cần Chăm Sóc (Skin Care Focus Map):**
  * **Gom thành 2 nhóm trạng thái trực quan chuẩn Spa:**
    * 🔴 **Điểm sưng viêm / nhạy cảm:** Vùng da có biểu hiện viêm đỏ, cần liệu trình kháng khuẩn, làm dịu và phục hồi.
    * 🟠 **Điểm bít tắc / mụn cám, mụn ẩn:** Vùng da có lỗ chân lông bị tắc nghẽn bã nhờn, cần làm sạch sâu, xông hơi và lấy nhân mụn chuẩn y khoa.
  * **Loại bỏ hiển thị tỷ lệ % xác suất suy đoán:**
    * Không hiển thị các con số như "82% sẩn viêm", "35% mụn mủ".
    * Thay bằng **Mức độ tập trung / Mật độ tổn thương** (*Mức độ nhẹ* / *Mức độ trung bình* / *Cần chăm sóc định kỳ*).
  * **Hiển thị trực quan trên ảnh:**
    * Thay các khung chữ nhật kỹ thuật thô cứng bằng các **điểm đánh dấu (Soft Pins / Circular Markers)** tinh tế, sang trọng.
    * Khách bấm vào điểm nào thì ảnh sẽ làm nổi bật vị trí điểm đó trên khuôn mặt.
  * **Bảng chi tiết phân tích theo Vùng khuôn mặt (Zone Breakdown):**
    * 📌 **Vùng chữ T (Trán, Mũi, Cằm):** Thống kê số lượng điểm bít tắc bã nhờn.
    * 📌 **Vùng chữ U (Hai bên má):** Thống kê số lượng điểm kích ứng/viêm.

---

### Hạng Mục 4: Bỏ Mapping Thủ Công — Gemini Tự Đọc Dataset Dịch Vụ & Đề Xuất

> [!IMPORTANT]
> **Điểm cải tiến đột phá:** Trước đây, quản trị viên phải vào trang quản trị để tự gán ghép dịch vụ nào trị loại mụn nào qua bảng `skin_service_map`. Giờ đây, chúng ta **loại bỏ hoàn toàn bước thủ công này**!

```mermaid
flowchart TD
    AcneSummary["Tình trạng da thực tế (Điểm viêm, điểm bít tắc, vùng chữ T/U)"] --> GeminiEngine
    DB_Services["Toàn bộ Danh mục Dịch vụ trong DB (Tên, mô tả công dụng, giá, thời lượng)"] --> GeminiEngine
    GeminiEngine["Gemini AI Reasoning"] --> MatchService["Tự động phân tích ngữ nghĩa, chọn 3 dịch vụ phù hợp nhất"]
    MatchService --> Explain["Viết lý do vì sao liệu trình này giúp cải thiện tình trạng da"]
    Explain --> RenderCustomer["Hiển thị trực tiếp cho khách hàng (Không cần bấm Đồng ý)"]
```

* **Cơ chế hoạt động:**
  1. Backend truy vấn toàn bộ danh sách dịch vụ đang hoạt động (`DichVu.query.filter_by(active=True)`), gồm: Mã dịch vụ (`madv`), Tên dịch vụ (`tendv`), Mô tả chi tiết (`mota`), Thời lượng, Giá tiền và Danh mục.
  2. Gửi đồng thời: **Tình trạng da của khách** (số nốt viêm, bít tắc, vùng tập trung) + **Dataset toàn bộ dịch vụ của Spa** vào prompt của Gemini.
  3. Gemini sử dụng khả năng hiểu ngữ nghĩa chuyên sâu để tự động ghép nối và chọn ra **3 dịch vụ phù hợp nhất**, đồng thời tự viết câu giải thích chuyên nghiệp (ví dụ: *"Liệu trình Lấy nhân mụn chuẩn y khoa giúp giải phóng bít tắc ở vùng chữ T, kết hợp Điện di kháng viêm giúp làm dịu các ổ mụn sưng đỏ ở hai bên má"*).
  4. Spa khi thêm mới hoặc sửa bất kỳ dịch vụ nào trong cơ sở dữ liệu, Gemini sẽ tự động cập nhật kiến thức mà không cần ai phải cấu hình lại!

---

### Hạng Mục 5: Đồng Bộ Gợi Ý Sang Trang Dịch Vụ (`/services`)

* **Lưu trạng thái gợi ý:** Khi có kết quả soi da gần nhất của khách hàng, danh sách ID dịch vụ được gợi ý sẽ được lưu lại.
* **Giao diện trang `/services`:**
  * **Banner đề xuất cá nhân hóa ở đầu trang:**
    > *"✨ **Dành riêng cho bạn:** Dựa trên kết quả soi da gần nhất, Bin Spa gợi ý các liệu trình chăm sóc phù hợp nhất với tình trạng da của bạn."*
  * **Ưu tiên hiển thị:** Các dịch vụ nằm trong danh sách gợi ý sẽ được đẩy lên vị trí nổi bật hoặc gắn huy hiệu đặc biệt: **`✨ Phù hợp với da bạn`**.
  * **Nút lọc nhanh:** Bổ sung nút lọc `Gợi ý cho bạn (3)` trên thanh danh mục để khách lọc xem riêng các dịch vụ này chỉ với 1 click.

---

### Hạng Mục 6: Lưu Ảnh Vào Hồ Sơ Khách Hàng & Hiển Thị Cho Nhân Viên

* **Lưu trữ dữ liệu:**
  * Ảnh khuôn mặt (chính diện và các góc) được lưu an toàn trong thư mục riêng biệt của khách hàng `uploads/skin/<makh>/`.
  * Liên kết trực tiếp bản ghi `skin_analysis` với mã khách hàng `makh`.
* **API Backend mới (Bảo mật theo vai trò nhân viên):**
  * `GET /api/admin/customers/<int:makh>/skin-analyses`: Trả về danh sách tất cả các lần soi da của khách hàng cụ thể.
  * `GET /api/admin/customers/<int:makh>/skin-analyses/<int:analysis_id>/image`: Cung cấp file ảnh cho nhân viên được ủy quyền (`admin`, `manager`, `letan`).
* **Cập nhật Giao diện Quản trị (`frontend/src/admin/booking/Customers.tsx`):**
  * Trong Drawer **Hồ sơ khách hàng** (khi nhân viên click vào khách hàng):
    * Bổ sung Tab mới: **"Ảnh & Hồ sơ soi da"**.
    * Hiển thị gallery ảnh khuôn mặt theo từng lần chụp, ngày thực hiện.
    * Cho phép nhân viên bấm phóng to ảnh để soi kỹ lỗ chân lông và các nốt mụn thực tế.
    * Hiển thị tóm tắt tình trạng và danh sách dịch vụ AI đã gợi ý để lễ tân/kỹ thuật viên thống nhất tư vấn cho khách.

---

### Hạng Mục 7: Làm Rõ Cách Demo Trên Điện Thoại (Chọn 1 trong 3)

Bạn **chỉ cần chọn duy nhất 1 cách** tiện lợi nhất cho mình:

* 🥇 **Cách khuyên dùng (Tiện nhất, 100% mở được camera): Dùng Tunnel (ngrok hoặc localtunnel)**
  * Chạy server web bình thường: `python run.py`.
  * Mở terminal thứ 2 gõ: `npx localtunnel --port 5000` (hoặc `ngrok http 5000`).
  * Nhận được link HTTPS (ví dụ `https://binspa.loca.lt`), dán vào điện thoại là camera mở mượt mà ngay, điện thoại dùng 4G hay Wi-Fi nào cũng được!
* 🥈 **Cách 2: Dùng HTTPS nội bộ (`python run.py --https`)**
  * Không cần cài thêm tool, nhưng điện thoại và PC phải chung mạng Wi-Fi. Mở `https://<IP_PC>:5000` và bấm chấp nhận chứng chỉ tự ký.
* 🥉 **Cách 3: Cắm cáp USB (Android qua Chrome Port Forwarding)**
  * Cắm cáp USB, mở `chrome://inspect` trên PC, trên điện thoại mở thẳng `http://localhost:5000`.

---

## 3. Lộ Trình Thực Hiện (Action Plan)

- [ ] **Bước 1: Nâng cấp Backend Gemini Recommendation (Bỏ skin_service_map)**
  - Cập nhật service gợi ý để query trực tiếp danh sách `DichVu` active.
  - Xây dựng prompt mới truyền Dataset dịch vụ + Tình trạng mụn/vùng da cho Gemini tự ghép nối.
  - Bổ sung API cho nhân viên xem lịch sử soi da và ảnh theo `makh`.
- [ ] **Bước 2: Giao diện Soi da Khách hàng (`customer/skin_analysis.html` & CSS/JS)**
  - Tái thiết kế layout theo chuẩn Bin Spa (banner hero xanh ngọc, font Playfair Display, container 1200px, card mềm mại).
  - Tích hợp luồng Camera trực tiếp: Khung oval, kiểm tra độ sáng thời gian thực, cảnh báo thiếu sáng.
  - Tích hợp chế độ chụp 3 góc (chính diện / trái / phải) và tải nhiều ảnh (`multiple`).
  - Thiết kế lại hiển thị nốt mụn: Bản đồ điểm cần chăm sóc da (viêm vs bít tắc), thống kê theo vùng khuôn mặt, bỏ % suy đoán.
  - Tự động gọi Gemini gợi ý dịch vụ và hiển thị ngay các thẻ dịch vụ tương ứng.
- [ ] **Bước 3: Đồng bộ sang Trang Dịch vụ (`services.html` & `services.js`)**
  - Thêm banner thông báo liệu trình khuyên dùng theo kết quả soi da gần nhất.
  - Đẩy các dịch vụ phù hợp lên đầu danh sách và gắn huy hiệu `"✨ Phù hợp với da bạn"`.
- [ ] **Bước 4: Cập nhật Cổng Quản lý Khách hàng (`Customers.tsx`)**
  - Thêm Tab **"Ảnh & Hồ sơ soi da"** vào Drawer chi tiết khách hàng.
  - Hiển thị ảnh chụp khuôn mặt, ngày giờ soi da, đánh giá vùng da và dịch vụ đã gợi ý.
- [ ] **Bước 5: Kiểm thử Toàn diện & Hướng dẫn Demo**
  - Kiểm thử e2e luồng chụp ảnh, phân tích, gợi ý và lưu trữ.
  - Kiểm thử phân quyền nhân viên khi xem ảnh khách.
  - Chạy thử nghiệm trên điện thoại thực tế qua HTTPS.
