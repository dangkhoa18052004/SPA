// ==========================================================================
// Bin Spa - Soi da bằng AI: Chụp trực tiếp, kiểm tra ánh sáng, phân tích vùng da & gợi ý dịch vụ
// ==========================================================================
(function () {
    const API = '/api/me/skin-analyses';
    const MAX_SIDE = 3000;
    const View = window.SkinAnalysisView;
    const detailId = Number(document.querySelector('.skin-main-container')?.dataset?.analysisId) || null;
    const esc = View.escapeHtml;

    // Elements
    const els = {
        container: document.querySelector('.skin-main-container'),
        tabCamera: document.getElementById('tabCamera'),
        tabUpload: document.getElementById('tabUpload'),
        cameraPanel: document.getElementById('cameraPanel'),
        uploadPanel: document.getElementById('uploadPanel'),
        skinVideo: document.getElementById('skinVideo'),
        calcCanvas: document.getElementById('calcCanvas'),
        faceGuide: document.getElementById('faceGuide'),
        lightingBanner: document.getElementById('lightingBanner'),
        lightingIcon: document.getElementById('lightingIcon'),
        lightingText: document.getElementById('lightingText'),
        angleBtns: document.getElementById('angleBtns'),
        shutterBtn: document.getElementById('shutterBtn'),
        skinFileInput: document.getElementById('skinFileInput'),
        capturedGallery: document.getElementById('capturedGallery'),
        photoCount: document.getElementById('photoCount'),
        photoTray: document.getElementById('photoTray'),
        skinConsent: document.getElementById('skinConsent'),
        btnAnalyze: document.getElementById('btnAnalyze'),
        skinStatus: document.getElementById('skinStatus'),

        // Result Card
        resultCard: document.getElementById('skinResultCard'),
        btnAgain: document.getElementById('btnAgain'),
        countInflamed: document.getElementById('countInflamed'),
        countClogged: document.getElementById('countClogged'),
        countTotal: document.getElementById('countTotal'),
        densityLabel: document.getElementById('densityLabel'),
        overviewSummaryText: document.getElementById('overviewSummaryText'),
        skinStageBox: document.getElementById('skinStageBox'),
        skinResultImg: document.getElementById('skinResultImg'),
        skinPinSvg: document.getElementById('skinPinSvg'),
        skinPinCaption: document.getElementById('skinPinCaption'),
        zoneTDesc: document.getElementById('zoneTDesc'),
        zoneUDesc: document.getElementById('zoneUDesc'),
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
    let currentStream = null;
    let lightCheckTimer = null;
    let currentAngle = 'Chính diện';
    let capturedPhotos = []; // array of { id, blob, url, angle, isPrimary }
    let currentAnalysis = null;
    let selectedPointId = null;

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
        if (!els.btnAnalyze) return;
        const hasPhotos = capturedPhotos.length > 0;
        const consentChecked = els.skinConsent && els.skinConsent.checked;
        els.btnAnalyze.disabled = !(hasPhotos && consentChecked);
    }

    // ==========================================
    // 1. QUẢN LÝ CAMERA & KIỂM TRA ÁNH SÁNG
    // ==========================================
    async function startCamera() {
        if (currentStream) return;
        try {
            currentStream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: 'user',
                    width: { ideal: 1280 },
                    height: { ideal: 960 }
                },
                audio: false
            });
            if (els.skinVideo) {
                els.skinVideo.srcObject = currentStream;
                await els.skinVideo.play();
                startLightMonitoring();
            }
        } catch (err) {
            console.warn('Camera error or blocked:', err);
            if (els.lightingText) {
                els.lightingText.textContent = 'Không mở được camera. Bạn có thể chuyển sang tab Tải ảnh.';
            }
            if (els.lightingBanner) {
                els.lightingBanner.className = 'lighting-banner is-low-light';
            }
        }
    }

    function stopCamera() {
        if (lightCheckTimer) {
            clearInterval(lightCheckTimer);
            lightCheckTimer = null;
        }
        if (currentStream) {
            currentStream.getTracks().forEach(track => track.stop());
            currentStream = null;
        }
    }

    function startLightMonitoring() {
        if (lightCheckTimer) clearInterval(lightCheckTimer);
        const ctx = els.calcCanvas ? els.calcCanvas.getContext('2d') : null;

        lightCheckTimer = setInterval(() => {
            if (!els.skinVideo || els.skinVideo.readyState !== 4 || !ctx) return;
            try {
                ctx.drawImage(els.skinVideo, 0, 0, 64, 64);
                const imgData = ctx.getImageData(0, 0, 64, 64);
                const luma = View.calculateLuminance(imgData);

                if (luma < 60) {
                    els.faceGuide?.classList.add('is-low-light');
                    els.faceGuide?.classList.remove('is-ready');
                    if (els.lightingBanner) els.lightingBanner.className = 'lighting-banner is-low-light';
                    if (els.lightingIcon) els.lightingIcon.className = 'fas fa-triangle-exclamation';
                    if (els.lightingText) {
                        els.lightingText.textContent = 'Ánh sáng hơi tối! Vui lòng bật thêm đèn hoặc đứng đối diện nguồn sáng.';
                    }
                } else {
                    els.faceGuide?.classList.remove('is-low-light');
                    els.faceGuide?.classList.add('is-ready');
                    if (els.lightingBanner) els.lightingBanner.className = 'lighting-banner is-good';
                    if (els.lightingIcon) els.lightingIcon.className = 'fas fa-sun';
                    if (els.lightingText) {
                        els.lightingText.textContent = 'Ánh sáng đạt chuẩn (sẵn sàng chụp)';
                    }
                }
            } catch (_) {}
        }, 350);
    }

    // ==========================================
    // 2. CHỤP VÀ QUẢN LÝ KHAY ẢNH
    // ==========================================
    function captureCurrentFrame() {
        if (!els.skinVideo || els.skinVideo.readyState !== 4) return;
        const video = els.skinVideo;
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth || 1280;
        canvas.height = video.videoHeight || 960;
        const ctx = canvas.getContext('2d');

        // Lật lại ảnh đúng chiều gương mặt khi chụp
        ctx.translate(canvas.width, 0);
        ctx.scale(-1, 1);
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

        canvas.toBlob((blob) => {
            if (!blob) return;
            addPhotoToTray(blob, currentAngle);
        }, 'image/jpeg', 0.95);
    }

    function addPhotoToTray(blob, angleName) {
        const photoUrl = URL.createObjectURL(blob);
        const isFirst = capturedPhotos.length === 0;
        capturedPhotos.push({
            id: Date.now() + Math.random(),
            blob: blob,
            url: photoUrl,
            angle: angleName,
            isPrimary: isFirst
        });
        renderPhotoTray();
        updateAnalyzeButton();
    }

    function renderPhotoTray() {
        if (!els.photoTray) return;
        els.photoTray.innerHTML = '';
        if (capturedPhotos.length === 0) {
            if (els.capturedGallery) els.capturedGallery.hidden = true;
            return;
        }

        if (els.capturedGallery) els.capturedGallery.hidden = false;
        if (els.photoCount) els.photoCount.textContent = capturedPhotos.length;

        capturedPhotos.forEach((photo) => {
            const item = document.createElement('div');
            item.className = `tray-item ${photo.isPrimary ? 'is-selected' : ''}`;
            item.title = `${photo.angle} (Bấm để chọn làm ảnh phân tích chính)`;
            item.innerHTML = `
                <img src="${photo.url}" alt="${photo.angle}">
                <span class="tray-badge">${photo.isPrimary ? '★ ' : ''}${esc(photo.angle)}</span>
                <button type="button" class="tray-remove-btn" data-del="${photo.id}" aria-label="Xóa ảnh">&times;</button>
            `;
            item.onclick = (e) => {
                if (e.target.closest('[data-del]')) return;
                capturedPhotos.forEach(p => p.isPrimary = (p.id === photo.id));
                renderPhotoTray();
            };
            els.photoTray.appendChild(item);
        });
    }

    // ==========================================
    // 3. THU NHỎ ẢNH TRƯỚC KHI GỬI (SHRINK)
    // ==========================================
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
    // 4. HIỂN THỊ KẾT QUẢ PHÂN TÍCH (SOFT PINS & ZONES)
    // ==========================================
    function displayAnalysisResult(data, imageSrc) {
        currentAnalysis = data;
        selectedPointId = null;

        if (els.resultCard) els.resultCard.hidden = false;
        if (els.skinCaptureCard) els.skinCaptureCard.hidden = true;

        const lesions = data.lesions || [];
        let inflamedCount = 0;
        let cloggedCount = 0;

        lesions.forEach(l => {
            const group = View.classifyGroup(l);
            if (group.key === 'inflamed') inflamedCount++;
            else cloggedCount++;
        });

        const totalCount = lesions.length;
        if (els.countInflamed) els.countInflamed.textContent = inflamedCount;
        if (els.countClogged) els.countClogged.textContent = cloggedCount;
        if (els.countTotal) els.countTotal.textContent = totalCount;

        if (els.densityLabel) {
            els.densityLabel.textContent = totalCount <= 5 ? 'Mật độ nhẹ' : totalCount <= 15 ? 'Mật độ trung bình' : 'Mật độ cao';
        }

        // Tóm tắt kết quả
        if (els.overviewSummaryText) {
            let summaryMsg = '';
            if (totalCount === 0) {
                summaryMsg = 'Làn da của bạn tương đối sạch và khỏe mạnh, không phát hiện thấy ổ viêm hay bít tắc lớn.';
            } else if (inflamedCount > 0 && cloggedCount > 0) {
                summaryMsg = `Phát hiện ${cloggedCount} điểm bít tắc bã nhờn và ${inflamedCount} điểm có dấu hiệu sưng viêm nhẹ. Khuyên dùng liệu trình làm sạch sâu kết hợp điện di kháng viêm.`;
            } else if (inflamedCount > 0) {
                summaryMsg = `Da đang có ${inflamedCount} điểm sưng đỏ nhạy cảm. Cần ưu tiên làm dịu và phục hồi hàng rào bảo vệ da.`;
            } else {
                summaryMsg = `Da có ${cloggedCount} điểm bít tắc lỗ chân lông (mụn cám, mụn đầu đen). Nên lấy nhân mụn chuẩn y khoa để thông thoáng lỗ chân lông.`;
            }
            els.overviewSummaryText.innerHTML = `<strong>Đánh giá chuyên gia:</strong> ${summaryMsg}`;
        }

        // Phân tích vùng da (Zones)
        const zones = View.analyzeZones(lesions, data.image_size);
        if (els.zoneTDesc) {
            els.zoneTDesc.textContent = `Ghi nhận ${zones.tZone.count} điểm. Trạng thái: ${zones.tZone.status}.`;
        }
        if (els.zoneUDesc) {
            els.zoneUDesc.textContent = `Ghi nhận ${zones.uZone.count} điểm. Trạng thái: ${zones.uZone.status}.`;
        }

        // Hiển thị ảnh
        if (els.skinResultImg) {
            els.skinResultImg.onload = () => drawSoftPins();
            els.skinResultImg.src = imageSrc;
        }

        renderFocusPointsList(lesions);
        els.resultCard.scrollIntoView({ behavior: 'smooth', block: 'start' });

        // TỰ ĐỘNG GỌI GEMINI GỢI Ý DỊCH VỤ NGAY LẬP TỨC!
        if (data.id) {
            loadGeminiRecommendations(data.id);
        }
    }

    function drawSoftPins() {
        if (!currentAnalysis || !els.skinPinSvg || !els.skinResultImg) return;
        const size = currentAnalysis.image_size || [];
        const w = size[0] || els.skinResultImg.naturalWidth;
        const h = size[1] || els.skinResultImg.naturalHeight;
        if (!w || !h) return;

        els.skinPinSvg.setAttribute('viewBox', `0 0 ${w} ${h}`);
        const lesions = currentAnalysis.lesions || [];
        const r = Math.max(12, Math.round(Math.max(w, h) / 70));

        els.skinPinSvg.innerHTML = lesions.filter(l => l.bbox && l.bbox.length === 4).map(l => {
            const [x1, y1, x2, y2] = l.bbox;
            const cx = (x1 + x2) / 2;
            const cy = (y1 + y2) / 2;
            const group = View.classifyGroup(l);
            const isSelected = l.id === selectedPointId;
            const strokeColor = group.color;

            return `
                <g class="skin-pin-group ${isSelected ? 'is-selected' : ''}" data-pin="${l.id}" transform-origin="${cx} ${cy}">
                    <circle cx="${cx}" cy="${cy}" r="${r}" class="skin-pin-circle" fill="${strokeColor}"></circle>
                    <text x="${cx}" y="${cy}" class="skin-pin-text">${l.id}</text>
                    <title>Điểm #${l.id}: ${esc(group.name)}</title>
                </g>
            `;
        }).join('');

        if (els.skinPinCaption) {
            els.skinPinCaption.textContent = `Hiển thị ${lesions.length} điểm cần chăm sóc. Chấm đỏ: sưng viêm | Chấm cam: bít tắc.`;
        }
    }

    function renderFocusPointsList(lesions) {
        if (!els.focusPointsList) return;
        if (!lesions.length) {
            els.focusPointsList.innerHTML = '<p class="text-muted" style="padding:10px 0;">Không phát hiện điểm bất thường nào.</p>';
            return;
        }

        els.focusPointsList.innerHTML = lesions.map(l => {
            const group = View.classifyGroup(l);
            const isSelected = l.id === selectedPointId;
            return `
                <div class="focus-point-item ${isSelected ? 'is-selected' : ''}" data-select-point="${l.id}">
                    <span class="focus-point-tag">
                        <span class="focus-badge ${group.badgeClass}">${l.id}</span>
                        <span>${esc(group.name)}</span>
                    </span>
                    <small style="color:${group.color};font-weight:600;">${group.action}</small>
                </div>
            `;
        }).join('');
    }

    function selectPoint(id) {
        selectedPointId = selectedPointId === id ? null : id;
        drawSoftPins();
        renderFocusPointsList(currentAnalysis?.lesions || []);

        if (selectedPointId && els.skinStageBox) {
            els.skinStageBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
    }

    // ==========================================
    // 5. GỢI Ý LIỆU TRÌNH GEMINI (TỰ ĐỘNG 100%)
    // ==========================================
    async function loadGeminiRecommendations(analysisId) {
        if (!els.recsCard || !els.recsGrid) return;
        els.recsCard.hidden = false;
        els.recsSummary.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Gemini đang rà soát danh mục Spa và chọn liệu trình tối ưu nhất...';
        els.recsGrid.innerHTML = '';

        try {
            const res = await authFetch(`${API}/${analysisId}/recommendations`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({})
            });
            const json = await res.json().catch(() => ({}));
            if (!res.ok || !json.data) throw new Error(json.message || 'Không thể tải gợi ý dịch vụ.');

            const data = json.data;
            const recs = data.recommendations || [];

            if (els.recsSummary) {
                els.recsSummary.textContent = data.summary || 'Các liệu trình dưới đây được đề xuất tối ưu theo tình trạng da của bạn:';
            }

            if (!recs.length) {
                els.recsGrid.innerHTML = '<p class="text-muted" style="grid-column:1/-1;">Chưa có dịch vụ phù hợp trong danh mục.</p>';
                return;
            }

            // Render các thẻ dịch vụ
            els.recsGrid.innerHTML = recs.map(s => `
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
                    </div>
                    <div class="rec-actions">
                        <a class="btn btn-outline" href="${s.detail_url}">Xem chi tiết</a>
                        <a class="btn btn-primary" href="${s.booking_url}">Đặt lịch ngay</a>
                    </div>
                </div>
            `).join('');

            // ĐỒNG BỘ GỢI Ý SANG TRANG DỊCH VỤ (/services)
            try {
                localStorage.setItem('binspa_skin_recommendations', JSON.stringify({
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
                els.recsSummary.textContent = 'Gợi ý dịch vụ tạm thời chưa khả dụng. Bạn có thể đặt lịch để chuyên viên tư vấn trực tiếp.';
            }
        }
    }

    // ==========================================
    // 6. GỬI PHÂN TÍCH (SUBMIT)
    // ==========================================
    async function submitAnalysis() {
        if (capturedPhotos.length === 0 || !els.skinConsent.checked) return;
        const primaryPhoto = capturedPhotos.find(p => p.isPrimary) || capturedPhotos[0];

        setStatus('Đang tải ảnh và phân tích da qua AI...', false);
        els.btnAnalyze.disabled = true;

        try {
            const shrunkBlob = await shrink(primaryPhoto.blob);
            const fd = new FormData();
            fd.append('image', shrunkBlob, 'face.jpg');
            fd.append('consent', els.skinConsent.value);

            const res = await authFetch(API, { method: 'POST', body: fd });
            const body = await res.json().catch(() => ({}));
            if (!res.ok || !body.data) throw new Error(body.message || 'Không thể phân tích ảnh.');

            const data = body.data;
            const imgSrc = data.image_url ? await loadBlobImage(data.image_url) : primaryPhoto.url;

            setStatus('');
            stopCamera();
            displayAnalysisResult(data, imgSrc);
            loadHistory();
        } catch (err) {
            setStatus(err.message || 'Lỗi trong quá trình phân tích ảnh.', true);
            els.btnAnalyze.disabled = false;
        }
    }

    async function loadBlobImage(url) {
        const res = await authFetch(url);
        if (!res.ok) throw new Error('Không tải được ảnh.');
        return URL.createObjectURL(await res.blob());
    }

    // ==========================================
    // 7. LỊCH SỬ PHÂN TÍCH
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

            els.historyList.innerHTML = items.map(item => `
                <li class="skin-history-item">
                    <div class="history-info">
                        <strong>${new Date(item.created_at).toLocaleString('vi-VN', { dateStyle: 'medium', timeStyle: 'short' })}</strong>
                        <small>Ghi nhận: ${item.lesion_count || 0} điểm cần chăm sóc</small>
                    </div>
                    <div class="history-actions">
                        <button type="button" class="btn btn-outline btn-sm" data-open="${item.id}">Mở lại</button>
                        <button type="button" class="btn btn-outline btn-sm" style="color:#b42318;border-color:#b42318;" data-del-history="${item.id}">Xóa</button>
                    </div>
                </li>
            `).join('');
        } catch (_) {}
    }

    async function openHistoryItem(id) {
        setStatus('Đang mở kết quả cũ...');
        try {
            const res = await authFetch(`${API}/${id}`);
            const body = await res.json().catch(() => ({}));
            if (!res.ok || !body.data) throw new Error(body.message || 'Không mở được kết quả.');
            const src = body.data.image_url ? await loadBlobImage(body.data.image_url) : '';
            setStatus('');
            stopCamera();
            displayAnalysisResult(body.data, src);
        } catch (err) {
            setStatus(err.message || 'Không thể mở kết quả.', true);
        }
    }

    async function deleteHistoryItem(id) {
        if (!confirm('Bạn có chắc muốn xóa lần soi da này? Ảnh và dữ liệu sẽ bị xóa hoàn toàn.')) return;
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
    // 8. SỰ KIỆN & KHỞI TẠO
    // ==========================================
    function setupEvents() {
        // Switch tab Camera / Upload
        els.tabCamera?.addEventListener('click', () => {
            els.tabCamera.classList.add('active');
            els.tabUpload?.classList.remove('active');
            if (els.cameraPanel) els.cameraPanel.hidden = false;
            if (els.uploadPanel) els.uploadPanel.hidden = true;
            startCamera();
        });

        els.tabUpload?.addEventListener('click', () => {
            els.tabUpload.classList.add('active');
            els.tabCamera?.classList.remove('active');
            if (els.uploadPanel) els.uploadPanel.hidden = false;
            if (els.cameraPanel) els.cameraPanel.hidden = true;
            stopCamera();
        });

        // Chọn góc chụp
        els.angleBtns?.addEventListener('click', (e) => {
            const btn = e.target.closest('.angle-btn');
            if (!btn) return;
            document.querySelectorAll('.angle-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentAngle = btn.dataset.angle || 'Chính diện';
        });

        // Bấm nút chụp
        els.shutterBtn?.addEventListener('click', captureCurrentFrame);

        // Upload file từ máy
        els.skinFileInput?.addEventListener('change', (e) => {
            const files = Array.from(e.target.files || []);
            files.forEach((file, index) => {
                const angle = files.length > 1 ? `Góc ${index + 1}` : currentAngle;
                addPhotoToTray(file, angle);
            });
            els.skinFileInput.value = '';
        });

        // Xóa ảnh khỏi khay
        els.photoTray?.addEventListener('click', (e) => {
            const delBtn = e.target.closest('[data-del]');
            if (!delBtn) return;
            const photoId = Number(delBtn.dataset.del);
            capturedPhotos = capturedPhotos.filter(p => p.id !== photoId);
            if (capturedPhotos.length && !capturedPhotos.some(p => p.isPrimary)) {
                capturedPhotos[0].isPrimary = true;
            }
            renderPhotoTray();
            updateAnalyzeButton();
        });

        // Tích chọn điều khoản
        els.skinConsent?.addEventListener('change', updateAnalyzeButton);

        // Nút phân tích
        els.btnAnalyze?.addEventListener('click', submitAnalysis);

        // Nút soi ảnh khác
        els.btnAgain?.addEventListener('click', () => {
            if (els.resultCard) els.resultCard.hidden = true;
            if (els.recsCard) els.recsCard.hidden = true;
            if (els.skinCaptureCard) els.skinCaptureCard.hidden = false;
            if (els.tabCamera?.classList.contains('active')) {
                startCamera();
            }
        });

        // Chọn điểm trên danh sách hoặc trên ảnh
        els.skinPinSvg?.addEventListener('click', (e) => {
            const pin = e.target.closest('[data-pin]');
            if (pin) selectPoint(Number(pin.dataset.pin));
        });

        els.focusPointsList?.addEventListener('click', (e) => {
            const item = e.target.closest('[data-select-point]');
            if (item) selectPoint(Number(item.dataset.selectPoint));
        });

        // Lịch sử toggle và action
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

        // Dọn dẹp camera khi rời trang
        window.addEventListener('beforeunload', stopCamera);
        window.addEventListener('pagehide', stopCamera);
    }

    async function initialize() {
        setupEvents();
        if (!detailId) {
            loadHistory();
            startCamera();
        } else {
            openHistoryItem(detailId);
        }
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
