// Toggle Password Visibility
const pendingAuthRequests = new Map();
function authReturnTarget() {
    let target = new URLSearchParams(window.location.search).get('redirect');
    if (!target) {
        try {
            const saved = JSON.parse(localStorage.getItem('booking.auth-return') || 'null');
            if (saved && Date.now() - saved.at < 30 * 60 * 1000) target = saved.path;
        } catch (_) { /* Invalid or expired context is ignored. */ }
    }
    return window.CustomerAuth?.safeRedirectPath(target) || '/';
}
function authStepUrl(path) { return `${path}?redirect=${encodeURIComponent(authReturnTarget())}`; }
// Multi-step pages keep several forms; only the visible one receives busy state and alerts.
function activeForm() {
    return [...document.querySelectorAll('form')].find(form => !form.closest('[hidden]')) || document.querySelector('form');
}
async function authFetch(url, options) {
    // Retain one request while a form is waiting for a response. Each caller
    // receives its own clone so a repeated submit cannot consume the same body.
    if (!pendingAuthRequests.has(url)) {
        const form = activeForm();
        const buttons = [...(form?.querySelectorAll('button:not(:disabled)') || [])];
        form?.setAttribute('aria-busy', 'true');
        buttons.forEach(button => button.disabled = true);
        pendingAuthRequests.set(url, fetch(url, options).finally(() => {
            pendingAuthRequests.delete(url);
            form?.removeAttribute('aria-busy');
            buttons.forEach(button => button.disabled = false);
        }));
    }
    const response = (await pendingAuthRequests.get(url)).clone();
    if (response.status === 429) {
        const body = await response.json();
        const wait = Number(response.headers.get('Retry-After')) || 60;
        body.message = `${body.message || 'Bạn đã thử quá nhiều lần.'} Thử lại sau ${wait} giây.`;
        return new Response(JSON.stringify(body), {status: 429, headers: response.headers});
    }
    return response;
}

function togglePassword() {
    const passwordInput = document.getElementById('matkhau');
    const eyeIcon = document.getElementById('eyeIcon');
    const visible = passwordInput.type === 'password';
    passwordInput.type = visible ? 'text' : 'password';
    eyeIcon?.classList.toggle('fa-eye', !visible);
    eyeIcon?.classList.toggle('fa-eye-slash', visible);
    const button = passwordInput.closest('.password-input')?.querySelector('.toggle-password');
    button?.setAttribute('aria-pressed', String(visible));
    button?.setAttribute('aria-label', visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
}

function togglePasswordFor(inputId, button) {
    const input = document.getElementById(inputId);
    if (!input) return;
    const visible = input.type === 'password';
    input.type = visible ? 'text' : 'password';
    const icon = button?.querySelector('i');
    icon?.classList.toggle('fa-eye', !visible);
    icon?.classList.toggle('fa-eye-slash', visible);
    button?.setAttribute('aria-pressed', String(visible));
}

// Auto-hide alerts after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    const authNotice = sessionStorage.getItem('auth_notice');
    if (authNotice) {
        sessionStorage.removeItem('auth_notice');
        showAlert('error', authNotice);
    }

    const alerts = document.querySelectorAll('.alert:not([data-static])');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.opacity = '0';
            setTimeout(() => alert.remove(), 300);
        }, 5000);
    });
});

// ==================== LOGIN ====================
const loginForm = document.getElementById('loginForm');
if (loginForm) {
    loginForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const formData = new FormData(loginForm);
        const data = Object.fromEntries(formData);
        
        try {
            const response = await authFetch('/api/auth/login/customer', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            });
            
            const result = await response.json();
            
            if (result.access_token) { // Kiểm tra access_token
                showAlert('success', 'Đăng nhập thành công! Đang chuyển hướng...');
                
                // Lưu trạng thái đăng nhập qua helper dùng chung.
                if (window.CustomerAuth) {
                    window.CustomerAuth.storeLogin(result);
                } else {
                    localStorage.setItem('access_token', result.access_token);
                    if (result.user) {
                        localStorage.setItem('user_info', JSON.stringify(result.user));
                    }
                }
                
                setTimeout(() => {
                    const redirectUrl = authReturnTarget();
                    localStorage.removeItem('booking.auth-return');
                    window.location.href = redirectUrl;
                }, 1000);
            } else {
                showAlert('error', result.message || 'Tài khoản hoặc mật khẩu không đúng!');
            }
        } catch (error) {
            console.error('Login error:', error);
            showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
        }
    });
}

// ==================== REGISTRATION STEPS ====================
// Step 1 checks the phone; the server decides: register, activate a counter profile, or log in.
const phoneCheckForm = document.getElementById('phoneCheckForm');
const REGISTER_STEPS = ['phoneCheckForm', 'accountExistsStep', 'activationForm', 'registerForm'];
const REGISTER_TITLES = {
    phoneCheckForm: 'Đăng ký tài khoản', accountExistsStep: 'Bạn đã có tài khoản',
    activationForm: 'Tạo tài khoản', registerForm: 'Đăng ký tài khoản',
};
let registerPhone = '';

function showRegisterStep(id) {
    REGISTER_STEPS.forEach(step => {
        const el = document.getElementById(step);
        if (el) el.hidden = step !== id;
    });
    document.querySelector('.alert:not([data-static])')?.remove();
    const title = document.getElementById('registerTitle');
    if (title) title.textContent = REGISTER_TITLES[id] || title.textContent;
    document.getElementById(id)?.querySelector('input:not([readonly]):not([type=hidden]), a, button')?.focus();
}

function restartRegister() {
    registerPhone = '';
    try { sessionStorage.removeItem('activation_token'); } catch (_) { /* storage optional */ }
    ['activationForm', 'registerForm'].forEach(id => document.getElementById(id)?.reset());
    showRegisterStep('phoneCheckForm');
}

function routePhoneStatus(result) {
    document.querySelectorAll('[data-phone-label]').forEach(el => { el.textContent = registerPhone; });
    if (result.status === 'new') {
        const sdt = document.getElementById('sdt');
        if (sdt) sdt.value = registerPhone;
        showRegisterStep('registerForm');
    } else if (result.status === 'activation_required') {
        // Profile exists without an account: prefilled form, name editable, phone locked.
        sessionStorage.setItem('activation_token', result.activation_token);
        document.getElementById('act_hoten').value = result.hoten || '';
        document.getElementById('act_sdt').value = result.sdt || registerPhone;
        showRegisterStep('activationForm');
    } else {
        const box = document.getElementById('accountExistsMessage');
        if (box) box.textContent = result.message;
        const forgot = document.getElementById('existsForgotLink');
        if (forgot) forgot.hidden = result.status !== 'account_exists';
        showRegisterStep('accountExistsStep');
        try { sessionStorage.setItem('reset_identifier', registerPhone); } catch (_) { /* storage optional */ }
    }
}

async function checkRegisterPhone(sdt) {
    try {
        const response = await authFetch('/api/auth/register/check-phone', {
            method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({sdt}),
        });
        const result = await response.json();
        if (!result.success) {
            showAlert('error', result.message || 'Không thể kiểm tra số điện thoại.');
            return;
        }
        registerPhone = sdt;
        routePhoneStatus(result);
    } catch (error) {
        console.error('Phone check error:', error);
        showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
    }
}

if (phoneCheckForm) {
    localStorage.setItem('booking.auth-return', JSON.stringify({path: authReturnTarget(), at: Date.now()}));
    document.querySelectorAll('[data-restart-register]').forEach(button => button.addEventListener('click', restartRegister));
    phoneCheckForm.addEventListener('submit', function(e) {
        e.preventDefault();
        const sdt = document.getElementById('check_sdt').value.replace(/\s+/g, '');
        if (!/^[0-9]{10,15}$/.test(sdt)) {
            showAlert('error', 'Số điện thoại phải gồm 10–15 chữ số!');
            return;
        }
        checkRegisterPhone(sdt);
    });
}

const activationForm = document.getElementById('activationForm');
if (activationForm) {
    activationForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(activationForm));
        data.hoten = (data.hoten || '').trim();
        data.email = (data.email || '').trim();
        if (!data.hoten) return showAlert('error', 'Vui lòng nhập họ và tên!');
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) return showAlert('error', 'Email không hợp lệ!');
        if (data.matkhau.length < 12 || data.matkhau.length > 128) return showAlert('error', 'Mật khẩu phải có từ 12 đến 128 ký tự!');
        if (data.matkhau !== data.confirm_matkhau) return showAlert('error', 'Mật khẩu xác nhận không khớp!');
        if (!data.agree_terms) return showAlert('error', 'Vui lòng đồng ý với điều khoản dịch vụ.');
        // The phone is not sent: the server takes it from the verified profile.
        const body = {activation_token: sessionStorage.getItem('activation_token'), hoten: data.hoten,
            email: data.email, matkhau: data.matkhau, confirm_matkhau: data.confirm_matkhau};
        try {
            const response = await authFetch('/api/auth/activation/details', {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
            });
            const result = await response.json();
            if (result.success || result.code === 'otp_send_failed') {
                sessionStorage.setItem('activation_email', result.email || data.email);
                if (!result.success) sessionStorage.setItem('auth_notice', result.message);
                window.location.href = activationForm.dataset.nextUrl || '/auth/activate/verify-otp';
            } else if (result.code === 'invalid_session') {
                showAlert('error', result.message);
                setTimeout(restartRegister, 2500);
            } else {
                showAlert('error', result.message || 'Không thể kích hoạt tài khoản.');
            }
        } catch (error) {
            console.error('Activation error:', error);
            showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
        }
    });
}

// ==================== REGISTRATION ====================
const registerForm = document.getElementById('registerForm');
if (registerForm) {
    // Xóa action để chắc chắn không submit traditional
    registerForm.removeAttribute('action');
    
    registerForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        e.stopPropagation(); // Thêm dòng này
        
        const formData = new FormData(registerForm);
        const data = Object.fromEntries(formData);
        
        // Validation
        if (data.matkhau !== data.confirm_password) {
            showAlert('error', 'Mật khẩu xác nhận không khớp!');
            return;
        }
        if (!/^[0-9]{10,15}$/.test(data.sdt)) {
            showAlert('error', 'Số điện thoại phải gồm 10–15 chữ số!');
            return;
        }
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) {
            showAlert('error', 'Email không hợp lệ!');
            return;
        }
        
        try {
            const response = await authFetch('/api/auth/register', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            });
            
            const result = await response.json();
            
            if (result.success) {
                sessionStorage.setItem('otp_email', data.email);
                showAlert('success', 'Đăng ký thành công! Vui lòng kiểm tra email để xác thực tài khoản.');
                setTimeout(() => {
                    window.location.href = registerForm.dataset.nextUrl || '/auth/verify-otp';
                }, 2000);
            } else if (result.code === 'activation_required' && document.getElementById('activationForm')) {
                // A counter profile appeared for this phone after step 1: switch to the prefilled form.
                checkRegisterPhone(data.sdt);
            } else {
                showAlert('error', result.message || 'Đăng ký thất bại!');
            }
        } catch (error) {
            console.error('Registration error:', error);
            showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
        }
    });
}
// ==================== OTP VERIFICATION ====================
const otpInputs = document.querySelectorAll('.otp-input');
if (otpInputs.length > 0) {
    // ... (Code xử lý input OTP của bạn đã đúng, giữ nguyên)
    otpInputs.forEach((input, index) => {
        input.addEventListener('input', function(e) {
            if (e.target.value.length === 1) {
                if (index < otpInputs.length - 1) {
                    otpInputs[index + 1].focus();
                }
            }
        });
        
        input.addEventListener('keydown', function(e) {
            if (e.key === 'Backspace' && !e.target.value) {
                if (index > 0) {
                    otpInputs[index - 1].focus();
                }
            }
        });
    });
}

async function verifyOTP() {
    // ... (Code verifyOTP của bạn đã đúng, giữ nguyên)
    const otpInputs = document.querySelectorAll('.otp-input');
    const otp = Array.from(otpInputs).map(input => input.value).join('');
    
    if (otp.length !== 6) {
        showAlert('error', 'Vui lòng nhập đầy đủ mã OTP!');
        return;
    }
    
    const otpForm = document.getElementById('otpForm');
    if (otpForm?.dataset.mode === 'activation') {
        return verifyActivationOTP(otpForm, otp);
    }
    try {
        const response = await authFetch('/api/auth/verify-otp', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ otp_code: otp, email: document.getElementById('otpEmailInput')?.value
                || sessionStorage.getItem('otp_email') || document.getElementById('otpForm')?.dataset.email })
        });
        
        const result = await response.json();
        
        if (result.success) {
            sessionStorage.removeItem('otp_email'); // Dọn dẹp
            showAlert('success', result.welcome_voucher?.issued
                ? 'Xác thực thành công! Bạn đã nhận quà chào mừng trong Ưu đãi của tôi. Đang chuyển hướng...'
                : 'Xác thực thành công! Đang chuyển hướng...');
            setTimeout(() => {
                window.location.href = document.getElementById('otpForm')?.dataset.nextUrl || '/auth/login';
            }, 1500);
        } else {
            showAlert('error', result.message || 'Mã OTP không đúng!');
        }
    } catch (error) {
        console.error('OTP verification error:', error);
        showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
    }
}

function activationSessionLost(otpForm, message) {
    sessionStorage.removeItem('activation_token');
    showAlert('error', message || 'Phiên kích hoạt đã hết hạn. Vui lòng bắt đầu lại.');
    setTimeout(() => { window.location.href = otpForm.dataset.restartUrl || '/auth/register'; }, 2500);
}

async function verifyActivationOTP(otpForm, otp) {
    const token = sessionStorage.getItem('activation_token');
    if (!token) return activationSessionLost(otpForm);
    try {
        const response = await authFetch('/api/auth/activation/verify-otp', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({activation_token: token, otp_code: otp}),
        });
        const result = await response.json();
        if (result.success) {
            sessionStorage.removeItem('activation_token');
            sessionStorage.removeItem('activation_email');
            showAlert('success', result.welcome_voucher?.issued
                ? 'Kích hoạt tài khoản thành công! Bạn đã nhận quà chào mừng trong Ưu đãi của tôi. Đang chuyển tới trang đăng nhập...'
                : 'Kích hoạt tài khoản thành công! Đang chuyển tới trang đăng nhập...');
            setTimeout(() => { window.location.href = otpForm.dataset.nextUrl || '/auth/login'; }, 1500);
        } else if (result.code === 'invalid_session' || result.code === 'already_completed') {
            activationSessionLost(otpForm, result.message);
        } else {
            showAlert('error', result.message || 'Mã OTP không đúng!');
        }
    } catch (error) {
        console.error('Activation OTP error:', error);
        showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
    }
}

// Resend OTP
let resendTimer;
let resendCountdown = 60;

function startResendTimer() {
    // ... (Code timer của bạn đã đúng, giữ nguyên)
    const resendBtn = document.getElementById('resendBtn');
    const timerSpan = document.getElementById('resendTimer');
    
    if (!resendBtn || !timerSpan) return;
    
    resendBtn.disabled = true;
    resendCountdown = 60;
    
    resendTimer = setInterval(() => {
        resendCountdown--;
        timerSpan.textContent = `(${resendCountdown}s)`;
        
        if (resendCountdown <= 0) {
            clearInterval(resendTimer);
            resendBtn.disabled = false;
            timerSpan.textContent = '';
        }
    }, 1000);
}

async function resendOTP() {
    const otpForm = document.getElementById('otpForm');
    if (otpForm?.dataset.mode === 'activation') {
        const token = sessionStorage.getItem('activation_token');
        if (!token) return activationSessionLost(otpForm);
        try {
            const response = await authFetch('/api/auth/activation/resend-otp', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({activation_token: token}),
            });
            const result = await response.json();
            if (result.success) {
                showAlert('success', 'Đã gửi lại mã OTP. Vui lòng kiểm tra email!');
                startResendTimer();
            } else if (result.code === 'invalid_session') {
                activationSessionLost(otpForm, result.message);
            } else {
                showAlert('error', result.message || 'Không thể gửi lại mã OTP!');
            }
        } catch (error) {
            console.error('Activation resend error:', error);
            showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
        }
        return;
    }
    // ✅ SỬA LỖI 2: Lấy email từ sessionStorage
    const email = document.getElementById('otpEmailInput')?.value || sessionStorage.getItem('otp_email')
        || document.getElementById('otpForm')?.dataset.email;
    if (!email) {
        showAlert('error', 'Không tìm thấy email. Vui lòng thử đăng ký lại.');
        return;
    }

    try {
        const response = await authFetch('/api/auth/resend-otp', {
            method: 'POST',
            // ✅ SỬA LỖI 2: Gửi email đi
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email: email })
        });
        
        const result = await response.json();
        
        if (result.success) {
            showAlert('success', 'Đã gửi lại mã OTP. Vui lòng kiểm tra email!');
            startResendTimer();
        } else {
            showAlert('error', result.message || 'Không thể gửi lại mã OTP!');
        }
    } catch (error) {
        console.error('Resend OTP error:', error);
        showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
    }
}

document.addEventListener('DOMContentLoaded', function() {
    if (document.getElementById('resendBtn')) {
        startResendTimer();
    }
});

// ==================== FORGOT PASSWORD ====================
const forgotPasswordForm = document.getElementById('forgotPasswordForm');
if (forgotPasswordForm) {
    localStorage.setItem('booking.auth-return', JSON.stringify({path:authReturnTarget(), at:Date.now()}));
    forgotPasswordForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const identifier = document.getElementById('identifier').value;
        
        if (!identifier) {
            showAlert('error', 'Vui lòng nhập Email hoặc SĐT.');
            return;
        }

        try {
            const response = await authFetch('/api/auth/forgot-password', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ identifier: identifier }) 
            });
            const result = await response.json();
            
            if (response.ok) {
                sessionStorage.setItem('reset_identifier', identifier);
                if (identifier.includes('@')) {
                    sessionStorage.setItem('reset_email', identifier);
                }
                
                showAlert('success', result.message);
                setTimeout(() => {
                    window.location.href = authStepUrl('/auth/reset-password');
                }, 2000);
            } else {                
                if (response.status === 400 && result.message.includes("email. Vui lòng đăng nhập bằng SĐT")) {
                    showAlert('warning', result.message);
                } else {
                    showAlert('error', result.message || 'Email hoặc SĐT không tồn tại!');
                }
            }
        } catch (error) {
            console.error('Forgot password error:', error);
            showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
        }
    });
}

// ==================== RESET PASSWORD ====================
const resetPasswordForm = document.getElementById('resetPasswordForm');
if (resetPasswordForm) {
    const identifierInput = resetPasswordForm.querySelector('[name="identifier"]');
    if (identifierInput) identifierInput.value = sessionStorage.getItem('reset_identifier') || sessionStorage.getItem('reset_email') || '';
    resetPasswordForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const formData = new FormData(resetPasswordForm);
        const data = Object.fromEntries(formData);
        
        // ... (Validate passwords)
        if (data.matkhau !== data.confirm_password) {
            showAlert('error', 'Mật khẩu xác nhận không khớp!');
            return;
        }
        if (data.matkhau.length < 12 || data.matkhau.length > 128) {
            showAlert('error', 'Mật khẩu phải có từ 12 đến 128 ký tự!');
            return;
        }
        
        // ✅ SỬA LỖI 1: Đổi tên key từ 'token' thành 'reset_code'
        data.reset_code = data.token; // Copy giá trị
        delete data.token; // Xóa key 'token' cũ
        
        try {
            const response = await authFetch('/api/auth/reset-password', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data) // data giờ đã có 'reset_code'
            });
            
            const result = await response.json();
            
            if (result.success) {
                sessionStorage.removeItem('reset_email'); // Dọn dẹp
                sessionStorage.removeItem('reset_identifier');
                window.CustomerAuth?.clearLocalSession();
                showAlert('success', 'Đặt lại mật khẩu thành công!');
                setTimeout(() => {
                    window.location.href = authStepUrl('/auth/login');
                }, 2000);
            } else {
                showAlert('error', result.message || 'Mã khôi phục không đúng!');
            }
        } catch (error) {
            console.error('Reset password error:', error);
            showAlert('error', 'Có lỗi xảy ra. Vui lòng thử lại!');
        }
    });
}

// ==================== UTILITY FUNCTIONS ====================
function showAlert(type, message) {
    // ... (Code của bạn đã đúng, giữ nguyên)
    const existingAlert = document.querySelector('.alert:not([data-static])');
    if (existingAlert) {
        existingAlert.remove();
    }

    const alertDiv = document.createElement('div');
    alertDiv.setAttribute('role', type === 'error' ? 'alert' : 'status');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.textContent = message;
    
    const form = activeForm();
    if (form) {
        form.insertAdjacentElement('beforebegin', alertDiv);
        if (document.body.classList.contains('customer-ui')) return;
        
        setTimeout(() => {
            alertDiv.style.opacity = '0';
            setTimeout(() => alertDiv.remove(), 300);
        }, 5000);
    }
}
