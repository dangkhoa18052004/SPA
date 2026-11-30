# Soi da bằng AI (phát hiện và phân loại mụn)

Khách hàng tự chụp hoặc tải ảnh khuôn mặt tại `/skin-analysis`. Website chuyển ảnh sang **dịch vụ AI cục bộ** (repo `E:\Project\BinSpa_AI`, `api/server.py`), lưu kết quả và ảnh **khi khách đã đồng ý**, rồi vẽ vị trí nốt mụn lên ảnh.

## Chạy trên máy

1. **Chạy dịch vụ AI** (cần GPU; chờ đến khi in dòng "BinSpa AI service on ..." là model đã nạp xong):
   ```powershell
   cd E:\Project\BinSpa_AI
   .\venv\Scripts\python.exe api\server.py --port 8008
   ```
   Kiểm tra: mở `http://127.0.0.1:8008/health`.

2. **Bật chức năng trên website:** thêm vào `.env` của website.
   ```
   SKIN_ANALYSIS_ENABLED=true
   AI_SKIN_URL=http://127.0.0.1:8008
   # Tùy chọn: khóa dùng chung, phải trùng với biến BINSPA_AI_KEY của dịch vụ AI
   # AI_SKIN_KEY=...
   # AI_SKIN_TIMEOUT=60
   ```

3. **Tạo bảng:** chạy `flask db upgrade`. Lệnh này áp dụng migration `20261021_0024_skin_analysis` và chỉ thêm bảng `skin_analysis`, không sửa bảng cũ.

4. Chạy website như bình thường, đăng nhập bằng tài khoản khách hàng rồi mở `/skin-analysis`.

Khi `SKIN_ANALYSIS_ENABLED` tắt (mặc định), trang và API trả 404. Nếu dịch vụ AI chưa chạy, khách sẽ thấy thông báo "Dịch vụ phân tích da đang tạm ngừng" (503), không có lỗi hệ thống.

## API (chỉ dành cho khách đã đăng nhập, `Cache-Control: private, no-store`)

| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/api/me/skin-analyses` | multipart: `image` và `consent=<CONSENT_VERSION>`. Ảnh bị yêu cầu chụp lại (`retake_photo`) không được lưu |
| GET | `/api/me/skin-analyses` | 20 lần phân tích gần nhất |
| GET | `/api/me/skin-analyses/<id>` | Chi tiết: vị trí, loại mụn, số lượng |
| GET | `/api/me/skin-analyses/<id>/image` | Ảnh, chỉ chủ tài khoản xem được |
| GET | `/skin-analysis/<id>` | Trang chi tiết; dữ liệu và ảnh vẫn lấy qua API kiểm tra chủ tài khoản |
| DELETE | `/api/me/skin-analyses/<id>` | Xóa kết quả và file ảnh (kèm gợi ý đã lưu tạm) |
| POST | `/api/me/skin-analyses/<id>/recommendations` | JSON `{"consent": "<RECOMMENDATION CONSENT_VERSION>"}`. Dịch vụ gợi ý cho lần phân tích này (xem mục bên dưới). 404 khi `SKIN_RECOMMENDATIONS_ENABLED` tắt |

### Kết quả theo tầng (dịch vụ AI mặc định, `engine = "tiered"`, từ 04/11/2026)

Dịch vụ AI mặc định (`api/server.py`, không cờ) **không chặn ảnh nào**: kết quả luôn là `ok`. Mỗi điểm trong `lesions` có `tier`:

| Tầng | Website hiển thị | `type` / `group` | `probability` | `reliable` |
| --- | --- | --- | --- | --- |
| `A` | Tên loại, ví dụ "Sẩn viêm"; khung màu theo loại | có / có | khả năng tên loại đúng | `true` |
| `B` | "Mụn viêm" hoặc "Mụn không viêm"; khung màu theo nhóm | `null` / có | khả năng nhóm đúng | `false` |
| `C` | "Nghi là mụn (chưa rõ loại)"; khung trắng nét đứt | `null` / `null` | `null` ("Chưa có") | `false` |

- **AI đoán** (từ 04/11/2026; bỏ hậu tố “chưa chắc” theo yêu cầu chủ dự án ngày 08/11/2026): điểm tầng B/C có thể kèm `guess_type` và `guess_probability`.
  - Đây là loại có khả năng cao nhất mà AI đưa ra, chỉ có ở những loại được phép theo luật chọn trên val.
  - Trang ghi "AI đoán: Sẩn viêm" với khung nét đứt và nhãn "Độ tin cậy thấp".
  - Đo trên dữ liệu kiểm tra, các dự đoán này chỉ đúng khoảng 61% (ảnh lâm sàng) và 53% (ảnh thường). Câu `statement` có nói điều này.
  - Dự đoán không phải `type`: không tính vào `type_counts`, không vào `highlights`, không dùng để gợi ý dịch vụ. `guess_counts` đếm riêng.
- Ảnh mờ, tối, mặt nhỏ, khác kiểu ảnh huấn luyện… tạo ra `reasons`, lấy từ `warnings` của AI. Trang hiện chúng thành banner "Lưu ý về ảnh". Ảnh vẫn được lưu và vẫn có kết quả.
- `statement` là câu độ chính xác đo được, lấy từ dịch vụ AI và hiện dưới kết quả. Đây là câu duy nhất được phép nói về độ chính xác.
- Chỉ tầng A là `reliable`, nên chỉ tầng A dùng cho `highlights` và cho gợi ý dịch vụ. Tầng B và C không bao giờ là bằng chứng để gợi ý.
- Loại, nhóm hoặc xác suất không hợp lệ thì điểm đó chỉ hiện vị trí, không bao giờ được nâng tầng.
- API có thêm các trường `engine`, `group_counts`, `location_only_count`, `group_labels`, `statement`.
- Kết quả cũ đã lưu theo định dạng legacy vẫn đọc như trước. Không đổi schema.

Trạng thái kết quả của định dạng legacy (`api/server.py --engine legacy [--demo]`):
- `ok`: có loại mụn cho các nốt AI chắc chắn.
- `location_only`: ảnh khác ảnh huấn luyện hoặc quá ít nốt, nên chỉ hiển thị vị trí.
- `retake_photo`: ảnh mờ, tối, mặt nhỏ…, kèm lý do bằng tiếng Việt.
- `demo`: dịch vụ AI chạy với `--demo`. Mọi nốt có top-1 hợp lệ đều có loại mụn, nốt chưa chắc được đánh dấu `low_confidence`. Trang kết quả hiển thị tối đa 8 điểm có điểm số cao nhất, không hiện banner thử nghiệm; trong lịch sử vẫn có nhãn "Thử nghiệm". Trạng thái và cờ tin cậy của API được giữ nguyên.

### Điểm "đủ tin cậy" và kết quả nổi bật

Mỗi điểm trong `lesions` có `id` theo thứ tự prediction gốc của AI (không đổi khi sắp xếp/lọc; số trên ảnh là `id`), `bbox` (null nếu tọa độ lỗi: vẫn liệt kê, không vẽ), `type/label/probability`, `low_confidence`, `reliable`, `alternatives`.

- `reliable = true` chỉ khi kết quả là `ok`, AI gắn `type_status = "confident"` (xác suất top-1 đã hiệu chỉnh ≥ ngưỡng của dịch vụ AI) và loại/xác suất hợp lệ (loại thuộc 5 loại đã biết, xác suất hữu hạn trong [0, 1]). Thiếu `type_status` thì coi là chưa chắc. Top-1 lỗi không bao giờ được thay bằng top-2.
- `highlights`: tối đa 3 loại có điểm `reliable`, xếp theo độ tin cậy cao nhất trong nhóm, rồi số điểm, rồi mã loại. `max_probability` là của điểm rõ nhất, không phải độ tin cậy chung của cả loại.
- Website không tự đặt ngưỡng 80%/90% và không hạ ngưỡng của dịch vụ AI. `highlights` trong API vẫn chỉ gồm nhóm đủ tin cậy. Giao diện dùng tối đa 8 điểm có điểm số cao nhất (`TOP_POINTS` trong `skin-analysis-view.js`), không yêu cầu điểm thuộc `highlights` và không đổi cờ `reliable` hay phần trăm thực tế.
- `detection_confidence` của detector không được hiển thị hay trộn vào xếp hạng độ tin cậy phân loại.

Trang kết quả: bên phải ảnh là tối đa 8 điểm sắp theo độ tin cậy giảm dần, kèm loại và phần trăm. Có ít hơn 8 điểm thì hiện đúng số điểm thực tế; điểm chưa có phần trăm ghi "Chưa có", không tạo thêm điểm hoặc điểm số. Chọn một thẻ để đối chiếu vị trí trên ảnh; khung nét đứt nghĩa là độ tin cậy thấp hoặc chưa xác định loại. "Xem chi tiết toàn bộ N điểm" mở trang `/skin-analysis/<id>` với mọi dòng ngay từ đầu, sắp cao → thấp, điểm chưa có độ tin cậy ở cuối. Trang chi tiết tải lại trực tiếp được, có nút quay về đúng kết quả nổi bật, checkbox hiện mọi vị trí và chọn từng dòng trên ảnh. Thông báo chụp lại ảnh, lỗi truy cập và câu tham khảo chuyên môn vẫn được giữ.

Theo yêu cầu ngày 24/10/2026, bỏ banner "Chế độ thử nghiệm", phần giải thích model huấn luyện trên ảnh chuyên dụng và thông báo trống "Chưa đủ độ tin cậy để xác định loại…". Câu giới thiệu dịch vụ khi `demo` giữ nội dung: "Dựa trên loại mụn AI phân loại ở chế độ thử nghiệm, chỉ để tham khảo. Hãy đặt lịch để chuyên viên tư vấn chính xác." (bỏ tiền tố "Gợi ý thử nghiệm:").

## Gợi ý dịch vụ bằng Gemini tự động (từ Dataset dịch vụ thực tế)

Từ 18/11/2026:
- **Loại bỏ roadmap map thủ công (`skin_service_map`)**: Gemini đọc trực tiếp toàn bộ danh mục dịch vụ `active` từ cơ sở dữ liệu và tự động phân tích ngữ nghĩa (semantic matching) đối chiếu với các vùng da cần chăm sóc (điểm sưng viêm, điểm bít tắc, vùng chữ T/U).
- **Tự động gợi ý không cần nút đồng ý**: Sau khi AI soi da phân tích xong, hệ thống tự động gọi Gemini lấy gợi ý và hiển thị 3 liệu trình tối ưu nhất ngay trong trang soi da.
- **Đồng bộ gợi ý sang trang Dịch vụ (`/services`)**: Kết quả gợi ý được lưu trong `localStorage['binspa_skin_recommendations']`. Khi khách chuyển sang trang dịch vụ, hệ thống hiển thị banner "Gợi ý dành riêng cho bạn sau lần soi da" và gắn huy hiệu *"Phù hợp với da bạn"* lên đúng các thẻ dịch vụ tương ứng.
- **Hồ sơ soi da & Ảnh cho Nhân viên**: Nhân viên lễ tân/quản lý có thể xem lại toàn bộ lịch sử soi da kèm ảnh chụp khuôn mặt có thể phóng to (zoom preview) ngay tại tab "Hồ sơ soi da & Ảnh" trong chi tiết Khách hàng của Cổng quản lý.
- **Hỗ trợ mở rộng tương lai**: Thiết kế sẵn sàng bổ sung phân tích nám (melasma) và sẹo (scars) vào cấu trúc dữ liệu `findings` mà không làm gãy luồng gợi ý.

### Kiểm tra giao diện kết quả ngày 24/10/2026

- `node --test tests/skin-analysis-view.test.cjs`: **5 passed** (xếp hạng, không đổi cờ/điểm số, ít điểm, thiếu điểm số, đầy đủ danh sách, escape HTML).
- `python -m pytest tests/test_skin_analysis.py -q --disable-warnings --tb=short`: **32 passed**, gồm quyền chủ tài khoản và trang chi tiết không nhúng dữ liệu riêng tư.
- `tests/skin-results.playwright.js` trên SQLite/ảnh tổng hợp riêng: 3 nhóm luồng đạt; upload thật qua form, kết quả demo, đủ 128 dòng chi tiết, tải lại/quay về, mobile 390/360px không tràn ngang, ít/không điểm, thiếu điểm số, chụp lại và lỗi không tìm thấy. Không page error/request failure; HTTP 404 là tình huống cố ý giả lập.
- Bằng chứng: `output/skin-results-2026-10-24/`. Không thay schema, cấu hình AI hay dữ liệu khách thật.

### Giữ gợi ý dịch vụ khi quay lại từ trang chi tiết

Lỗi cũ: chuyển sang trang chi tiết rồi mở lại trang kết quả làm biến `recConsent` khởi tạo lại thành `false`; phần dịch vụ đã có bị thay bằng bước đồng ý. Nút Back cũng có thể mở lại URL chưa chứa ID phân tích hoặc ảnh blob đã bị thu hồi.

- `app/static/js/customers/skin-analysis.js`: nhớ bản hiển thị gợi ý gần nhất trong `sessionStorage` tối đa 30 phút, gắn đúng chủ tài khoản, ID phân tích và phiên bản thông báo đồng ý. Không lưu ảnh/token; chỉ khôi phục sau khi API xác minh quyền xem kết quả. Bản nhớ chỉ khôi phục các thẻ dịch vụ, không khôi phục sự đồng ý gửi thêm dữ liệu. Xóa bản nhớ khi xóa phân tích.
- URL kết quả giữ `?analysis=<id>`; Back/Forward mở lại đúng phân tích. Khi trình duyệt phục hồi một document từ cache, kiểm tra quyền xem lại trước khi hiển thị kết quả và giữ ảnh blob dùng được.
- `app/templates/customer/skin_analysis.html`: tăng version script lên `3.1` để tránh cache mã cũ.
- `tests/skin-results.playwright.js`: thêm kiểm tra nút quay lại, Back/Forward, tải lại và phục hồi document đều giữ nguyên gợi ý, **không thêm request gợi ý**. Kiểm tra bản nhớ khác tài khoản/phân tích, hết hạn, sai phiên bản, và API từ chối truy cập không được khôi phục. Tổng **5 nhóm luồng trình duyệt đạt**, không page error/request failure; console chỉ có 404 cố ý giả lập. Kiểm tra JS syntax/diff đạt; 5 test hàm hiển thị vẫn đạt.
- Bằng chứng bổ sung: `output/skin-results-2026-10-24/browser-return.log`, `recommendations-after-return.png`. Kiểm tra bằng dữ liệu SQLite/ảnh tổng hợp riêng.
- Gửi sang Gemini: mã/tên loại, số điểm đủ tin cậy, độ tin cậy cao nhất mỗi loại, và tên/mô tả/danh mục/loại được phép của dịch vụ ứng viên. **Không gửi** ảnh, bbox, tên, SĐT, email, token, đường dẫn ảnh, giá.
- Kiểm tra output: JSON đúng dạng; chỉ ID trong danh sách ứng viên, bỏ trùng; `matched_type_codes` phải thuộc loại được duyệt của dịch vụ đó và có bằng chứng; lý do/tóm tắt có câu chẩn đoán, thuốc, hứa chữa khỏi, giá/ưu đãi, link hoặc ký tự HTML thì thay bằng câu trung tính. Giá, thời lượng, link (`/services/<madv>`, `/appointments/create?service=<madv>`) luôn lấy từ database.
- Đồng ý: khách bấm "Đồng ý và xem gợi ý" trên trang; request gửi `consent` = `CONSENT_VERSION` của `skin_recommendation_service.py`. Từ chối vẫn xem kết quả soi da. Lựa chọn chỉ nhớ trong lần mở trang đó và **không lưu vào database** (lưu bền cần thêm cột/bảng, phải duyệt riêng). Đổi nội dung thông báo thì tăng phiên bản này.
- Chống trùng/chi phí: một request đang chạy cho mỗi lần phân tích (409), tối đa 10 lần gọi Gemini / 10 phút / khách (429), cache 30 phút theo lần phân tích + phiên bản danh mục ứng viên + phiên bản prompt; xóa lần phân tích thì xóa cache. Các giới hạn này nằm trong bộ nhớ **từng tiến trình**: chạy nhiều worker thì mỗi worker có giới hạn và cache riêng.
- Trước khi bật cho khách thật: spa cần duyệt map dịch vụ (DB, hoặc `SKIN_SERVICE_MAP` dự phòng) và nội dung thông báo gửi dữ liệu tới Google Gemini.

## Chế độ cũ (legacy / demo), giữ để quay lại

Bản theo tầng ở bước 1 là bản đã nghiệm thu (BinSpa_AI P11, 04/11/2026). Muốn quay lại bản cũ, chạy dịch vụ AI với:
```powershell
cd E:\Project\BinSpa_AI
.\venv\Scripts\python.exe api\server.py --port 8008 --engine legacy --demo
```
Website không cần cấu hình thêm. Ở chế độ `demo` này, trên ảnh khác nguồn huấn luyện loại mụn chỉ đúng khoảng 21–28%. Chỉ dùng chế độ này để trình diễn, không dùng để tư vấn khách thật.

## Dữ liệu và quyền riêng tư

- **Không phân tích, không lưu** nếu khách chưa tick đồng ý. Phiên bản điều khoản đồng ý (`CONSENT_VERSION` trong `app/services/skin_analysis_service.py`) được lưu cùng mỗi lần phân tích. Khi đổi nội dung điều khoản thì tăng phiên bản này.
- Ảnh lưu ở `uploads/skin/<makh>/` (đã nằm trong `.gitignore`), không có đường dẫn công khai, chỉ chủ tài khoản tải được qua API.
- Ảnh được xoay đúng chiều theo EXIF, rồi mã hóa lại thành JPEG. Chính file JPEG này vừa được gửi sang AI vừa được lưu, nên tọa độ các khung khớp với ảnh đã lưu.
- Dịch vụ AI không lưu ảnh.

## Giới hạn hiện tại của model

Bản theo tầng (`hyb_d1`) được train thêm trên ảnh điện thoại. Kết quả nghiệm thu (`E:\Project\BinSpa_AI\reports\selfie_v1\final_evaluation\MODEL_CARD.md`):
- Tên loại được hiển thị đúng 91,9% trên ảnh lâm sàng có nhãn bác sĩ và 83,5% trên ảnh thường có nhãn chưa xác minh.
- Nhưng AI bỏ sót khoảng 60% nốt. Chỉ một phần nốt có tên loại; mụn đầu trắng và đầu đen hiếm khi được gọi tên.
- Ảnh rất xấu (mờ, nén và tối cùng lúc) làm tên loại kém đúng hẳn.
- Chưa kiểm định trên selfie có nhãn chuyên gia.

Đây là giới hạn đã đo được của model, không phải lỗi website. Kết quả chỉ mang tính tham khảo chăm sóc da, không phải chẩn đoán.

Website thu nhỏ ảnh còn tối đa 3000 px và mã hóa lại JPEG trước khi gửi. Vì vậy cùng một ảnh, kết quả trên website có thể khác chút ít so với trang thử `http://127.0.0.1:8008`.

## Kiểm thử

```powershell
.\venv\Scripts\python.exe -m pytest tests/test_skin_service_map.py tests/test_skin_analysis.py tests/test_recommendations.py -q
node --test tests/skin-analysis-view.test.cjs
```

Các test giả lập dịch vụ AI và Gemini, nên không cần GPU hay khóa API.

Kiểm tra trang duyệt map với SQLite tạm và Gemini giả (chỉ bind loopback):

```powershell
.\venv\Scripts\python.exe tests\skin_service_map_preview.py --port 5079
# Ở terminal khác:
playwright-cli -s=skin-map open http://127.0.0.1:5079/__preview/login
playwright-cli -s=skin-map run-code --filename tests/skin-service-map.playwright.js
playwright-cli -s=skin-map eval 'localStorage.skin_map_qa'
```

Kịch bản kiểm tra đề xuất không tự lưu, sửa checkbox, xác nhận số lượng, duyệt rồi reload, lưu rỗng quay về `.env`, escape dữ liệu HTML, giao diện desktop/mobile và lỗi console/request. Ảnh chụp lưu trong `.playwright-cli/skin-map-desktop.png` và `skin-map-mobile.png`. Route đăng nhập preview không được đăng ký trong ứng dụng thật.

Xem giao diện với dữ liệu giả (SQLite tạm, AI và Gemini giả, ảnh tổng hợp):
```powershell
.\venv\Scripts\python.exe tests\skin_analysis_preview.py --port 5078
# Mở http://127.0.0.1:5078/__preview/session?customer=1
# Đổi kịch bản: /__preview/mode?ai=ok|many|location_only|demo|empty|retake|tiered|real&gemini=ok|fail|none
# tiered: AI giả theo tầng; real: gửi ảnh tới dịch vụ AI thật ở AI_SKIN_URL (mặc định http://127.0.0.1:8008)
```
