// ==================== AUTH HELPER ====================
function getAuthToken() {
    return window.CustomerAuth
        ? window.CustomerAuth.getAccessToken()
        : localStorage.getItem('access_token');
}

function getAuthHeaders(includeContentType = true) {
    const token = getAuthToken();
    const headers = {};

    if (includeContentType) {
        headers['Content-Type'] = 'application/json';
        headers['Accept'] = 'application/json';
    }

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }
    return headers;
}

function customerAuthFetch(input, options) {
    return window.CustomerAuth
        ? window.CustomerAuth.fetch(input, options)
        : fetch(input, options);
}

// ==================== INIT ====================
let profileReady = false;
window.addEventListener('hashchange', () => {
    const section = location.hash.slice(1);
    if (section && document.getElementById(`${section}-section`)) switchSection(section, true);
});
document.addEventListener('DOMContentLoaded', async function() {
    initMenuLinks();
    initAvatarUpload();

    // Link trực tiếp (#treatments, #loyalty, ...) mở đúng tab; mặc định là Lịch hẹn.
    const initialSection = location.hash.slice(1);
    switchSection(initialSection && document.getElementById(`${initialSection}-section`) ? initialSection : 'appointments');

    await initializeProfilePage();
    const reviewId = Number(new URLSearchParams(location.search).get('review'));
    if (reviewId > 0) {
        switchSection('appointments');
        openReviewModal(reviewId, 'Lịch hẹn đã hoàn thành');
    }
});

// ==================== CHECK LOGIN ====================
async function initializeProfilePage() {
    let token = getAuthToken();
    if (!token && window.CustomerAuth) {
        token = await window.CustomerAuth.restoreAccessToken();
    }

    if (!token) {
        window.CustomerAuth.redirectToLogin(
            'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
            location.pathname + location.search + location.hash
        );
        return;
    }

    await loadUserProfile();
    profileReady = true;
    loadProfileSection(document.querySelector('.profile-section.active')?.id.replace(/-section$/, '') || 'appointments');
}

// ==================== LOAD USER PROFILE ====================
async function loadUserProfile() {
    const token = getAuthToken();
    if (!token) {
        window.location.href = '/auth/login?redirect=/profile';
        return;
    }

    try {
        const response = await customerAuthFetch('/api/profile', {
            headers: getAuthHeaders(false)
        });

        if (!response.ok) {
            if (response.status === 401 || response.status === 422) {
                window.CustomerAuth.redirectToLogin(
                    'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
                    location.pathname + location.search + location.hash
                );
            } else {
                displayProfileLoadError();
            }
            return;
        }

        const data = await response.json();

        if (data.success && data.user) {
            displayUserInfo(data.user);
        } else {
            displayProfileLoadError(data.message);
        }
    } catch (error) {
        console.error('Error loading profile:', error);
        displayProfileLoadError('Không thể tải thông tin. Vui lòng thử lại.');
    }
}

// ==================== DISPLAY USER INFO ====================
function setDynamicProfileText(elementId, value) {
    const element = document.getElementById(elementId);
    if (!element) return;

    if (['userEmail', 'infoEmail'].includes(elementId) && value.includes('@')) {
        // Break only between email components. Each component (including "com")
        // stays whole, and wbr contributes no characters when the email is copied.
        const fragment = document.createDocumentFragment();
        const parts = value.match(/[^@.]+[@.]?|[@.]/g) || [value];
        parts.forEach((part, index) => {
            if (index) fragment.appendChild(document.createElement('wbr'));
            const span = document.createElement('span');
            span.className = 'profile-email-part';
            span.textContent = part;
            fragment.appendChild(span);
        });
        element.replaceChildren(fragment);
        element.title = value;
    } else {
        element.textContent = value;
        element.removeAttribute('title');
    }
    // translateDOM caches the initial "Loading..." value. Keep that cache in
    // sync so changing language cannot overwrite data loaded from the API.
    element.setAttribute('data-orig-vi', value);
}

function displayUserInfo(user) {
    window.CustomerAccount?.setProfile(user);
    setDynamicProfileText('userName', user.hoten || 'Chưa cập nhật');
    setDynamicProfileText('userEmail', user.email || 'Chưa cập nhật');

    const avatarImgEl = document.getElementById('avatarImg');
    if (avatarImgEl) {
        avatarImgEl.src = user.anhdaidien ? `/api/profile/avatar/${user.anhdaidien}` : '/static/images/default-avatar.svg';
        avatarImgEl.onerror = function() {
            this.onerror = null;
            this.src = '/static/images/default-avatar.svg';
        };
    }

    // Info section
    setDynamicProfileText('infoHoten', user.hoten || 'Chưa cập nhật');
    setDynamicProfileText('infoEmail', user.email || 'Chưa cập nhật');
    setDynamicProfileText('infoSdt', user.sdt || 'Chưa cập nhật');
    setDynamicProfileText('infoDiachi', user.diachi || 'Chưa cập nhật');

    // Edit form

    if (typeof window.changeLang === 'function') {
        window.changeLang(localStorage.getItem('spa_lang') || 'vi');
    }
}

function displayProfileLoadError(message = 'Không thể tải thông tin') {
    setDynamicProfileText('userName', message);
    setDynamicProfileText('userEmail', 'Vui lòng tải lại trang');
    setDynamicProfileText('infoHoten', message);
    setDynamicProfileText('infoEmail', 'Vui lòng tải lại trang');
    setDynamicProfileText('infoSdt', 'Không có dữ liệu');
    setDynamicProfileText('infoDiachi', 'Không có dữ liệu');
}

// ==================== MENU NAVIGATION ====================
function initMenuLinks() {
    const menuLinks = document.querySelectorAll('.menu-link');

    menuLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();

            const sectionName = this.getAttribute('data-section');
            switchSection(sectionName);
        });
    });
    document.querySelectorAll('[data-goto-section]').forEach(link => {
        link.addEventListener('click', e => {
            e.preventDefault();
            switchSection(link.dataset.gotoSection);
        });
    });
}

// Chỉnh sửa thông tin / đổi mật khẩu thuộc nhóm Tài khoản trên menu.
const SECTION_MENU = { edit: 'info', password: 'info' };

function switchSection(sectionName, fromHistory = false) {
    if (!document.getElementById(`${sectionName}-section`)) return;
    document.querySelectorAll('.profile-section').forEach(section => {
        section.classList.remove('active');
    });

    document.getElementById(`${sectionName}-section`).classList.add('active');

    const menuSection = SECTION_MENU[sectionName] || sectionName;
    document.querySelectorAll('.menu-link').forEach(link => {
        const isActive = link.getAttribute('data-section') === menuSection;
        link.classList.toggle('active', isActive);
        if (isActive) {
            link.setAttribute('aria-current', 'page');
            // Mobile: tab hiện hành luôn nằm trong vùng nhìn của thanh tab kéo ngang.
            link.scrollIntoView?.({ block: 'nearest', inline: 'center' });
        } else {
            link.removeAttribute('aria-current');
        }
    });
    if (location.hash !== `#${sectionName}`) {
        if (profileReady && !fromHistory) history.pushState(null, '', `${location.pathname}${location.search}#${sectionName}`);
        else history.replaceState(null, '', `${location.pathname}${location.search}#${sectionName}`);
    }
    if (profileReady) loadProfileSection(sectionName);
}

function loadProfileSection(sectionName) {
    window.CustomerAccount?.showSection(sectionName);
    document.dispatchEvent(new CustomEvent('customer:section', {detail: sectionName}));

    // Load data khi chuyển section
    if (sectionName === 'appointments') {
        loadUserAppointments();
    } else if (sectionName === 'invoices') {
        loadUserInvoices();
    } else if (sectionName === 'treatments') {
        window.PackageCare?.loadTreatments();
    } else if (sectionName === 'reviews') {
        window.ReviewUI?.loadMy();
    } else if (sectionName === 'loyalty') {
        window.CustomerLoyalty?.load();
    }
}

// ==================== AVATAR UPLOAD ====================
function initAvatarUpload() {
    const avatarInput = document.getElementById('avatarInput');
    const preview = document.getElementById('avatarPreview');
    const dialog = document.getElementById('avatarDialog');
    document.getElementById('avatarChange')?.addEventListener('click', () => avatarInput.click());
    preview?.addEventListener('click', () => {
        document.getElementById('avatarDialogImage').src = document.getElementById('avatarImg').src;
        if (!dialog.open) dialog.showModal();
    });
    document.getElementById('avatarDialogClose')?.addEventListener('click', () => dialog.close());
    dialog?.addEventListener('click', event => {
        const bounds = dialog.getBoundingClientRect();
        if (event.target === dialog && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) dialog.close();
    });

    avatarInput.addEventListener('change', async function(e) {
        const file = e.target.files[0];
        if (!file) return;

        if (!file.type.startsWith('image/')) {
            showAlert('error', 'Vui lòng chọn file ảnh!');
            return;
        }

        if (file.size > 2 * 1024 * 1024) {
            showAlert('error', 'File ảnh không được vượt quá 2MB!');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        try {
            const token = getAuthToken();
            const response = await customerAuthFetch('/api/profile/upload-avatar', {
                method: 'POST',
                body: formData,
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });

            const data = await response.json();

            if (data.success) {
                showAlert('success', 'Cập nhật avatar thành công!');
                await loadUserProfile();
                if (typeof checkLoginStatus === 'function') await checkLoginStatus();
            } else {
                showAlert('error', data.message || 'Upload avatar thất bại!');
            }
        } catch (error) {
            console.error('Upload error:', error);
            showAlert('error', 'Có lỗi xảy ra khi upload!');
        }
    });
}

// ==================== FORM HANDLERS ====================


// ==================== LOAD APPOINTMENTS ====================
let appointmentRequest = 0;
let appointmentPage = {page: 1, page_size: 8, total: 0, status: 'all', scope: 'all'};
async function loadUserAppointments(page = 1, status = appointmentPage.status, scope = appointmentPage.scope) {
    const ticket = ++appointmentRequest;
    try {
        const params = new URLSearchParams({page: String(page), page_size: '8', status, scope});
        const response = await customerAuthFetch(`/api/appointments/my-appointments?${params}`, {
            headers: getAuthHeaders(true)
        });

        if (!response.ok) {
            throw new Error('Failed to load appointments');
        }

        const data = await response.json();
        if (ticket !== appointmentRequest) return;

        if (data.success && data.appointments) {
            appointmentPage = {page: data.page || 1, page_size: data.page_size || 8,
                total: data.total ?? data.appointments.length, status, scope};
            displayAppointments(data.appointments);
        } else {
            displayNoAppointments();
        }
    } catch (error) {
        if (ticket !== appointmentRequest) return;
        console.error('Error loading appointments:', error);
        window.CustomerAccount.error('appointments', 'Không thể tải lịch hẹn. Vui lòng thử lại.');
    }
}

let myAppointments = [];

function displayAppointments(appointments) {
    myAppointments = appointments || []; window.CustomerAccount.appointments(myAppointments, appointmentPage);
}

function displayNoAppointments() {
    displayAppointments([]);
}

async function cancelAppointment(id, confirmed = false) {
    if (!confirmed && !confirm(window.CustomerLanguage?.t('Bạn có chắc muốn hủy lịch hẹn này?') || 'Bạn có chắc muốn hủy lịch hẹn này?')) return;

    try {
        const response = await customerAuthFetch(`/api/appointments/${id}/cancel`, {
            method: 'PUT',
            headers: getAuthHeaders(true)
        });

        const data = await response.json();

        if (data.success) {
            showAlert('success', 'Hủy lịch hẹn thành công! Buổi gói đã giữ (nếu có) được hoàn lại.');
            loadUserAppointments();
        } else {
            // API trả lý do ở "message"; hiện đúng lý do thay vì câu chung chung.
            showAlert('error', data.message || data.msg || 'Không thể hủy lịch hẹn!');
        }
    } catch (error) {
        console.error('Cancel error:', error);
        showAlert('error', 'Có lỗi xảy ra!');
    }
}

// ==================== ĐỔI DỊCH VỤ (trước giờ hẹn) ====================
function escapeProfileHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}

async function openChangeServices(malh) {
    const apt = myAppointments.find(a => a.malh === malh);
    if (!apt || !window.ChangeServicesDialog) return;
    try {
        const [servicesRes, treatmentsRes] = await Promise.all([
            customerAuthFetch('/api/services', { headers: getAuthHeaders(false) }).then(r => r.json()),
            customerAuthFetch('/api/packages/my-treatments', { headers: getAuthHeaders(false) })
                .then(r => r.ok ? r.json() : { treatments: [] }).catch(() => ({ treatments: [] })),
        ]);
        const current = new Map((apt.services || []).map(s => [s.madv, { package: s.package, label: 'Đang dùng buổi gói' }]));
        const day = apt.ngaygio.slice(0, 10);
        // Lượt gói còn dùng được vào ngày hẹn, cho dịch vụ thêm mới.
        const packageOptions = madv => (treatmentsRes.treatments || []).flatMap(t => t.status === 'cancelled' ? [] :
            t.items.filter(i => i.madv === madv && i.usable !== false && i.available_sessions > 0
                && (!i.effective_expires_at || i.effective_expires_at.slice(0, 10) >= day)
                && (!i.valid_from || i.valid_from.slice(0, 10) <= day))
                .map(i => ({ value: `${t.mathe}:${i.id}`, label: `${i.source_type === 'gift' ? 'Quà tặng' : 'Dùng buổi gói'}: ${t.tengoi} — còn ${i.available_sessions} buổi` })));
        const stored = new Map((apt.services || []).map(s => [s.madv, s.gia]));
        const services = (servicesRes.services || []).filter(s => s.active !== false || current.has(s.madv))
            .map(s => ({...s, gia: stored.get(s.madv) ?? s.gia}));
        window.ChangeServicesDialog.open({
            title: 'Đổi dịch vụ',
            subtitle: `Lịch #${malh} · ${escapeProfileHtml(formatDate(apt.ngaygio))} · giữ nguyên giờ hẹn và kỹ thuật viên. Dịch vụ bỏ đi sẽ được hoàn buổi gói.`,
            services, current, packageOptions, startAt: apt.ngaygio,
            submit: async (madv_list, package_usages) => {
                const response = await customerAuthFetch(`/api/appointments/${malh}/services`, {
                    method: 'PUT', headers: getAuthHeaders(true), body: JSON.stringify({ madv_list, package_usages,
                        expected_prices: Object.fromEntries(services.filter(s => madv_list.includes(s.madv)).map(s => [String(s.madv),String(s.gia)])) }),
                });
                const data = await response.json();
                if (!response.ok || !data.success) throw new Error(data.message || 'Không thể đổi dịch vụ');
                showAlert('success', `Đã đổi dịch vụ. Dự kiến kết thúc lúc ${data.end_time}.`);
                loadUserAppointments();
            },
        });
    } catch (error) {
        showAlert('error', 'Không tải được danh sách dịch vụ. Vui lòng thử lại.');
    }
}
window.openChangeServices = openChangeServices;

// Thanh toán hóa đơn trả trước; khi hộp đóng (đã trả hoặc để sau) thì tải lại danh sách lịch.


// ==================== LOAD INVOICES ====================
async function loadUserInvoices() {
    try {
        const response = await customerAuthFetch('/api/payment/invoices', {
            headers: getAuthHeaders(true)
        });

        if (!response.ok) {
            throw new Error('Failed to load invoices');
        }

        const invoices = await response.json();
        displayInvoices(invoices);
    } catch (error) {
        console.error('Error loading invoices:', error);
        window.CustomerAccount.error('invoices', 'Không thể tải hóa đơn. Vui lòng thử lại.');
    }
}

function displayInvoices(invoices) {
    window.CustomerAccount.invoices(invoices || []);
}

function displayNoInvoices() {
    displayInvoices([]);
}

// ==================== INVOICE DETAILS MODAL ====================

// ==================== PAYMENT HANDLING (ĐÃ SỬA: TẠO QR MOMO) ====================

// ==================== HÀM HIỂN THỊ QR (MỚI) ====================

// ==================== POLLING (MỚI) ====================

// ==================== UTILITY FUNCTIONS ====================
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function showAlert(type, message) {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.style.cssText = `
        position: fixed;
        top: 100px;
        right: 20px;
        padding: 15px 20px;
        background: ${type === 'success' ? '#d4edda' : '#f8d7da'};
        color: ${type === 'success' ? '#155724' : '#721c24'};
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        z-index: 10000;
        animation: slideIn 0.3s ease;
    `;
    alertDiv.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : 'exclamation-circle'}"></i>
        ${message}
    `;

    document.body.appendChild(alertDiv);

    setTimeout(() => {
        alertDiv.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => alertDiv.remove(), 300);
    }, 3000);
}


// Review context also handles existing reviews from email links.
function openReviewModal(malh) {
    return window.ReviewUI.openAppointmentReview(malh);
}
document.addEventListener('reviews-updated', () => {
    if (document.getElementById('appointments-section')?.classList.contains('active')) loadUserAppointments();
});
