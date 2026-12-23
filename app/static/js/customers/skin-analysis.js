// ==========================================================================
// Bin Spa - Soi da bằng AI: Trải nghiệm chuẩn Chuyên viên & Đa góc mặt
// ==========================================================================
(function () {
    const API = '/api/me/skin-analyses';
    const MAX_SIDE = 3000;
    const View = window.SkinAnalysisView;
    const detailId = Number(document.querySelector('.skin-main-container')?.dataset?.analysisId) || null;
    const queryId = Number(new URLSearchParams(location.search).get('analysis'));
    const requestedAnalysisId = detailId || (Number.isSafeInteger(queryId) && queryId > 0 ? queryId : null);
    const esc = View.escapeHtml;

    // Elements
    const els = {
        container: document.querySelector('.skin-main-container'),
        skinCaptureCard: document.getElementById('skinCaptureCard'),

        // Choice Screen & Switchers
        modeChoiceScreen: document.getElementById('modeChoiceScreen'),
        btnStartCameraMode: document.getElementById('btnStartCameraMode'),
        btnStartUploadMode: document.getElementById('btnStartUploadMode'),
        btnChangeMode: document.getElementById('btnChangeMode'),

        // Camera panels and controls (lifecycle lives in SkinCamera).
        cameraPanel: document.getElementById('cameraPanel'),
        uploadPanel: document.getElementById('uploadPanel'),
        skinVideo: document.getElementById('skinVideo'),
        faceGuide: document.getElementById('faceGuide'),
        guideBadge: document.getElementById('guideBadge'),

        // Docked Camera Controls
        shutterBtn: document.getElementById('shutterBtn'),

        // Upload & Tray
        skinFileInput: document.getElementById('skinFileInput'),
        capturedGallery: document.getElementById('capturedGallery'),
        photoCount: document.getElementById('photoCount'),
        photoTray: document.getElementById('photoTray'),
        skinConsent: document.getElementById('skinConsent'),
        btnAnalyze: document.getElementById('btnAnalyze'),
        skinStatus: document.getElementById('skinStatus'),

        // Result Card & Multi-Photo Switcher
        resultCard: document.getElementById('skinResultCard'),
        btnAgain: document.getElementById('btnAgain'),
        resultPhotoSwitcher: document.getElementById('resultPhotoSwitcher'),
        switcherPills: document.getElementById('switcherPills'),
        skinStageBox: document.getElementById('skinStageBox'),
        skinResultImg: document.getElementById('skinResultImg'),
        skinPinSvg: document.getElementById('skinPinSvg'),
        skinPinCaption: document.getElementById('skinPinCaption'),
        focusPointsList: document.getElementById('focusPointsList'),

        // Recommendations Card
        recsCard: document.getElementById('skinRecs') || document.getElementById('skinRecsCard'),
        recsSummary: document.getElementById('recsSummary'),
        recsGrid: document.getElementById('recsGrid'),

        // History Card
        btnToggleHistory: document.getElementById('btnToggleHistory'),
        historyPanel: document.getElementById('historyPanel'),
        historyEmpty: document.getElementById('historyEmpty'),
        historyList: document.getElementById('historyList'),
    };

    // State
    let camera;
    let submitting = false;
    let retakePhotoId = null;
    let replaceUploadId = null;
    let capturedPhotos = []; // { id, blob, url, angle (optional, user selected), source, filename }
    let multiAnalyses = [];  // array of { id, angle, data, imgSrc }
    let activeAnalysisIndex = 0;
    let currentAnalysis = null;
    let selectedPointId = null;
    let detailShown = View.PAGE_SIZE;

    const price = (v) => `${Math.round(Number(v) || 0).toLocaleString('vi-VN')}đ`;

    function authFetch(url, options) {
        return window.CustomerAuth ? window.CustomerAuth.fetch(url, options) : fetch(url, options);
    }

    function setStatus(text, isError = false) {
        if (!els.skinStatus) return;
        els.skinStatus.textContent = text || '';
        els.skinStatus.classList.toggle('is-error', !!isError);
    }

    function updateAnalyzeButton() {
        const count = capturedPhotos.length;
        if (els.skinFileInput) els.skinFileInput.disabled = submitting;
        if (els.skinConsent) els.skinConsent.disabled = submitting;
        if (els.photoCount) els.photoCount.textContent = count;
        document.getElementById('cameraPhotoCount').textContent = `${count}/3 ảnh`;
        document.getElementById('cameraReviewCount').textContent = count;
        document.getElementById('cameraReview').disabled = count === 0;
        document.getElementById('btnStartCameraMode').disabled = submitting || count >= 3;
        document.getElementById('btnStartUploadMode').disabled = submitting || count >= 3;
        els.photoTray.querySelectorAll('button,select').forEach(control => { control.disabled = submitting; });

        if (els.btnAnalyze) {
            const consentChecked = els.skinConsent && els.skinConsent.checked;
            els.btnAnalyze.disabled = submitting || !(count > 0 && consentChecked);
            if (count > 0) {
                els.btnAnalyze.innerHTML = `<i class="fas fa-wand-magic-sparkles"></i> Phân tích da (${count} ảnh)`;
            } else {
                els.btnAnalyze.innerHTML = `<i class="fas fa-wand-magic-sparkles"></i> Phân tích da`;
            }
        }
    }

    function startCamera() { if (!submitting) return camera.start(); }
    function stopCamera() { camera?.stop(); }

    function closeCamera(review = false) {
        stopCamera(); retakePhotoId = null;
        els.cameraPanel.hidden = true; els.uploadPanel.hidden = true;
        els.modeChoiceScreen.hidden = false; els.btnChangeMode.hidden = true;
        if (review && capturedPhotos.length) els.capturedGallery.scrollIntoView({behavior: 'smooth', block: 'start'});
    }

    function addPhoto(blob, source, replaceId = null) {
        const existing = capturedPhotos.find(p => p.id === replaceId);
        if (!existing && capturedPhotos.length >= 3) return false;
        const photo = {id: existing?.id || Date.now() + Math.random(), blob,
            url: URL.createObjectURL(blob), angle: existing?.angle || '', source,
            filename: source === 'upload' ? blob.name : ''};
        if (existing) {
            capturedPhotos = capturedPhotos.map(p => p.id === existing.id ? photo : p);
            URL.revokeObjectURL(existing.url);
        } else capturedPhotos.push(photo);
        renderPhotoTray(); updateAnalyzeButton();
        return true;
    }

    function renderPhotoTray() {
        els.capturedGallery.hidden = capturedPhotos.length === 0;
        els.photoTray.innerHTML = capturedPhotos.map((photo, i) => `
            <div class="tray-item">
                <img src="${photo.url}" alt="Ảnh ${i + 1}">
                <button type="button" class="tray-remove-btn" data-del="${photo.id}" aria-label="Xóa ảnh ${i + 1}">&times;</button>
                <strong class="tray-badge">Ảnh ${i + 1}</strong>
                <small class="tray-filename">${photo.source === 'upload' ? esc(photo.filename) : 'Chụp bằng camera'}</small>
                <label class="tray-angle-label">Góc ảnh (tùy chọn)
                    <select data-photo-angle="${photo.id}" aria-label="Góc của ảnh ${i + 1}">
                        <option value="">Chưa chọn góc</option>
                        ${window.SkinCaptureQuality.angles.map(angle => `<option value="${angle}" ${photo.angle === angle ? 'selected' : ''}>${angle}</option>`).join('')}
                    </select>
                </label>
                <div class="tray-actions">
                    <button type="button" class="btn btn-outline btn-sm" data-retake="${photo.id}">Chụp lại</button>
                    <button type="button" class="btn btn-outline btn-sm" data-replace="${photo.id}">Thay ảnh</button>
                </div>
            </div>`).join('');
    }

    async function shrink(blob) {
        const bitmap = await createImageBitmap(blob, { imageOrientation: 'from-image' });
        const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(bitmap.width * scale);
        canvas.height = Math.round(bitmap.height * scale);
        canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        bitmap.close();
        return new Promise((resolve, reject) =>
            canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('encode_failed'))), 'image/jpeg', 0.92)
        );
    }

    // ==========================================
    // 3. HIỂN THỊ KẾT QUẢ VÀ BỘ CHỌN ĐA GÓC MẶT
    // ==========================================
    function renderMultiAnalysisResult() {
        if (!multiAnalyses.length) return;

        if (els.resultCard) els.resultCard.hidden = false;
        if (els.skinCaptureCard) els.skinCaptureCard.hidden = true;

        // Render bộ chuyển đổi góc ảnh (Photo Switcher Pills)
        if (els.resultPhotoSwitcher && els.switcherPills) {
            if (multiAnalyses.length > 1) {
                els.resultPhotoSwitcher.hidden = false;
                els.switcherPills.innerHTML = multiAnalyses.map((item, idx) => `
                    <button type="button" class="switcher-pill ${idx === activeAnalysisIndex ? 'active' : ''}" data-analysis-idx="${idx}">
                        <i class="fas fa-camera"></i> ${esc(item.angle)} (${item.data.lesions?.length || 0} nốt)
                    </button>
                `).join('');
            } else {
                els.resultPhotoSwitcher.hidden = true;
            }
        }

        displayActiveAnalysis();

        // Tự động gọi Gemini gợi ý liệu trình
        if (multiAnalyses[0]?.id) {
            loadGeminiRecommendations(multiAnalyses[0].id);
        }

        els.resultCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function displayActiveAnalysis() {
        const current = multiAnalyses[activeAnalysisIndex];
        if (!current) return;
        currentAnalysis = current.data;
        selectedPointId = null; detailShown = View.PAGE_SIZE;
        const lesions = currentAnalysis.lesions || [];
        const shown = detailId ? lesions.length : Math.min(View.TOP_POINTS, lesions.length);
        document.getElementById('skinResultSummary').textContent = !lesions.length
            ? 'AI chưa ghi nhận nốt mụn trong ảnh này. Bạn có thể thử lại với ảnh rõ hơn.'
            : detailId ? `Tất cả ${lesions.length} nốt trong ảnh`
                : `Hiển thị ${shown}/${lesions.length} nốt`;
        document.getElementById('points-title').textContent = detailId ? 'Tất cả vùng nhận diện' : 'Các vùng nổi bật';
        const link = document.getElementById('btnViewAllPoints');
        link.hidden = !!detailId || !lesions.length || !current.id;
        if (current.id) link.href = `/skin-analysis/${current.id}`;
        link.textContent = `Xem chi tiết (${lesions.length} nốt)`;
        const back = document.getElementById('btnBackOverview');
        if (back && current.id) back.href = `/skin-analysis?analysis=${current.id}`;
        const notes = (currentAnalysis.reasons || []).filter(value => typeof value === 'string' && value);
        const notice = document.getElementById('skinResultNotice');
        notice.hidden = !notes.length;
        notice.textContent = notes.join(' ');
        if (els.skinResultImg) {
            els.skinResultImg.onload = drawSoftPins;
            els.skinResultImg.src = current.imgSrc;
        }
        drawSoftPins(); renderFocusPointsList(lesions); renderSkinive();
    }

    function drawSoftPins() {
        if (!currentAnalysis || !els.skinPinSvg || !els.skinResultImg) return;
        const size = currentAnalysis.image_size || [];
        const w = size[0] || els.skinResultImg.naturalWidth, h = size[1] || els.skinResultImg.naturalHeight;
        if (!w || !h) { els.skinPinSvg.innerHTML = ''; return; }
        els.skinPinSvg.setAttribute('viewBox', `0 0 ${w} ${h}`);
        const ordered = View.sortDetail(currentAnalysis.lesions || []);
        const ranks = new Map(ordered.map((lesion,index) => [lesion.id,index+1]));
        const visible = View.visiblePoints(currentAnalysis, {showAll: !!detailId, selectedId: selectedPointId});
        const r = Math.max(9, Math.max(w,h) / 65);
        els.skinPinSvg.innerHTML = visible.map(lesion => {
            const [x1,y1,x2,y2] = lesion.bbox, cx = (x1+x2)/2, cy = (y1+y2)/2;
            const info = View.describeLesion(lesion), rank = ranks.get(lesion.id);
            return `<g class="skin-pin-group ${lesion.id === selectedPointId ? 'is-selected' : ''}" data-pin="${lesion.id}">
                <circle cx="${cx}" cy="${cy}" r="${r}" class="skin-pin-circle" fill="${info.color}"></circle>
                <text x="${cx}" y="${cy}" style="font-size:${r}px" class="skin-pin-text">${rank}</text>
                <title>Nốt ${rank}: ${esc(info.name)}</title>
            </g>`;
        }).join('');
        els.skinPinCaption.textContent = visible.length
            ? `Số trên ảnh tương ứng với danh sách · Đang đánh dấu ${visible.length} nốt`
            : ordered.length ? 'Những nốt này chưa có tọa độ để đánh dấu trên ảnh.' : 'Không có nốt được đánh dấu trong ảnh này.';
    }

    function renderFocusPointsList(lesions) {
        const ordered = View.sortDetail(lesions);
        const shown = detailId ? ordered.slice(0,detailShown) : ordered.slice(0,View.TOP_POINTS);
        els.focusPointsList.innerHTML = shown.length ? shown.map((lesion,index) => {
            const info = View.describeLesion(lesion), selected = selectedPointId === lesion.id;
            return `<button type="button" class="focus-point-item ${selected ? 'is-selected' : ''}" data-select-point="${lesion.id}" aria-pressed="${selected}">
                <span class="focus-badge ${info.badgeClass}">${index+1}</span>
                <span class="focus-point-copy"><strong>${esc(info.name)}</strong><small>${esc(info.note)}${View.hasBox(lesion) ? '' : ' · Chưa có vị trí trên ảnh'}</small></span>
            </button>`;
        }).join('') : '<p class="skin-result-empty">Chưa có nốt để hiển thị. Kết quả này không đồng nghĩa là da không có mụn.</p>';
        const more = document.getElementById('btnMorePoints');
        more.hidden = !detailId || detailShown >= ordered.length;
        more.textContent = `Xem thêm ${Math.min(View.PAGE_SIZE, Math.max(0,ordered.length-detailShown))} nốt`;
        document.getElementById('pointsListStatus').textContent = shown.length ? `Đang xem ${shown.length}/${ordered.length} nốt` : '';
    }

    function selectPoint(id) {
        selectedPointId = selectedPointId === id ? null : id;
        if (detailId && selectedPointId !== null) {
            const index = View.sortDetail(currentAnalysis?.lesions || []).findIndex(lesion => lesion.id === selectedPointId);
            if (index >= detailShown) detailShown = Math.ceil((index+1)/View.PAGE_SIZE) * View.PAGE_SIZE;
        }
        drawSoftPins(); renderFocusPointsList(currentAnalysis?.lesions || []); renderSkinive();
    }

    // ==========================================
    // Ý KIẾN THỨ HAI TỪ SKINIVE (dịch vụ ngoài, từng nốt, khách đồng ý mỗi lần)
    // ==========================================
    const SKINIVE_CONSENT = '2026-11-27';  // = SKINIVE_CONSENT_VERSION in skin_analysis_service.py
    const SKINIVE_NAMES = {'2A_acne_vulgaris': 'Mụn trứng cá thông thường', '2A_acne_pustular': 'Mụn mủ', '2A_acne_cystic': 'Mụn nang',
        '2A_comedone_closed': 'Mụn đầu trắng', '2A_comedone_open': 'Mụn đầu đen', '2A_milium': 'Mụn thịt (milium)',
        '2A_rosacea': 'Chứng đỏ mặt (rosacea)', '1B_skin': 'Da không có bệnh lý'};
    const SKINIVE_RISK = {low: 'thấp', medium: 'trung bình', high: 'cao'};
    let skiniveBusy = false;

    function skinivePanel() {
        let panel = document.getElementById('skinivePanel');
        if (!panel && els.focusPointsList) {
            panel = document.createElement('div');
            panel.id = 'skinivePanel';
            panel.className = 'skinive-panel';
            els.focusPointsList.insertAdjacentElement('afterend', panel);
            panel.addEventListener('change', event => {
                if (event.target.id === 'skiniveConsent') document.getElementById('btnSkinive').disabled = !event.target.checked || skiniveBusy;
            });
            panel.addEventListener('click', event => { if (event.target.closest('#btnSkinive')) askSkinive(); });
        }
        return panel;
    }

    function skiniveAnswer(record, rank) {
        if (record.outcome !== 'predict_success') {
            return `<p class="skinive-note">Skinive không nhận vùng ảnh quanh nốt ${rank} (thường do vùng ảnh dính mắt, mũi, miệng hoặc chưa đủ cận). Không có nhận định cho nốt này.</p>`;
        }
        return `<p class="skinive-title"><i class="fas fa-user-doctor"></i> Ý kiến tham khảo từ Skinive cho nốt ${rank}</p>
            <ol class="skinive-top">${(record.top || []).map(t => `<li><strong>${esc(SKINIVE_NAMES[t.code] || t.name)}</strong>
                ${SKINIVE_NAMES[t.code] ? `<small>(${esc(t.name)})</small>` : ''}${t.percent !== null && t.percent !== undefined ? ` · ${esc(t.percent)}%` : ''}
                ${t.risk ? `<small> · mức lưu ý ${esc(SKINIVE_RISK[String(t.risk).toLowerCase()] || t.risk)}</small>` : ''}</li>`).join('')}</ol>
            <p class="skinive-note">Skinive là dịch vụ phân tích da của bên thứ ba, chỉ nhìn một vùng nhỏ quanh nốt này. Kết quả chỉ để tham khảo, không thay thế chẩn đoán của bác sĩ.</p>`;
    }

    function renderSkinive(message = '', isError = false) {
        const panel = skinivePanel();
        if (!panel) return;
        const analysisId = multiAnalyses[activeAnalysisIndex]?.id;
        if (!currentAnalysis?.skinive_enabled || !analysisId || !(currentAnalysis.lesions || []).length) { panel.hidden = true; return; }
        panel.hidden = false;
        const ordered = View.sortDetail(currentAnalysis.lesions || []);
        const lesion = ordered.find(item => item.id === selectedPointId);
        if (!lesion) {
            panel.innerHTML = '<p class="skinive-note"><i class="fas fa-circle-info"></i> Chọn một nốt trong danh sách để xem thêm ý kiến tham khảo từ Skinive.</p>';
            return;
        }
        const rank = ordered.indexOf(lesion) + 1;
        const saved = (currentAnalysis.skinive || {})[String(lesion.id)];
        if (saved) { panel.innerHTML = skiniveAnswer(saved, rank); return; }
        if (!View.hasBox(lesion)) { panel.innerHTML = `<p class="skinive-note">Nốt ${rank} chưa có vị trí trên ảnh nên không hỏi Skinive được.</p>`; return; }
        panel.innerHTML = `<p class="skinive-title"><i class="fas fa-user-doctor"></i> Hỏi thêm ý kiến Skinive cho nốt ${rank}?</p>
            <p class="skinive-note">Bin Spa sẽ gửi một vùng ảnh nhỏ quanh nốt này tới Skinive, dịch vụ phân tích da của bên thứ ba, để nhận ý kiến tham khảo.</p>
            <label class="skinive-consent"><input type="checkbox" id="skiniveConsent" ${skiniveBusy ? 'disabled' : ''}>
                <span>Tôi đồng ý gửi vùng ảnh quanh nốt này cho Skinive. Skinive sẽ lưu vùng ảnh đó trên máy chủ của họ.</span></label>
            <button type="button" class="btn btn-outline" id="btnSkinive" disabled>${skiniveBusy ? '<i class="fas fa-spinner fa-spin"></i> Đang hỏi Skinive…' : 'Hỏi Skinive'}</button>
            ${message ? `<p class="skinive-note ${isError ? 'is-error' : ''}">${esc(message)}</p>` : ''}`;
    }

    async function askSkinive() {
        const analysisId = multiAnalyses[activeAnalysisIndex]?.id, lesionId = selectedPointId;
        if (skiniveBusy || !analysisId || lesionId === null || !document.getElementById('skiniveConsent')?.checked) return;
        skiniveBusy = true; renderSkinive();
        let message = '', isError = false;
        try {
            const res = await authFetch(`${API}/${analysisId}/lesions/${lesionId}/skinive`, {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({consent: SKINIVE_CONSENT}),
            });
            const json = await res.json().catch(() => ({}));
            if (!res.ok || !json.data) throw new Error(json.message || 'Chưa hỏi được Skinive. Vui lòng thử lại sau.');
            const analysis = multiAnalyses.find(item => item.id === analysisId);
            if (analysis) analysis.data.skinive = {...(analysis.data.skinive || {}), [String(lesionId)]: json.data};
        } catch (error) {
            message = error.message; isError = true;
        } finally {
            skiniveBusy = false;
            if (multiAnalyses[activeAnalysisIndex]?.id === analysisId && selectedPointId === lesionId) renderSkinive(message, isError);
        }
    }


    // ==========================================
    // 4. GỢI Ý LIỆU TRÌNH TỪ GEMINI
    // ==========================================
    // Câu trả lời sức khỏe chỉ giữ trong trang này; không lưu vào hồ sơ khách.
    let healthAnswer = null;
    const HEALTH_NOTE_KEY = 'binspa_health_note';  // Booking.tsx điền sẵn vào ghi chú lịch hẹn

    function askHealthBeforeRecommendations(analysisId) {
        els.recsSummary.textContent = 'Trước khi gợi ý liệu trình, vui lòng cho Bin Spa biết tình trạng sức khỏe để loại các dịch vụ không phù hợp.';
        els.recsGrid.innerHTML = `<div class="skin-health-ask" style="grid-column:1/-1;">
                ${window.HealthScreening.form('Bạn có đang gặp tình trạng nào dưới đây không?')}
                <p class="skin-health-error" role="alert" hidden>Vui lòng chọn ít nhất một câu trả lời.</p>
                <button type="button" class="btn btn-primary" data-health-submit>Xem gợi ý dịch vụ</button>
            </div>`;
        const box = els.recsGrid.querySelector('[data-health]');
        const error = els.recsGrid.querySelector('.skin-health-error');
        window.HealthScreening.bind(box, () => { error.hidden = true; });
        els.recsGrid.querySelector('[data-health-submit]').onclick = () => {
            const answer = window.HealthScreening.read(box);
            if (!answer) { error.hidden = false; return; }
            healthAnswer = answer;
            loadGeminiRecommendations(analysisId);
        };
    }

    async function loadGeminiRecommendations(analysisId) {
        if (!els.recsCard || !els.recsGrid) return;
        if (!window.CustomerAuth?.getCustomerId()) await window.CustomerAuth?.restoreAccessToken(true);
        const customerId = window.CustomerAuth?.getCustomerId();
        if (!customerId) return;
        const sessionGeneration = window.CustomerAuth?.generation();
        els.recsCard.hidden = false;
        if (!healthAnswer) {
            askHealthBeforeRecommendations(analysisId);
            return;
        }
        els.recsSummary.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Gemini đang đối chiếu tình trạng da và chọn liệu trình tối ưu nhất từ Bin Spa...';
        els.recsGrid.innerHTML = '';

        try {
            const res = await authFetch(`${API}/${analysisId}/recommendations`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ health: healthAnswer })
            });
            const json = await res.json().catch(() => ({}));
            if (!customerId || customerId !== window.CustomerAuth?.getCustomerId() || sessionGeneration !== window.CustomerAuth?.generation()) return;
            if (!res.ok || !json.data) {
                const error = new Error(json.message || 'Không thể tải gợi ý dịch vụ.');
                error.serverMessage = json.message;
                throw error;
            }

            const data = json.data;
            const recs = data.recommendations || [];

            try {
                if (data.booking_note) sessionStorage.setItem(HEALTH_NOTE_KEY, data.booking_note);
                else sessionStorage.removeItem(HEALTH_NOTE_KEY);
            } catch (_) {}
            const healthBlock = `${data.health_notice ? `<div class="ai-health-warning" role="alert" style="grid-column:1/-1;">
                    <p>⚠ ${esc(data.health_notice)}</p>
                    <a class="btn btn-outline btn-sm" href="/#contact">Liên hệ nhân viên tư vấn</a>
                </div>` : ''}
                <p style="grid-column:1/-1;margin:0;"><button type="button" class="btn btn-link btn-sm" data-health-reset>Trả lời lại câu hỏi sức khỏe</button></p>`;
            const bindHealthReset = () => {
                const reset = els.recsGrid.querySelector('[data-health-reset]');
                if (reset) reset.onclick = () => { healthAnswer = null; loadGeminiRecommendations(analysisId); };
            };

            if (els.recsSummary) {
                els.recsSummary.textContent = data.summary || data.message || 'Các liệu trình dưới đây được đề xuất tối ưu theo tình trạng da của bạn:';
            }

            if (!recs.length) {
                localStorage.removeItem('binspa_skin_recommendations');
                els.recsGrid.innerHTML = healthBlock + '<p class="text-muted" style="grid-column:1/-1;">Chưa có dịch vụ phù hợp trong danh mục.</p>';
                bindHealthReset();
                return;
            }

            els.recsGrid.innerHTML = healthBlock + recs.map(s => `
                <div class="rec-card">
                    <div>
                        <span class="rec-category">${esc(s.category_name || 'Liệu trình Spa')}</span>
                        <h3 class="rec-title">${esc(s.tendv)}</h3>
                        <div class="rec-meta">
                            <span class="rec-price">${price(s.gia)}</span>
                            <span>· ${Number(s.thoiluong) || 60} phút</span>
                        </div>
                        <div class="rec-reason">
                            <i class="fas fa-check-circle" style="color:var(--primary-green);margin-right:4px;"></i>
                            ${esc(s.reason)}
                        </div>
                        ${s.health_advice ? `<div class="rec-reason rec-health-advice"><i class="fas fa-heart-pulse" style="color:#d97706;margin-right:4px;"></i>${esc(s.health_advice)}</div>` : ''}
                    </div>
                    <div class="rec-actions">
                        <a class="btn btn-outline" href="${s.detail_url}">Xem chi tiết</a>
                        <a class="btn btn-primary" href="${s.booking_url}">Đặt lịch ngay</a>
                    </div>
                </div>
            `).join('');
            bindHealthReset();

            try {
                localStorage.setItem('binspa_skin_recommendations', JSON.stringify({
                    customerId,
                    analysisId: analysisId,
                    timestamp: Date.now(),
                    serviceIds: recs.map(r => r.madv),
                    recommendations: recs,
                    summary: data.summary || 'Liệu trình phù hợp theo kết quả soi da của bạn'
                }));
            } catch (_) {}

        } catch (err) {
            console.warn('Recommendation load error:', err);
            if (els.recsSummary) {
                els.recsSummary.textContent = err.serverMessage || 'Gợi ý dịch vụ tạm thời chưa khả dụng. Bạn có thể đặt lịch để chuyên viên tư vấn trực tiếp.';
                els.recsGrid.innerHTML = '<p style="grid-column:1/-1;margin:0;"><button type="button" class="btn btn-outline btn-sm" data-recs-retry>Thử lại</button></p>';
                els.recsGrid.querySelector('[data-recs-retry]')?.addEventListener('click', () => loadGeminiRecommendations(analysisId));
            }
        }
    }

    // ==========================================
    // 5. GỬI PHÂN TÍCH NHIỀU ẢNH (SUBMIT)
    // ==========================================
    async function submitAnalysis() {
        if (submitting || capturedPhotos.length === 0 || !els.skinConsent.checked) return;
        submitting = true; stopCamera();
        updateAnalyzeButton();
        const photos = capturedPhotos.slice();

        els.btnAnalyze.disabled = true;
        multiAnalyses = [];
        const total = photos.length;
        const batchId = 'batch_' + Date.now();

        try {
            for (let i = 0; i < total; i++) {
                const photo = photos[i];
                const angleName = photo.angle || `Ảnh ${i + 1}`;
                setStatus(`Đang phân tích ảnh ${i + 1}/${total} (${angleName})...`, false);

                const shrunkBlob = await shrink(photo.blob);
                const fd = new FormData();
                fd.append('image', shrunkBlob, `${angleName}.jpg`);
                fd.append('consent', els.skinConsent.value);
                fd.append('angle', angleName);
                fd.append('batch_id', batchId);

                const res = await authFetch(API, { method: 'POST', body: fd });
                const body = await res.json().catch(() => ({}));
                if (!res.ok || !body.data) throw new Error(body.message || `Lỗi khi phân tích ảnh ${angleName}`);

                const data = body.data;
                if (data.status === 'retake_photo' || data.analysis_status === 'retake_photo' || data.saved === false) throw new Error(`Ảnh ${angleName} cần chụp lại. ${data.message || 'Hãy kiểm tra ánh sáng và độ rõ.'}`);
                const imgSrc = data.image_url ? await loadBlobImage(data.image_url) : photo.url;
                multiAnalyses.push({
                    id: data.id,
                    angle: angleName,
                    data: data,
                    imgSrc: imgSrc
                });
            }

            setStatus('');
            stopCamera();
            activeAnalysisIndex = 0;
            renderMultiAnalysisResult();
            loadHistory();
        } catch (err) {
            setStatus(err.message || 'Lỗi trong quá trình phân tích ảnh.', true);
        } finally {
            submitting = false; updateAnalyzeButton();
        }
    }

    async function loadBlobImage(url) {
        const res = await authFetch(url);
        if (!res.ok) throw new Error('Không tải được ảnh.');
        return URL.createObjectURL(await res.blob());
    }

    // ==========================================
    // 6. LỊCH SỬ PHÂN TÍCH
    // ==========================================
    async function loadHistory() {
        if (!els.historyList) return;
        try {
            const res = await authFetch(API);
            if (res.status === 401) return;
            const body = await res.json().catch(() => ({}));
            const items = (res.ok && body.data) || [];

            if (els.historyEmpty) els.historyEmpty.hidden = items.length > 0;
            if (els.btnToggleHistory) {
                els.btnToggleHistory.innerHTML = `<i class="fas fa-eye"></i> Xem lịch sử${items.length ? ` (${items.length})` : ''}`;
            }

            // Nhóm các ảnh cùng đợt soi da (cùng batch_id hoặc chụp cách nhau <= 2 phút)
            const sessions = [];
            items.forEach(item => {
                const found = sessions.find(group => {
                    const first = group[0];
                    if (item.batch_id && first.batch_id && item.batch_id === first.batch_id) return true;
                    const t1 = new Date(item.created_at).getTime();
                    const t0 = new Date(first.created_at).getTime();
                    return Math.abs(t1 - t0) <= 120000;
                });
                if (found) found.push(item);
                else sessions.push([item]);
            });

            els.historyList.innerHTML = sessions.map(group => {
                const primary = group[0];
                const totalLesions = group.reduce((sum, g) => sum + (g.lesion_count || 0), 0);
                const anglesText = group.map(g => esc(g.angle || 'Ảnh chưa gắn góc')).join(', ');
                return `
                    <li class="skin-history-item">
                        <div class="history-info">
                            <strong>${new Date(primary.created_at).toLocaleString('vi-VN', { dateStyle: 'medium', timeStyle: 'short' })}</strong>
                            <div style="margin-top:4px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                                <span class="skin-history-angles">
                                    <i class="fas fa-layer-group"></i> ${group.length} ảnh (${anglesText})
                                </span>
                                <small style="color:#64748B;">Tổng ${totalLesions} nốt được ghi nhận</small>
                            </div>
                        </div>
                        <div class="history-actions">
                            <button type="button" class="btn btn-outline btn-sm" data-open="${primary.id}">
                                <i class="fas fa-folder-open"></i> Xem lại (${group.length} ảnh)
                            </button>
                            <button type="button" class="btn btn-outline btn-sm" style="color:#b42318;border-color:#b42318;" data-del-history="${primary.id}" aria-label="Xóa lần phân tích">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    </li>
                `;
            }).join('');
        } catch (_) {}
    }

    async function openHistoryItem(id) {
        setStatus('Đang mở kết quả cũ...');
        try {
            const res = await authFetch(`${API}/${id}`);
            const body = await res.json().catch(() => ({}));
            if (!res.ok || !body.data) throw new Error(body.message || 'Không mở được kết quả.');
            const primary = body.data;
            const src = primary.image_url ? await loadBlobImage(primary.image_url) : '';
            setStatus('');
            stopCamera();
            multiAnalyses = [{
                id: primary.id,
                angle: primary.angle || 'Ảnh chưa gắn góc',
                data: primary,
                imgSrc: src
            }];

            if (primary.related_photos && primary.related_photos.length) {
                for (const rel of primary.related_photos) {
                    const relSrc = rel.image_url ? await loadBlobImage(rel.image_url) : '';
                    multiAnalyses.push({
                        id: rel.id,
                        angle: rel.angle || 'Ảnh chưa gắn góc',
                        data: rel,
                        imgSrc: relSrc
                    });
                }
            }

            activeAnalysisIndex = 0;
            renderMultiAnalysisResult();
        } catch (err) {
            setStatus(err.message || 'Không thể mở kết quả.', true);
        }
    }

    async function deleteHistoryItem(id) {
        if (!confirm(window.CustomerLanguage?.t('Bạn có chắc muốn xóa lần soi da này? Ảnh và dữ liệu sẽ bị xóa hoàn toàn.') || 'Bạn có chắc muốn xóa lần soi da này? Ảnh và dữ liệu sẽ bị xóa hoàn toàn.')) return;
        try {
            const res = await authFetch(`${API}/${id}`, { method: 'DELETE' });
            if (res.ok) {
                if (currentAnalysis && currentAnalysis.id === id) {
                    currentAnalysis = null;
                    if (els.resultCard) els.resultCard.hidden = true;
                    if (els.recsCard) els.recsCard.hidden = true;
                    if (els.skinCaptureCard) els.skinCaptureCard.hidden = false;
                }
                loadHistory();
            }
        } catch (_) {}
    }

    // ==========================================
    // 7. SỰ KIỆN & ĐIỀU HƯỚNG
    // ==========================================
    function setupEvents() {
        const nativeCamera = document.getElementById('nativeCameraInput');
        const liveCamera = window.isSecureContext && !!navigator.mediaDevices?.getUserMedia;
        if (!liveCamera) {
            els.btnStartCameraMode.querySelector('strong').textContent = 'Chụp bằng ứng dụng camera';
            els.btnStartCameraMode.querySelector('span').textContent = 'Mở camera của điện thoại để chụp rồi chọn ảnh';
            const notice = document.getElementById('cameraAvailability');
            notice.hidden = false;
            notice.textContent = 'Địa chỉ hiện tại chưa hỗ trợ camera trực tiếp. Bạn vẫn có thể chụp bằng ứng dụng camera hoặc tải ảnh có sẵn.';
        }
        // Nút chọn Chụp Camera từ Choice Screen
        els.btnStartCameraMode?.addEventListener('click', () => {
            if (!liveCamera) { nativeCamera.click(); return; }
            if (els.modeChoiceScreen) els.modeChoiceScreen.hidden = true;
            if (els.cameraPanel) els.cameraPanel.hidden = false;
            if (els.btnChangeMode) els.btnChangeMode.hidden = false;
            startCamera();
        });

        // Nút chọn Tải ảnh từ Choice Screen
        els.btnStartUploadMode?.addEventListener('click', () => {
            if (els.modeChoiceScreen) els.modeChoiceScreen.hidden = true;
            if (els.uploadPanel) els.uploadPanel.hidden = false;
            if (els.cameraPanel) els.cameraPanel.hidden = true;
            if (els.btnChangeMode) els.btnChangeMode.hidden = false;
            stopCamera();
            retakePhotoId = null; replaceUploadId = null; els.skinFileInput.multiple = true;
            els.skinFileInput?.click();
        });

        // Nút Đổi phương thức
        const resetToChoice = () => {
            stopCamera();
            if (els.cameraPanel) els.cameraPanel.hidden = true;
            if (els.uploadPanel) els.uploadPanel.hidden = true;
            if (els.modeChoiceScreen) els.modeChoiceScreen.hidden = false;
            if (els.btnChangeMode) els.btnChangeMode.hidden = true;
        };
        els.btnChangeMode?.addEventListener('click', () => { retakePhotoId = null; resetToChoice(); });
        document.getElementById('cameraClose').addEventListener('click', () => closeCamera());
        document.getElementById('cameraReview').addEventListener('click', () => closeCamera(true));

        // Bấm nút chụp thủ công
        els.shutterBtn?.addEventListener('click', () => {
            camera.capture();
        });

        // Uploaded files retain their own identity; order never implies a face angle.
        const receivePhotos = (e) => {
            if (submitting) return;
            const files = Array.from(e.target.files || []);
            stopCamera();
            const replaceId = replaceUploadId; replaceUploadId = null;
            let overflow = false;
            for (const file of files) {
                if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) { setStatus('Chỉ hỗ trợ JPG, PNG hoặc WebP.', true); continue; }
                if (!addPhoto(file, 'upload', replaceId)) overflow = true;
                if (replaceId !== null) break;
            }
            if (overflow) setStatus('Đã đủ 3 ảnh. Hãy xóa hoặc thay ảnh nếu bạn muốn chọn ảnh khác.', true);
            else setStatus('');
            e.target.value = ''; els.skinFileInput.multiple = true;
        };
        els.skinFileInput?.addEventListener('change', receivePhotos);
        nativeCamera?.addEventListener('change', receivePhotos);
        els.skinFileInput?.addEventListener('cancel', () => {
            replaceUploadId = null; els.skinFileInput.multiple = true;
        });
        els.photoTray?.addEventListener('change', e => {
            const select = e.target.closest('[data-photo-angle]');
            if (!select || submitting) return;
            const photo = capturedPhotos.find(p => p.id === Number(select.dataset.photoAngle));
            if (photo) photo.angle = window.SkinCaptureQuality.angles.includes(select.value) ? select.value : '';
        });
        els.photoTray?.addEventListener('click', e => {
            if (submitting || camera.state === 'saving') return;
            const retake = e.target.closest('[data-retake]');
            if (retake) {
                retakePhotoId = Number(retake.dataset.retake);
                els.modeChoiceScreen.hidden = true; els.uploadPanel.hidden = true;
                els.cameraPanel.hidden = false; els.btnChangeMode.hidden = false;
                startCamera(); return;
            }
            const replace = e.target.closest('[data-replace]');
            if (replace) {
                replaceUploadId = Number(replace.dataset.replace); els.skinFileInput.multiple = false;
                els.skinFileInput.click(); return;
            }
            const del = e.target.closest('[data-del]');
            if (!del) return;
            const photo = capturedPhotos.find(p => p.id === Number(del.dataset.del));
            if (photo) URL.revokeObjectURL(photo.url);
            capturedPhotos = capturedPhotos.filter(p => p !== photo);
            renderPhotoTray(); updateAnalyzeButton();
        });

        // Tích chọn điều khoản
        els.skinConsent?.addEventListener('change', updateAnalyzeButton);

        // Bắt đầu phân tích
        els.btnAnalyze?.addEventListener('click', submitAnalysis);

        // Chuyển góc ảnh trong màn hình Kết quả
        els.switcherPills?.addEventListener('click', (e) => {
            const pill = e.target.closest('.switcher-pill');
            if (!pill) return;
            activeAnalysisIndex = Number(pill.dataset.analysisIdx);
            document.querySelectorAll('.switcher-pill').forEach((p, idx) => {
                p.classList.toggle('active', idx === activeAnalysisIndex);
            });
            displayActiveAnalysis();
        });

        // Soi ảnh khác
        els.btnAgain?.addEventListener('click', () => {
            if (els.resultCard) els.resultCard.hidden = true;
            if (els.recsCard) els.recsCard.hidden = true;
            if (els.skinCaptureCard) els.skinCaptureCard.hidden = false;
            resetToChoice();
        });

        document.getElementById('btnMorePoints')?.addEventListener('click', () => {
            detailShown += View.PAGE_SIZE;
            renderFocusPointsList(currentAnalysis?.lesions || []);
        });

        // Chọn điểm trên SVG hoặc danh sách
        els.skinPinSvg?.addEventListener('click', (e) => {
            const pin = e.target.closest('[data-pin]');
            if (pin) selectPoint(Number(pin.dataset.pin));
        });

        els.focusPointsList?.addEventListener('click', (e) => {
            const item = e.target.closest('[data-select-point]');
            if (item) selectPoint(Number(item.dataset.selectPoint));
        });

        // Lịch sử toggle
        els.btnToggleHistory?.addEventListener('click', () => {
            const isHidden = els.historyPanel.hidden;
            els.historyPanel.hidden = !isHidden;
            els.btnToggleHistory.setAttribute('aria-expanded', String(!isHidden));
        });

        els.historyList?.addEventListener('click', (e) => {
            const openBtn = e.target.closest('[data-open]');
            const delBtn = e.target.closest('[data-del-history]');
            if (openBtn) openHistoryItem(Number(openBtn.dataset.open));
            if (delBtn) deleteHistoryItem(Number(delBtn.dataset.delHistory));
        });

        document.getElementById('cameraRetry')?.addEventListener('click', startCamera);
        document.getElementById('cameraUpload')?.addEventListener('click', () => {
            const replaceId = retakePhotoId;
            closeCamera(); els.modeChoiceScreen.hidden = true; els.uploadPanel.hidden = false; els.btnChangeMode.hidden = false;
            replaceUploadId = replaceId; els.skinFileInput.multiple = replaceId === null; els.skinFileInput.click();
        });
        document.addEventListener('visibilitychange', () => { if (document.hidden) closeCamera(); });
        window.addEventListener('beforeunload', stopCamera);
        window.addEventListener('pagehide', stopCamera);
    }

    async function initialize() {
        camera = new window.SkinCamera({
            canCapture: () => retakePhotoId !== null || capturedPhotos.length < 3,
            onPhoto: blob => {
                const replacing = retakePhotoId !== null;
                const saved = addPhoto(blob, 'camera', retakePhotoId);
                retakePhotoId = null;
                if (!saved) throw Error('Đã đủ 3 ảnh. Hãy xóa một ảnh trước khi chụp tiếp.');
                return !replacing && capturedPhotos.length < 3;
            },
            onComplete: () => closeCamera(true),
        });
        renderPhotoTray(); updateAnalyzeButton();
        setupEvents();
        if (!detailId) loadHistory();
        if (requestedAnalysisId) openHistoryItem(requestedAnalysisId);
    }

    document.addEventListener('DOMContentLoaded', () => {
        if (window.CustomerAuth && !window.CustomerAuth.getAccessToken()) {
            window.CustomerAuth.restoreAccessToken().then((token) => {
                if (!token) {
                    window.CustomerAuth.redirectToLogin('Vui lòng đăng nhập để dùng chức năng soi da.', location.pathname + location.search);
                } else {
                    initialize();
                }
            });
        } else {
            initialize();
        }
    });
})();
