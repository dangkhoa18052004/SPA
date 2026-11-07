// Cấu hình phần cứng và thời gian (không chứa bí mật).
#pragma once

// RC522 <-> ESP32 (VSPI)
#define PIN_RFID_SS   5
#define PIN_RFID_SCK  18
#define PIN_RFID_MOSI 23
#define PIN_RFID_MISO 19
#define PIN_RFID_RST  22

#define SERIAL_BAUD 115200

// Đọc thẻ
#define RFID_POLL_INTERVAL_MS     50      // tần suất hỏi RC522
#define SAME_CARD_COOLDOWN_MS     3000    // cùng UID chỉ gửi lại khi đã rời đầu đọc >= 3 giây
#define RC522_HEALTH_INTERVAL_MS  30000   // kiểm tra RC522 còn phản hồi, tự khởi tạo lại nếu treo
#define RC522_RETRY_WHEN_DOWN_MS  2000    // khi RC522 mất kết nối: thử khởi tạo lại mỗi 2 giây

// Wi-Fi
#define WIFI_CONNECT_TIMEOUT_MS   15000   // chờ tối đa khi khởi động, không treo vô hạn
#define WIFI_RETRY_INTERVAL_MS    10000   // khoảng cách giữa các lần tự kết nối lại

// API
#define HTTP_CONNECT_TIMEOUT_MS   4000
#define HTTP_TIMEOUT_MS           6000
#define API_MAX_ATTEMPTS          3       // 1 lần gửi + tối đa 2 lần thử lại (chỉ khi lỗi mạng/5xx)
#define API_RETRY_BASE_MS         1000    // chờ 1s, 2s giữa các lần thử lại (không dùng delay)
#define MAX_RESPONSE_BYTES        4096
