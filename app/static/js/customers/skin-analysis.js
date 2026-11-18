// ==========================================================================
// Bin Spa - Soi da bằng AI: Trải nghiệm chuẩn Chuyên viên & Đa góc mặt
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
        skinCaptureCard: document.getElementById('skinCaptureCard'),

        // Choice Screen & Switchers
        modeChoiceScreen: document.getElementById('modeChoiceScreen'),
        btnStartCameraMode: document.getElementById('btnStartCameraMode'),
        btnStartUploadMode: document.getElementById('btnStartUploadMode'),
        btnChangeMode: document.getElementById('btnChangeMode'),

        // Camera Panels & Viewfinder
        cameraPanel: document.getElementById('cameraPanel'),
        uploadPanel: document.getElementById('uploadPanel'),
        skinVideo: document.getElementById('skinVideo'),
        calcCanvas: document.getElementById('calcCanvas'),
        cameraFlash: document.getElementById('cameraFlash'),
        countdownBadge: document.getElementById('countdownBadge'),
        faceGuide: document.getElementById('faceGuide'),
        lightingBanner: document.getElementById('lightingBanner'),
        lightingIcon: document.getElementById('lightingIcon'),
        lightingText: document.getElementById('lightingText'),
        btnToggleAutoCapture: document.getElementById('btnToggleAutoCapture'),
        guideBadge: document.getElementById('guideBadge'),

        // Docked Camera Controls
        angleBtns: document.getElementById('angleBtns'),
        btnQuickGallery: document.getElementById('btnQuickGallery'),
        dockPhotoCount: document.getElementById('dockPhotoCount'),
        shutterBtn: document.getElementById('shutterBtn'),
        btnSwitchCameraOrBack: document.getElementById('btnSwitchCameraOrBack'),
        shutterHint: document.getElementById('shutterHint'),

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
    let monitorTimer = null;
    let autoCaptureEnabled = true;
    let stableFrameCount = 0;
    let isCountingDown = false;
    let countdownTimer = null;
    let currentAngle = 'Chính diện';
    let capturedPhotos = []; // array of { id, blob, url, angle, isPrimary }
    let multiAnalyses = [];  // array of { id, angle, data, imgSrc }
    let activeAnalysisIndex = 0;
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
        const count = capturedPhotos.length;
        if (els.dockPhotoCount) els.dockPhotoCount.textContent = count;
        if (els.photoCount) els.photoCount.textContent = count;

        if (els.btnAnalyze) {
            const consentChecked = els.skinConsent && els.skinConsent.checked;
            els.btnAnalyze.disabled = !(count > 0 && consentChecked);
            if (count > 0) {
                els.btnAnalyze.innerHTML = `<i class="fas fa-wand-magic-sparkles"></i> Phân tích ngay (${count} ảnh góc mặt)`;
            } else {
                els.btnAnalyze.innerHTML = `<i class="fas fa-wand-magic-sparkles"></i> Bắt đầu phân tích da & nhận gợi ý`;
            }
        }
    }

    // Âm thanh chụp nhẹ nhàng (Web Audio API không cần tải file ngoài)
    function playShutterSound() {
        try {
            const AudioContext = window.AudioContext || window.webkitAudioContext;
            if (!AudioContext) return;
            const ctx = new AudioContext();
            const osc = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.type = 'sine';
            osc.frequency.setValueAtTime(900, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(220, ctx.currentTime + 0.08);
            gain.gain.setValueAtTime(0.25, ctx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.08);
            osc.connect(gain);
            gain.connect(ctx.destination);
            osc.start();
            osc.stop(ctx.currentTime + 0.09);
        } catch (_) {}
    }

    // Hiệu ứng chớp sáng màn hình
    function triggerFlash() {
        if (!els.cameraFlash) return;
        els.cameraFlash.hidden = false;
        setTimeout(() => {
            if (els.cameraFlash) els.cameraFlash.hidden = true;
        }, 280);
    }

    // ==========================================
    // 1. QUẢN LÝ CAMERA & KIỂM TRA ĐIỀU KIỆN CHỤP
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
                startConditionMonitoring();
            }
        } catch (err) {
            console.warn('Camera blocked or unavailable:', err);
            if (els.lightingText) {
                els.lightingText.textContent = 'Không mở được camera. Vui lòng chuyển sang Tải ảnh từ máy.';
            }
            if (els.lightingBanner) {
                els.lightingBanner.className = 'lighting-pill is-low-light';
            }
        }
    }

    function stopCamera() {
        if (monitorTimer) {
            clearInterval(monitorTimer);
            monitorTimer = null;
        }
        cancelCountdown();
        if (currentStream) {
            currentStream.getTracks().forEach(track => track.stop());
            currentStream = null;
        }
    }

    // Vòng lặp kiểm tra thời gian thực: Ánh sáng $\ge 90$ và Khuôn mặt cận cảnh trong khung
    function startConditionMonitoring() {
        if (monitorTimer) clearInterval(monitorTimer);
        const ctx = els.calcCanvas ? els.calcCanvas.getContext('2d') : null;

        monitorTimer = setInterval(() => {
            if (!els.skinVideo || els.skinVideo.readyState !== 4 || !ctx) return;
            try {
                ctx.drawImage(els.skinVideo, 0, 0, 64, 64);
                const imgData = ctx.getImageData(0, 0, 64, 64);
                const evalResult = View.evaluateConditions(imgData);

                updateConditionFeedback(evalResult);

                // Tự động chụp khi đủ điều kiện
                if (evalResult.canCapture) {
                    if (autoCaptureEnabled && !isCountingDown) {
                        stableFrameCount++;
                        if (stableFrameCount >= 5) { // Đạt chuẩn ổn định trong 1.25 giây
                            startAutoCountdown();
                        }
                    }
                } else {
                    stableFrameCount = 0;
                    if (isCountingDown) {
                        cancelCountdown();
                    }
                }
            } catch (_) {}
        }, 250);
    }

    function updateConditionFeedback(evalResult) {
        const { isLightOk, isFaceClose, canCapture, lumaPercent, statusMessage } = evalResult;

        // Cập nhật trạng thái khung Oval
        if (canCapture) {
            els.faceGuide?.classList.remove('is-low-light', 'is-not-close');
            els.faceGuide?.classList.add('is-ready');
        } else if (!isLightOk) {
            els.faceGuide?.classList.remove('is-ready', 'is-not-close');
            els.faceGuide?.classList.add('is-low-light');
        } else {
            els.faceGuide?.classList.remove('is-ready', 'is-low-light');
            els.faceGuide?.classList.add('is-not-close');
        }

        // Cập nhật banner ánh sáng
        if (els.lightingBanner) {
            els.lightingBanner.className = `lighting-pill ${isLightOk ? 'is-good' : 'is-low-light'}`;
        }
        if (els.lightingIcon) {
            els.lightingIcon.className = isLightOk ? 'fas fa-sun' : 'fas fa-triangle-exclamation';
        }
        if (els.lightingText) {
            els.lightingText.textContent = isLightOk ? `Đủ sáng (${lumaPercent}%)` : `Thiếu sáng (${lumaPercent}%)`;
        }

        // Cập nhật chỉ dẫn
        if (els.guideBadge) {
            els.guideBadge.className = `guide-instruction-badge ${canCapture ? 'is-good' : 'is-warn'}`;
            els.guideBadge.innerHTML = `<i class="${canCapture ? 'fas fa-circle-check' : 'fas fa-circle-info'}"></i> ${esc(statusMessage)}`;
        }

        // Cập nhật nút chụp
        if (els.shutterBtn) {
            els.shutterBtn.disabled = !canCapture;
        }
        if (els.shutterHint) {
            els.shutterHint.textContent = canCapture ? 'Sẵn sàng! Bấm chụp hoặc giữ yên để tự động chụp' : statusMessage;
        }
    }

    // Quy trình đếm ngược tự động chụp: 3... 2... 1... Tách!
    function startAutoCountdown() {
        if (isCountingDown) return;
        isCountingDown = true;
        let count = 3;

        if (els.countdownBadge) {
            els.countdownBadge.textContent = count;
            els.countdownBadge.hidden = false;
        }

        countdownTimer = setInterval(() => {
            count--;
            if (count > 0) {
                if (els.countdownBadge) els.countdownBadge.textContent = count;
            } else {
                clearInterval(countdownTimer);
                countdownTimer = null;
                isCountingDown = false;
                if (els.countdownBadge) els.countdownBadge.hidden = true;

                // Thực hiện chụp
                triggerFlash();
                playShutterSound();
                captureCurrentFrame();

                // Chuyển góc tiếp theo
                advanceNextAngle();
            }
        }, 700);
    }

    function cancelCountdown() {
        if (countdownTimer) {
            clearInterval(countdownTimer);
            countdownTimer = null;
        }
        isCountingDown = false;
        stableFrameCount = 0;
        if (els.countdownBadge) els.countdownBadge.hidden = true;
    }

    function advanceNextAngle() {
        if (currentAngle === 'Chính diện') {
            setAngle('Nghiêng trái');
            showAngleInstructionPrompt('Góc chính diện hoàn tất! 👉 Mời bạn nghiêng mặt sang TRÁI');
        } else if (currentAngle === 'Nghiêng trái') {
            setAngle('Nghiêng phải');
            showAngleInstructionPrompt('Góc má trái hoàn tất! 👉 Mời bạn nghiêng mặt sang PHẢI');
        } else if (currentAngle === 'Nghiêng phải') {
            showAngleInstructionPrompt('🎉 Đã chụp đủ 3 góc mặt! Bạn có thể kiểm tra lại hoặc bấm "Phân tích ngay"');
            autoCaptureEnabled = false;
            updateAutoCaptureUI();
            if (els.btnAnalyze) {
                els.btnAnalyze.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        }
    }

    function showAngleInstructionPrompt(msg) {
        if (els.guideBadge) {
            els.guideBadge.className = 'guide-instruction-badge is-good';
            els.guideBadge.innerHTML = `<i class="fas fa-sparkles"></i> ${esc(msg)}`;
        }
    }

    function setAngle(angleName) {
        currentAngle = angleName;
        document.querySelectorAll('.angle-pill, .angle-btn').forEach(b => {
            b.classList.toggle('active', b.dataset.angle === angleName);
        });
    }

    // ==========================================
    // 2. CHỤP ẢNH & QUẢN LÝ KHAY ẢNH
    // ==========================================
    function captureCurrentFrame() {
        if (!els.skinVideo || els.skinVideo.readyState !== 4) return;
        const video = els.skinVideo;
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth || 1280;
        canvas.height = video.videoHeight || 960;
        const ctx = canvas.getContext('2d');

        // Lật lại ảnh gương để có bức ảnh thật đúng chiều như mắt nhìn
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
            angle: angleName || 'Chính diện',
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
        if (els.dockPhotoCount) els.dockPhotoCount.textContent = capturedPhotos.length;

        capturedPhotos.forEach((photo) => {
            const item = document.createElement('div');
            item.className = `tray-item ${photo.isPrimary ? 'is-selected' : ''}`;
            item.title = `${photo.angle}`;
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
                        <i class="fas fa-camera"></i> ${esc(item.angle)} (${item.data.lesions?.length || 0} điểm)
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
        selectedPointId = null;

        const data = current.data;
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

        if (els.overviewSummaryText) {
            let summaryMsg = '';
            if (totalCount === 0) {
                summaryMsg = `Góc ${current.angle}: Da tương đối sạch và thông thoáng, không phát hiện thấy ổ viêm hay bít tắc lớn.`;
            } else if (inflamedCount > 0 && cloggedCount > 0) {
                summaryMsg = `Góc ${current.angle}: Phát hiện ${cloggedCount} điểm bít tắc bã nhờn và ${inflamedCount} điểm sưng viêm. Khuyên dùng liệu trình làm sạch sâu kết hợp phục hồi dịu nhẹ.`;
            } else if (inflamedCount > 0) {
                summaryMsg = `Góc ${current.angle}: Da đang có ${inflamedCount} điểm nhạy cảm sưng đỏ. Cần ưu tiên làm dịu và kháng khuẩn.`;
            } else {
                summaryMsg = `Góc ${current.angle}: Da có ${cloggedCount} điểm bít tắc lỗ chân lông. Khuyên dùng liệu trình xông hơi và lấy nhân mụn chuẩn y khoa.`;
            }
            els.overviewSummaryText.innerHTML = `<strong>Đánh giá góc ${esc(current.angle)}:</strong> ${summaryMsg}`;
        }

        const zones = View.analyzeZones(lesions, data.image_size);
        if (els.zoneTDesc) {
            els.zoneTDesc.textContent = `Ghi nhận ${zones.tZone.count} điểm. Trạng thái: ${zones.tZone.status}.`;
        }
        if (els.zoneUDesc) {
            els.zoneUDesc.textContent = `Ghi nhận ${zones.uZone.count} điểm. Trạng thái: ${zones.uZone.status}.`;
        }

        // Tải ảnh và vẽ các điểm mụn
        if (els.skinResultImg) {
            els.skinResultImg.onload = () => drawSoftPins();
            els.skinResultImg.src = current.imgSrc;
        }

        renderFocusPointsList(lesions);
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
            els.focusPointsList.innerHTML = '<p class="text-muted" style="padding:10px 0;">Không phát hiện điểm bất thường nào ở góc này.</p>';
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
    // 4. GỢI Ý LIỆU TRÌNH TỪ GEMINI
    // ==========================================
    async function loadGeminiRecommendations(analysisId) {
        if (!els.recsCard || !els.recsGrid) return;
        els.recsCard.hidden = false;
        els.recsSummary.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Gemini đang đối chiếu tình trạng da và chọn liệu trình tối ưu nhất từ Bin Spa...';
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
    // 5. GỬI PHÂN TÍCH NHIỀU ẢNH (SUBMIT)
    // ==========================================
    async function submitAnalysis() {
        if (capturedPhotos.length === 0 || !els.skinConsent.checked) return;

        els.btnAnalyze.disabled = true;
        multiAnalyses = [];
        const total = capturedPhotos.length;
        const batchId = 'batch_' + Date.now();

        try {
            for (let i = 0; i < total; i++) {
                const photo = capturedPhotos[i];
                const angleName = photo.angle || (i === 0 ? 'Chính diện' : i === 1 ? 'Nghiêng trái' : 'Nghiêng phải');
                setStatus(`Đang phân tích góc ${i + 1}/${total} (${angleName})...`, false);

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
            els.btnAnalyze.disabled = false;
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
                const anglesText = group.map(g => esc(g.angle || 'Chính diện')).join(', ');
                return `
                    <li class="skin-history-item">
                        <div class="history-info">
                            <strong>${new Date(primary.created_at).toLocaleString('vi-VN', { dateStyle: 'medium', timeStyle: 'short' })}</strong>
                            <div style="margin-top:4px;display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                                <span class="badge" style="background:rgba(223,161,61,0.18);color:#a87413;padding:2px 8px;border-radius:999px;font-size:0.75rem;font-weight:700;">
                                    <i class="fas fa-layer-group"></i> ${group.length} góc ảnh (${anglesText})
                                </span>
                                <small style="color:#64748B;">Tổng ${totalLesions} điểm cần chăm sóc</small>
                            </div>
                        </div>
                        <div class="history-actions">
                            <button type="button" class="btn btn-outline btn-sm" data-open="${primary.id}">
                                <i class="fas fa-folder-open"></i> Xem lại (${group.length} ảnh)
                            </button>
                            <button type="button" class="btn btn-outline btn-sm" style="color:#b42318;border-color:#b42318;" data-del-history="${primary.id}">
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
                angle: primary.angle || 'Chính diện',
                data: primary,
                imgSrc: src
            }];

            if (primary.related_photos && primary.related_photos.length) {
                for (const rel of primary.related_photos) {
                    const relSrc = rel.image_url ? await loadBlobImage(rel.image_url) : '';
                    multiAnalyses.push({
                        id: rel.id,
                        angle: rel.angle || 'Góc nghiêng',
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
    // 7. SỰ KIỆN & ĐIỀU HƯỚNG
    // ==========================================
    function setupEvents() {
        // Nút chọn Chụp Camera từ Choice Screen
        els.btnStartCameraMode?.addEventListener('click', () => {
            if (els.modeChoiceScreen) els.modeChoiceScreen.hidden = true;
            if (els.cameraPanel) els.cameraPanel.hidden = false;
            if (els.btnChangeMode) els.btnChangeMode.hidden = false;
            startCamera();
        });

        // Nút chọn Tải ảnh từ Choice Screen
        els.btnStartUploadMode?.addEventListener('click', () => {
            if (els.modeChoiceScreen) els.modeChoiceScreen.hidden = true;
            if (els.uploadPanel) els.uploadPanel.hidden = false;
            if (els.btnChangeMode) els.btnChangeMode.hidden = false;
            stopCamera();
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
        els.btnChangeMode?.addEventListener('click', resetToChoice);
        els.btnSwitchCameraOrBack?.addEventListener('click', resetToChoice);

        // Bật/tắt tự động chụp
        els.btnToggleAutoCapture?.addEventListener('click', () => {
            autoCaptureEnabled = !autoCaptureEnabled;
            updateAutoCaptureUI();
        });

        // Chọn góc chụp trong Camera dock
        els.angleBtns?.addEventListener('click', (e) => {
            const btn = e.target.closest('.angle-pill, .angle-btn');
            if (!btn) return;
            setAngle(btn.dataset.angle || 'Chính diện');
        });

        // Bấm nút chụp thủ công
        els.shutterBtn?.addEventListener('click', () => {
            triggerFlash();
            playShutterSound();
            captureCurrentFrame();
        });

        // Nút mở nhanh danh sách ảnh chụp
        els.btnQuickGallery?.addEventListener('click', () => {
            if (els.capturedGallery) {
                els.capturedGallery.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
        });

        // Upload file từ máy
        els.skinFileInput?.addEventListener('change', (e) => {
            const files = Array.from(e.target.files || []);
            const angles = ['Chính diện', 'Nghiêng trái', 'Nghiêng phải'];
            files.forEach((file, index) => {
                const angle = angles[index % angles.length] || `Góc ${index + 1}`;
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

        window.addEventListener('beforeunload', stopCamera);
        window.addEventListener('pagehide', stopCamera);
    }

    function updateAutoCaptureUI() {
        if (!els.btnToggleAutoCapture) return;
        els.btnToggleAutoCapture.classList.toggle('is-active', autoCaptureEnabled);
        els.btnToggleAutoCapture.innerHTML = `<i class="fas fa-bolt"></i> <span>Tự động chụp: ${autoCaptureEnabled ? 'BẬT' : 'TẮT'}</span>`;
        if (!autoCaptureEnabled) cancelCountdown();
    }

    async function initialize() {
        setupEvents();
        if (!detailId) {
            loadHistory();
            // KHÔNG tự động mở Camera khi vừa vào trang! Khách chủ động bấm chọn.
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
