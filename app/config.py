import os
from datetime import timedelta
from dotenv import load_dotenv

# Chỉ tải file .env khi ứng dụng chạy local
load_dotenv() 

# Không cung cấp credential mặc định trong source. Môi trường chạy phải cấu hình
# DATABASE_URL; test có thể override SQLALCHEMY_DATABASE_URI ở application factory.
DATABASE_URL = os.getenv("DATABASE_URL")

# Điều chỉnh tiền tố URL cho SQLAlchemy
# Nếu đang ở môi trường Production (Render), Render cung cấp postgres://
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)


def _is_truthy(value):
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def validate_production_config(config):
    """Fail fast when production is missing security-critical settings."""
    if config.get('STAFF_SECURITY_ENABLED'):
        from cryptography.fernet import Fernet
        try:
            Fernet(str(config.get('STAFF_MFA_ENCRYPTION_KEY') or '').encode())
        except (ValueError, TypeError):
            raise RuntimeError('STAFF_MFA_ENCRYPTION_KEY phải là khóa Fernet hợp lệ khi bật bảo mật nhân viên.')
    is_production = (
        str(config.get("APP_ENV", "")).lower() == "production"
        or _is_truthy(config.get("RENDER"))
    )
    if not is_production:
        return

    required = {
        "DATABASE_URL": config.get("SQLALCHEMY_DATABASE_URI"),
        "SECRET_KEY": config.get("SECRET_KEY"),
        "JWT_SECRET_KEY": config.get("JWT_SECRET_KEY"),
        "SEPAY_API_KEY": config.get("SEPAY_API_KEY"),
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            "Thiếu cấu hình bảo mật bắt buộc cho production: "
            + ", ".join(sorted(missing))
        )

class Config:
    STAFF_SECURITY_ENABLED = _is_truthy(os.getenv('STAFF_SECURITY_ENABLED', 'false'))
    STAFF_MFA_ENCRYPTION_KEY = os.getenv('STAFF_MFA_ENCRYPTION_KEY', '')
    AI_CHAT_JOBS_ENABLED = _is_truthy(os.getenv('AI_CHAT_JOBS_ENABLED', 'false'))
    ATTENDANCE_ENABLED = _is_truthy(os.getenv('ATTENDANCE_ENABLED', 'false'))
    ATTENDANCE_SIMPLE_MODE = _is_truthy(os.getenv('ATTENDANCE_SIMPLE_MODE', 'false'))
    ATTENDANCE_BRANCH_ID = int(os.getenv('ATTENDANCE_BRANCH_ID', '0'))
    PAYROLL_V2_ENABLED = _is_truthy(os.getenv('PAYROLL_V2_ENABLED', 'false'))
    EMPLOYEE_PORTAL_ENABLED = _is_truthy(os.getenv('EMPLOYEE_PORTAL_ENABLED', 'false'))
    BUSINESS_PORTAL_ENABLED = _is_truthy(os.getenv('BUSINESS_PORTAL_ENABLED', 'false'))
    # Lịch hẹn và khách hàng trên khung quản trị React (cần BUSINESS_PORTAL_ENABLED).
    ADMIN_BOOKING_REACT_ENABLED = _is_truthy(os.getenv('ADMIN_BOOKING_REACT_ENABLED', 'false'))
    # Hóa đơn và bán gói tại quầy trên khung quản trị React (cần BUSINESS_PORTAL_ENABLED).
    ADMIN_BILLING_REACT_ENABLED = _is_truthy(os.getenv('ADMIN_BILLING_REACT_ENABLED', 'false'))
    # Dịch vụ, gói dịch vụ và liệu trình khách trên khung quản trị React (cần BUSINESS_PORTAL_ENABLED).
    ADMIN_CATALOG_REACT_ENABLED = _is_truthy(os.getenv('ADMIN_CATALOG_REACT_ENABLED', 'false'))
    # Nhân viên, chức vụ, ca làm, đăng ký/duyệt ca, lịch cá nhân và lịch sử lương cũ trên khung React.
    ADMIN_PEOPLE_REACT_ENABLED = _is_truthy(os.getenv('ADMIN_PEOPLE_REACT_ENABLED', 'false'))
    ADMIN_CARE_REACT_ENABLED = _is_truthy(os.getenv('ADMIN_CARE_REACT_ENABLED', 'false'))
    CUSTOMER_BOOKING_REACT_ENABLED = _is_truthy(os.getenv('CUSTOMER_BOOKING_REACT_ENABLED', 'false'))
    CUSTOMER_PUBLIC_UI_ENABLED = _is_truthy(os.getenv('CUSTOMER_PUBLIC_UI_ENABLED', 'false'))
    CUSTOMER_ACCOUNT_REACT_ENABLED = _is_truthy(os.getenv('CUSTOMER_ACCOUNT_REACT_ENABLED', 'false'))
    CRM_ENABLED = _is_truthy(os.getenv('CRM_ENABLED', 'false'))
    CUSTOMER_CONSENT_ENABLED = _is_truthy(os.getenv('CUSTOMER_CONSENT_ENABLED', 'false'))
    PERSONALIZATION_ENABLED = _is_truthy(os.getenv('PERSONALIZATION_ENABLED', 'true'))
    RECOMMENDATION_METRICS_ENABLED = _is_truthy(os.getenv('RECOMMENDATION_METRICS_ENABLED', 'false'))
    BI_REPORTS_ENABLED = _is_truthy(os.getenv('BI_REPORTS_ENABLED', 'false'))
    OBSERVABILITY_ENABLED = _is_truthy(os.getenv('OBSERVABILITY_ENABLED', 'false'))
    AUTH_RATE_LIMIT_ENABLED = _is_truthy(os.getenv('AUTH_RATE_LIMIT_ENABLED', 'false'))
    # Only set this behind a known, trusted proxy; never trust arbitrary X-Forwarded-*.
    TRUSTED_PROXY_HOPS = int(os.getenv('TRUSTED_PROXY_HOPS', '0'))
    PAYROLL_V2_CUTOVER_DATE = os.getenv('PAYROLL_V2_CUTOVER_DATE', '')
    # Sử dụng biến đã được kiểm tra và điều chỉnh tiền tố
    SQLALCHEMY_DATABASE_URI = DATABASE_URL 
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    APP_ENV = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "development"))
    RENDER = os.getenv("RENDER")
    SECRET_KEY = os.getenv("SECRET_KEY")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=1)
    # Flask session acts as the long-lived, HTTP-only login session. The
    # frontend can use it to obtain a new short-lived JWT without asking the
    # customer to sign in again.
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Mail (SMTP)
    MAIL_SERVER = os.getenv("MAIL_SERVER")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "True") == "True"
    MAIL_FROM = os.getenv("MAIL_FROM")

    # Twilio (Chỉ bao gồm các biến bạn đã định nghĩa)
    TWILIO_SID = os.getenv("TWILIO_SID")
    TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
    TWILIO_FROM = os.getenv("TWILIO_FROM")
    
    # MoMo
    MOMO_PARTNER_CODE_SANDBOX = os.getenv("MOMO_PARTNER_CODE_SANDBOX")
    MOMO_ACCESS_KEY_SANDBOX = os.getenv("MOMO_ACCESS_KEY_SANDBOX")
    MOMO_SECRET_KEY_SANDBOX = os.getenv("MOMO_SECRET_KEY_SANDBOX")
    MOMO_API_ENDPOINT_SANDBOX = os.getenv("MOMO_API_ENDPOINT_SANDBOX")
    YOUR_REDIRECT_URL = os.getenv("YOUR_REDIRECT_URL")
    YOUR_IPN_URL = os.getenv("YOUR_IPN_URL") 
    YOUR_BASE_DOMAIN = os.getenv("YOUR_BASE_DOMAIN", "http://127.0.0.1:5000")
    PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "https://binspa.id.vn")
    # Số phút sau giờ hẹn mà khách chưa đến thì notification-worker tự hủy lịch.
    NO_SHOW_GRACE_MINUTES = int(os.getenv("NO_SHOW_GRACE_MINUTES", "30"))
    # Check-in bằng thẻ RFID (ESP32 + RC522). Mỗi đầu đọc có khóa riêng: "DEVICE_ID=khóa,DEVICE_2=khóa".
    # Để trống = tắt API thiết bị. Khóa phải dài tối thiểu 16 ký tự; không bao giờ commit khóa thật.
    IOT_DEVICE_KEYS = os.getenv("IOT_DEVICE_KEYS", "")
    # Khách được quét thẻ từ X phút trước đến Y phút sau giờ hẹn.
    RFID_CHECKIN_BEFORE_MINUTES = int(os.getenv("RFID_CHECKIN_BEFORE_MINUTES", "30"))
    RFID_CHECKIN_AFTER_MINUTES = int(os.getenv("RFID_CHECKIN_AFTER_MINUTES", "30"))
    # Thời gian chờ khách quét thẻ khi nhân viên bấm "Gán thẻ".
    RFID_ENROLL_TIMEOUT_SECONDS = int(os.getenv("RFID_ENROLL_TIMEOUT_SECONDS", "60"))
    # Gemini AI (giai đoạn 5): chỉ đọc từ môi trường; để trống thì AI tắt, phần còn lại vẫn chạy.
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    GEMINI_TIMEOUT = int(os.getenv("GEMINI_TIMEOUT", "30"))
    # Model dự phòng (phân tách bằng dấu phẩy) khi model chính quá tải 429/5xx.
    GEMINI_FALLBACK_MODELS = os.getenv("GEMINI_FALLBACK_MODELS", "")
    # Phân tích mụn qua dịch vụ AI cục bộ (repo BinSpa_AI, api/server.py). Tắt mặc định.
    SKIN_ANALYSIS_ENABLED = _is_truthy(os.getenv('SKIN_ANALYSIS_ENABLED', 'false'))
    AI_SKIN_URL = os.getenv("AI_SKIN_URL", "http://127.0.0.1:8008")
    AI_SKIN_KEY = os.getenv("AI_SKIN_KEY", "")
    AI_SKIN_TIMEOUT = int(os.getenv("AI_SKIN_TIMEOUT", "60"))
    # Gemini gợi ý dịch vụ từ kết quả soi da. Tắt mặc định; chỉ gợi ý các dịch vụ spa đã duyệt cho từng loại mụn,
    # JSON dạng {"papule": [madv, ...], "pustule": [...]} (để trống = không có dịch vụ để gợi ý).
    SKIN_RECOMMENDATIONS_ENABLED = _is_truthy(os.getenv('SKIN_RECOMMENDATIONS_ENABLED', 'false'))
    SKIN_SERVICE_MAP = os.getenv("SKIN_SERVICE_MAP", "")
    # Lịch lỡ cũ hơn số giờ này chỉ tự hủy, không gửi email (tránh gửi thư cho lịch tồn đọng).
    NO_SHOW_EMAIL_MAX_AGE_HOURS = int(os.getenv("NO_SHOW_EMAIL_MAX_AGE_HOURS", "24"))
    
    # VietQR & SePay Configuration
    VIETQR_BANK_ID = os.getenv("VIETQR_BANK_ID")
    VIETQR_ACCOUNT_NO = os.getenv("VIETQR_ACCOUNT_NO")
    VIETQR_ACCOUNT_NAME = os.getenv("VIETQR_ACCOUNT_NAME")
    SEPAY_API_KEY = os.getenv("SEPAY_API_KEY")
    # Tự hỏi SePay giao dịch mới (khi webhook không tới được máy chủ). Token mặc định = SEPAY_API_KEY.
    SEPAY_API_TOKEN = os.getenv("SEPAY_API_TOKEN", "")
    SEPAY_POLL_ENABLED = os.getenv("SEPAY_POLL_ENABLED", "true").lower() in ("1", "true", "yes")

    # config Upload
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), '..', 'uploads')
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5")) * 1024 * 1024
