// ==================== TOAST NOTIFICATION SYSTEM ====================
const Toast = {
    container: null,
    
    // Initialize toast container
    init() {
        if (!this.container) {
            this.container = document.createElement('div');
            this.container.className = 'toast-container';
            document.body.appendChild(this.container);
        }
    },
    
    // Show toast notification
    show(type, title, message, duration = 4000) {
        this.init();
        
        // Create toast element
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        
        // Icon based on type
        const icons = {
            success: '<i class="fas fa-check"></i>',
            error: '<i class="fas fa-times"></i>',
            warning: '<i class="fas fa-exclamation"></i>',
            info: '<i class="fas fa-info"></i>'
        };
        
        toast.innerHTML = `
            <div class="toast-icon">${icons[type] || icons.info}</div>
            <div class="toast-content">
                ${title ? `<div class="toast-title">${this.escapeHtml(title)}</div>` : ''}
                <div class="toast-message">${this.escapeHtml(message)}</div>
            </div>
            <button class="toast-close" onclick="Toast.remove(this.parentElement)">
                <i class="fas fa-times"></i>
            </button>
            ${duration > 0 ? `<div class="toast-progress" style="animation-duration: ${duration}ms;"></div>` : ''}
        `;
        
        // Add to container
        this.container.appendChild(toast);
        
        // Auto remove after duration
        if (duration > 0) {
            setTimeout(() => {
                this.remove(toast);
            }, duration);
        }
        
        return toast;
    },
    
    // Remove toast
    remove(toast) {
        if (!toast || !toast.parentElement) return;
        
        toast.classList.add('removing');
        setTimeout(() => {
            if (toast.parentElement) {
                toast.parentElement.removeChild(toast);
            }
        }, 300);
    },
    
    // Helper to escape HTML
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },
    
    // Shortcut methods
    success(message, title = 'Thành công!', duration = 4000) {
        return this.show('success', title, message, duration);
    },
    
    error(message, title = 'Lỗi!', duration = 5000) {
        return this.show('error', title, message, duration);
    },
    
    warning(message, title = 'Cảnh báo!', duration = 4500) {
        return this.show('warning', title, message, duration);
    },
    
    info(message, title = 'Thông tin', duration = 4000) {
        return this.show('info', title, message, duration);
    },
    
    // Clear all toasts
    clear() {
        if (this.container) {
            this.container.innerHTML = '';
        }
    }
};

// ==================== USAGE EXAMPLES ====================
/*
// Success toast
Toast.success('Đặt lịch hẹn thành công!');

// Error toast
Toast.error('Vui lòng chọn ít nhất một dịch vụ!');

// Warning toast
Toast.warning('Token sắp hết hạn, vui lòng đăng nhập lại!');

// Info toast
Toast.info('Đang tải dữ liệu...');

// Custom duration (in milliseconds)
Toast.success('Đã lưu!', 'Thành công!', 2000);

// No auto-dismiss (duration = 0)
Toast.error('Lỗi nghiêm trọng!', 'Lỗi!', 0);

// With custom title
Toast.success('Thông tin đã được cập nhật', 'Cập nhật thành công!');
*/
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

// ==================== GLOBAL VARIABLES ====================
let currentLang = 'vi';
let currentConversationId = null;
let customerChatSending=false;
let conversationConnection=null, unreadRefreshVersion=0;
let unreadCount = 0; // Số tin nhắn chưa đọc
let chatRefreshInterval = null; // Interval để refresh tin nhắn

// ==================== INIT ====================
document.addEventListener('DOMContentLoaded', function() {
    initTheme(); // Khởi tạo chế độ Night Spa Dark Mode nếu được lưu
    initLang(); // Khởi tạo ngôn ngữ đã lưu (VI/EN)
    initNavbar();
    initDropdowns();
    loadServices();
    initSmoothScroll();
    checkLoginStatus(); // Kiểm tra đăng nhập và load unread count
    setupChatRefresh(); // Setup auto-refresh cho chat
    setupChatInput(); // Setup input handler
    initSpaMusic(); // Khởi tạo âm thanh Spa thư giãn duy trì giữa các trang
});


// ==================== NAVBAR ====================
function initNavbar() {
    const navbar = document.getElementById('navbar');
    if (!navbar) return;
    
    window.addEventListener('scroll', function() {
        if (window.scrollY > 50) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
    });
}

// ==================== DROPDOWNS ====================
function initDropdowns() {
    const langBtn = document.getElementById('langBtn');
    const langDropdown = document.getElementById('langDropdown');
    
    if (langBtn && langDropdown) {
        langBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            langDropdown.classList.toggle('show');
            const userDropdown = document.getElementById('userDropdown');
            if (userDropdown) userDropdown.classList.remove('show');
        });
    }
    
    const userBtn = document.getElementById('userBtn');
    const userDropdown = document.getElementById('userDropdown');
    
    if (userBtn && userDropdown) {
        userBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            userDropdown.classList.toggle('show');
            if (langDropdown) langDropdown.classList.remove('show');
        });
    }
    
    const mobileMenuBtn = document.getElementById('mobileMenuBtn');
    const navMenu = document.getElementById('navMenu');

    const closeMobileMenu = () => {
        if (!mobileMenuBtn || !navMenu) return;
        const restoreFocus = navMenu.classList.contains('show') && navMenu.contains(document.activeElement);
        navMenu.classList.remove('show');
        mobileMenuBtn.setAttribute('aria-expanded', 'false');
        mobileMenuBtn.setAttribute('aria-label', 'Open menu');
        const icon = mobileMenuBtn.querySelector('i');
        if (icon) {
            icon.classList.remove('fa-times');
            icon.classList.add('fa-bars');
        }
        document.body.classList.remove('menu-open');
        if (restoreFocus) mobileMenuBtn.focus({preventScroll:true});
    };
    
    if (mobileMenuBtn && navMenu) {
        mobileMenuBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            const isOpen = navMenu.classList.toggle('show');
            mobileMenuBtn.setAttribute('aria-expanded', String(isOpen));
            mobileMenuBtn.setAttribute('aria-label', isOpen ? 'Close menu' : 'Open menu');
            const icon = mobileMenuBtn.querySelector('i');
            if (icon) {
                icon.classList.toggle('fa-bars', !isOpen);
                icon.classList.toggle('fa-times', isOpen);
            }
            document.body.classList.toggle('menu-open', isOpen);
            if (isOpen && e.detail === 0) {
                const firstLink = navMenu.querySelector('a');
                firstLink?.focus({preventScroll:true});
                if (document.activeElement !== firstLink) window.requestAnimationFrame(() => {
                    if (navMenu.classList.contains('show')) firstLink?.focus({preventScroll:true});
                });
            }
        });

        navMenu.addEventListener('click', function(e) {
            e.stopPropagation();
            if (e.target.closest('.nav-link')) closeMobileMenu();
        });

        window.addEventListener('resize', function() {
            if (window.innerWidth > 900) closeMobileMenu();
        });
    }
    
    document.addEventListener('click', function() {
        if (langDropdown) langDropdown.classList.remove('show');
        if (userDropdown) userDropdown.classList.remove('show');
        closeMobileMenu();
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') closeMobileMenu();
    });
}

// ==================== LANGUAGE (i18n) ====================
// Shared customer language engine observes static and asynchronously loaded UI.
// Compatibility functions remain for existing inline handlers and renderers.
function initLang() {
    changeLang(localStorage.getItem('spa_lang') || 'vi');
}

function changeLang(lang) {
    currentLang = lang === 'en' ? 'en' : 'vi';
    localStorage.setItem('spa_lang', currentLang);
    document.documentElement.lang = currentLang;
    const label = document.getElementById('currentLang');
    if (label) label.textContent = currentLang.toUpperCase();
    window.CustomerLanguage?.set(currentLang);
    document.getElementById('langDropdown')?.classList.remove('show');
}

function translateDOM() {
    window.CustomerLanguage?.refresh();
}

// ==================== SERVICES ====================
async function loadServices() {
    if (window.location.pathname !== '/') return;
    try {
        const fetcher = window.CustomerAuth ? window.CustomerAuth.fetch.bind(window.CustomerAuth) : fetch;
        const response = await fetcher('/api/services?page=1&per_page=6&images=url', {headers: getAuthHeaders(false)});
        if (!response.ok) throw new Error('Services unavailable');
        const data = await response.json();
        
        if (data.success && data.services) {
            allServices = data.services;
            displayServices(allServices.slice(0, 6));
        } else throw new Error('Services unavailable');
    } catch (error) {
        console.error('Error loading services:', error);
        const grid = document.getElementById('servicesGrid');
        if (window.CustomerCatalog && grid) grid.innerHTML = '<div role="alert"><p>Chưa tải được dịch vụ. Vui lòng thử lại.</p><button type="button" class="btn btn-outline" onclick="loadServices()">Thử lại</button></div>';
    }
}

function displayServices(services) {
    const servicesGrid = document.getElementById('servicesGrid');
    if (!servicesGrid) return;

    if (window.CustomerCatalog) {
        servicesGrid.innerHTML = services.map(service => window.CustomerCatalog.serviceCard(service)).join('') || '<p role="status">Chưa có dịch vụ. Vui lòng quay lại sau.</p>';
        if (typeof changeLang === 'function') changeLang(localStorage.getItem('spa_lang') || 'vi');
        return;
    }
    
    servicesGrid.innerHTML = services.map(service => {
        return `
            <div class="service-card" data-service-id="${service.madv}" onclick="viewServiceDetail(${service.madv})">
                <div class="service-image-container">
                    <img src="${escapeHtml(window.CustomerCatalog?.serviceImage(service) || service.image_url || (service.anhdichvu ? (service.anhdichvu.startsWith('data:image/') ? service.anhdichvu : 'data:image/jpeg;base64,' + service.anhdichvu) : '/static/images/service-placeholder.svg'))}"
                         alt="${service.tendv}" 
                         class="service-image"
                         onerror="this.src='/static/images/service-placeholder.svg'">
                </div>
                <div class="service-content">
                    <h3 class="service-name">${service.tendv}</h3>
                    <p class="service-description">${service.mota || 'Dịch vụ chất lượng cao tại Bin Spa'}</p>
                    
                    <div class="service-meta">
                        <div class="service-price">${formatPrice(service.gia)}</div>
                        ${service.thoiluong ? `
                            <div class="service-duration">
                                <i class="fas fa-clock"></i>
                                <span>${service.thoiluong} phút</span>
                            </div>
                        ` : ''}
                    </div>
                    
                    <div class="service-actions">
                        <a href="/appointments/create?service=${service.madv}" class="btn btn-primary" onclick="event.stopPropagation()">
                            <i class="fas fa-calendar-check"></i> Đặt lịch
                        </a>
                        <button class="btn btn-outline" onclick="event.stopPropagation(); openQuickView(${service.madv})">
                            <i class="fas fa-eye"></i> Xem nhanh
                        </button>
                    </div>
                </div>
            </div>
        `;
    }).join('');

    if (typeof currentLang !== 'undefined' && currentLang === 'en') {
        translateDOM('en');
    }
}

function viewServiceDetail(serviceId) {
    window.location.href = `/services/${serviceId}`;
}

// ==================== QUICK VIEW MODAL ====================
let quickViewTrigger = null;
let quickViewPreviousOverflow = '';
const quickViewInert = new Map();
function quickViewKeys(event) {
    const modal = document.getElementById('quickViewModal');
    if (!modal?.classList.contains('show')) return;
    if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeQuickView(); }
    if (event.key === 'Tab') {
        const nodes = [...modal.querySelectorAll('button, a[href], input, [tabindex="0"]')].filter(el => !el.disabled && el.getClientRects().length);
        const first = nodes[0], last = nodes[nodes.length - 1];
        if (!first) { event.preventDefault(); modal.querySelector('[role="dialog"]').focus(); return; }
        if (event.shiftKey && (document.activeElement === first || !modal.contains(document.activeElement))) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && (document.activeElement === last || !modal.contains(document.activeElement))) { event.preventDefault(); first.focus(); }
    }
}
function openQuickView(serviceId) {
    let service = allServices.find(s => s.madv === serviceId);
    if (!service && pickerServicesMap[serviceId]) {
        service = pickerServicesMap[serviceId];
    }
    if (!service) return;

    const modal = document.getElementById('quickViewModal');
    window.CustomerRecommendations?.track('view_service', {madv: Number(serviceId)});
    const body = document.getElementById('quickViewBody');
    if (!modal || !body) return;

    const imgSrc = escapeHtml(window.CustomerCatalog?.serviceImage(service) || service.image_url || (service.anhdichvu ? (service.anhdichvu.startsWith('data:image/') ? service.anhdichvu : 'data:image/jpeg;base64,' + service.anhdichvu) : '/static/images/service-placeholder.svg'));
    
    body.innerHTML = `
        <div class="quick-view-grid">
            <div class="quick-view-img-box">
                <img src="${imgSrc}" alt="${escapeHtml(service.tendv)}" onerror="this.src='/static/images/service-placeholder.svg'">
            </div>
            <div class="quick-view-info">
                <span class="quick-view-tag"><i class="fas fa-spa"></i> Dịch Vụ Cao Cấp Bin Spa</span>
                <h2 id="quickViewTitle" class="quick-view-title">${escapeHtml(service.tendv)}</h2>
                <div class="quick-view-meta">
                    <span class="quick-view-price">${formatPrice(service.gia)}</span>
                    <span class="quick-view-duration"><i class="far fa-clock"></i> ${service.thoiluong || 60} phút</span>
                </div>
                <p class="quick-view-desc">${escapeHtml(service.mota || 'Trải nghiệm liệu trình thư giãn và chăm sóc sức khỏe toàn diện với công nghệ tự nhiên tại Bin Spa & Wellness.')}</p>
                <div class="quick-view-features">
                    <div><i class="fas fa-check-circle"></i> Kỹ thuật viên lành nghề</div>
                    <div><i class="fas fa-check-circle"></i> 100% thảo dược thiên nhiên</div>
                    <div><i class="fas fa-check-circle"></i> Trà thảo mộc đón tiếp miễn phí</div>
                </div>
                <div class="quick-view-cta">
                    <a href="/appointments/create?service=${service.madv}" class="btn btn-primary btn-block">
                        <i class="fas fa-calendar-check"></i> ĐẶT LỊCH HẸN NGAY
                    </a>
                </div>
            </div>
        </div>
    `;
    
    if (!modal.classList.contains('show')) {
        quickViewTrigger = document.activeElement;
        quickViewPreviousOverflow = document.body.style.overflow;
        for (const sibling of document.body.children) {
            if (sibling !== modal && sibling instanceof HTMLElement && !['SCRIPT', 'STYLE', 'LINK'].includes(sibling.tagName)) {
                quickViewInert.set(sibling, sibling.inert);
                sibling.inert = true;
            }
        }
    }
    modal.classList.add('show');
    modal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
    modal.querySelector('.quick-view-close')?.focus({preventScroll: true});
    document.addEventListener('keydown', quickViewKeys, true);

    if (typeof currentLang !== 'undefined' && currentLang === 'en') {
        translateDOM('en');
    }
}

function closeQuickView(e) {
    if (e && e.target && e.target.closest('.quick-view-content')) return;
    const modal = document.getElementById('quickViewModal');
    if (modal) { modal.classList.remove('show'); modal.setAttribute('aria-hidden', 'true'); }
    document.removeEventListener('keydown', quickViewKeys, true);
    document.body.style.overflow = quickViewPreviousOverflow;
    for (const [element, previous] of quickViewInert) element.inert = previous;
    quickViewInert.clear();
    if (quickViewTrigger?.isConnected) quickViewTrigger.focus();
    quickViewTrigger = null;
}

// ==================== GIAO DIỆN ====================
// Đã bỏ chế độ tối: luôn dùng giao diện sáng và xóa lựa chọn tối cũ còn lưu trong trình duyệt.
function initTheme() {
    document.body.classList.remove('dark-theme');
    try { localStorage.removeItem('spa_theme'); } catch (e) { /* bỏ qua */ }
}

function formatPrice(price) {
    return new Intl.NumberFormat('vi-VN', { 
        style: 'currency', 
        currency: 'VND' 
    }).format(parseFloat(price));
}

// ==================== SMOOTH SCROLL ====================
function initSmoothScroll() {
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            const href = this.getAttribute('href');
            if (!href || href === '#' || this.classList.contains('skip-link')) return;
            const target = document.getElementById(href.slice(1));
            if (target) {
                e.preventDefault();
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
}

function toggleChat() {
    const chatBox = document.getElementById('chatBox');
    if (!chatBox) return;
    
    chatBox.classList.toggle('show');
    
    if (chatBox.classList.contains('show')) {
        document.dispatchEvent(new CustomEvent('binspa:open-human-chat'));
        loadOrCreateConversation();
    }
}

function openChat() {
    const chatBox = document.getElementById('chatBox');
    if (!chatBox) return;
    
    chatBox.classList.add('show');
    document.dispatchEvent(new CustomEvent('binspa:open-human-chat'));
    loadOrCreateConversation();
}

async function loadOrCreateConversation() {
    if(currentConversationId)return loadMessages(currentConversationId);
    if(conversationConnection)return conversationConnection;
    conversationConnection=(async()=>{
    try {
        const token = getAuthToken();
        const chatInputArea = document.querySelector('.chat-input-area');

        if (!token) {
            const chatMessages = document.getElementById('chatMessages');
            if (chatMessages) {
                chatMessages.innerHTML = `
                    <div class="chat-login-prompt">
                        <i class="fas fa-lock" style="font-size: 36px; color: #D4AF37; margin-bottom: 12px;"></i>
                        <p>Vui lòng đăng nhập để sử dụng tính năng chat</p>
                        <a href="/auth/login" class="btn btn-primary">Đăng nhập</a>
                    </div>
                `;
            }
            if (chatInputArea) {
                chatInputArea.style.display = 'none';
            }
            return;
        }

        if (chatInputArea) {
            chatInputArea.style.display = 'flex';
        }

        // Gọi API để lấy hoặc tạo conversation
        const response = await window.CustomerAuth.fetch('/api/chat/conversations', {
            method: 'POST',
            headers: getAuthHeaders(true)
        });
        
        const data = await response.json();
        
        if (data.success && data.conversation) {
            currentConversationId = data.conversation.maht;
            await loadMessages(currentConversationId);
        } else {
            showChatMessage('bot', 'Không thể kết nối. Vui lòng thử lại!');
        }
    } catch (error) {
        console.error('Error loading/creating conversation:', error);
        showChatMessage('bot', 'Có lỗi xảy ra. Vui lòng thử lại!');
    }
    })();
    try{return await conversationConnection;}finally{conversationConnection=null;}
}

async function sendQuickReply(text) {
    const chatInput = document.getElementById('chatInput');
    if (chatInput) {
        chatInput.value = text;
        await sendMessage();
    }
}

async function loadMessages(conversationId) {
    if(document.hidden || conversationId!==currentConversationId || !document.getElementById('chatBox')?.classList.contains('show'))return;
    try {
        const response = await window.CustomerAuth.fetch(`/api/chat/conversations/${conversationId}/messages`, {
            headers: getAuthHeaders(false)
        });
        
        const data = await response.json();
        if(conversationId!==currentConversationId || document.hidden || !document.getElementById('chatBox')?.classList.contains('show'))return;
        if (data.success && data.messages) {
            updateUnreadCount();
            const chatMessages = document.getElementById('chatMessages');
            if (!chatMessages) return;
            
            chatMessages.innerHTML = data.messages.map(msg => {
                const isCustomer = msg.is_customer || msg.nguoigui_makh !== undefined;
                const messageClass = isCustomer ? 'user-message' : 'bot-message';
                const timeStr = formatMessageTime(msg.thoigiangui || msg.thoigian);
                
                return `
                    <div class="chat-message ${messageClass}">
                        <div class="message-content">
                            <div class="message-text">
                                ${renderMessageHTML(msg.noidung)}
                            </div>
                            <span class="message-time">${timeStr}</span>
                        </div>
                    </div>
                `;
            }).join('');
            
            // Scroll to bottom
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
    } catch (error) {
        console.error('Error loading messages:', error);
    }
}

function renderMessageHTML(content) {
    if (!content) return '';
    
    // Kiểm tra tin nhắn Rich Card dạng [SERVICE_CARD:madv|tendv|gia|thoiluong|imgUrl]
    const cardMatch = content.match(/^\[SERVICE_CARD:(.+?)\|(.+?)\|(.+?)\|(.+?)\|(.+?)\]\s*([\s\S]*)$/);
    if (cardMatch) {
        const madv = cardMatch[1];
        const tendv = cardMatch[2];
        const gia = cardMatch[3];
        const thoiluong = cardMatch[4];
        const imgUrl = cardMatch[5];
        const textMsg = cardMatch[6];
        return `
            <div class="chat-service-card">
                <img src="${imgUrl}" class="chat-card-img" alt="${escapeHtml(tendv)}" onerror="this.src='/static/images/service-placeholder.svg'">
                <div class="chat-card-body">
                    <div class="chat-card-title">${escapeHtml(tendv)}</div>
                    <div class="chat-card-meta">
                        <span class="chat-card-price">${formatPrice(gia)}</span>
                        <span class="chat-card-duration"><i class="far fa-clock"></i> ${thoiluong} phút</span>
                    </div>
                    <a href="/appointments/create?service=${madv}" class="chat-card-book-btn">
                        <i class="fas fa-calendar-check"></i> Đặt lịch ngay
                    </a>
                </div>
            </div>
            ${textMsg ? `<p>${escapeHtml(textMsg)}</p>` : ''}
        `;
    }

    // Kiểm tra tin nhắn có chứa thẻ ảnh [IMG:url]
    const imgMatch = content.match(/^\[IMG:(.+?)\]\s*([\s\S]*)$/);
    if (imgMatch) {
        const imgUrl = imgMatch[1];
        const textMsg = imgMatch[2];
        return `
            <div class="message-image-wrapper">
                <img src="${imgUrl}" class="chat-message-image" alt="Dịch vụ" onerror="this.parentElement.style.display='none'">
            </div>
            ${textMsg ? `<p>${escapeHtml(textMsg)}</p>` : ''}
        `;
    }
    
    return `<p>${escapeHtml(content)}</p>`;
}

function showTypingIndicator() {
    const chatMessages = document.getElementById('chatMessages');
    if (!chatMessages || document.getElementById('typingIndicator')) return;
    
    const html = `
        <div class="chat-message bot-message" id="typingIndicator">
            <div class="message-content typing-bubble">
                <div class="typing-dots">
                    <span></span><span></span><span></span>
                </div>
            </div>
        </div>
    `;
    chatMessages.insertAdjacentHTML('beforeend', html);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function hideTypingIndicator() {
    const el = document.getElementById('typingIndicator');
    if (el) el.remove();
}

function showChatMessage(type, message) {
    const chatMessages = document.getElementById('chatMessages');
    if (!chatMessages) return;
    
    const messageClass = type === 'user' ? 'user-message' : 'bot-message';
    const timeStr = new Date().toLocaleTimeString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', hour: '2-digit', minute: '2-digit' });
    const messageHtml = `
        <div class="chat-message ${messageClass}">
            <div class="message-content">
                <div class="message-text">
                    ${renderMessageHTML(message)}
                </div>
                <span class="message-time">${timeStr}</span>
            </div>
        </div>
    `;
    
    chatMessages.insertAdjacentHTML('beforeend', messageHtml);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function sendMessage() {
    const chatInput = document.getElementById('chatInput');
    if (!chatInput || customerChatSending) return;
    
    const message = chatInput.value.trim();
    if (!message) return;
    
    customerChatSending=true;
    const sendButton=document.querySelector('.chat-send-btn');if(sendButton)sendButton.disabled=true;
    try {
    if (!currentConversationId) {
        showChatMessage('bot', 'Đang kết nối...');
        await loadOrCreateConversation();
        if (!currentConversationId) return;
    }
    
    // Hiển thị tin nhắn ngay lập tức
    showChatMessage('user', message);
    chatInput.value = '';
    
        const conversationId=currentConversationId;
        const response = await window.CustomerAuth.fetch(`/api/chat/conversations/${currentConversationId}/messages`, {
            method: 'POST',
            headers: getAuthHeaders(true),
            body: JSON.stringify({ noidung: message })
        });
        
        const data = await response.json();
        
        if (!response.ok || !data.success) {
            if(response.status<500){chatInput.value=message;showChatMessage('bot', data.message||'Chưa gửi được tin nhắn.');}
            else {await loadMessages(conversationId);showChatMessage('bot','Chưa xác định kết quả gửi. Hãy kiểm tra lịch sử trước khi gửi lại.');}
        }else await loadMessages(conversationId);
    } catch (error) {
        await loadMessages(currentConversationId);
        showChatMessage('bot', 'Chưa xác định kết quả gửi. Hãy kiểm tra lịch sử trước khi gửi lại.');
    } finally {customerChatSending=false;if(sendButton)sendButton.disabled=false;}
}

// ✅ FIX: Cập nhật số tin nhắn chưa đọc
async function updateUnreadCount() {
    const version=++unreadRefreshVersion;
    try {
        const token = getAuthToken();
        if (!token) {
            unreadCount = 0;
            updateUnreadBadge();
            return;
        }

        const response = await window.CustomerAuth.fetch('/api/chat/conversations', {
            headers: getAuthHeaders(false)
        });
        
        const data = await response.json();
        
        if (data.success && data.conversations && version===unreadRefreshVersion && token===getAuthToken()) {
            // Tính tổng số tin nhắn chưa đọc từ tất cả conversations
            unreadCount = data.conversations.reduce((total, conv) => {
                return total + (conv.unread_count || 0);
            }, 0);
            
            console.log('Unread count updated:', unreadCount); // Debug log
            updateUnreadBadge();
        }
    } catch (error) {
        console.error('Error updating unread count:', error);
    }
}

function updateUnreadBadge() {
    const chatButton = document.getElementById('chatFloat');
    if (!chatButton) {
        console.warn('❌ Chat button not found!');
        return;
    }
    
    let badge = chatButton.querySelector('.chat-unread-badge');
    
    if (unreadCount > 0) {
        if (!badge) {
            badge = document.createElement('span');
            badge.className = 'chat-unread-badge';
            chatButton.appendChild(badge);
        }
        
        badge.textContent = unreadCount > 99 ? '99+' : unreadCount;
        badge.style.display = 'flex';
        badge.style.animation = 'badgeBounceIn 0.5s ease';
        
        console.log('✅ Badge displayed:', unreadCount);
    } else {
        if (badge) {
            badge.style.display = 'none';
        }
        console.log('✅ Badge hidden (no unread)');
    }
}


// ✅ FIX: Setup auto-refresh cho chat và unread count
function setupChatRefresh() {
    clearInterval(chatRefreshInterval);
    // Cập nhật unread count ngay lập tức
    updateUnreadCount();
    
    // Cập nhật unread count mỗi 10 giây
    chatRefreshInterval = setInterval(async () => {
        if (document.hidden || !getAuthToken()) return;
        await updateUnreadCount();
        
        // Nếu chat đang mở và có conversation, refresh tin nhắn
        const chatBox = document.getElementById('chatBox');
        if (chatBox && chatBox.classList.contains('show') && currentConversationId) {
            await loadMessages(currentConversationId);
        }
    }, 10000); // 10 giây
}
window.addEventListener('pagehide', () => { clearInterval(chatRefreshInterval); chatRefreshInterval = null; });
// Back/Forward can restore the same document after pagehide stopped its polling.
window.addEventListener('pageshow', event => {
    if (event.persisted && getAuthToken()) setupChatRefresh();
});

// Setup chat input handler
function setupChatInput() {
    const chatInput = document.getElementById('chatInput');
    if (chatInput) {
        chatInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });
    }
}

// Cleanup khi rời trang
window.addEventListener('beforeunload', function() {
    if (chatRefreshInterval) {
        clearInterval(chatRefreshInterval);
    }
});

// ==================== SERVICE PICKER ====================
let pickerServicesMap = {};
let pickerServicesLoaded = false, pickerServicesPromise = null;

function toggleServicePicker() {
    const servicePicker = document.getElementById('servicePicker');
    if (!servicePicker) return;
    
    servicePicker.classList.toggle('show');
    if (servicePicker.classList.contains('show')) void loadServicePicker();
}

async function loadServicePicker() {
    const servicePickerList = document.getElementById('servicePickerList');
    if (!servicePickerList || pickerServicesLoaded) return;
    if (pickerServicesPromise) return pickerServicesPromise;
    servicePickerList.innerHTML = '<p role="status">Đang tải dịch vụ…</p>';
    pickerServicesPromise = (async () => {
        const response = await fetch('/api/services?images=url');
        if (!response.ok) throw new Error('Services unavailable');
        const data = await response.json();
        
        if (data.success && data.services) {
            pickerServicesMap = {};
            servicePickerList.innerHTML = data.services.map(service => {
                pickerServicesMap[service.madv] = service;
                const imgSrc = escapeHtml(window.CustomerCatalog?.serviceImage(service) || service.image_url || (service.anhdichvu ? (service.anhdichvu.startsWith('data:image/') ? service.anhdichvu : 'data:image/jpeg;base64,' + service.anhdichvu) : '/static/images/service-placeholder.svg'));
                const safeName = escapeHtml(service.tendv);
                return `
                    <div class="service-picker-item" onclick="selectService(${service.madv})">
                        <img src="${imgSrc}" 
                             alt="${safeName}" 
                             class="service-picker-image"
                             loading="lazy"
                             onerror="this.src='/static/images/service-placeholder.svg'">
                        <div class="service-picker-info">
                            <div class="service-picker-name">${safeName}</div>
                            <div class="service-picker-price">${formatPrice(service.gia)}</div>
                        </div>
                    </div>
                `;
            }).join('');
            pickerServicesLoaded = true;
        } else throw new Error('Services unavailable');
    })().catch(error => {
        servicePickerList.innerHTML = '<p role="alert">Chưa tải được dịch vụ.</p><button type="button" onclick="loadServicePicker()">Thử lại</button>';
        console.error('Error loading service picker:', error);
    }).finally(() => { pickerServicesPromise = null; });
    return pickerServicesPromise;
}

function selectService(serviceId) {
    const service = pickerServicesMap[serviceId];
    const input = document.getElementById('chatInput');
    if (input) {
        if (service) {
            const imgSrc = escapeHtml(window.CustomerCatalog?.serviceImage(service) || service.image_url || (service.anhdichvu ? (service.anhdichvu.startsWith('data:image/') ? service.anhdichvu : 'data:image/jpeg;base64,' + service.anhdichvu) : '/static/images/service-placeholder.svg'));
            const duration = service.thoiluong || 60;
            input.value = `[SERVICE_CARD:${service.madv}|${service.tendv}|${service.gia}|${duration}|${imgSrc}] Tôi muốn đặt lịch dịch vụ: ${service.tendv}`;
        } else {
            input.value = `Tôi muốn đặt lịch dịch vụ`;
        }
        toggleServicePicker();
        sendMessage();
    }
}

// ==================== SPA MUSIC PLAYER ====================
function initSpaMusic() {
    const audio = document.getElementById('spaAudio');
    const musicBtn = document.getElementById('musicFloat');
    const musicIcon = document.getElementById('musicIcon');
    if (!audio || !musicBtn) return;

    // Mặc định phát nhạc ngoại trừ khi người dùng chủ động TẮT ('false')
    const musicState = localStorage.getItem('spa_music_enabled');
    const shouldPlay = !document.body.classList.contains('customer-ui') && (musicState === null || musicState === 'true');

    if (shouldPlay) {
        audio.volume = 0.35; // Âm lượng 35% vừa phải
        audio.play().then(() => {
            musicBtn.classList.add('playing');
            if (musicIcon) musicIcon.className = 'fas fa-volume-up';
        }).catch(() => {
            // Khi trình duyệt chặn autoplay, tự động phát nhạc ngay khi người dùng chạm/click bất kỳ đâu
            const startOnInteraction = () => {
                if (audio.paused && (localStorage.getItem('spa_music_enabled') !== 'false')) {
                    audio.play().then(() => {
                        musicBtn.classList.add('playing');
                        if (musicIcon) musicIcon.className = 'fas fa-volume-up';
                    }).catch(() => {});
                }
                document.removeEventListener('click', startOnInteraction);
                document.removeEventListener('touchstart', startOnInteraction);
            };
            document.addEventListener('click', startOnInteraction);
            document.addEventListener('touchstart', startOnInteraction);
        });
    } else {
        audio.pause();
        musicBtn.classList.remove('playing');
        if (musicIcon) musicIcon.className = 'fas fa-music';
    }
}

function toggleSpaMusic() {
    const audio = document.getElementById('spaAudio');
    const musicBtn = document.getElementById('musicFloat');
    const musicIcon = document.getElementById('musicIcon');
    if (!audio || !musicBtn) return;
    
    if (audio.paused) {
        audio.volume = 0.35;
        audio.play().then(() => {
            localStorage.setItem('spa_music_enabled', 'true');
            musicBtn.classList.add('playing');
            if (musicIcon) musicIcon.className = 'fas fa-volume-up';
            if (window.Toast) Toast.show('info', 'Âm thanh Spa', 'Đã bật nhạc thiền thư giãn 🌿');
        }).catch(err => {
            console.log('Audio playback error:', err);
        });
    } else {
        audio.pause();
        localStorage.setItem('spa_music_enabled', 'false');
        musicBtn.classList.remove('playing');
        if (musicIcon) musicIcon.className = 'fas fa-music';
        if (window.Toast) Toast.show('info', 'Âm thanh Spa', 'Đã tắt nhạc thư giãn');
    }
}

// ==================== SMART NEED-BASED SERVICE FILTERING ====================
function filterServices(category, btn) {
    const buttons = document.querySelectorAll('.smart-filters .filter-chip');
    buttons.forEach(b => { b.classList.toggle('active', b === btn); b.setAttribute('aria-pressed', String(b === btn)); });
    displayServices(allServices.filter(service => category === 'all' || service.category_slug === category).slice(0, 6));
}

// ==================== LOGOUT ====================
async function logout() {
    clearInterval(chatRefreshInterval);
    chatRefreshInterval = null;
    currentConversationId = null;
    unreadCount = 0;
    sessionStorage.removeItem('binspa.pending-booking');
    if (window.CustomerAuth?.logout) return window.CustomerAuth.logout();
    if (window.CustomerAuth) {
        window.CustomerAuth.clearLocalSession();
    } else {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user_info');
    }
    
    try {
        await fetch('/api/auth/logout', {
            method: 'POST',
            headers: getAuthHeaders(false)
        });
    } catch (error) {
        console.error('Error logging out on server:', error);
    }
    
    window.location.href = '/';
}

// ==================== CHECK LOGIN STATUS ====================
async function checkLoginStatus() {
    const ticket = window.CustomerAuth?.generation();
    try {
        let token = getAuthToken();
        
        if (!token) {
            token = window.CustomerAuth
                ? await window.CustomerAuth.restoreAccessToken()
                : null;
            if (!token) {
                console.log('Chưa đăng nhập');
                return;
            }
        }

        const response = await window.CustomerAuth.fetch('/api/profile', {
            headers: getAuthHeaders(false)
        });
        
        if (!response.ok) {
            if (response.status === 401 || response.status === 422) {
                window.CustomerAuth.clearLocalSession();
                console.log('Phiên đăng nhập không hợp lệ');
            }
            return;
        }
        
        const data = await response.json();
        if (window.CustomerAuth?.isLoggedOut() || ticket !== window.CustomerAuth?.generation()) return;
        
        if (data.success && data.user) {
            // Cập nhật UI khi đã đăng nhập
            const userBtn = document.getElementById('userBtn');
            const userDropdown = document.getElementById('userDropdown');
            
            if (userBtn) {
                userBtn.innerHTML = `
                    ${data.user.anhdaidien ? 
                        `<img src="/api/profile/avatar/${data.user.anhdaidien}" alt="Avatar" class="user-avatar" onerror="this.onerror=null; this.src='/static/images/default-avatar.svg';">` : 
                        '<img src="/static/images/default-avatar.svg" alt="Avatar" class="user-avatar">'}
                    <i class="fas fa-chevron-down"></i>
                `;
            }
            if (userDropdown) {
                userDropdown.innerHTML = `
                    <a href="/profile" data-lang-vi="Thông tin cá nhân" data-lang-en="Profile">
                        <i class="fas fa-user"></i> Thông tin cá nhân
                    </a>
                    <a href="#" onclick="logout()" data-lang-vi="Đăng xuất" data-lang-en="Logout">
                        <i class="fas fa-sign-out-alt"></i> Đăng xuất
                    </a>
                `;
            }
            
            localStorage.setItem('user_info', JSON.stringify(data.user));
            
            // ✅ FIX: Load unread count ngay sau khi đăng nhập
            await updateUnreadCount();
        } else {
            window.CustomerAuth.clearLocalSession();
        }
        
    } catch (error) {
        console.error('Error checking login status:', error);
    }
}

window.addEventListener('customer-logout', () => {
    // Remove account data immediately, even while the logout request is offline.
    const content = document.getElementById('customer-content');
    if (content) content.innerHTML = '<p>Đã đăng xuất. <a href="/auth/login">Đăng nhập</a></p>';
    const menu = document.getElementById('userDropdown');
    if (menu) menu.innerHTML = '<a href="/auth/login">Đăng nhập</a>';
    const button = document.getElementById('userBtn');
    if (button) button.innerHTML = '<i class="fas fa-user-circle"></i>';
});

// ==================== HELPER FUNCTIONS ====================
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatMessageTime(timeStr) {
    if (!timeStr) return '';
    
    const date = new Date(timeStr);
    if (!timeStr.includes('Z') && !timeStr.includes('+')) {
        const utcDate = new Date(timeStr.replace(' ', 'T') + '+07:00');
        return utcDate.toLocaleTimeString('vi-VN', { 
            hour: '2-digit', 
            minute: '2-digit',
            timeZone: 'Asia/Ho_Chi_Minh' 
        });
    }
    
    return date.toLocaleTimeString('vi-VN', { 
        hour: '2-digit', 
        minute: '2-digit',
        timeZone: 'Asia/Ho_Chi_Minh'
    });
}
