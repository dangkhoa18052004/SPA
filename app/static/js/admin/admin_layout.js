// ====== ADMIN LAYOUT - BIN SPA ======
// Quản lý sidebar, authentication và layout chung

// ====== CONSTANTS ======
const AUTH_TOKEN_KEY = 'admin_token';
const AUTH_ROLE_KEY = 'admin_role';
const AUTH_USER_KEY = 'admin_user';
const LOGIN_PATH = '/admin/login';

// ====== AUTHENTICATION FUNCTIONS ======

/**
 * Lấy token xác thực từ localStorage
 * @returns {string|null} Token hoặc null nếu không có
 */
function getAdminAuthToken() {
    return localStorage.getItem(AUTH_TOKEN_KEY);
}

/**
 * Tạo headers cho API request
 * @param {boolean} includeContentType - Có thêm Content-Type header không
 * @returns {Object|null} Headers object hoặc null nếu không có token
 */
function getAuthHeaders(includeContentType = true) {
    const token = getAdminAuthToken();

    if (!token) {
        console.warn('⚠️ No auth token found, redirecting to login...');
        logout();
        return null;
    }

    const headers = {
        'Authorization': `Bearer ${token}`
    };

    if (includeContentType) {
        headers['Content-Type'] = 'application/json';
        headers['Accept'] = 'application/json';
    }

    return headers;
}

/**
 * Kiểm tra token có hợp lệ không (không expired)
 * @returns {boolean} True nếu token hợp lệ
 */
function isTokenValid() {
    const token = getAdminAuthToken();
    if (!token) return false;

    try {
        // Parse JWT token (phần payload)
        const payload = JSON.parse(atob(token.split('.')[1]));
        const exp = payload.exp * 1000; // Convert to milliseconds

        // Kiểm tra expiration
        if (Date.now() >= exp) {
            console.warn('⚠️ Token expired');
            return false;
        }

        return true;
    } catch (error) {
        console.error('❌ Error parsing token:', error);
        return false;
    }
}

/**
 * Đăng xuất và redirect về trang login
 */
function logout() {
    console.log('🚪 Logging out...');
    const token = getAdminAuthToken();
    if (token && window.BINSPA_FEATURES?.staffSecurity) {
        fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin', keepalive: true,
            headers: { Authorization: `Bearer ${token}` } }).catch(() => {});
    }

    // Clear all auth data
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_ROLE_KEY);
    localStorage.removeItem(AUTH_USER_KEY);

    // Redirect to login if not already there
    if (!window.location.pathname.includes(LOGIN_PATH)) {
        window.location.href = LOGIN_PATH;
    }
}

/**
 * Kiểm tra user có role được phép không
 * @param {string|string[]} allowedRoles - Role hoặc danh sách roles
 * @returns {boolean} True nếu có quyền
 */
function hasRole(allowedRoles) {
    const userRole = localStorage.getItem(AUTH_ROLE_KEY);

    if (!userRole) return false;

    // Convert to array nếu là string
    const rolesArray = Array.isArray(allowedRoles) ? allowedRoles : [allowedRoles];

    return rolesArray.includes(userRole);
}

// ====== SIDEBAR MANAGEMENT ======

/**
 * Cấu hình menu items cho từng role
 */
// Sắp theo tần suất dùng: việc hằng ngày trước, danh mục/nhân sự/chăm sóc theo nhóm, trang cá nhân cuối.
const MENU_ITEMS = {
    security: { title: 'Bảo mật tài khoản', href: '/admin/security', icon: 'fa-shield-halved' },
    reports: { title: 'Báo cáo & vận hành', href: '/admin/reports', icon: 'fa-chart-line' },
    crm: { title: 'Chăm sóc khách hàng', href: '/admin/crm', icon: 'fa-heart' },
    attendance: { title: 'Chấm công GPS', href: '/employee/attendance', icon: 'fa-location-dot' },
    operations: { title: 'Công & lương', href: '/admin/operations', icon: 'fa-user-clock' },
    dashboard: { title: 'Tổng quan', href: '/admin/dashboard', icon: 'fa-tachometer-alt' },
    appointments: { title: 'Lịch hẹn', href: '/admin/appointments', icon: 'fa-calendar-alt' },
    invoices: { title: 'Hóa đơn', href: '/admin/invoices', icon: 'fa-file-invoice-dollar' },
    package_sales: { title: 'Bán gói', href: '/admin/package-sales', icon: 'fa-receipt' },
    customers: { title: 'Khách hàng', href: '/admin/customers', icon: 'fa-user-friends' },
    services: { title: 'Dịch vụ', href: '/admin/services', icon: 'fa-spa' },
    skin_service_map: { title: 'Dịch vụ theo loại mụn', href: '/admin/skin-service-map', icon: 'fa-check-double' },
    packages: { title: 'Gói dịch vụ / Liệu trình', href: '/admin/packages', icon: 'fa-box-open' },
    roles: { title: 'Chức vụ', href: '/admin/roles', icon: 'fa-user-tag' },
    staff: { title: 'Nhân viên', href: '/admin/staff', icon: 'fa-users-cog' },
    shifts: { title: 'Ca làm', href: '/admin/shifts', icon: 'fa-clock' },
    approve_shifts: { title: 'Duyệt đăng ký ca', href: '/admin/approve-shifts', icon: 'fa-calendar-check' },
    salary: { title: 'Lương', href: '/admin/salary', icon: 'fa-money-bill-wave' },
    loyalty: { title: 'Điểm thưởng', href: '/admin/loyalty', icon: 'fa-gift' },
    reviews: { title: 'Đánh giá', href: '/admin/reviews', icon: 'fa-star' },
    chat: { title: 'Tin nhắn', href: '/admin/chat', icon: 'fa-comments' },
    my_schedule: { title: 'Lịch làm của tôi', href: '/admin/my-schedule', icon: 'fa-calendar-check' },
    my_appointments: { title: 'Lịch hẹn của tôi', href: '/employee/appointments', icon: 'fa-calendar-day' },
    register_shift: { title: 'Đăng ký ca', href: '/admin/register-shift', icon: 'fa-calendar-plus' },
    my_salary: { title: 'Lương của tôi', href: '/admin/my-salary', icon: 'fa-money-bill-wave' },
    profile: { title: 'Trang cá nhân', href: '/admin/profile', icon: 'fa-user-cog' },
};

const menuItem = (key, overrides = {}) => ({ key, ...MENU_ITEMS[key],
    ...(key === 'my_salary' && window.BINSPA_FEATURES?.employeePortal && window.BINSPA_FEATURES?.payrollV2
        ? { title: 'Thu nhập của tôi', href: '/employee/income' } : {}), ...overrides });
const menuGroup = title => ({ group: title });

const MENU_CONFIG = {
    admin: [
        menuItem('dashboard'), menuItem('appointments'), menuItem('invoices'), menuItem('package_sales'), menuItem('customers'),
        menuItem('operations'), menuItem('attendance'),
        menuGroup('Danh mục'), menuItem('services'), menuItem('skin_service_map'), menuItem('packages'), menuItem('roles'),
        menuGroup('Nhân sự'), menuItem('staff'), menuItem('shifts'), menuItem('approve_shifts'), menuItem('salary'),
        menuGroup('Chăm sóc'), menuItem('loyalty'), menuItem('reviews'), menuItem('chat'),
        menuGroup('Tài khoản'), menuItem('my_appointments'), menuItem('profile'),
    ],

    manager: [
        menuItem('operations'), menuItem('attendance'),
        menuItem('dashboard'), menuItem('appointments'), menuItem('invoices'), menuItem('package_sales'), menuItem('customers'),
        menuGroup('Danh mục'), menuItem('skin_service_map'), menuItem('packages'),
        menuGroup('Chăm sóc'), menuItem('loyalty'), menuItem('reviews'), menuItem('chat'),
        menuGroup('Tài khoản'), menuItem('my_appointments'), menuItem('my_salary'), menuItem('profile'),
    ],

    letan: [
        menuItem('attendance'),
        menuItem('dashboard'), menuItem('appointments'), menuItem('invoices'), menuItem('package_sales'), menuItem('customers'),
        menuItem('packages', { title: 'Liệu trình khách hàng', href: '/admin/packages#treatments' }),
        menuItem('loyalty', { title: 'Đổi quà / Tra mã', href: '/admin/loyalty?tab=redemptions' }),
        menuItem('chat'),
        menuGroup('Của tôi'), menuItem('my_appointments'), menuItem('my_schedule'), menuItem('register_shift'), menuItem('my_salary'), menuItem('profile'),
    ],

    staff: [
        menuItem('attendance'),
        menuItem('dashboard'), menuItem('my_appointments'), menuItem('my_schedule'),
        menuItem('packages', { title: 'Liệu trình khách hàng', href: '/admin/packages#treatments' }),
        menuItem('reviews', { title: 'Đánh giá của khách' }),
        menuGroup('Của tôi'), menuItem('register_shift'), menuItem('my_salary'), menuItem('profile'),
    ]
};

for (const role of ['admin', 'manager', 'letan', 'staff']) MENU_CONFIG[role].push(menuItem('security'));

for (const role of ['admin', 'manager', 'letan']) {
    const index = MENU_CONFIG[role].findIndex(item => item.key === 'customers');
    MENU_CONFIG[role].splice(index + 1, 0, menuItem('crm'));
}
for (const role of ['admin', 'manager']) {
    const index = MENU_CONFIG[role].findIndex(item => item.key === 'crm');
    MENU_CONFIG[role].splice(index + 1, 0, menuItem('reports'));
}

/**
 * Xây dựng sidebar menu theo role
 */
function buildSidebar() {
    const role = localStorage.getItem(AUTH_ROLE_KEY);
    const menu = document.getElementById('sidebar-menu');

    if (!role) {
        console.error('❌ No role found');
        logout();
        return;
    }

    if (!menu) {
        console.error('❌ Sidebar menu element not found');
        return;
    }

    // Lấy menu items cho role
    const menuItems = (MENU_CONFIG[role] || []).filter(item =>
        (item.key !== 'security' || window.BINSPA_FEATURES?.staffSecurity) &&
        (item.key !== 'reports' || window.BINSPA_FEATURES?.bi) &&
        (item.key !== 'crm' || window.BINSPA_FEATURES?.crm) &&
        (!['attendance', 'operations', 'my_appointments'].includes(item.key) || window.BINSPA_FEATURES?.employeePortal));

    if (menuItems.length === 0) {
        console.warn(`⚠️ No menu items defined for role: ${role}`);
        menu.innerHTML = '<li><a href="#"><i class="fas fa-exclamation-triangle"></i> <span>Không có menu</span></a></li>';
        return;
    }

    const currentPath = window.location.pathname;

    // Build HTML (mục nhóm là tiêu đề không bấm được)
    const menuHTML = menuItems.map(entry => {
        if (entry.group) {
            return `<li class="sidebar-group" role="presentation">${entry.group}</li>`;
        }
        const targetPath = new URL(entry.href, window.location.origin).pathname;
        const isActive = currentPath === targetPath;
        return `
            <li>
                <a href="${entry.href}" class="${isActive ? 'active' : ''}" ${isActive ? 'aria-current="page"' : ''}>
                    <i class="fas ${entry.icon}" aria-hidden="true"></i>
                    <span>${entry.title}</span>
                </a>
            </li>
        `;
    }).join('');

    menu.innerHTML = menuHTML;
    document.dispatchEvent(new Event('binspa:sidebar-ready'));

    console.log(`✅ Sidebar built for role: ${role} (${menuItems.filter(i => !i.group).length} items)`);
}

// ====== USER INFO DISPLAY ======

/**
 * Cập nhật thông tin user trong header
 */
function updateHeaderInfo() {
    try {
        const userStr = localStorage.getItem(AUTH_USER_KEY);
        const role = localStorage.getItem(AUTH_ROLE_KEY);

        if (!userStr || !role) {
            console.warn('⚠️ Missing user info or role');
            return;
        }

        const user = JSON.parse(userStr);

        // Update username
        const usernameEl = document.getElementById('admin-username');
        if (usernameEl) {
            usernameEl.textContent = user.hoten || user.taikhoan || 'User';
        }

        // Update role
        const roleEl = document.getElementById('admin-role');
        if (roleEl) {
            const roleLabels = {
                'admin': 'Quản trị viên',
                'manager': 'Quản lý',
                'letan': 'Lễ tân',
                'staff': 'Nhân viên'
            };
            roleEl.textContent = roleLabels[role] || role;
        }

        console.log('✅ Header info updated:', user.hoten, role);

    } catch (error) {
        console.error('❌ Error updating header info:', error);
    }
}

// ====== PAGE INITIALIZATION ======

/**
 * Khởi tạo layout khi trang load
 */
function initializeLayout() {
    const currentPath = window.location.pathname;

    console.log('📍 Current path:', currentPath);

    // Bỏ qua kiểm tra nếu đang ở trang login
    if (currentPath.includes(LOGIN_PATH)) {
        console.log('✅ On login page, skipping auth check');
        return;
    }

    // Kiểm tra authentication
    const token = getAdminAuthToken();
    const role = localStorage.getItem(AUTH_ROLE_KEY);
    const user = localStorage.getItem(AUTH_USER_KEY);

    console.log('🔐 Auth check:', {
        token: token ? '✅ Found' : '❌ Not found',
        role: role || '❌ Not found',
        user: user ? '✅ Found' : '❌ Not found'
    });

    // Redirect nếu thiếu thông tin auth
    if (!token || !role) {
        console.log('❌ Missing auth data, redirecting to login...');
        logout();
        return;
    }

    // Kiểm tra token có hợp lệ không
    if (!isTokenValid()) {
        console.log('❌ Invalid or expired token, redirecting to login...');
        logout();
        return;
    }

    console.log('✅ Auth valid, building UI...');

    // Build UI
    buildSidebar();
    updateHeaderInfo();

    // Setup auto-refresh token (optional)
    setupTokenRefresh();
}

/**
 * Setup auto-refresh token trước khi hết hạn
 */
function setupTokenRefresh() {
    // Refresh token mỗi 25 phút (nếu token hết hạn sau 30 phút)
    const REFRESH_INTERVAL = 25 * 60 * 1000; // 25 minutes

    setInterval(async () => {
        if (!isTokenValid()) {
            console.warn('⚠️ Token expired during session');
            logout();
            return;
        }

        // Call API để refresh token (nếu backend hỗ trợ)
        // await refreshAuthToken();

    }, REFRESH_INTERVAL);
}

// ====== EVENT LISTENERS ======

/**
 * Setup các event listeners
 */
function setupEventListeners() {
    // Logout button
    const logoutBtns = document.querySelectorAll('.logout-btn, [data-action="logout"]');
    logoutBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            if (confirm('Bạn có chắc muốn đăng xuất?')) {
                logout();
            }
        });
    });

    // Handle unauthorized API responses globally
    window.addEventListener('unhandledrejection', (event) => {
        if (event.reason && event.reason.status === 401) {
            console.warn('⚠️ Received 401 Unauthorized, logging out...');
            logout();
        }
    });
}

// ====== UTILITY FUNCTIONS ======

/**
 * Format role name thành tiếng Việt
 * @param {string} role - Role key
 * @returns {string} Tên role tiếng Việt
 */
function formatRoleName(role) {
    const roleNames = {
        'admin': 'Quản trị viên',
        'manager': 'Quản lý',
        'letan': 'Lễ tân',
        'staff': 'Nhân viên'
    };
    return roleNames[role] || role;
}

/**
 * Kiểm tra user có quyền truy cập trang hiện tại không
 * @returns {boolean} True nếu có quyền
 */
function checkPageAccess() {
    const currentPath = window.location.pathname;
    const role = localStorage.getItem(AUTH_ROLE_KEY);

    // Define restricted pages
    const restrictions = {
        // letan sees only the gift desk tab there; every other loyalty API stays admin/manager.
        '/admin/loyalty': ['admin', 'manager', 'letan'],
        '/admin/packages': ['admin', 'manager', 'letan', 'staff'],
        '/admin/reviews': ['admin', 'manager', 'staff'],
        '/admin/package-sales': ['admin', 'manager', 'letan'],
        // Same gates as the React screens and role menus.
        '/admin/customers': ['admin', 'manager', 'letan'],
        '/admin/invoices': ['admin', 'manager', 'letan'],
        '/admin/services': ['admin', 'manager'],
        '/admin/skin-service-map': ['admin', 'manager'],
        '/admin/staff': ['admin', 'manager'],
        '/admin/salary': ['admin', 'manager'],
        '/admin/roles': ['admin'],
        '/admin/approve-shifts': ['admin', 'manager']
    };

    for (const [path, allowedRoles] of Object.entries(restrictions)) {
        if (currentPath.includes(path)) {
            if (!allowedRoles.includes(role)) {
                console.warn(`⚠️ Access denied to ${path} for role ${role}`);
                return false;
            }
        }
    }

    return true;
}

// ====== ICON ACCESSIBILITY ======

/**
 * Font Awesome glyphs come from ::before and become a button's accessible name,
 * hiding its title. Mark them decorative, including rows rendered later.
 */
function hideDecorativeIcons(root) {
    const selector = 'i.fas:not([aria-hidden]), i.far:not([aria-hidden]), i.fab:not([aria-hidden])';
    if (root.matches?.(selector)) root.setAttribute('aria-hidden', 'true');
    root.querySelectorAll?.(selector).forEach(icon => icon.setAttribute('aria-hidden', 'true'));
}

// ====== DOM READY ======

document.addEventListener('DOMContentLoaded', function () {
    console.log('🚀 Admin layout initializing...');
    hideDecorativeIcons(document);
    new MutationObserver(records => records.forEach(record =>
        record.addedNodes.forEach(node => node.nodeType === 1 && hideDecorativeIcons(node))
    )).observe(document.body, { childList: true, subtree: true });

    // Small delay để đảm bảo DOM đã sẵn sàng
    setTimeout(() => {
        initializeLayout();
        setupEventListeners();

        // Check page access
        if (!checkPageAccess()) {
            alert('Bạn không có quyền truy cập trang này!');
            window.location.href = '/admin/dashboard';
        }

        console.log('✅ Admin layout initialized successfully');
    }, 100);
});

// ====== EXPORT (nếu cần) ======
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        getAuthHeaders,
        hasRole,
        logout,
        isTokenValid
    };
}
