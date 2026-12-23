/* Trợ lý AI tư vấn Bin Spa (Gemini) cho trang khách.
   - Ẩn hoàn toàn nếu server chưa cấu hình AI (/api/ai/status).
   - AI chỉ tạo BẢN NHÁP; lịch hẹn chỉ được tạo khi khách bấm "Xác nhận đặt lịch".
   - Câu hỏi được xử lý nền; trang mới nối lại bằng mã yêu cầu, không gửi trùng cho AI.
   - Tin nhắn lưu trên trình duyệt, tách theo tài khoản; yêu cầu đang xử lý theo phiên. */
(() => {
    'use strict';
    const KEY = 'binspa.ai.history';
    const HISTORY_LIMIT = 200;
    let scopeKey = KEY + '.anonymous';
    let sessionKey = scopeKey;
    let activeConversationId = null;
    function setScope(status) {
        sessionKey = status.conversation_scope ? KEY + '.' + status.conversation_scope : KEY + '.anonymous';
        const nextScope = status.conversation_kind === 'anonymous' ? KEY + '.anonymous' : sessionKey;
        if (nextScope !== scopeKey) activeConversationId = null;
        scopeKey = nextScope;
    }
    const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const money = v => new Intl.NumberFormat('vi-VN').format(Number(v) || 0) + 'đ';
    // Only known site destinations can become clickable model-provided links.
    const adviceLink = url => /^\/(?:services(?:\/\d+)?|packages(?:\/\d+)?|profile(?:#[a-z-]+)?|auth\/login|skin-analysis|terms|privacy|#contact)$/.test(url)
        || /^\/appointments\/create(?:\?service=\d+)?$/.test(url);
    // Old stored replies may contain model-invented link references. Their
    // suffix is not a verified service ID, so use the ordinary booking page.
    const normalizeBookingLinks = text => {
        const marker = String.raw`(?:\\?_){1,2}booking(?:\\?_)url(?:(?:\\?_)\d+)?(?:\\?_){1,2}`;
        return String(text ?? '')
            .replace(new RegExp(String.raw`\[([^\]\n]+)\]\(\s*${marker}\s*\)`, 'gi'), (_, label) => `[${label}](/appointments/create)`)
            .replace(new RegExp(marker, 'gi'), '[Đặt lịch](/appointments/create)');
    };
    // Models sometimes escape Markdown delimiters or put spaces around URLs.
    // Parse those variants before applying the same internal-link allowlist.
    const adviceMarkdownLink = /\\?\[([^\\\]\n]+)\\?\]\\?\(\s*([^\s)\\]+)\s*\\?\)/g;
    const normalizeAdviceMarkdown = text => normalizeBookingLinks(text)
        .replace(/\\(?=\r?$)/gm, '')
        .replace(/\\\*\\\*/g, '**');
    // Escape first; model output never supplies HTML or arbitrary navigation.
    const format = text => esc(normalizeAdviceMarkdown(text))
        .replace(adviceMarkdownLink, (_, label, url) => adviceLink(url) ? `<a href="${url}">${label}</a>` : `${label} (${url})`)
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/^\s*[*-]\s+(.*)$/gm, '<span class="ai-bullet">• $1</span>')
        .replace(/\n/g, '<br>');
    const store = {
        read() {
            let raw;
            try { raw = localStorage.getItem(scopeKey); } catch { /* use session fallback */ }
            try {
                if (raw == null) raw = sessionStorage.getItem(sessionKey);
                const data = JSON.parse(raw || 'null');
                if (Array.isArray(data)) {
                    const thread = this.thread(data);
                    return { version: 2, activeId: thread.id, conversations: [thread] };
                }
                if (data?.version === 2 && Array.isArray(data.conversations)) {
                    const seen = new Set();
                    const conversations = data.conversations.filter(c => c && typeof c.id === 'string' && !seen.has(c.id) && seen.add(c.id))
                        .map(c => ({...c, title: String(c.title || 'Cuộc trò chuyện mới').slice(0, 80), messages: this.messages(c.messages)}));
                    return {version: 2, activeId: data.activeId, conversations};
                }
            } catch { /* invalid or unavailable storage */ }
            return {version: 2, activeId: null, conversations: []};
        },
        messages(items) {
            return Array.isArray(items) ? items.filter(h => h && ['user', 'model'].includes(h.role) && typeof h.text === 'string').slice(-HISTORY_LIMIT) : [];
        },
        thread(items = []) {
            const messages = this.messages(items), now = Date.now();
            return {id: newRequestId(), title: messages.find(h => h.role === 'user')?.text.slice(0, 80) || 'Cuộc trò chuyện mới', createdAt: now, updatedAt: now, messages};
        },
        write(data) {
            const raw = JSON.stringify(data);
            try { localStorage.setItem(scopeKey, raw); }
            catch { try { sessionStorage.setItem(sessionKey, raw); } catch { /* storage unavailable */ } }
        },
        active(data) {
            let thread = data.conversations.find(c => c.id === (activeConversationId || data.activeId));
            if (!thread) thread = data.conversations.find(c => c.id === data.activeId);
            if (!thread) { thread = this.thread(); data.conversations.push(thread); }
            data.activeId = thread.id; activeConversationId = thread.id;
            return thread;
        },
        load() {
            const data = this.read(), thread = this.active(data);
            this.write(data);
            return thread.messages;
        },
        current() { const data = this.read(); return this.active(data); },
        save(items, id) {
            const data = this.read(), thread = id ? data.conversations.find(c => c.id === id) : this.active(data);
            if (!thread) return;
            thread.messages = this.messages(items); thread.updatedAt = Date.now();
            if (thread.title === 'Cuộc trò chuyện mới') thread.title = thread.messages.find(h => h.role === 'user')?.text.slice(0, 80) || thread.title;
            this.write(data);
        },
        create() {
            const data = this.read(), current = this.active(data);
            if (current.messages.length) { const thread = this.thread(); data.conversations.push(thread); data.activeId = thread.id; activeConversationId = thread.id; }
            this.write(data); return this.active(data).messages;
        },
        select(id) {
            const data = this.read(), thread = data.conversations.find(c => c.id === id);
            if (!thread) return null;
            data.activeId = id; activeConversationId = id; this.write(data); return thread.messages;
        },
        list() { return this.read().conversations.filter(c => c.messages.length).sort((a, b) => b.updatedAt - a.updatedAt); },
        updateDraft(conversationId, draftId, fields) {
            const data = this.read(), thread = data.conversations.find(c => c.id === conversationId);
            if (!thread) return;
            for (const item of thread.messages) if (item.draft?.draft_id === draftId) Object.assign(item.draft, fields);
            this.write(data);
        },
    };
    const readValue = key => { try { return sessionStorage.getItem(sessionKey + key); } catch { return null; } };
    const writeValue = (key, value) => { try { if (value === null) sessionStorage.removeItem(sessionKey + key); else sessionStorage.setItem(sessionKey + key, value); } catch { /* storage unavailable */ } };
    const readPending = () => { try { const p = JSON.parse(readValue('.pending') || 'null'); return p && typeof p.id === 'string' && /^[0-9a-f-]{36}$/.test(p.id) && typeof p.text === 'string' && Array.isArray(p.history) ? p : null; } catch { return null; } };
    const savePending = p => writeValue('.pending', p ? JSON.stringify(p) : null);
    let history = [];
    let busy = false;
    const newRequestId = () => {
        if (crypto.randomUUID) return crypto.randomUUID();
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
        const hex = [...bytes].map(b => b.toString(16).padStart(2, '0')).join('');
        return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
    };

    function token() {
        return window.CustomerAuth ? window.CustomerAuth.getAccessToken() : localStorage.getItem('access_token');
    }

    async function post(url, body, auth, method = 'POST') {
        const headers = { 'Content-Type': 'application/json' };
        const t = token();
        if (t) headers.Authorization = `Bearer ${t}`;
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), url.includes('/chat/jobs') ? 10000 : 45000);
        const options = { method, headers, ...(method === 'GET' ? {} : { body: JSON.stringify(body) }),
            ...(url === '/api/ai/chat/jobs' ? { keepalive: true } : {}), signal: controller.signal, credentials: 'same-origin' };
        let response, data;
        try {
            response = auth && window.CustomerAuth ? await window.CustomerAuth.fetch(url, options) : await fetch(url, options);
            data = await response.json();
            if (!data || typeof data !== 'object' || Array.isArray(data)) throw new SyntaxError('Invalid response');
        } catch (cause) {
            const error = new Error(cause.name === 'AbortError'
                ? 'Trợ lý phản hồi quá lâu. Vui lòng thử lại hoặc mở trang Đặt lịch.'
                : cause.name === 'SyntaxError' ? 'Máy chủ trả phản hồi chưa hợp lệ. Vui lòng tải lại trang hoặc thử lại sau.'
                : 'Mất kết nối tới Bin Spa. Vui lòng kiểm tra mạng và tải lại trang; nếu dùng HTTPS tại máy, hãy kiểm tra cảnh báo chứng chỉ của trình duyệt.');
            error.status = response?.status >= 400 ? response.status : 0;
            throw error;
        } finally { clearTimeout(timer); }
        if (!response.ok || data.success === false) {
            const error = new Error(data.msg || data.message || 'Có lỗi xảy ra, vui lòng thử lại.');
            error.status = response.status;
            error.configured = data.configured;
            throw error;
        }
        return data;
    }

    function build() {
        const root = document.createElement('div');
        root.className = 'ai-widget';
        root.innerHTML = `
            <button type="button" class="ai-fab" aria-expanded="false" aria-controls="aiPanel" aria-label="Hỏi AI">
                <i class="fas fa-wand-magic-sparkles" aria-hidden="true"></i><span>Hỏi AI</span></button>
            <section class="ai-panel" id="aiPanel" role="dialog" aria-label="Trợ lý AI tư vấn" hidden>
                <header class="ai-head"><div><strong>Trợ lý Bin Spa</strong><small>Dịch vụ · Ưu đãi · Gói liệu trình</small></div>
                    <button type="button" class="ai-icon-btn" data-reset title="Cuộc trò chuyện mới" aria-label="Cuộc trò chuyện mới"><i class="fas fa-plus" aria-hidden="true"></i></button>
                    <button type="button" class="ai-icon-btn" data-close aria-label="Đóng trợ lý"><i class="fas fa-xmark" aria-hidden="true"></i></button></header>
                <div class="ai-thread-bar"><span data-thread-title>Cuộc trò chuyện mới</span><button type="button" data-history aria-expanded="false" aria-controls="aiHistory"><i class="fas fa-clock-rotate-left" aria-hidden="true"></i> Lịch sử</button></div>
                <section class="ai-history" id="aiHistory" data-history-view aria-label="Lịch sử trò chuyện" hidden>
                    <div class="ai-history-heading"><h3>Lịch sử trò chuyện</h3><button type="button" data-history-back aria-label="Quay lại cuộc trò chuyện"><i class="fas fa-arrow-left" aria-hidden="true"></i> Quay lại</button></div>
                    <p class="ai-history-note">Mở một cuộc trò chuyện để xem lại và chat tiếp. Lịch sử được lưu trên trình duyệt này.</p>
                    <div class="ai-history-list" data-history-list></div>
                </section>
                <div class="ai-log" data-log aria-live="polite"></div>
                <div class="ai-quick" data-quick>
                    <button type="button" data-question="Dịch vụ nào đang giảm giá?">Ưu đãi hôm nay</button>
                    <button type="button" data-question="Tư vấn gói liệu trình cho tôi">Gói liệu trình</button>
                    <button type="button" data-question="Chăm sóc da trong ngân sách 500.000đ">Chọn theo ngân sách</button>
                    <button type="button" data-question="Địa chỉ và giờ mở cửa của spa?">Địa chỉ & giờ mở cửa</button>
                    <button type="button" data-question="Đặt massage chiều mai">Đặt lịch</button>
                </div>
                <form class="ai-input" data-form>
                    <input type="text" maxlength="1000" placeholder="Hỏi về dịch vụ, ưu đãi, gói liệu trình..." aria-label="Tin nhắn cho trợ lý AI" required>
                    <button type="submit" aria-label="Gửi"><i class="fas fa-paper-plane" aria-hidden="true"></i></button>
                </form>
                <p class="ai-note">AI có thể nhầm lẫn. Giá và giờ trống lấy từ hệ thống; lịch chỉ được đặt khi bạn bấm xác nhận.</p>
            </section>`;
        const bookingHeader = document.body.classList.contains('customer-booking') ? document.querySelector('.booking-header') : null;
        (bookingHeader || document.body).appendChild(root);
        return root;
    }

    function message(log, role, html) {
        const el = document.createElement('div');
        el.className = `ai-msg ai-${role}`;
        el.innerHTML = html;
        log.appendChild(el);
        log.scrollTop = log.scrollHeight;
        return el;
    }

    function draftCard(log, draft) {
        const conversationId = store.current().id;
        const card = message(log, 'model', `
            <div class="ai-draft">
                <p class="ai-draft-title"><i class="fas fa-calendar-check" aria-hidden="true"></i> Bản nháp đặt lịch (chưa đặt)</p>
                ${draft.branch_name ? `<p><i class="fas fa-map-marker-alt" aria-hidden="true"></i> <strong>${esc(draft.branch_name)}</strong>${draft.branch_address ? `<br>${esc(draft.branch_address)}` : ''}</p>` : ''}
                <ul>${draft.dich_vu.map(s => `<li><span>${esc(s.tendv)}</span><span>${money(s.gia_vnd)}</span></li>`).join('')}</ul>
                ${(draft.package_usages || []).map(item => `<p><strong>${esc(item.tengoi)}</strong><br>Thẻ #${esc(item.mathe)} · Dùng 1 buổi${item.source_type === 'gift' ? ' quà tặng' : ''} · Còn ${esc(item.available_sessions)} buổi trước khi đặt</p>`).join('')}
                <p>🕒 ${esc(draft.ngaygio.replace('T', ' '))} → ${esc(draft.ket_thuc)} · ${esc(draft.ky_thuat_vien)}</p>
                <p class="ai-draft-total">${draft.package_usages?.length ? 'Cần trả thêm' : 'Tổng'}: <strong>${money(draft.tong_tien_vnd)}</strong></p>
                ${draft.dich_vu.some(s => s.loi_khuyen_suc_khoe) ? `<div class="ai-draft-advice"><p class="ai-draft-advice-title">Lời khuyên sức khỏe của Bin Spa</p>${draft.dich_vu.filter(s => s.loi_khuyen_suc_khoe).map(s => `<p><strong>${esc(s.tendv)}:</strong> ${esc(s.loi_khuyen_suc_khoe)}</p>`).join('')}</div>` : ''}
                ${window.HealthScreening.form('Trước khi đặt lịch: bạn có đang gặp tình trạng nào dưới đây không?')}
                <div class="ai-health-warning" role="alert" hidden></div>
                <div class="ai-draft-actions">
                    <button type="button" class="ai-btn ai-btn-primary" data-confirm>Xác nhận đặt lịch</button>
                    <button type="button" class="ai-btn" data-dismiss>Không đặt</button>
                </div>
                <p class="ai-draft-status" role="status"></p>
            </div>`);
        card.dataset.draftId = draft.draft_id;
        const confirm = card.querySelector('[data-confirm]');
        const status = card.querySelector('.ai-draft-status');
        const health = card.querySelector('[data-health]');
        const warning = card.querySelector('.ai-health-warning');
        const closeHealth = () => { health.remove(); warning.remove(); };
        // Đổi câu trả lời thì phải xem lại cảnh báo mới.
        window.HealthScreening.bind(health, () => { warning.hidden = true; warning.innerHTML = ''; confirm.hidden = false; });
        const submit = async acknowledged => {
            const answer = window.HealthScreening.read(health);
            if (!answer) {
                status.textContent = 'Vui lòng trả lời câu hỏi sức khỏe trước khi đặt lịch.';
                health.querySelector('input')?.focus();
                return;
            }
            confirm.disabled = true;
            warning.querySelector('[data-ack]')?.setAttribute('disabled', '');
            status.textContent = 'Đang đặt lịch...';
            try {
                const data = await post('/api/ai/booking/confirm', { draft_id: draft.draft_id, health: answer, acknowledged }, true);
                if (data.needs_acknowledgement) {
                    status.textContent = '';
                    confirm.disabled = false;
                    confirm.hidden = true;
                    warning.hidden = false;
                    warning.innerHTML = `<p>⚠ ${esc(data.notice)}</p>
                        <div class="ai-draft-actions">
                            <a class="ai-btn" href="/#contact">Liên hệ nhân viên tư vấn</a>
                            <button type="button" class="ai-btn ai-btn-primary" data-ack>Tôi đã hiểu, vẫn đặt lịch</button>
                        </div>`;
                    warning.querySelector('[data-ack]').onclick = () => submit(true);
                    return;
                }
                const malh = data.draft?.malh || data.appointment?.malh;
                status.innerHTML = `✅ ${esc(data.msg)} Mã lịch #${esc(malh)}. <a href="/profile#appointments">Xem lịch hẹn</a>`;
                card.querySelector('[data-dismiss]').remove();
                confirm.remove();
                closeHealth();
                store.updateDraft(conversationId, draft.draft_id, {confirmed_appointment_id: malh});
                if (store.current().id === conversationId) history = store.load();
            } catch (error) {
                status.textContent = error.message;
                confirm.disabled = error.status === 410 || error.status === 403;
                warning.querySelector('[data-ack]')?.removeAttribute('disabled');
            }
        };
        confirm.onclick = () => submit(false);
        card.querySelector('[data-dismiss]').onclick = () => {
            closeHealth();
            card.querySelector('.ai-draft-actions').remove();
            status.textContent = 'Đã bỏ bản nháp. Bạn có thể nhờ trợ lý chọn giờ khác.';
            store.updateDraft(conversationId, draft.draft_id, {dismissed: true});
            history = store.load();
        };
        if (draft.confirmed_appointment_id || draft.dismissed) {
            closeHealth();
            card.querySelector('.ai-draft-actions').remove();
            status.innerHTML = draft.confirmed_appointment_id
                ? `✅ Đã xác nhận lịch #${esc(draft.confirmed_appointment_id)}. <a href="/profile#appointments">Xem lịch hẹn</a>`
                : 'Đã bỏ bản nháp.';
        }
    }

    function init(status) {
        setScope(status);
        history = store.load();
        const pending = status.chat_jobs ? readPending() : null;
        if (pending?.conversationId) history = store.select(pending.conversationId) || history;
        const root = build();
        const fab = root.querySelector('.ai-fab');
        const panel = root.querySelector('.ai-panel');
        const log = root.querySelector('[data-log]');
        const form = root.querySelector('[data-form]');
        const input = form.querySelector('input');
        const historyButton = root.querySelector('[data-history]');
        const historyView = root.querySelector('[data-history-view]');
        const mobile = () => window.matchMedia('(max-width: 900px)').matches;
        // iOS moves/shrinks the visual viewport for its keyboard without resizing
        // the layout viewport used by fixed elements and vh/dvh units.
        const fitViewport = () => {
            const open = !panel.hidden;
            document.body.classList.toggle('ai-chat-open', open && mobile());
            if (!open || !mobile()) { root.classList.remove('is-compact', 'is-short'); return; }
            const viewport = window.visualViewport;
            root.classList.toggle('is-compact', (viewport?.height || window.innerHeight) < 420);
            root.classList.toggle('is-short', (viewport?.height || window.innerHeight) < 260);
            root.style.setProperty('--ai-viewport-top', `${viewport?.offsetTop || 0}px`);
            root.style.setProperty('--ai-viewport-left', `${viewport?.offsetLeft || 0}px`);
            root.style.setProperty('--ai-viewport-height', `${viewport?.height || window.innerHeight}px`);
            root.style.setProperty('--ai-viewport-width', `${viewport?.width || window.innerWidth}px`);
        };
        let viewportFrame;
        const scheduleViewport = () => {
            cancelAnimationFrame(viewportFrame);
            viewportFrame = requestAnimationFrame(fitViewport);
        };
        window.visualViewport?.addEventListener('resize', scheduleViewport);
        window.visualViewport?.addEventListener('scroll', scheduleViewport);
        window.addEventListener('resize', scheduleViewport);
        const showHistory = show => {
            root.classList.toggle('show-history', show);
            historyView.hidden = !show;
            historyButton.setAttribute('aria-expanded', String(show));
            if (show) {
                const activeId = store.current().id;
                const threads = store.list();
                const date = value => new Intl.DateTimeFormat('vi-VN', {day:'2-digit', month:'2-digit', hour:'2-digit', minute:'2-digit'}).format(new Date(Number(value) || Date.now()));
                const preview = text => normalizeAdviceMarkdown(text).replace(adviceMarkdownLink, '$1').replace(/\*\*(.+?)\*\*/g, '$1').replace(/^\s*[-*]\s+/gm, '').replace(/\s+/g, ' ').slice(0, 100);
                root.querySelector('[data-history-list]').innerHTML = threads.length ? threads.map(c => `
                    <button type="button" class="ai-history-item" data-conversation="${esc(c.id)}" ${c.id === activeId ? 'aria-current="true"' : ''}>
                        <span class="ai-history-title">${esc(c.title)}</span><time>${esc(date(c.updatedAt))}</time>
                        <span class="ai-history-preview">${esc(preview(c.messages[c.messages.length - 1].text))}</span>
                        ${c.id === activeId ? '<small>Đang mở</small>' : ''}</button>`).join('') : '<p class="ai-history-empty">Chưa có cuộc trò chuyện nào. Hãy gửi tin nhắn để bắt đầu.</p>';
                root.querySelectorAll('[data-conversation]').forEach(button => button.onclick = () => {
                    if (busy) return;
                    const messages = store.select(button.dataset.conversation);
                    if (!messages) return;
                    history = messages; input.value = ''; greet(); showHistory(false); input.focus();
                });
            }
        };

        function bookingOptions(el, reply, {branches, staff_options, treatment_options}) {
            const choices = treatment_options || staff_options || branches;
            if (!Array.isArray(choices) || !choices.length) return;
            el.innerHTML = format(reply.split('\n')[0]);
            choices.forEach((choice, i) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'ai-btn ai-branch';
                button.dataset.choice = 'open';
                if (treatment_options) {
                    const label = choice.source_type === 'gift' ? 'Buổi quà tặng' : choice.tengoi;
                    button.innerHTML = `<strong>${esc(label)}</strong><small>${esc(choice.tendv)} · Thẻ #${esc(choice.mathe)} · Còn ${esc(choice.available_sessions)} buổi${choice.expires_on ? ' · Hạn ' + esc(choice.expires_on) : ''}</small>`;
                    button.onclick = () => send(`Tôi chọn liệu trình ${choice.tengoi}, dịch vụ ${choice.tendv} (mã lượt #${choice.the_item_id}).`);
                } else if (staff_options) {
                    button.textContent = `${i + 1}. ${choice.hoten}`;
                    button.onclick = () => send(`Tôi chọn kỹ thuật viên ${choice.hoten} (#${choice.manv}).`);
                } else {
                    button.innerHTML = `<strong>${i + 1}. ${esc(choice.name)}</strong>${choice.address ? `<small>${esc(choice.address)}</small>` : ''}`;
                    button.onclick = () => send(`Tôi chọn cơ sở #${choice.id} (${choice.name}).`);
                }
                el.appendChild(button);
            });
        }

        const greet = () => {
            root.querySelector('[data-thread-title]').textContent = store.current().title;
            log.innerHTML = '';
            message(log, 'model', 'Xin chào! Mình có thể giúp bạn chọn dịch vụ, xem ưu đãi đang áp dụng, so sánh gói liệu trình và đặt lịch tại Bin Spa. Bạn đang muốn chăm sóc gì và dự kiến ngân sách bao nhiêu ạ?');
            history.forEach(h => {
                const el = message(log, h.role, h.role === 'user' ? esc(h.text) : format(h.text));
                if (h.role === 'model' && h === history.at(-1)) bookingOptions(el, h.text, h);
                if (h.role === 'model' && h.draft && token()) draftCard(log, h.draft);
            });
        };
        const toggle = (open, focus = true) => {
            panel.hidden = !open;
            fab.setAttribute('aria-expanded', String(open));
            root.classList.toggle('is-open', open);
            fitViewport();
            writeValue('.open', open ? '1' : '0');
            if (open) {
                document.getElementById('chatBox')?.classList.remove('show');
                fab.querySelector('span').textContent = 'Hỏi AI';
                if (focus) {
                    if (mobile()) root.querySelector('[data-close]').focus({ preventScroll: true });
                    else input.focus();
                }
                requestAnimationFrame(() => { log.scrollTop = log.scrollHeight; });
            } else if (panel.contains(document.activeElement)) {
                document.activeElement.blur();
                if (focus) fab.focus({ preventScroll: true });
            }
        };
        fab.onclick = () => toggle(panel.hidden);
        document.addEventListener('binspa:open-human-chat', () => toggle(false, false));
        root.querySelector('[data-close]').onclick = () => toggle(false);
        root.querySelector('[data-reset]').onclick = () => { if (!busy) { history = store.create(); savePending(null); input.value = ''; greet(); showHistory(false); input.focus(); } };
        historyButton.onclick = () => { if (!busy) showHistory(historyView.hidden); };
        root.querySelector('[data-history-back]').onclick = () => { showHistory(false); input.focus(); };
        document.addEventListener('keydown', e => { if (e.key === 'Escape' && !panel.hidden) { if (!historyView.hidden) showHistory(false); else toggle(false); } });
        root.querySelectorAll('[data-quick] button').forEach(b => b.onclick = () => send(b.dataset.question || b.textContent));

        function controls(disabled) {
            root.querySelectorAll('[data-quick] button, [data-reset], [data-history], [data-form] button, [data-choice="open"]').forEach(b => { b.disabled = disabled; });
        }
        function fail(typing, text, error, pending) {
            if (pending) { pending.failed = true; pending.error = error.message; savePending(pending); }
            typing.innerHTML = `<span class="ai-error">${esc(error.message)}</span><div class="ai-draft-actions"><button type="button" class="ai-btn" data-retry>Thử lại</button><a class="ai-btn" href="/appointments/create">Mở trang Đặt lịch</a></div>`;
            typing.querySelector('[data-retry]').onclick = () => send(text, typing);
            if (!input.value) input.value = text;
            busy = false; controls(false);
        }
        function completed(data, text, requestId, typing) {
            log.querySelectorAll('[data-choice="open"]').forEach(b => { b.disabled = true; delete b.dataset.choice; });
            typing.innerHTML = format(data.reply);
            bookingOptions(typing, data.reply, data);
            if (!requestId || !history.some(h => h.role === 'model' && h.request_id === requestId)) {
                if (data.draft) {
                    // An updated draft keeps its ID. Show a single confirmation card.
                    history.forEach(h => { if (h.draft?.draft_id === data.draft.draft_id) delete h.draft; });
                    log.querySelectorAll('[data-draft-id]').forEach(card => {
                        if (card.dataset.draftId === data.draft.draft_id) card.remove();
                    });
                }
                history.push({ role: 'user', text, request_id: requestId }, { role: 'model', text: data.reply, request_id: requestId,
                    ...(data.draft ? { draft: data.draft } : {}), ...(data.branches ? { branches: data.branches } : {}),
                    ...(data.staff_options ? {staff_options: data.staff_options} : {}),
                    ...(data.treatment_options ? {treatment_options: data.treatment_options} : {}) });
                store.save(history);
                root.querySelector('[data-thread-title]').textContent = store.current().title;
            }
            if (data.draft) {
                if (!token()) message(log, 'model', 'Vui lòng <a href="/auth/login">đăng nhập</a> để xác nhận đặt lịch.');
                else draftCard(log, data.draft);
            }
            if (panel.hidden) fab.querySelector('span').textContent = 'AI đã trả lời';
            busy = false; controls(false); log.scrollTop = log.scrollHeight;
        }
        async function resume(pending, typing) {
            busy = true; controls(true);
            while (true) {
                try {
                    const data = pending.accepted
                        ? await post(`/api/ai/chat/jobs/${pending.id}`, undefined, true, 'GET')
                        : await post('/api/ai/chat/jobs', { request_id: pending.id, message: pending.text, history: pending.history }, true);
                    pending.accepted = true; savePending(pending);
                    if (data.status === 'SUCCEEDED') {
                        completed(data.result, pending.text, pending.id, typing); savePending(null); return;
                    }
                    if (data.status === 'FAILED') { fail(typing, pending.text, new Error(data.message || 'Trợ lý chưa trả lời được. Vui lòng thử lại.'), pending); return; }
                    typing.innerHTML = `<span class="ai-typing"><i></i><i></i><i></i></span><small class="ai-progress">${data.status === 'PENDING' ? 'Đang chờ trợ lý trả lời…' : 'Trợ lý đang trả lời…'} Bạn có thể chuyển trang, câu trả lời vẫn được giữ.</small>`;
                } catch (error) {
                    if (error.configured === false) { fail(typing, pending.text, error, pending); return; }
                    if (error.status && error.status !== 429 && error.status < 500) { fail(typing, pending.text, error, pending); return; }
                    // Unknown POST outcomes are retried with the SAME id. The server
                    // queues it once; page unload or a lost acknowledgement cannot duplicate work.
                    typing.innerHTML = '<span class="ai-progress">Đang kết nối lại để nhận câu trả lời. Câu hỏi của bạn vẫn được giữ…</span>';
                    await new Promise(resolve => setTimeout(resolve, 10000));
                    continue;
                }
                await new Promise(resolve => setTimeout(resolve, 1000));
            }
        }

        async function send(text, retryMessage) {
            text = String(text || '').trim();
            if (!text || busy) return;
            busy = true;
            input.value = '';
            if (!retryMessage) message(log, 'user', esc(text));
            const typing = retryMessage || message(log, 'model', '');
            typing.innerHTML = '<span class="ai-typing"><i></i><i></i><i></i></span>';
            controls(true);
            const context = history.slice(-10).map(h => {
                const item = { role: h.role, text: h.text.slice(0, 1000) };
                if (h.draft && !h.draft.confirmed_appointment_id && !h.draft.dismissed) item.draft_id = h.draft.draft_id;
                return item;
            });
            if (status.chat_jobs) {
                const pending = { id: newRequestId(), conversationId: store.current().id, text, history: context, accepted: false };
                savePending(pending);
                await resume(pending, typing);
                return;
            }
            try {
                const data = await post('/api/ai/chat', { message: text, history: context });
                completed(data, text, null, typing);
            } catch (error) {
                fail(typing, text, error);
            } finally {
                busy = false;
                controls(false);
                log.scrollTop = log.scrollHeight;
            }
        }
        form.onsubmit = e => { e.preventDefault(); send(input.value); };
        greet();
        const open = readValue('.open') === '1';
        toggle(open, false);
        if (pending && !history.some(h => h.role === 'model' && h.request_id === pending.id)) {
            message(log, 'user', esc(pending.text));
            const typing = message(log, 'model', '<span class="ai-progress">Đang lấy tiếp câu trả lời…</span>');
            if (pending.failed) fail(typing, pending.text, new Error(pending.error), pending);
            else void resume(pending, typing);
        } else if (pending) savePending(null);
    }

    document.addEventListener('DOMContentLoaded', async () => {
        try {
            if (window.CustomerAuth?.restoreAccessToken) await window.CustomerAuth.restoreAccessToken();
            const status = await post('/api/ai/status', undefined, true, 'GET');
            setScope(status);
            if (status.configured || status.chat_jobs && readPending()) init(status);
        } catch (e) { /* AI tùy chọn: lỗi thì không hiện widget */ }
    });
})();
