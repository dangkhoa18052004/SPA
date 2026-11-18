// Soi da bằng AI: các hàm thuần chọn điểm, nhóm trạng thái (viêm/bít tắc), phân vùng khuôn mặt và kiểm tra ánh sáng.
(function (root) {
    const TOP_POINTS = 8;
    const PAGE_SIZE = 20;

    const isProbability = (p) => typeof p === 'number' && Number.isFinite(p) && p >= 0 && p <= 1;

    // Sắp xếp chi tiết: điểm hợp lệ giảm dần, điểm chưa rõ nằm cuối, giữ id gốc
    function sortDetail(lesions) {
        const score = (l) => (isProbability(l.probability) ? l.probability : -1);
        return lesions.slice().sort((a, b) => score(b) - score(a) || a.id - b.id);
    }

    function topPoints(lesions, limit = TOP_POINTS) {
        return sortDetail(lesions).slice(0, limit);
    }

    function visiblePoints(data, view) {
        const lesions = data.lesions || [];
        const drawable = lesions.filter((l) => l.bbox);
        let points;
        if (view.showAll) points = sortDetail(drawable);
        else points = topPoints(lesions).filter((l) => l.bbox);
        const selected = drawable.find((l) => l.id === view.selectedId);
        if (selected && !points.includes(selected)) points = points.concat(selected);
        return points;
    }

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, (c) => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
        })[c]);
    }

    // Phân loại trực quan: 2 nhóm chính (Viêm vs Bít tắc), tránh phô điểm yếu AI
    function classifyGroup(lesion) {
        const code = (lesion.type || lesion.group || lesion.guess_type || '').toLowerCase();
        if (['papule', 'pustule', 'nodule', 'inflammatory'].includes(code)) {
            return {
                key: 'inflamed',
                name: 'Điểm sưng viêm / nhạy cảm',
                color: '#d94343',
                badgeClass: 'is-inflamed',
                action: 'Làm dịu & kháng khuẩn'
            };
        }
        if (['closed_comedo', 'open_comedo', 'non_inflammatory'].includes(code)) {
            return {
                key: 'clogged',
                name: 'Điểm bít tắc / mụn cám, mụn ẩn',
                color: '#e68a00',
                badgeClass: 'is-clogged',
                action: 'Làm sạch sâu & thanh lọc'
            };
        }
        if (code.includes('melasma') || code.includes('pigment')) {
            return {
                key: 'pigment',
                name: 'Vùng sắc tố / tàn nhang',
                color: '#8b5a2b',
                badgeClass: 'is-pigment',
                action: 'Làm mờ thâm nám'
            };
        }
        if (code.includes('scar')) {
            return {
                key: 'scar',
                name: 'Vùng sẹo / tổn thương da',
                color: '#7b4397',
                badgeClass: 'is-scar',
                action: 'Tái tạo phục hồi'
            };
        }
        return {
            key: 'clogged',
            name: 'Điểm bít tắc bã nhờn',
            color: '#e68a00',
            badgeClass: 'is-clogged',
            action: 'Làm sạch sâu'
        };
    }

    // Tính toán phân bổ theo vùng khuôn mặt (Zone Breakdown)
    function analyzeZones(lesions, imageSize) {
        const [w, h] = imageSize && imageSize.length === 2 ? imageSize : [1000, 1200];
        let tZoneCount = 0;
        let uZoneCount = 0;

        for (const l of lesions) {
            if (!l.bbox || l.bbox.length < 4) {
                tZoneCount++;
                continue;
            }
            const [x1, y1, x2, y2] = l.bbox;
            const cx = (x1 + x2) / 2;
            const cy = (y1 + y2) / 2;

            // Vùng chữ T: Nửa trên mặt (trán, y < 0.45h) hoặc dọc sống mũi & cằm (0.32w < cx < 0.68w)
            if (cy < h * 0.45 || (cx > w * 0.32 && cx < w * 0.68)) {
                tZoneCount++;
            } else {
                uZoneCount++;
            }
        }

        return {
            tZone: {
                count: tZoneCount,
                status: tZoneCount > 8 ? 'Độ bít tắc cao' : tZoneCount > 3 ? 'Có bít tắc vừa' : 'Tương đối sạch',
            },
            uZone: {
                count: uZoneCount,
                status: uZoneCount > 6 ? 'Nhạy cảm / dễ kích ứng' : uZoneCount > 2 ? 'Có điểm kích ứng nhẹ' : 'Khỏe mạnh',
            }
        };
    }

    // Đo độ sáng từ dữ liệu RGBA của canvas nhỏ (64x64)
    function calculateLuminance(imageData) {
        const data = imageData.data;
        let sum = 0;
        const totalPixels = data.length / 4;
        for (let i = 0; i < data.length; i += 4) {
            // Chuẩn Rec. 601 Luma
            sum += (0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]);
        }
        return sum / totalPixels;
    }

    // Đánh giá toàn diện điều kiện chụp: Đủ sáng (ngưỡng 90/255) & Khuôn mặt cận cảnh trong khung Oval
    function evaluateConditions(imageData) {
        const data = imageData.data;
        const w = 64;
        const h = 64;
        let lumaSum = 0;
        let skinInsideOval = 0;
        let totalInsideOval = 0;

        // Bán kính oval quy chuẩn trên lưới 64x64 (tâm 32,32; rx=20, ry=26)
        const cx = 32, cy = 32, rx = 20, ry = 26;
        const rx2 = rx * rx;
        const ry2 = ry * ry;

        for (let y = 0; y < h; y++) {
            const dy2 = (y - cy) * (y - cy);
            for (let x = 0; x < w; x++) {
                const idx = (y * w + x) * 4;
                const r = data[idx];
                const g = data[idx + 1];
                const b = data[idx + 2];

                // Độ sáng Rec. 601
                lumaSum += (0.299 * r + 0.587 * g + 0.114 * b);

                // Kiểm tra điểm ảnh có nằm trong khung oval không
                const dx2 = (x - cx) * (x - cx);
                if ((dx2 / rx2) + (dy2 / ry2) <= 1.0) {
                    totalInsideOval++;
                    // Nhận diện phổ sắc tố da người (Fitzpatrick III/IV châu Á)
                    // R > G > B, độ tương phản vừa đủ
                    if (r > 60 && g > 40 && b > 20 && r > g && r > b && (r - g) >= 10 && Math.abs(r - b) >= 10) {
                        skinInsideOval++;
                    }
                }
            }
        }

        const avgLuma = lumaSum / (w * h);
        const skinRatio = totalInsideOval > 0 ? (skinInsideOval / totalInsideOval) : 0;

        // Ngưỡng sáng tăng cường theo yêu cầu (90 trên thang 255, tương đương ~36% ánh sáng studio/phòng)
        const isLightOk = avgLuma >= 90;
        // Mặt cận cảnh: diện tích da người chiếm tối thiểu 40% diện tích khung oval
        const isFaceClose = skinRatio >= 0.40;
        const canCapture = isLightOk && isFaceClose;

        let statusMessage = 'Khuôn mặt đạt chuẩn! Sẵn sàng chụp.';
        if (!isLightOk && !isFaceClose) {
            statusMessage = '⚠️ Ánh sáng chưa đủ & Hãy đưa mặt lại gần khung oval hơn';
        } else if (!isLightOk) {
            statusMessage = '⚠️ Ánh sáng chưa đủ sáng! Vui lòng bật thêm đèn hoặc đứng trước nguồn sáng';
        } else if (!isFaceClose) {
            statusMessage = '⚠️ Hãy đưa mặt lại gần và khớp vào khung oval';
        }

        return {
            luma: Math.round(avgLuma),
            lumaPercent: Math.min(100, Math.round((avgLuma / 255) * 100)),
            isLightOk,
            skinRatio: Math.round(skinRatio * 100),
            isFaceClose,
            canCapture,
            statusMessage
        };
    }

    root.SkinAnalysisView = {
        TOP_POINTS,
        PAGE_SIZE,
        isProbability,
        sortDetail,
        topPoints,
        visiblePoints,
        escapeHtml,
        classifyGroup,
        analyzeZones,
        calculateLuminance,
        evaluateConditions,
    };
})(typeof window !== 'undefined' ? window : globalThis);
