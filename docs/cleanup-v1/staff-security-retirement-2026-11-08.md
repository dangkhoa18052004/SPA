# Gỡ Bảo mật tài khoản cho bản demo — 08/11/2026

Chủ dự án yêu cầu bỏ tính năng, nút/thông báo và dữ liệu bảo mật tài khoản; đã thực hiện trên nhánh `cleanup-v1` và DB demo `Spa1_demo_v2`. Phạm vi là MFA/TOTP, mã dự phòng và xác minh bổ sung trước thao tác nhạy cảm. Đăng nhập, hash mật khẩu, đổi/quên mật khẩu, JWT/session, kiểm tra tài khoản hoạt động và phân quyền nghiệp vụ được giữ.

## Source và giao diện

- Xóa `app/security_models.py`, `app/routes/staff_security_bp.py`, `app/services/staff_security_service.py`; bỏ đăng ký blueprint/CLI/model và các decorator MFA trong staff/role/salary/operations. Giữ guard quyền sẵn có. Logout và đổi mật khẩu không truy vấn bảng MFA nữa.
- Xóa `frontend/src/{Security,StepUpGate}.tsx`, `security.css`. Bỏ menu/nút trên admin shell, profile, employee/account; bỏ thông báo ở trang nhân viên, chức vụ, đổi mật khẩu. API client không giữ/replay thao tác để yêu cầu xác minh; các timeout AI được giữ nguyên khi đơn giản hóa chữ ký helper.
- Bỏ hai biến `STAFF_SECURITY_ENABLED`, `STAFF_MFA_ENCRYPTION_KEY` khỏi config, `.env.example` và `.env` local; không thay `DATABASE_URL` hoặc các secret khác. Bỏ direct runtime dependency `cryptography` vì không còn consumer trong app; giữ trong `requirements-dev.txt` cho HTTPS/certificate tooling của Werkzeug.
- `/admin/security`, `GET /api/me/security`, `POST /api/me/security/<action>` không còn đăng ký, trả 404; CLI `staff-security prune` được gỡ. Các snapshot API/UI/time được tạo lại: **267 API, 50 route ngoài API, 65 model tables, 102 cột thời gian**. Browser registry bỏ harness MFA cũ, giữ các hành trình nghiệp vụ.
- Bỏ test/harness của tính năng đã nghỉ hưu; giữ kiểm thử migration 0023 lịch sử, bổ sung test retirement/0030 và Playwright regression. Các fixture còn lại bỏ flag MFA cũ.

## Dữ liệu và rollback

Migration mới `20261108_0030` sau `20261107_0029` xóa đúng bốn bảng: `staff_mfa` (1 dòng), `staff_recovery_code` (10), `staff_step_up` (1), `staff_security_audit` (17). Không cần xóa cột trong `nhanvien`, không dùng CASCADE. Đã kiểm không có FK từ bảng nghiệp vụ vào bốn bảng này. Giữ migration 0023 nguyên vẹn để nâng DB cũ/cài mới có lịch sử đầy đủ; downgrade 0030 chỉ tạo lại bảng rỗng, không khôi phục secret/audit đã xóa.

Backup trước thay đổi: `backups/retire-staff-security-20261108-verified/Spa1_demo_v2-before-remove-security.dump`, **18.904.260 byte**. Archive đã đọc và restore thành công vào DB tạm; thử migration trước khi áp dụng đích. DB tạm đã xóa sau kiểm. `verification.json`, `before-after-fingerprints.json` và migration log cùng thư mục local, không commit dữ liệu/secret. Một backup preflight trước đó cũng được giữ tại `backups/retire-staff-security-20261108/`.

Đích hiện ở **0030, 65 bảng nghiệp vụ + alembic_version**. Nội dung mọi dòng (bao gồm ảnh bytea, tiền và thời gian), tài khoản/mật khẩu và sequence của 65 bảng giữ nguyên theo fingerprint trước/sau. Lần preflight đầu dừng trước DDL vì helper so sánh `memoryview` bằng địa chỉ đối tượng; đã sửa helper so sánh nội dung byte và thử lại đạt. Không có chuyển đổi giờ lịch sử. DB nguồn `Spa1` không sửa.

Nếu cần khôi phục tính năng/dữ liệu: phải giữ giao dịch phát sinh sau backup, phục hồi trên đích cô lập để đối soát và duyệt kế hoạch restore trước; không tự restore hoặc downgrade DB vận hành. Downgrade schema đơn thuần không phục hồi dữ liệu MFA.

## Kiểm chứng

- **92 backend checks đạt**, không skip: fresh/legacy migrations, 0023/0030 upgrade/downgrade, schema, retirement, giờ VN, BI/release, attendance/payroll và UI dispatcher; SQLite + PostgreSQL cô lập. Log `.test-tmp/postgres-d5893755a9644ce7a38afd2982b1ef76/pytest.log`.
- Sau bổ sung test quyền sửa nhân viên: **14 checks retirement + phase0 security đạt**, gồm các test retirement chạy lại; không cộng hai lượt thành số test duy nhất. **5 Node auth/session checks đạt**.
- Hai kiểm thử bổ sung detector unmanaged 0029 và retirement một phần đạt; schema thiếu một phần yêu cầu review thủ công, không tự stamp đoán.
- **73 Vitest đạt**, TypeScript/Vite build đạt. Hai harness `admin_people_browser`, `admin_shell_browser` đạt; log `.test-tmp/ui-check-ab33c9ebe96d462dbb37201e26379abe/` và `.test-tmp/ui-check-c99f551ab75240aeae9dd41481aa3ab4/`.
- Skill Playwright CLI chạy `tests/staff-security-retirement.playwright.js`: bốn vai trò, 390/1440 px, profile/account/menu/nhân viên/chức vụ; **0 lỗi console, 0 request thất bại, 0 request API bảo mật**. Fixture không có favicon nên route favicon được stub riêng; không coi đây là sửa favicon sản phẩm. Ảnh `output/retire-staff-security-20261108/profile-*.png`, đã xem ảnh mobile admin.
- App test client trỏ đúng DB mới: health ready **200**, route nghỉ hưu **404**. Audit read-only sau DDL không thiếu/thừa bảng; chỉ còn hai khác biệt comment OTP khách hàng từ schema gốc, không phải cột/type/FK/index bị lệch. JSON tại `output/retire-staff-security-20261108/schema-audit-after.json`.
- **Giới hạn server đang chạy:** kiểm GET cổng 5000 trả health 503 và route bảo mật 404. Process web vẫn giữ `DATABASE_URL` tới `Spa1` trong môi trường cũ; `.env` đã trỏ `Spa1_demo_v2`. Chưa dừng/khởi động lại server/worker của chủ dự án. Cần dừng server cũ và chạy lại từ terminal mới để nạp DB đích; không mở worker/provider tự động trong lần này.

Chỉ commit local; chưa push/merge/deploy. Đã dừng preview SQLite cổng 5117 và browser thuộc phiên QA. Việc gỡ MFA không đóng FIX-03b đối soát ngày báo cáo lịch sử.
