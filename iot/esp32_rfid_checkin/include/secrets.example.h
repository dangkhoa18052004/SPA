// Sao chép file này thành include/secrets.h rồi điền giá trị thật.
// include/secrets.h đã nằm trong .gitignore — KHÔNG commit Wi-Fi password hoặc khóa thiết bị.
#pragma once

#define WIFI_SSID "YOUR_WIFI"
#define WIFI_PASSWORD "YOUR_PASSWORD"

// Địa chỉ Flask, không có dấu "/" ở cuối.
//  - Chạy local: IP LAN của máy chạy Flask, ví dụ "http://192.168.1.10:5000" (Flask phải nghe 0.0.0.0).
//  - Production: "https://binspa.id.vn"
#define API_BASE_URL "http://YOUR_SERVER:5000"

// Phải khớp một mục trong biến môi trường IOT_DEVICE_KEYS của backend: DEVICE_ID=DEVICE_API_KEY
#define DEVICE_ID "BINSPA_FRONTDESK_01"
#define DEVICE_API_KEY "YOUR_DEVICE_KEY"

// Tùy chọn cho HTTPS: chứng chỉ CA gốc (PEM) của máy chủ để xác thực TLS.
// Nếu bỏ trống khi dùng https://, firmware vẫn mã hóa nhưng KHÔNG xác thực chứng chỉ (chỉ nên dùng khi thử nghiệm).
// #define API_ROOT_CA "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n"
