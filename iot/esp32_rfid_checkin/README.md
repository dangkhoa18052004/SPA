# BinSpa RFID Check-in — ESP32 + RC522

Firmware cho đầu đọc thẻ tại quầy lễ tân. Khách chạm thẻ/móc khóa RFID → ESP32 đọc UID → gửi lên
Flask API (`POST /api/iot/checkin`) → backend tìm lịch hẹn phù hợp nhất của khách và check-in
(`pending/confirmed → in_progress`, đúng nghiệp vụ nút "Check-in" sẵn có trong trang quản trị).

Toàn bộ build, upload, Serial Monitor dùng **VS Code + PlatformIO**. Không cần Arduino IDE.

---

## 1. Phần cứng

| Thiết bị | Ghi chú |
|---|---|
| ESP32 DevKit (ESP32-WROOM-32) | USB-UART CP2102, máy test nhận ở **COM8** |
| RC522 RFID 13.56 MHz | Cấp nguồn **3.3V** (không dùng 5V) |
| Thẻ/móc khóa RFID 13.56 MHz (MIFARE) | UID 4 byte, ví dụ `FB:6E:4E:06` |

### Sơ đồ dây

```text
RC522        ESP32

SDA   ->     GPIO 5
SCK   ->     GPIO 18
MOSI  ->     GPIO 23
MISO  ->     GPIO 19
RST   ->     GPIO 22
GND   ->     GND
3.3V  ->     3V3
IRQ   ->     không nối
```

Chân được khai báo trong `include/config.h`.

---

## 2. Cài PlatformIO

1. Cài **Visual Studio Code**.
2. Extensions → tìm **PlatformIO IDE** → Install. Khởi động lại VS Code.
3. (Windows) Nếu không thấy COM8: cài driver **CP210x USB to UART** của Silicon Labs.
4. `File → Open Folder…` → mở thư mục **`iot/esp32_rfid_checkin`** (thư mục chứa `platformio.ini`),
   không mở thư mục gốc repo, để PlatformIO nhận project.

> Có thể dùng PlatformIO Core CLI: `pip install platformio`. Trên Windows, extension cài sẵn tại
> `%USERPROFILE%\.platformio\penv\Scripts\pio.exe`.

Lần build đầu tiên PlatformIO tự tải toolchain ESP32 và các thư viện trong `lib_deps`
(`miguelbalboa/MFRC522`, `bblanchon/ArduinoJson`). WiFi/HTTPClient có sẵn trong ESP32 Arduino core.

---

## 3. Cấu hình Wi-Fi, API URL, Device Key

```bash
cd iot/esp32_rfid_checkin
cp include/secrets.example.h include/secrets.h     # Windows: copy include\secrets.example.h include\secrets.h
```

Sửa `include/secrets.h`:

```cpp
#define WIFI_SSID "TenWifi"
#define WIFI_PASSWORD "MatKhauWifi"
#define API_BASE_URL "http://192.168.1.10:5000"   // IP LAN của máy chạy Flask, không có "/" cuối
#define DEVICE_ID "BINSPA_FRONTDESK_01"
#define DEVICE_API_KEY "<khóa thiết bị>"
```

- `include/secrets.h` nằm trong `.gitignore`, **không bao giờ commit**.
- Chưa có `secrets.h` thì firmware vẫn build và chạy ở **chế độ chỉ test RFID**: chỉ in UID, không gửi gì.
- ESP32 chỉ hỗ trợ Wi-Fi **2.4 GHz**.
- Dùng `https://` (production): thêm `API_ROOT_CA` (PEM) để xác thực chứng chỉ. Nếu không thêm, kết nối
  vẫn mã hóa nhưng không kiểm tra chứng chỉ (Serial Monitor có cảnh báo).

### Phía backend (`.env` của Flask)

```env
# Tạo khóa: python -c "import secrets;print(secrets.token_urlsafe(32))"
IOT_DEVICE_KEYS=BINSPA_FRONTDESK_01=<khóa thiết bị>
RFID_CHECKIN_BEFORE_MINUTES=30
RFID_CHECKIN_AFTER_MINUTES=30
RFID_ENROLL_TIMEOUT_SECONDS=60
```

- Mỗi đầu đọc một khóa riêng: `ID1=khoa1,ID2=khoa2`. Khóa tối thiểu 16 ký tự.
- `IOT_DEVICE_KEYS` để trống thì `/api/iot/*` trả `503 iot_disabled`.
- Nên để `RFID_CHECKIN_AFTER_MINUTES` ≤ `NO_SHOW_GRACE_MINUTES` (30), vì worker tự hủy lịch khách không đến.
- Chạy migration: `flask db upgrade` (thêm bảng `customer_rfid_card`, `rfid_enrollment`; chỉ thêm, không xóa dữ liệu).
- Chạy Flask nghe trên LAN: `python run.py` (nghe `0.0.0.0:5000`). Mở cổng 5000 trên Windows Firewall
  (mạng Private) để ESP32 kết nối được.

---

## 4. Build — Upload — Monitor

Trong VS Code dùng thanh PlatformIO ở dưới cùng (✓ Build, → Upload, 🔌 Serial Monitor), panel
*Project Tasks*, hoặc CLI:

```bash
cd iot/esp32_rfid_checkin
pio run                                  # Build
pio run -t upload                        # Upload (tự dò cổng)
pio run -t upload --upload-port COM8     # Upload chỉ định COM8
pio device monitor -b 115200             # Serial Monitor (Ctrl+C để thoát)
pio device monitor -p COM8 -b 115200
```

Có thể bỏ dấu `;` ở `upload_port = COM8` / `monitor_port = COM8` trong `platformio.ini` nếu máy có nhiều cổng.
**Đóng Serial Monitor trước khi upload** (mỗi lúc chỉ một chương trình mở được cổng COM).
Nếu upload đứng ở `Connecting....`, giữ nút **BOOT** trên ESP32 cho đến khi bắt đầu ghi.

### Log mong đợi

```text
=================================
BINSPA RFID CHECK-IN
=================================

Initializing RC522...
RC522 OK (firmware 0x92)

Device: BINSPA_FRONTDESK_01
API: http://192.168.1.10:5000
Connecting WiFi...
SSID: TenWifi
.....
WiFi connected
IP: 192.168.1.50
Checking API...
API OK, device authorized

Ready.
Please scan card.

RFID detected
UID: FB:6E:4E:06
Sending to API...
HTTP 200
CHECK-IN SUCCESS
Customer: Nguyen Van A
Appointment: #15 2026-11-04T10:00
Message: Check-in thành công
```

---

## 5. Hành vi firmware

| Nội dung | Cách xử lý |
|---|---|
| UID | Định dạng HEX in hoa, cách nhau bởi `:` (`FB:6E:4E:06`); backend chuẩn hóa lại lần nữa |
| Chống spam | Cùng UID không gửi lại khi thẻ còn nằm trên đầu đọc hoặc chưa rời đầu đọc đủ 3 giây. Thẻ khác được gửi ngay |
| Wi-Fi | Khởi động chờ tối đa 15 giây (không treo vô hạn); sau đó tự kết nối lại mỗi 10 giây, log `WiFi lost/reconnecting/connected` |
| HTTP | Timeout kết nối 4 giây, timeout phản hồi 6 giây, phản hồi giới hạn 4 KB |
| Retry | Tối đa 3 lần gửi (chờ 1 giây rồi 2 giây bằng `millis()`, không dùng `delay`), chỉ khi lỗi mạng/timeout/5xx. Lỗi 4xx (unauthorized, no_appointment…) không gửi lại. Gửi lại an toàn vì backend idempotent |
| JSON | Phản hồi sai hoặc không phải JSON → in `Invalid JSON response`, không crash |
| RC522 | Mỗi 30 giây kiểm tra thanh ghi VersionReg, tự khởi tạo lại nếu module bị treo |
| Vòng lặp | Không có `delay()` dài; Wi-Fi, đọc thẻ, retry đều chạy theo `millis()` |

---

## 6. API

### `POST /api/iot/checkin`

Header `X-Device-Key: <khóa>`; body:

```json
{ "uid": "FB:6E:4E:06", "device_id": "BINSPA_FRONTDESK_01" }
```

| HTTP | `status` | Ý nghĩa |
|---|---|---|
| 200 | `checked_in` | Check-in thành công (lịch → `in_progress`) |
| 200 | `already_checked_in` | Đã check-in trước đó, không ghi thêm gì |
| 200 | `card_assigned` | Nhân viên đang chờ gán thẻ → thẻ này vừa được gán cho khách |
| 400 | `validation_error` / `invalid_uid` | Body sai / UID sai định dạng |
| 401 | `device_unauthorized` | Thiếu hoặc sai khóa, hoặc khóa của thiết bị khác |
| 403 | `card_inactive` | Thẻ đang khóa, đã báo mất hoặc đã gỡ |
| 404 | `card_not_registered` / `customer_not_found` / `no_appointment` | — |
| 409 | `too_early` / `too_late` / `appointment_cancelled` / `appointment_completed` / `card_in_use` | — |
| 500 | `server_error` | — |
| 503 | `iot_disabled` | Server chưa cấu hình `IOT_DEVICE_KEYS` |

### `GET /api/iot/ping`

Header `X-Device-Id`, `X-Device-Key`. Firmware gọi khi khởi động để kiểm tra kết nối và khóa.

### Test bằng curl (không cần ESP32)

```bash
curl -i -X POST http://127.0.0.1:5000/api/iot/checkin \
  -H "Content-Type: application/json" -H "X-Device-Key: <khóa thiết bị>" \
  -d '{"uid":"fb:6e:4e:06","device_id":"BINSPA_FRONTDESK_01"}'
```

---

## 7. Gán thẻ cho khách (trang quản trị)

Trang quản trị → **Khách hàng** → **Hồ sơ** → tab **Thẻ RFID** (vai trò admin, manager, lễ tân):

1. Bấm **Gán thẻ** (hoặc **Đổi thẻ**). Hộp thoại hiện "Mời khách đặt thẻ lên đầu đọc" và đếm ngược 60 giây.
2. Khách chạm thẻ vào đầu đọc → Serial Monitor in `CARD ASSIGNED`, hộp thoại tự đóng và hiện UID.
3. **Khóa thẻ / Mở khóa** (tạm thời), **Báo mất**, **Gỡ thẻ** (vĩnh viễn; lịch sử thẻ vẫn được giữ).
4. Không quét được: mở **Nhập UID thủ công** rồi gõ UID.

Trong lúc đang chờ gán thẻ, lần chạm kế tiếp trên đầu đọc đó dùng **để gán thẻ, không check-in**.
Đóng hộp thoại là hủy yêu cầu chờ gán.

---

## 8. Checklist test phần cứng

| # | Test | Cách làm | Kết quả mong đợi |
|---|---|---|---|
| 1 | Build | `pio run` | `SUCCESS` |
| 2 | Upload | `pio run -t upload --upload-port COM8` | `Hard resetting via RTS pin...` |
| 3 | Monitor | `pio device monitor -p COM8 -b 115200` | Thấy banner |
| 4 | RC522 | Chạm thẻ (chưa cần secrets.h) | `UID: FB:6E:4E:06` |
| 5 | Wi-Fi | Cấu hình secrets.h | `WiFi connected` + IP |
| 6 | Wi-Fi reconnect | Tắt rồi bật lại router/hotspot | `WiFi lost. Reconnecting...` → `WiFi connected` |
| 7 | API thành công | Khách có lịch trong khoảng ±30 phút | `CHECK-IN SUCCESS` |
| 8 | Unauthorized | Đặt `DEVICE_API_KEY` sai | Khi khởi động in `DEVICE UNAUTHORIZED`; khi chạm thẻ in `Reason: device_unauthorized` |
| 9 | Timeout | Tắt Flask hoặc đặt sai IP | `API connection failed` + 2 lần retry → `Reason: API connection failed` |
| 10 | no_appointment | Khách không có lịch hôm nay | `Reason: no_appointment` |
| 11 | Giữ thẻ | Để thẻ nằm trên đầu đọc 10 giây | Chỉ **1** request |
| 12 | Thẻ khác | Chạm thẻ A rồi thẻ B ngay sau đó | B được gửi ngay |

## 9. End-to-end với UID `FB:6E:4E:06`

1. `flask db upgrade`; đặt `IOT_DEVICE_KEYS` trong `.env`; chạy `python run.py`.
2. Trang quản trị → Khách hàng → khách test → Thẻ RFID → **Gán thẻ** → chạm thẻ → `CARD ASSIGNED`.
3. Tạo lịch cho khách đó **hôm nay**, giờ hẹn trong khoảng từ bây giờ đến 30 phút nữa (trạng thái Chờ xác nhận/Đã xác nhận).
4. Chạm thẻ → `CHECK-IN SUCCESS`, `Appointment: #...`.
5. Trang quản trị → **Lịch hẹn**: lịch hiển thị **Đang thực hiện**, ghi chú `[Check-in HH:MM dd/mm/yyyy bởi thẻ RFID BINSPA_FRONTDESK_01]`.
6. Nhấc thẻ ra quá 3 giây rồi chạm lại → `ALREADY CHECKED IN`, lịch không thay đổi.

---

## 10. Xử lý sự cố

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| `RC522 NOT FOUND (0x00)` hoặc `(0xFF)` | Kiểm tra dây (nhất là SDA→5, RST→22), nguồn 3.3V, GND; dùng dây cắm ngắn |
| Chạm thẻ không thấy UID | Thẻ không phải 13.56 MHz (thẻ 125 kHz không đọc được); để thẻ cách đầu đọc 1–3 cm |
| Upload lỗi `could not open port 'COM8'` | Serial Monitor/chương trình khác đang giữ cổng → đóng lại; kiểm tra Device Manager có COM8 |
| Upload đứng ở `Connecting...` | Giữ nút BOOT khi upload; dùng cáp USB có truyền dữ liệu (không phải cáp chỉ sạc) |
| Monitor ra ký tự rác | Sai baud, phải là 115200 (`monitor_speed`) |
| `WiFi not connected yet (timeout)` | Sai SSID/mật khẩu, hoặc mạng chỉ có 5 GHz |
| `API connection failed (connection refused)` | Sai IP/cổng, Flask không nghe `0.0.0.0`, hoặc Windows Firewall chặn cổng 5000 |
| `DEVICE UNAUTHORIZED` | `DEVICE_ID`/`DEVICE_API_KEY` không khớp `IOT_DEVICE_KEYS`; khởi động lại Flask sau khi sửa `.env` |
| `IoT disabled on server` | `IOT_DEVICE_KEYS` trống hoặc khóa ngắn hơn 16 ký tự |
| `Reason: card_not_registered` | Thẻ chưa được gán → gán thẻ trong hồ sơ khách |
| `Reason: too_early` / `too_late` | Ngoài khung ±30 phút quanh giờ hẹn (chỉnh `RFID_CHECKIN_*_MINUTES`) |
| `flask db upgrade` chạy xong nhưng không tạo bảng (Windows) | Console lỗi mã hóa tiếng Việt nên Flask CLI thoát im lặng. Chạy: `set PYTHONUTF8=1` (PowerShell: `$env:PYTHONUTF8=1`) rồi chạy lại `flask --app run.py db upgrade` |
| Lỗi `fatal error: secrets.h` | Không xảy ra: thiếu file thì firmware tự chạy chế độ chỉ test RFID |
